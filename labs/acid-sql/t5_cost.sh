#!/bin/sh
# Cost of the guarantees on PostgreSQL: pgbench TPC-B-like, scale 20, 8 clients, 5 s per run, three rounds, container acid-pg.
P="docker exec -e PGUSER=postgres -e PGPASSWORD=${ACID_PW:-Acid_2027} acid-pg"
$P pgbench -i -q -s 20 postgres >/dev/null 2>&1
$P pg_test_fsync -s 1 -f /var/lib/postgresql/fsync.tmp 2>/dev/null | grep -m1 -E '^ *fdatasync '
run() { # label, PGOPTIONS
  docker exec -e PGUSER=postgres -e PGOPTIONS="$2" acid-pg pgbench -n -c 8 -j 4 -T 5 --max-tries=100 postgres 2>/dev/null |
    awk -v l="$1" '/^tps/{t=$3} /retried/{r=$0} /latency average/{a=$4} END{printf "%-34s tps %7.0f  latency %s ms  %s\n", l, t, a, r}'; }
for i in 1 2 3; do
  run "read committed, sync on"  "-c default_transaction_isolation=read\\ committed"
  run "repeatable read, sync on" "-c default_transaction_isolation=repeatable\\ read"
  run "serializable, sync on"    "-c default_transaction_isolation=serializable"
  run "read committed, sync off" "-c synchronous_commit=off"
  run "serializable, sync off"   "-c default_transaction_isolation=serializable -c synchronous_commit=off"
done
# Why SERIALIZABLE varies: the plan chosen for the tiny branches table on fresh tables, against an index scan.
for i in 1 2 3; do
  for s in on off; do
    $P pgbench -i -q -s 20 postgres >/dev/null 2>&1
    plan=$(docker exec -e PGUSER=postgres -e PGOPTIONS="-c enable_seqscan=$s" acid-pg psql -qtAc "EXPLAIN UPDATE pgbench_branches SET bbalance = 0 WHERE bid = 7" | sed -n 2p | sed 's/ *-> *//; s/  (.*//')
    run "serializable, fresh, seqscan=$s" "-c default_transaction_isolation=serializable -c enable_seqscan=$s"; echo "    plan: $plan"
  done
done
