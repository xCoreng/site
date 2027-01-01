"""The ledger under load (PostgreSQL): four ways to write a transfer, then idempotency, deadlock and reconciliation.
Usage: t3_ledger.py [variant|checks]. Each variant uses its own database, so variants can run side by side."""
import random, sys, threading, time, uuid
import psycopg
from engines import PW

DSN = f"host=127.0.0.1 port=55432 user=postgres password={PW}"
N_ACC, START, WORKERS, EACH = 10, 1000, 8, 100


def connect(): return psycopg.connect(DSN, autocommit=True)


def reset():
    with connect() as c:
        c.execute("DROP TABLE IF EXISTS entry, transfer, account CASCADE; DROP FUNCTION IF EXISTS post_transfer")
        c.execute(open("ledger.sql").read())
        c.execute("INSERT INTO account SELECT g, %s FROM generate_series(1, %s) g", (START, N_ACC))


def naive(c, d, r, a):
    """Read both balances, compute in the client, write the results back. READ COMMITTED."""
    with c.transaction():
        b = dict(c.execute("SELECT id, balance FROM account WHERE id IN (%s, %s)", (d, r)).fetchall())
        if b[d] < a: return
        c.execute("UPDATE account SET balance = %s WHERE id = %s", (b[d] - a, d))
        c.execute("UPDATE account SET balance = %s WHERE id = %s", (b[r] + a, r))


def naive_serializable(c, d, r, a):
    c.isolation_level = psycopg.IsolationLevel.SERIALIZABLE
    naive(c, d, r, a)


def locked(c, d, r, a):
    """Same arithmetic in the client, but both rows are locked first, always in id order."""
    with c.transaction():
        b = dict(c.execute("SELECT id, balance FROM account WHERE id IN (%s, %s) ORDER BY id FOR UPDATE", (d, r)).fetchall())
        if b[d] < a: return
        c.execute("UPDATE account SET balance = %s WHERE id = %s", (b[d] - a, d))
        c.execute("UPDATE account SET balance = %s WHERE id = %s", (b[r] + a, r))


def function(c, d, r, a):
    c.execute("SELECT post_transfer(%s, %s, %s, %s)", (uuid.uuid4(), d, r, a))


def function_for_update(c, d, r, a):
    """The first version of post_transfer: FOR UPDATE instead of FOR NO KEY UPDATE (see README)."""
    function(c, d, r, a)


def load(fn, seed, each=EACH, limit=None):
    reset(); retries = [0] * WORKERS; done = [0] * WORKERS; gave = [0] * WORKERS; codes = {}
    if fn is function_for_update:
        with connect() as c: c.execute(open("ledger.sql").read().split("CREATE FUNCTION")[1].join(["CREATE OR REPLACE FUNCTION", ""]).replace("FOR NO KEY UPDATE", "FOR UPDATE"))
    def work(i):
        rnd = random.Random(seed * 100 + i)
        with connect() as c:
            for _ in range(each):
                d, r = rnd.sample(range(1, N_ACC + 1), 2); a = rnd.randint(1, 20)
                while not limit or time.time() - t0 < limit:
                    try: fn(c, d, r, a); done[i] += 1; break
                    except (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected) as e:
                        retries[i] += 1; codes[e.sqlstate] = codes.get(e.sqlstate, 0) + 1
                        time.sleep(rnd.random() * 0.005)
                    except psycopg.errors.CheckViolation: gave[i] += 1; break
    t0 = time.time(); ts = [threading.Thread(target=work, args=(i,)) for i in range(WORKERS)]
    [t.start() for t in ts]; [t.join() for t in ts]; dt = time.time() - t0
    with connect() as c: total = c.execute("SELECT sum(balance) FROM account").fetchone()[0]
    print(f"{fn.__name__:20} seed {seed}: {sum(done)} done, {sum(gave)} rejected, {sum(retries)} retries {codes}, {sum(done)/dt:6.0f}/s, money drift {total - N_ACC*START:+}" + (f" (stopped after {limit} s)" if limit else ""), flush=True)


def idempotency():
    reset(); k = uuid.uuid4(); out = []; gate = threading.Barrier(16)
    def go():
        with connect() as c: gate.wait(); out.append(c.execute("SELECT post_transfer(%s, 1, 2, 50)", (k,)).fetchone()[0])
    ts = [threading.Thread(target=go) for _ in range(16)]; [t.start() for t in ts]; [t.join() for t in ts]
    with connect() as c:
        print("idempotency, 16 concurrent copies:", {x: out.count(x) for x in set(out)}, "balances", c.execute("SELECT balance FROM account WHERE id < 3 ORDER BY id").fetchall())
        try: c.execute("SELECT post_transfer(%s, 1, 2, 51)", (k,))
        except Exception as e: print("same key, other amount:", str(e).splitlines()[0])
        try: c.execute("SELECT post_transfer(%s, 1, 2, 5000)", (uuid.uuid4(),))
        except Exception as e: print("overdraft:", e.sqlstate, str(e).splitlines()[0])
        for a in ("0.005", "50.005", "NaN"):
            try: c.execute("SELECT post_transfer(%s, 1, 2, %s::numeric)", (uuid.uuid4(), a)); print("amount", a, "accepted")
            except Exception as e: print(f"amount {a}:", str(e).splitlines()[0])
        print("rows after the rejected calls: transfers", c.execute("SELECT count(*) FROM transfer").fetchone()[0], "entries", c.execute("SELECT count(*) FROM entry").fetchone()[0])


def refused_key():
    """A refused transfer leaves no key: the same request is posted once the account is funded."""
    reset(); k = uuid.uuid4()
    with connect() as c:
        try: c.execute("SELECT post_transfer(%s, 1, 2, 5000)", (k,))
        except psycopg.errors.CheckViolation as e: first = e.sqlstate
        c.execute("UPDATE account SET balance = balance + 5000 WHERE id = 1")
        print("same key, refused then funded:", first, "then", c.execute("SELECT post_transfer(%s, 1, 2, 5000)", (k,)).fetchone()[0])


def permissions():
    """A role that may execute the function and may not write to the tables."""
    reset()
    def attempt(sql):
        with connect() as c:
            c.execute("SET ROLE teller")
            try: c.execute(sql); return "ok"
            except Exception as e: return f"{e.sqlstate} {str(e).splitlines()[0]}"
    call = f"SELECT post_transfer('{uuid.uuid4()}', 1, 2, 50)"
    with connect() as c:
        c.execute("DROP ROLE IF EXISTS teller"); c.execute("CREATE ROLE teller")
        c.execute("REVOKE EXECUTE ON FUNCTION post_transfer FROM PUBLIC"); c.execute("GRANT EXECUTE ON FUNCTION post_transfer TO teller")
        print("teller, function as written:", attempt(call))
        c.execute("ALTER FUNCTION post_transfer SECURITY DEFINER SET search_path = public, pg_temp")
        print("teller, SECURITY DEFINER:", attempt(call), "| direct UPDATE:", attempt("UPDATE account SET balance = 0"))
        c.execute("REVOKE ALL ON FUNCTION post_transfer FROM teller"); c.execute("DROP ROLE teller")


def deadlock():
    """Two transfers in opposite directions without a fixed lock order."""
    reset(); res = []; gate = threading.Barrier(2)
    def go(a, b):
        with connect() as c:
            try:
                with c.transaction():
                    c.execute("UPDATE account SET balance = balance - 1 WHERE id = %s", (a,)); gate.wait()
                    c.execute("UPDATE account SET balance = balance + 1 WHERE id = %s", (b,))
                res.append("committed")
            except Exception as e: res.append(e.sqlstate)
    ts = [threading.Thread(target=go, args=x) for x in ((1, 2), (2, 1))]; [t.start() for t in ts]; [t.join() for t in ts]
    print("opposite lock order:", sorted(res))


def reconcile():
    reset()
    with connect() as c:
        for i in range(200): c.execute("SELECT post_transfer(%s, %s, %s, 3)", (uuid.uuid4(), i % 9 + 1, 10))
        q = f"""SELECT a.id, a.balance - {START} - coalesce(sum(e.amount), 0) AS diff FROM account a LEFT JOIN entry e ON e.account = a.id
                GROUP BY a.id HAVING a.balance - {START} - coalesce(sum(e.amount), 0) <> 0"""
        print("reconciliation breaks, clean run:", c.execute(q).fetchall())
        c.execute("UPDATE account SET balance = balance + 7 WHERE id = 4")  # a manual fix that bypasses the journal
        print("reconciliation breaks after a manual update:", c.execute(q).fetchall())


VARIANTS = (naive, naive_serializable, locked, function, function_for_update)

if __name__ == "__main__":
    for name in sys.argv[1:] or [f.__name__ for f in VARIANTS] + ["checks"]:
        DSN = DSN.split(" dbname=")[0]
        with connect() as c:
            if not c.execute("SELECT 1 FROM pg_database WHERE datname = %s", (f"lab_{name}",)).fetchone(): c.execute(f"CREATE DATABASE lab_{name}")
        DSN += f" dbname=lab_{name}"
        if name == "checks": idempotency(); refused_key(); permissions(); deadlock(); reconcile()
        elif name == "function_for_update": load(function_for_update, 1, limit=20)   # stops after 20 s
        else:
            for seed in (1, 2, 3): load(globals()[name], seed)
