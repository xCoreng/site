"""Isolation: five anomalies, every level each engine offers, two scripted sessions.
Usage: t2_isolation.py [--fixes] [engine ...]. --fixes runs the repaired code at each engine's default level instead."""
import queue, sys, threading, time
from engines import *

LEVELS = {
    "postgresql": ["READ COMMITTED", "REPEATABLE READ", "SERIALIZABLE"],
    "mysql": ["READ UNCOMMITTED", "READ COMMITTED", "REPEATABLE READ", "SERIALIZABLE"],
    "sqlserver": ["READ UNCOMMITTED", "READ COMMITTED", "RCSI", "REPEATABLE READ", "SNAPSHOT", "SERIALIZABLE"],
    "oracle": ["READ COMMITTED", "SERIALIZABLE"],
}
STEP = 0.5  # seconds to wait before treating a statement as blocked and moving to the other session


class Actor(threading.Thread):
    """Runs the steps of one session in order; a blocked step does not stop the other session."""

    def __init__(self, engine, level):
        super().__init__(daemon=True)
        self.s, self.q, self.err, self.val, self.blocked = Session(engine), queue.Queue(), None, {}, False
        self.level, self.committed = level, False
        self.start()

    def run(self):
        while True:
            fn, done = self.q.get()
            if fn is None: break
            if self.err is None:
                try: fn(self)
                except Exception as e:
                    self.err = "rule refused the withdrawal" if isinstance(e, AssertionError) else code(self.s.engine, e)
                    try: self.s.rollback()
                    except Exception: pass
            done.set()

    def do(self, fn):
        d = threading.Event(); self.q.put((fn, d))
        if not d.wait(STEP): self.blocked = True
        return d


def begin(a): a.s.begin(a.level)
def commit(a): a.s.commit(); a.committed = True
def rollback(a): a.s.rollback()
def read(key, sql): return lambda a: a.val.__setitem__(key, a.s.one(sql))
def write(f): return lambda a: a.s.run(f(a) if callable(f) else f)

BAL = "SELECT bal FROM acct WHERE id = 1"
SUM = "SELECT SUM(bal) FROM acct WHERE owner = 'X'"
CNT = "SELECT COUNT(*) FROM orders_t WHERE qty > 10"


def check_then_withdraw(acct):
    def f(a):
        assert a.val["sum"] >= 150   # the application rule: never withdraw more than the joint balance
        a.s.run(f"UPDATE acct SET bal = bal - 150 WHERE id = {acct}")
    return f


SCENARIOS = {
    "dirty read": ([(1, begin), (2, begin), (1, write("UPDATE acct SET bal = 50 WHERE id = 1")), (2, read("r", BAL)), (1, rollback), (2, commit)],
                   lambda t1, t2, f: t2.val.get("r") == 50),
    "non-repeatable read": ([(2, begin), (2, read("r1", BAL)), (1, begin), (1, write("UPDATE acct SET bal = 50 WHERE id = 1")), (1, commit), (2, read("r2", BAL)), (2, commit)],
                            lambda t1, t2, f: None not in (t2.val.get("r1"), t2.val.get("r2")) and t2.val["r1"] != t2.val["r2"]),
    "phantom": ([(2, begin), (2, read("r1", CNT)), (1, begin), (1, write("INSERT INTO orders_t (id, qty) VALUES (2, 20)")), (1, commit), (2, read("r2", CNT)), (2, commit)],
                lambda t1, t2, f: None not in (t2.val.get("r1"), t2.val.get("r2")) and t2.val["r1"] != t2.val["r2"]),
    "lost update": ([(1, begin), (2, begin), (1, read("b", BAL)), (2, read("b", BAL)),
                     (1, write(lambda a: f"UPDATE acct SET bal = {a.val['b'] - 30} WHERE id = 1")), (1, commit),
                     (2, write(lambda a: f"UPDATE acct SET bal = {a.val['b'] - 50} WHERE id = 1")), (2, commit)],
                    lambda t1, t2, f: t1.committed and t2.committed and f["bal"] != 20),
    "write skew": ([(1, begin), (2, begin), (1, read("sum", SUM)), (2, read("sum", SUM)),
                    (1, check_then_withdraw(1)), (2, check_then_withdraw(2)), (1, commit), (2, commit)],
                   lambda t1, t2, f: t1.committed and t2.committed and f["sum"] < 0),
}


def lock_rows(where):
    """Lock the rows a decision depends on before reading them."""
    def f(a):
        if a.s.engine == "sqlserver": a.s.cur.execute(f"SELECT id, bal FROM acct WITH (UPDLOCK, ROWLOCK, HOLDLOCK) WHERE {where}")
        else: a.s.cur.execute(f"SELECT id, bal FROM acct WHERE {where} ORDER BY id FOR UPDATE")
        a.val["sum"] = int(sum(r[1] for r in a.s.cur.fetchall()))
    return f


LOST, SKEW = SCENARIOS["lost update"][1], SCENARIOS["write skew"][1]
FIXES = {
    "lost update: relative UPDATE": ([(1, begin), (2, begin), (1, read("b", BAL)), (2, read("b", BAL)),
        (1, write("UPDATE acct SET bal = bal - 30 WHERE id = 1")), (1, commit), (2, write("UPDATE acct SET bal = bal - 50 WHERE id = 1")), (2, commit)], LOST),
    "lost update: locking read": ([(1, begin), (2, begin), (1, lock_rows("id = 1")), (1, read("b", BAL)), (2, lock_rows("id = 1")), (2, read("b", BAL)),
        (1, write(lambda a: f"UPDATE acct SET bal = {a.val['b'] - 30} WHERE id = 1")), (1, commit),
        (2, write(lambda a: f"UPDATE acct SET bal = {a.val['b'] - 50} WHERE id = 1")), (2, commit)], LOST),
    "write skew: locking read": ([(1, begin), (2, begin), (1, lock_rows("owner = 'X'")), (1, read("sum", SUM)), (2, lock_rows("owner = 'X'")), (2, read("sum", SUM)),
        (1, check_then_withdraw(1)), (1, commit), (2, check_then_withdraw(2)), (2, commit)], SKEW),
    "write skew: plain read first": ([(1, begin), (2, begin), (1, read("sum", SUM)), (2, read("sum", SUM)),
        (1, lock_rows("owner = 'X'")), (1, read("sum", SUM)), (2, lock_rows("owner = 'X'")), (2, read("sum", SUM)),
        (1, check_then_withdraw(1)), (1, commit), (2, check_then_withdraw(2)), (2, commit)], SKEW),
    "write skew: use locked values": ([(1, begin), (2, begin), (1, read("sum", SUM)), (2, read("sum", SUM)),
        (1, lock_rows("owner = 'X'")), (2, lock_rows("owner = 'X'")),
        (1, check_then_withdraw(1)), (1, commit), (2, check_then_withdraw(2)), (2, commit)], SKEW),
}
DEFAULT = {"postgresql": "READ COMMITTED", "mysql": "REPEATABLE READ", "sqlserver": "READ COMMITTED", "oracle": "READ COMMITTED"}


def reset(s):
    drop(s, "acct", "orders_t")
    s.run("CREATE TABLE acct (id INT PRIMARY KEY, owner CHAR(1) NOT NULL, bal INT NOT NULL)")
    s.run("CREATE TABLE orders_t (id INT PRIMARY KEY, qty INT NOT NULL)")
    for q in ("INSERT INTO acct VALUES (1, 'X', 100)", "INSERT INTO acct VALUES (2, 'X', 100)", "INSERT INTO orders_t VALUES (1, 50)"): s.run(q)
    if s.engine == "oracle": s.c.commit()


def trial(engine, level, name):
    steps, bad = (SCENARIOS | FIXES)[name]
    ctl = Session(engine); reset(ctl)
    t = {1: Actor(engine, level), 2: Actor(engine, level)}
    waits = [t[n].do(fn) for n, fn in steps]
    for d in waits:
        if not d.wait(60): raise RuntimeError("stuck")
    final = {"bal": ctl.one(BAL), "sum": ctl.one(SUM)}
    r = dict(hit=bad(t[1], t[2], final), errs=[x.err for x in t.values() if x.err], blocked=any(x.blocked for x in t.values()), final=final)
    for a in t.values(): a.q.put((None, None)); a.join(5); a.s.close()
    ctl.close()
    return r


def main(engines, reps=3, fixes=False):
    for e in engines:
        for lv in [DEFAULT[e]] if fixes else LEVELS[e]:
            if e == "sqlserver": rcsi(lv == "RCSI")
            for name in FIXES if fixes else SCENARIOS:
                rs = [trial(e, lv, name) for _ in range(reps)]
                hits = sum(r["hit"] for r in rs)
                how = sorted({", ".join(r["errs"]) or ("waited" if r["blocked"] else "old version or no conflict") for r in rs})
                print(f"{e:11}|{lv:16}|{name:29}|{'ANOMALY' if hits else 'prevented':9}|{hits}/{reps}|{'' if hits == reps else '; '.join(how):32}|final {rs[-1]['final']}", flush=True)
    if "sqlserver" in engines: rcsi(False)


if __name__ == "__main__":
    admin_sqlserver()
    args = [a for a in sys.argv[1:] if a != "--fixes"]
    main(args or ENGINES, fixes="--fixes" in sys.argv)
