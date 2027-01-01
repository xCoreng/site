#!/usr/bin/env bash
# Does llama-server finish open requests when it receives SIGTERM? Plain Docker, no Kubernetes.
set -euo pipefail
MODELS=${MODELS:-$HOME/.cache/llmops-lab/models}
docker run -d --name llmops-sigterm -p 127.0.0.1:18081:8080 -v "$MODELS":/models:ro ghcr.io/ggml-org/llama.cpp:server \
  -m /models/qwen-q4.gguf --host 0.0.0.0 --port 8080 --parallel 1 -c 1024 -t 1 >/dev/null
trap 'docker rm -f llmops-sigterm >/dev/null' EXIT
until [ "$(curl -s -o /dev/null -w '%{http_code}' localhost:18081/health)" = 200 ]; do sleep 1; done
out=$(mktemp)
curl -sN localhost:18081/v1/chat/completions -o "$out" -w 'http=%{http_code} total=%{time_total}s\n' \
  -d '{"messages":[{"role":"user","content":"Tell a long story."}],"max_tokens":300,"stream":true,"ignore_eos":true}' &
sleep 4
start=$(date +%s.%N)
docker stop -t 60 llmops-sigterm >/dev/null
wait || true
echo "container stopped $(echo "$(date +%s.%N) - $start" | bc)s after SIGTERM, exit code $(docker inspect -f '{{.State.ExitCode}}' llmops-sigterm)"
echo "chunks received: $(grep -c '^data: ' "$out" || true); stream ended with [DONE]: $(grep -c 'data: \[DONE\]' "$out" || true)"
rm -f "$out"
