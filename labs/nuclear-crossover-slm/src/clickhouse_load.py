"""Load test channels and predictions into ClickHouse, check the SQL moving
averages against NumPy, and save the query results.

  docker run -d --name slm-ch -p 127.0.0.1:8123:8123 -e CLICKHOUSE_SKIP_USER_SETUP=1 \
      clickhouse/clickhouse-server
"""
import json, re
import numpy as np
import clickhouse_connect
from features import anscombe, sma
from model import QUESTIONS

ch = clickhouse_connect.get_client(host="127.0.0.1", port=8123)
for stmt in open("../sql/schema.sql").read().split(";"):
    if stmt.strip():
        ch.command(stmt)
ch.command("TRUNCATE TABLE lab.counts")
ch.command("TRUNCATE TABLE lab.predictions")

z = np.load("../results/predictions.npz")
y = z["y"]
n, T = y.shape
ch.insert("lab.counts", [np.repeat(np.arange(n), T), np.tile(np.arange(T), n), y.ravel()],
          column_names=["channel", "t", "y"], column_oriented=True)
for model in ("oracle", "slm"):
    for q in QUESTIONS:
        p = z[f"{model}_{q}"]
        p = p / p.sum(1, keepdims=True)
        ch.insert("lab.predictions",
                  [list(range(n)), [model] * n, [q] * n, z[f"true_{q}"].tolist(), p.tolist()],
                  column_names=["channel", "model", "question", "truth", "probs"],
                  column_oriented=True)

blocks = re.split(r"-- name: (\w+)\n", open("../sql/queries.sql").read())[1:]
out = {"version": ch.command("SELECT version()"), "rows_counts": ch.command("SELECT count() FROM lab.counts")}
for name, sql in zip(blocks[::2], blocks[1::2]):
    sql = sql.strip().rstrip(";")
    if name == "moving_averages":
        ch.command(sql)
        continue
    r = ch.query(sql)
    out[name] = {"columns": r.column_names, "rows": [list(map(str, row)) for row in r.result_rows]}

r = ch.query("SELECT channel, t, ma14, ma34 FROM lab.crossovers WHERE channel < 200 ORDER BY channel, t")
a = np.array(r.result_rows, dtype=float)
x = anscombe(y[:200])
m14, m34 = sma(x, 14), sma(x, 34)
out["sql_vs_numpy_max_abs_diff"] = float(max(np.abs(a[:, 2] - m14.ravel()).max(),
                                            np.abs(a[:, 3] - m34.ravel()).max()))
assert out["sql_vs_numpy_max_abs_diff"] < 1e-8
out["crossovers_found"] = ch.command("SELECT countIf(crossed) FROM lab.crossovers WHERE t >= 34")
json.dump(out, open("../results/clickhouse.json", "w"), indent=1)
print(json.dumps(out, indent=1)[:3000])
