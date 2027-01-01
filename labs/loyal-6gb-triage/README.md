# Loyal 6GB break triage

A Rust agent that asks a local model to investigate synthetic trade-reconciliation breaks.
The model proposes a cause; `src/verify.rs` assigns a verdict. Nothing writes to any system.

## Run the model

Follow the model card at https://huggingface.co/LoyalAI/loyal-6gb: build llama.cpp at commit
`1f1e6cb26a478c772d8d1c1d456f62ecd1a3be6c` with `llama-cpp-explicit-post.patch`, then:

    llama-server -m loyal-6gb.gguf --alias loyal -c 16384 -np 1 -t 4 \
      --jinja --reasoning-format deepseek --host 127.0.0.1 --port 8080

## Run the lab

    cargo test                                   # no model needed
    cargo run --release -- baseline              # rules only
    cargo run --release -- --presence-penalty 0 --out results/penalty0.jsonl
    cargo run --release -- rejudge results/penalty0.jsonl

Options: `--url`, `--presence-penalty`, `--thinking`, `--cases BRK-006,BRK-012`, `--limit`, `--out`.

All data are invented. The results describe 24 cases, one run, on 4 virtual CPUs without a GPU.
This is not a books-and-records system and no post-trade professional validated the labels.
