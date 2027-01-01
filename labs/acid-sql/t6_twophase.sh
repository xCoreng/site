#!/bin/sh
# Two-phase commit on PostgreSQL: a prepared transaction survives kill -9 and keeps its locks until somebody decides.
docker run -d --name acid-2pc -e POSTGRES_PASSWORD=x postgres:19 -c max_prepared_transactions=5 >/dev/null
q() { docker exec acid-2pc psql -U postgres -v ON_ERROR_STOP=0 -qAtc "$1" 2>&1; }
up() { for i in $(seq 60); do docker exec acid-2pc pg_isready -h 127.0.0.1 -q && return; sleep 0.5; done; }
up; q "CREATE TABLE a (id int PRIMARY KEY, bal int)"; q "INSERT INTO a VALUES (1, 100)"
docker exec -i acid-2pc psql -U postgres -q <<'S'
BEGIN; UPDATE a SET bal = 50 WHERE id = 1; PREPARE TRANSACTION 'leg-1';
S
docker kill -s KILL acid-2pc >/dev/null; docker start acid-2pc >/dev/null; up
echo "after kill and restart, prepared: $(q 'SELECT gid FROM pg_prepared_xacts'); balance read: $(q 'SELECT bal FROM a')"
echo "another writer: $(q "SET lock_timeout='1s'; UPDATE a SET bal = bal + 1 WHERE id = 1")"
q "COMMIT PREPARED 'leg-1'"; echo "after COMMIT PREPARED: balance $(q 'SELECT bal FROM a')"
docker rm -f acid-2pc >/dev/null
