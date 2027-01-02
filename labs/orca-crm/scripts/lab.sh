#!/usr/bin/env bash
# Starts the lab: Orca (headless), the CRM, the signer mock and the monitor.
# Usage: ORCA_SRC=/path/to/orca (built) scripts/lab.sh up|down
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
export LAB_RUN=${LAB_RUN:-/tmp/orca-crm-lab}
export LAB_REPO=$LAB_RUN/workspace
export HOME_ORCA=$LAB_RUN/home
: "${ORCA_SRC:?path to a built checkout of stablyai/orca}"
NODE=${NODE:-$(command -v node)}

down() {
  for p in "$LAB_RUN"/*.pid; do [ -f "$p" ] && kill "$(cat "$p")" 2>/dev/null || true; done
  pkill -f "$ORCA_SRC/out/orcad" 2>/dev/null || true
  pkill -f "$LAB_RUN/crm_agent" 2>/dev/null || true
}
[ "${1:-up}" = down ] && { down; exit 0; }
down; sleep 1
if [ -e "$LAB_RUN" ] && [ ! -e "$LAB_RUN/.orca-crm-lab" ]; then
  echo "refusing to delete $LAB_RUN: not created by this script" >&2; exit 1
fi
rm -rf "$LAB_RUN"; mkdir -p "$LAB_RUN/bin" "$HOME_ORCA" "$LAB_REPO"; chmod 700 "$LAB_RUN"
touch "$LAB_RUN/.orca-crm-lab"

cat > "$LAB_RUN/bin/orca" <<SH
#!/bin/sh
exec env HOME="$HOME_ORCA" ORCA_USER_DATA_PATH="$HOME_ORCA/.orca" DO_NOT_TRACK=1 \
  "$NODE" "$ORCA_SRC/out/cli/index.js" "\$@"
SH
chmod +x "$LAB_RUN/bin/orca"
export ORCA_BIN=$LAB_RUN/bin/orca

git -C "$LAB_REPO" init -q -b main
git -C "$LAB_REPO" -c user.email=lab@example.invalid -c user.name=lab commit -q --allow-empty -m init

(cd "$ROOT" && cargo build --release -q)
cp "$ROOT"/target/release/{crm_api,esign_mock,crm_agent,orchestrator,monitor} "$LAB_RUN/"

# Fresh random secrets each time. Each role gets only its own token.
secret() { head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n'; }
: > "$LAB_RUN/server.env"; chmod 600 "$LAB_RUN/server.env"
for role in qualifier attendant proposer control signer human; do
  t=$(secret)
  echo "TOKEN_${role^^}=$t" >> "$LAB_RUN/server.env"
  printf 'CRM_TOKEN=%s\nORCA_BIN=%s\n%s\n%s\n' "$t" "$ORCA_BIN" \
    "${USE_MODEL:+USE_MODEL=1}" "${AGENT_DELAY_MS:+AGENT_DELAY_MS=$AGENT_DELAY_MS}" > "$LAB_RUN/$role.env"
  chmod 600 "$LAB_RUN/$role.env"
done
echo "ESIGN_SECRET=$(secret)" >> "$LAB_RUN/server.env"
echo "ESIGN_URL=http://127.0.0.1:8081" >> "$LAB_RUN/server.env"
echo "CRM_DB=$LAB_RUN/crm.db" >> "$LAB_RUN/server.env"

start() { # name, command...
  local name=$1; shift
  nohup "$@" > "$LAB_RUN/$name.log" 2>&1 & echo $! > "$LAB_RUN/$name.pid"
}
# Orca passes its environment on to every agent terminal, so it starts without the
# server's secrets. Only the CRM and the signature mock load them.
unset ESIGN_SECRET TOKEN_QUALIFIER TOKEN_ATTENDANT TOKEN_PROPOSER TOKEN_CONTROL TOKEN_SIGNER TOKEN_HUMAN
start orcad env HOME="$HOME_ORCA" DO_NOT_TRACK=1 "$NODE" "$ORCA_SRC/out/orcad/orcad.js" --json --bind 127.0.0.1 --no-pairing
for _ in $(seq 60); do grep -q orca_server_ready "$LAB_RUN/orcad.log" && break; sleep 1; done
"$ORCA_BIN" repo add --path "$LAB_REPO" --json > /dev/null
with_secrets() ( set -a; . "$LAB_RUN/server.env"; set +a; start "$@" )
with_secrets crm_api "$LAB_RUN/crm_api"
with_secrets esign "$LAB_RUN/esign_mock"
STALE_SECS=${STALE_SECS:-60} GATE_SLA_SECS=${GATE_SLA_SECS:-900} start monitor "$LAB_RUN/monitor"
sleep 1
echo "lab up in $LAB_RUN (monitor: http://127.0.0.1:9100)"
