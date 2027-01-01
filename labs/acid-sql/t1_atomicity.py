"""Atomicity and consistency: what is left when one statement fails and the client commits anyway?"""
from engines import *


def setup(s):
    drop(s, "orders", "profiles", "users")
    s.run("CREATE TABLE users (id INT PRIMARY KEY, name VARCHAR(20) NOT NULL)")
    s.run("CREATE TABLE profiles (user_id INT NOT NULL, bio VARCHAR(20), CONSTRAINT fk_p FOREIGN KEY (user_id) REFERENCES users(id))")
    s.run("CREATE TABLE orders (id INT PRIMARY KEY, user_id INT NOT NULL, CONSTRAINT fk_o FOREIGN KEY (user_id) REFERENCES users(id))")


def attempt(s, sql):
    try:
        s.run(sql)
        return "ok"
    except Exception as e:
        return code(s.engine, e)


def case(s, name, before=None, savepoint=False, bad="INSERT INTO profiles (user_id, bio) VALUES (99, 'no such user')", end="commit"):
    s.run("DELETE FROM profiles"); s.run("DELETE FROM users")
    if s.engine == "oracle": s.c.commit()
    if before: s.run(before)
    s.begin("READ COMMITTED")
    s.run("INSERT INTO users (id, name) VALUES (1, 'Ana')")
    if savepoint: s.run("SAVE TRANSACTION sp" if s.engine == "sqlserver" else "SAVEPOINT sp")
    err = attempt(s, bad)
    nxt = None
    if savepoint: s.run("ROLLBACK TRANSACTION sp" if s.engine == "sqlserver" else "ROLLBACK TO SAVEPOINT sp")
    elif s.engine == "postgresql": nxt = attempt(s, "SELECT 1")
    try:
        s.commit() if end == "commit" else s.rollback()
        c = end
    except Exception as e:
        c = f"{end} failed: {code(s.engine, e)}"
        s.rollback()
    tag = s.cur.statusmessage if s.engine == "postgresql" and s.cur.statusmessage else ""
    n = s.one("SELECT COUNT(*) FROM users")
    print(f"{s.engine:11} {name:34} failing statement: {err:15} then {c} {tag:9} users rows = {n}" + (f"  (next statement: {nxt})" if nxt else ""))


def case_try_catch(s):
    """The same savepoint inside one batch with TRY/CATCH, the form a stored procedure would use."""
    s.run("DELETE FROM profiles"); s.run("DELETE FROM users")
    for opt in ("OFF", "ON"):
        s.run("DELETE FROM users")
        s.cur.execute(f"""SET XACT_ABORT {opt}; DECLARE @m VARCHAR(80) = 'ok'; DECLARE @x INT;
            BEGIN TRANSACTION; INSERT INTO users (id, name) VALUES (1, 'Ana'); SAVE TRANSACTION sp;
            BEGIN TRY INSERT INTO profiles (user_id, bio) VALUES (99, 'x'); END TRY
            BEGIN CATCH SET @x = XACT_STATE();
              BEGIN TRY ROLLBACK TRANSACTION sp; COMMIT TRANSACTION; END TRY
              BEGIN CATCH SET @m = CONCAT('Msg ', ERROR_NUMBER()); IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION; END CATCH
            END CATCH
            SELECT @x, @m, (SELECT COUNT(*) FROM users)""")
        while s.cur.description is None and s.cur.nextset(): pass
        x, m, n = s.cur.fetchone()
        print(f"sqlserver   savepoint in TRY/CATCH, XACT_ABORT {opt:3} XACT_STATE {x}, rollback to savepoint and commit: {m}; users rows = {n}")


if __name__ == "__main__":
    admin_sqlserver()
    for e in ENGINES:
        s = Session(e); setup(s)
        print("--", banner(s))
        case(s, "error, client commits")
        case(s, "error, client rolls back", end="rollback")
        case(s, "error inside a savepoint, commit", savepoint=True)
        if e == "sqlserver":
            case(s, "XACT_ABORT ON, client commits", before="SET XACT_ABORT ON")
            try: case(s, "XACT_ABORT ON, savepoint", savepoint=True)
            except Exception as x:
                s.rollback(); print(f"sqlserver   XACT_ABORT ON, savepoint           rollback to savepoint failed: {code(e, x)}; users rows = {s.one('SELECT COUNT(*) FROM users')}")
            case_try_catch(s)
            s.run("SET XACT_ABORT OFF")
            case(s, "XACT_ABORT OFF, conversion error", bad="SELECT CAST('x' AS INT)")
        s.run("DELETE FROM profiles"); s.run("DELETE FROM users"); s.run("INSERT INTO users (id, name) VALUES (1, 'Ana')")
        bad, good = attempt(s, "INSERT INTO orders (id, user_id) VALUES (1, 99)"), attempt(s, "INSERT INTO orders (id, user_id) VALUES (2, 1)")
        if e == "oracle": s.c.commit()
        print(f"{e:11} order for user 99: {bad}; order for user 1: {good}; orders rows = {s.one('SELECT COUNT(*) FROM orders')}")
        s.close()
