#!/bin/bash
export LAB=${LAB:-$HOME/vllm-lab}; mkdir -p $LAB/logs
# usage: srv.sh LOG KV_GIB args...
source $LAB/venv/bin/activate
L=$1; K=$2; shift 2
export LD_PRELOAD=$LAB/venv/lib/libiomp5.so VLLM_CPU_KVCACHE_SPACE=$K HF_HUB_OFFLINE=1 VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1
exec vllm serve $LAB/model --served-model-name qwen3-0.6b --dtype bfloat16 --port 8000 --host 127.0.0.1 "$@" > $L 2>&1
