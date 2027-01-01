#!/bin/sh
# Start a second server on the already downloaded models with NO network interface
# except loopback, generate once, then try a pull (which must fail).
set -u
VOL="${VOL:-01-ollama_models}"
docker run -d --rm --name ollama-offline --network none -v "$VOL":/root/.ollama ollama/ollama:0.40.26 >/dev/null
sleep 5
echo "interfaces: $(docker exec ollama-offline sh -c 'ls /sys/class/net | tr "\n" " "')"
docker exec ollama-offline ollama run qwen3:0.6b --think=false "Reply with the single word: offline"
docker exec ollama-offline ollama pull qwen3:1.7b 2>&1 | tail -n 1
docker stop ollama-offline >/dev/null
