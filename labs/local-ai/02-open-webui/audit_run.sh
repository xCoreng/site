#!/bin/sh
# What does the audit log record? Three configurations, same actions (audit_actions.py).
# Run after lab.py. Saves one excerpt per configuration in results/audit_*.log
set -eu
FILES="-f docker-compose.yml ${EXTRA_COMPOSE:-}"
up() { until curl -sf --noproxy 127.0.0.1 http://127.0.0.1:3000/api/config >/dev/null; do sleep 5; done; }
for cfg in "NONE|/chats,/chat,/folders|false|default" "METADATA|/chats,/chat,/folders|false|metadata_default_exclusions" \
           "METADATA|/folders|false|chat_paths_included" "METADATA|/folders|true|with_get_requests"; do
  IFS='|' read -r level excl gets name <<EOC
$cfg
EOC
  cat > .audit.yml <<EOC
services:
  webui:
    environment:
      AUDIT_LOG_LEVEL: $level
      AUDIT_EXCLUDED_PATHS: "$excl"
      ENABLE_AUDIT_GET_REQUESTS: "$gets"
EOC
  docker compose $FILES -f .audit.yml up -d --force-recreate webui >/dev/null 2>&1; up
  docker compose $FILES -f .audit.yml exec -T webui rm -f /app/backend/data/audit.log
  docker compose $FILES -f .audit.yml restart webui >/dev/null 2>&1; up
  python3 audit_actions.py
  docker compose $FILES -f .audit.yml exec -T webui sh -c 'cat /app/backend/data/audit.log 2>/dev/null || true' \
    | python3 -c '
import sys, json
for l in sys.stdin:
    d = json.loads(l)
    print(d.get("verb"), d.get("request_uri", "").split(":3000")[-1], d.get("response_status_code"), (d.get("user") or {}).get("name"))
' > results/audit_$name.log
  echo "== $name: $(wc -l < results/audit_$name.log) lines"; cat results/audit_$name.log
done
rm .audit.yml
docker compose $FILES up -d --force-recreate webui >/dev/null 2>&1
