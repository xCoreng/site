#!/bin/sh
# Start Open WebUI again on the same data volume with NO network interface except
# loopback, then sign in and query the knowledge base built by lab.py.
set -u
VOL="${VOL:-02-open-webui_webui}"
IMG=ghcr.io/open-webui/open-webui:0.14.3
docker compose stop webui >/dev/null
docker run -d --rm --name owui-offline --network none -e OFFLINE_MODE=true -v "$VOL":/app/backend/data "$IMG" >/dev/null
for i in $(seq 1 60); do docker exec owui-offline curl -sf localhost:8080/health >/dev/null 2>&1 && break; sleep 5; done
docker exec -e KB="$(cat results/kb_default.txt)" owui-offline sh -c '
  echo "interfaces: $(ls /sys/class/net | tr "\n" " ")"
  T=$(curl -s localhost:8080/api/v1/auths/signin -H "Content-Type: application/json" \
      -d "{\"email\":\"admin@lab.test\",\"password\":\"Lab-Only-Password-2027!\"}" | python3 -c "import sys,json;print(json.load(sys.stdin)[\"token\"])")
  curl -s -H "Authorization: Bearer $T" -H "Content-Type: application/json" localhost:8080/api/v1/retrieval/query/collection \
       -d "{\"collection_names\":[\"$KB\"],\"query\":\"recovery time objective of the order management system\",\"k\":3}" | grep -o "20 minutes" | head -1'
docker stop owui-offline >/dev/null
docker compose start webui >/dev/null
