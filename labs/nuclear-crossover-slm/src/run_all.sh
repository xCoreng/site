#!/bin/sh
# Three seeds of the main model, then the pretraining ablation.
set -e
mkdir -p ../results
for s in 1 2 3; do python train.py --seed $s --out ../results/model_s$s; done
python train.py --seed 1 --train 20000 --steps 2500 --out ../results/small_scratch
python train.py --seed 1 --train 20000 --steps 2500 --pretrain 3000 --out ../results/small_pretrained
