#!/bin/bash
# Runs every experiment of the article in order. About fifteen minutes on three cores.
cd "$(dirname "$0")"; export LAB=${LAB:-$HOME/vllm-lab}; P=$LAB/venv/bin/python; R=results; B="--block-size 64"
./up.sh base 2 --max-model-len 4096 --max-num-seqs 64 $B; $P exp_base.py $R/base.json
for b in 4096 512 256; do ./up.sh sched$b 2 --max-model-len 4096 --max-num-seqs 64 $B --max-num-batched-tokens $b; $P exp_sched.py $R/sched$b.json; done
./up.sh pre48 2 --max-model-len 1024 --max-num-seqs 64 $B --num-gpu-blocks-override 48; $P exp_preempt.py $R/pre48.json
./up.sh pre292 2 --max-model-len 1024 --max-num-seqs 64 $B; $P exp_preempt.py $R/pre292.json
./up.sh adm0 2 --max-model-len 1024 --max-num-seqs 1 $B; $P exp_admit.py $R/adm_none.json
./up.sh adm4 2 --max-model-len 1024 --max-num-seqs 1 $B --max-num-queued-reqs 4; $P exp_admit.py $R/adm_q4.json
./up.sh sec 2 --max-model-len 1024 --max-num-seqs 8 $B --api-key lab-key; $P exp_sec.py $R/sec.json http://127.0.0.1:8000 lab-key
./up.sh gw 2 --max-model-len 4096 --max-num-seqs 8 $B --api-key lab-key; $P test_gateway.py > $R/gateway.txt 2>&1
pkill -9 -f "vllm serve $LAB/model"; pkill -9 -f "VLLM::"
