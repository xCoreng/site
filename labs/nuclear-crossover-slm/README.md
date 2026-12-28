# Tiny decision model for moving average crossovers in counting series

Lab of the xCoreng article "Decision SLM from scratch". A 411,410 parameter encoder transformer
answers three typed questions about a series of detector counts: trend (lateral, up, down),
14/34 moving average crossover within 10 samples, and data quality (clean, spike, dropout).
The reference is the exact Bayesian filter of the simulator that generates the data.

## Run

Python 3.11 or later. CPU only.

```bash
pip install -r requirements.txt
pytest
cd src
sh run_all.sh          # three seeds, then the pretraining ablation
python evaluate.py     # exact posterior, baselines, metrics
docker run -d --name slm-ch -p 127.0.0.1:8123:8123 -e CLICKHOUSE_SKIP_USER_SETUP=1 \
    clickhouse/clickhouse-server
python clickhouse_load.py
python realdata.py minute.csv
```

`minute.csv` is the one minute file of the Lomnicky Stit neutron monitor record on Zenodo
(record 10790916, CC BY 4.0), about 450 MB. The ClickHouse container has no user setup and is
bound to the local interface only. Do not expose it as it is.

`results/` holds the measured metrics of the published run. Model weights are not versioned.

The data is synthetic apart from the neutron monitor check. This is a research lab, not an
instrument for operating or safety decisions.
