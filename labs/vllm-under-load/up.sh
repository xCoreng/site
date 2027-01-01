#!/bin/bash
export LAB=${LAB:-$HOME/vllm-lab}; mkdir -p $LAB/logs
# up.sh NAME KVGIB args... : (re)start the server and wait for health
pkill -9 -f "vllm serve $LAB/model"; pkill -9 -f "VLLM::"; while pgrep -f "VLLM::" >/dev/null; do sleep .5; done
N=$1; K=$2; shift 2
setsid "$(dirname "$0")/srv.sh" $LAB/logs/$N.log $K --enforce-eager "$@" </dev/null >/dev/null 2>&1 &
S=$(date +%s)
for i in $(seq 90); do sleep 1; curl -s -m 2 localhost:8000/health -o /dev/null && { echo "$N up after $(( $(date +%s)-S )) s"; exit 0; }; pgrep -f "vllm serve $LAB/model" >/dev/null || { [ $i -gt 5 ] && { tail -5 $LAB/logs/$N.log | cut -c1-300; exit 1; }; }; done; echo timeout; tail -3 $LAB/logs/$N.log|cut -c1-300
