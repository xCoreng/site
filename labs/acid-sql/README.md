# ACID in SQL: laboratory

Scripts and raw results behind the article "ACID in SQL: Four Promises, Tested in Four Engines" (January 2027).
They test PostgreSQL 19, MySQL 9.7 (InnoDB), SQL Server 2025 and Oracle AI Database 26ai Free in Docker. Synthetic data only.

## Start the engines

```sh
export ACID_PW=Acid_2027   # throwaway password for local containers
docker run -d --name acid-pg -e POSTGRES_PASSWORD=$ACID_PW -p 127.0.0.1:55432:5432 postgres:19
docker run -d --name acid-my -e MYSQL_ROOT_PASSWORD=$ACID_PW -e MYSQL_DATABASE=acid -p 127.0.0.1:53306:3306 mysql:9.7
docker run -d --name acid-ms -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD=$ACID_PW -e MSSQL_PID=EnterpriseDeveloper -p 127.0.0.1:51433:1433 mcr.microsoft.com/mssql/server:2025-latest
docker run -d --name acid-or -e ORACLE_PASSWORD=$ACID_PW -e APP_USER=acid -e APP_USER_PASSWORD=$ACID_PW -p 127.0.0.1:51521:1521 gvenzl/oracle-free:23-slim
pip install "psycopg[binary]" pymysql cryptography pymssql oracledb
```

`MSSQL_PID=EnterpriseDeveloper` and `ACCEPT_EULA=Y` accept the vendor's licence for development and test use. Check the licences of all four images.

## Run

| Script | What it does | Raw result |
| --- | --- | --- |
| `t1_atomicity.py` | One statement fails, the client commits anyway; savepoints, with and without XACT_ABORT; foreign key | `results/atomicity.txt` |
| `t2_isolation.py` | Five anomalies at every distinct read-write level of each engine, three trials each (225) | `results/isolation.txt` |
| `t2_isolation.py --fixes` | The same conflicts with a relative UPDATE or a locking read, default levels; one order that still fails in MySQL | `results/isolation-fixes.txt` |
| `t3_ledger.py` | 800 transfers written four ways, idempotency, refused amounts and keys, permissions, deadlock, reconciliation (PostgreSQL) | `results/ledger.txt` |
| `t4_durability.py ENGINE 3` | SIGKILL during commits, restart, compare with what was acknowledged | `results/durability.txt` |
| `t5_cost.sh` | flush time, pgbench by isolation level and commit setting, and the query plan behind the SERIALIZABLE spread | `results/cost.txt` |
| `t6_twophase.sh` | A prepared transaction survives SIGKILL and keeps its locks | `results/twophase.txt` |

`t4_durability.py` kills and restarts the containers named above. Run it only against throwaway databases.

## Known limits

- One scripted interleaving per anomaly. "Prevented" means that this script did not produce it.
- SIGKILL is a process crash, not a power cut: the operating system page cache survives.
- `ledger.sql` is a teaching example: no authorisation, holds, value dates, multi-currency or key retention. Nothing in the schema forces the entries of a transfer to add up to zero, so direct table writes must be refused by permissions. That requires `SECURITY DEFINER` with a fixed `search_path` and `REVOKE EXECUTE ... FROM PUBLIC` (see `permissions()` in `t3_ledger.py`).
- A refused transfer leaves no key behind: the same request is posted once the account is funded. Production code should store refusals too.
- In MySQL at REPEATABLE READ, a plain SELECT before the locking read fixes the snapshot and the protection is lost (`write skew: plain read first`).
- `post_transfer` was tested at READ COMMITTED. At higher levels callers must also retry on SQLSTATE 40001.
- The first version of `post_transfer` used FOR UPDATE and deadlocked, because the foreign key check already holds FOR KEY SHARE on the same rows. `t3_ledger.py function_for_update` reproduces it.
- Ledger variants ran side by side, so their speeds are not comparable. Cost figures come from a four-core virtual machine with a virtual disk.
