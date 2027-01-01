"""Durability: kill -9 the whole container while a client is committing, restart, compare with what was acknowledged.
Usage: t4_durability.py engine [trials]. A process crash, not a power cut: the operating system page cache survives."""
import subprocess, sys, threading, time
from engines import *

BOX = {"postgresql": "acid-pg", "mysql": "acid-my", "sqlserver": "acid-ms", "oracle": "acid-or"}
MODES = {"postgresql": ["default", "synchronous_commit=off"], "mysql": ["default", "flush_log_at_trx_commit=0", "flush_log_at_trx_commit=2"],
         "sqlserver": ["default", "DELAYED_DURABILITY"], "oracle": ["default", "WRITE BATCH NOWAIT"]}


def wait_up(e, secs=150):
    t0 = time.time()
    while True:
        try: s = Session(e); s.one("SELECT COUNT(*) FROM dur"); return s, time.time() - t0
        except Exception:
            if time.time() - t0 > secs: raise
            time.sleep(0.5)


def trial(e, mode):
    s = Session(e); drop(s, "dur"); s.run("CREATE TABLE dur (id INT PRIMARY KEY)")
    if e == "mysql": s.run(f"SET GLOBAL innodb_flush_log_at_trx_commit = {mode[-1] if '=' in mode else 1}")
    if e == "sqlserver": s.run("ALTER DATABASE acid SET DELAYED_DURABILITY = " + ("ALLOWED" if mode != "default" else "DISABLED"))
    if e == "postgresql" and mode != "default": s.run("SET synchronous_commit = off")
    o = Session(e); o.begin("READ COMMITTED"); o.run("INSERT INTO dur (id) VALUES (-1)")   # never committed
    acked = [0]
    def client():
        i = 0
        try:
            while True:
                i += 1
                if e == "sqlserver": s.run("BEGIN TRANSACTION")
                elif e in ("postgresql", "mysql"): s.run("BEGIN")
                s.run(f"INSERT INTO dur (id) VALUES ({i})")
                if e == "sqlserver" and mode != "default": s.run("COMMIT TRANSACTION WITH (DELAYED_DURABILITY = ON)")
                elif e == "oracle" and mode != "default": s.run("COMMIT WRITE BATCH NOWAIT")
                else: s.commit()
                acked[0] = i
        except Exception: pass
    t = threading.Thread(target=client, daemon=True); t.start(); time.sleep(2.0)
    subprocess.run(["docker", "kill", "-s", "KILL", BOX[e]], check=True, capture_output=True); t.join(20)
    subprocess.run(["docker", "start", BOX[e]], check=True, capture_output=True)
    n, up = wait_up(e)
    top, rows, open_ = n.one("SELECT COALESCE(MAX(id), 0) FROM dur WHERE id > 0"), n.one("SELECT COUNT(*) FROM dur WHERE id > 0"), n.one("SELECT COUNT(*) FROM dur WHERE id = -1")
    n.close()
    print(f"{e:11}|{mode:26}|acknowledged {acked[0]:6}|recovered {top:6}|lost {max(0, acked[0]-top):5}|unacknowledged but present {max(0, top-acked[0])}|gaps {top-rows}|uncommitted row present {open_}|back in {up:4.1f} s", flush=True)


if __name__ == "__main__":
    e = sys.argv[1]
    for m in MODES[e]:
        for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 3): trial(e, m)
