"""Connections and small dialect differences for the four engines. Every engine runs in Docker (see README.md)."""
import os
import oracledb, psycopg, pymssql, pymysql

PW = os.environ.get("ACID_PW", "Acid_2027")
oracledb.defaults.fetch_lobs = False


class Session:
    """One database session with explicit transactions. Autocommit drivers are used, so every BEGIN is visible here."""

    def __init__(self, engine):
        self.engine = engine
        if engine == "postgresql":
            self.c = psycopg.connect(host="127.0.0.1", port=55432, user="postgres", password=PW, autocommit=True)
        elif engine == "mysql":
            self.c = pymysql.connect(host="127.0.0.1", port=53306, user="root", password=PW, database="acid", autocommit=True)
        elif engine == "sqlserver":
            self.c = pymssql.connect("127.0.0.1", "sa", PW, "acid", port=51433, autocommit=True)
        elif engine == "oracle":
            self.c = oracledb.connect(user="acid", password=PW, dsn="127.0.0.1:51521/FREEPDB1")
        self.cur = self.c.cursor()

    def begin(self, level):
        """Start a transaction at `level`. 'RCSI' is READ COMMITTED on a database with READ_COMMITTED_SNAPSHOT ON."""
        e = self.engine
        if e == "postgresql":
            self.run(f"BEGIN ISOLATION LEVEL {level}")
        elif e == "mysql":
            self.run(f"SET SESSION TRANSACTION ISOLATION LEVEL {level}")
            self.run("START TRANSACTION")
        elif e == "sqlserver":
            self.run(f"SET TRANSACTION ISOLATION LEVEL {'READ COMMITTED' if level == 'RCSI' else level}")
            self.run("BEGIN TRANSACTION")
        else:  # Oracle has no BEGIN: the transaction starts here with its isolation level
            self.run(f"SET TRANSACTION ISOLATION LEVEL {level}")

    def run(self, sql):
        self.cur.execute(sql)
        return self.cur.fetchone() if self.cur.description else None

    def one(self, sql):
        return int(self.run(sql)[0])

    def commit(self):
        if self.engine == "sqlserver":
            self.run("COMMIT TRANSACTION")
        elif self.engine == "oracle":
            self.c.commit()
        else:
            self.run("COMMIT")

    def rollback(self):
        if self.engine == "sqlserver":
            self.run("IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION")
        elif self.engine == "oracle":
            self.c.rollback()
        else:
            self.run("ROLLBACK")

    def close(self):
        try:
            self.c.close()
        except Exception:
            pass


def code(engine, err):
    """The error code an application would branch on."""
    if engine == "postgresql":
        return f"SQLSTATE {err.sqlstate}"
    if engine == "oracle":
        return getattr(err.args[0], "full_code", str(err)[:40])
    n = err.args[0]
    return f"{'ERROR' if engine == 'mysql' else 'Msg'} {n[0] if isinstance(n, tuple) else n}"


def drop(s, *tables):
    for t in tables:
        s.run(f"DROP TABLE IF EXISTS {t}")
    if s.engine == "oracle":
        s.c.commit()


def admin_sqlserver():
    c = pymssql.connect("127.0.0.1", "sa", PW, "master", port=51433, autocommit=True)
    cur = c.cursor()
    cur.execute("IF DB_ID('acid') IS NULL CREATE DATABASE acid")
    cur.execute("ALTER DATABASE acid SET ALLOW_SNAPSHOT_ISOLATION ON")
    c.close()


def rcsi(on):
    c = pymssql.connect("127.0.0.1", "sa", PW, "master", port=51433, autocommit=True)
    c.cursor().execute(f"ALTER DATABASE acid SET READ_COMMITTED_SNAPSHOT {'ON' if on else 'OFF'} WITH ROLLBACK IMMEDIATE")
    c.close()


def banner(s):
    q = {"postgresql": "SELECT version()", "mysql": "SELECT version()", "sqlserver": "SELECT @@VERSION",
         "oracle": "SELECT banner_full FROM v$version"}[s.engine]
    return s.run(q)[0].replace("\n", " ")[:110]


ENGINES = ["postgresql", "mysql", "sqlserver", "oracle"]
