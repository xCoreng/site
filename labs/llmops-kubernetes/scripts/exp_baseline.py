"""One pod, two slots: what happens to latency as concurrency passes the slot count."""
import time
from lab import *

key = api_key()
kubectl("-n", "llm", "scale", "deploy/llm", "--replicas=1")
kubectl("-n", "llm", "rollout", "status", "deploy/llm", "--timeout=300s")
pod = [p for p in pods() if ready(p)][0]["metadata"]["name"]
out = []
for users in (1, 2, 4, 8, 16):
    load = Load(key, users, max_tokens=48)
    time.sleep(45)
    gauge = prom('sum(llamacpp:requests_deferred{track="stable"})')
    top = kubectl("top", "pod", "-n", "llm", pod, "--no-headers", check=False).split()
    t0 = time.time()
    res = load.stop()
    elapsed = t0 - res[0]["start"]
    row = {"users": users, "window_s": 45, "cpu": top[1] if top else None,
           "deferred_at_45s": gauge,
           "output_tokens_per_s": round(sum(r["chunks"] for r in res if r["ok"] and r["start"] + r["total"] <= t0) / elapsed, 1),
           **summary(res)}
    out.append(row)
    print(row["users"], row["cpu"], row["output_tokens_per_s"], row["ttft_s"], row["total_s"], row["failed"])
    time.sleep(5)
save("baseline.json", out)
