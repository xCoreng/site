# vLLM Under Load: laboratory

Scripts and raw results behind the article "vLLM Under Load: Blocks, Budgets, Preemption and the Price of a Shared GPU" (January 2027).
They test the official CPU build of vLLM 0.36.0 with Qwen3-0.6B on a virtual machine with four cores, three of them for the model, and no GPU. Prompts are random tokens or short questions. No real data.

The seconds are useless as a forecast of a production server. The behavior of the scheduler, the block manager, the admission control and the HTTP layer is what these scripts are for.

## Prepare

1. Create a virtual environment in `$LAB/venv` (default `~/vllm-lab/venv`, Python 3.12) and install the CPU build of vLLM 0.36.0 by following the [CPU installation page](https://github.com/vllm-project/vllm/tree/v0.36.0/docs/getting_started/installation) of that version. We used `vllm 0.36.0+cpu`, `torch 2.14.0+cpu`, `transformers 5.27.1`, `aiohttp 3.14.5` and `intel-openmp 2024.2.1`.
2. Download [Qwen/Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) to `$LAB/model`.
3. Only if the compilation of the sampler does not finish on your machine, as on ours: `python patch_sampler.py $LAB/venv/lib/python3.12/site-packages`. It replaces the token sampler with the index of the largest value and refuses any temperature other than zero. Never use it outside this laboratory.

## Run

`./run_all.sh` runs everything. `up.sh` stops any process whose command line contains `VLLM::` before it starts the next server, so do not run it on a machine that serves other models.

| Script | What it does | Raw result |
| --- | --- | --- |
| `exp_base.py` | Throughput with 1, 4, 16 and 32 clients; prefix cache and salt; prompt above the context; repetition at temperature zero | `results/base.json` |
| `exp_sched.py` | A prompt of 3,500 tokens arrives while eight answers run, with step budgets of 4,096, 512 and 256 | `results/sched*.json` |
| `exp_preempt.py` | Sixteen growing answers with 292 and with 48 blocks | `results/pre*.json` |
| `exp_admit.py` | Bursts of 40 requests, without a limit and with `--max-num-queued-reqs 4` | `results/adm_*.json` |
| `exp_sec.py` | Routes of a server started with `--api-key`, called without the key | `results/sec.json` |
| `test_gateway.py` | 62 requests against `gateway.py`, the listing of the article | `results/gateway.txt` |

`results/console-*.txt` are the terminal logs of the original runs. In `console-1.txt` the admission test with a limit stopped with an error: our client did not expect a refusal inside a stream that had begun with status 200. The client was corrected and the test was repeated in `console-2.txt`. After the runs, the folder names in the scripts were replaced by `$LAB` and `run_all.sh` was written from the original commands.

## Known limits

- No GPU: nothing here tests CUDA memory, parallelism, quantization, speculative decoding or disaggregation.
- The budget and admission tests ran three times each and the others once. The client shared the machine with the server.
- `gateway.py` is a teaching example: static tokens, no TLS, no audit record, no limit of calls over time, one process. It protects nothing if the port of vLLM can be reached by another route.
