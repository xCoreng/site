# Orca behind a CRM: laboratory

Code and raw results behind the article "Orca Behind a CRM: From Lead to Signed Contract with Agents in Rust" (January 2027).
A Rust CRM owns the funnel; [Orca](https://github.com/stablyai/orca) runs one terminal per agent role and coordinates them with Runs, tasks and decision gates.
The e-signature provider is a mock. All data is synthetic. Nothing here signs anything with legal effect.

| Path | What it is |
| --- | --- |
| `src/domain.rs` | the funnel state machine, price list and policy |
| `src/orca.rs` | client over the `orca` CLI (`--json`) |
| `src/bin/crm_api.rs` | system of record, per-role tokens, audit, signed webhook |
| `src/bin/orchestrator.rs` | one Orca Run per lead, six tasks, one decision gate |
| `src/bin/crm_agent.rs` | the agents (rules, or a local model with `USE_MODEL=1`) |
| `src/bin/monitor.rs` | `/metrics` and a live page |
| `scripts/` | start the lab, human approval, end-to-end scenarios, model evaluation |
| `results/` | output of the recorded runs |

## Run

Build Orca from source (tested: commit `2a1498c`, version 1.4.214, Node 24, pnpm 12, Linux x64):

```sh
git clone https://github.com/stablyai/orca && cd orca && git checkout 2a1498c
pnpm install --frozen-lockfile && pnpm -C mobile install --frozen-lockfile
pnpm run build:cli && pnpm run build:mobile-web && pnpm run build:orcad
```

Then, in this folder (Rust 1.85 or newer):

```sh
export PATH=/path/to/node24/bin:$PATH
ORCA_SRC=/path/to/orca GATE_SLA_SECS=5 scripts/lab.sh up
scripts/e2e.py                 # 14 scenarios, writes results/e2e.json
scripts/model_eval.py          # needs Ollama with qwen3:1.7b on 127.0.0.1:11434
ORCA_SRC=/path/to/orca scripts/lab.sh down
```

The agent terminals run as your user. This lab shows the control flow, not isolation between agents.
