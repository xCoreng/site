"""Canary of a new model artifact (q8) beside the stable one (q4) using HTTPRoute weights.

Also measures the cold start of a new pod of each variant (images already on the node).
"""
import json, time
from datetime import datetime
from lab import *

key = api_key()


def weights(stable, canary):
    patch = [{"op": "replace", "path": "/spec/rules/0/backendRefs/0/weight", "value": stable},
             {"op": "replace", "path": "/spec/rules/0/backendRefs/1/weight", "value": canary}]
    kubectl("-n", "llm", "patch", "httproute", "llm", "--type=json", "-p", json.dumps(patch))


def split(n):
    counts = {}
    for _ in range(n):
        r = ask(key, max_tokens=2)
        k = r["model"] if r["ok"] else f"error {r['status']}"
        counts[k] = counts.get(k, 0) + 1
    return counts


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def cold_start(pod):
    c = {x["type"]: x["lastTransitionTime"] for x in pod["status"]["conditions"]}
    created = ts(pod["metadata"]["creationTimestamp"])
    return {"init_done_s": (ts(c["Initialized"]) - created).total_seconds(),
            "ready_s": (ts(c["Ready"]) - created).total_seconds(), "node": pod["spec"]["nodeName"]}


kubectl("-n", "llm", "scale", "deploy/llm", "--replicas=1")
kubectl("-n", "llm", "scale", "deploy/llm-canary", "--replicas=1")
for d in ("llm", "llm-canary"):
    kubectl("-n", "llm", "rollout", "status", "deploy/" + d, "--timeout=400s")
cold = {"q8_canary": cold_start(pods("canary")[0]), "q4_stable": []}
kubectl("-n", "llm", "delete", "pod", "-l", "app=llm,track=stable")
kubectl("-n", "llm", "rollout", "status", "deploy/llm", "--timeout=400s")
cold["q4_stable"] = cold_start([p for p in pods() if ready(p)][0])
out = {"cold_start": cold, "split": {}}
for s, c, n in ((100, 0, 100), (90, 10, 300), (50, 50, 200)):
    weights(s, c)
    time.sleep(6)
    out["split"][f"{s}/{c}"] = split(n)
    print(f"{s}/{c}", out["split"][f"{s}/{c}"], flush=True)
# rollback: time until the gateway stops sending requests to the canary
weights(100, 0)
t0, last_canary = time.time(), 0.0
while time.time() - t0 < 15:
    r = ask(key, max_tokens=1)
    if r["model"] and r["model"].endswith("q8"):
        last_canary = time.time() - t0
out["rollback_last_canary_answer_after_s"] = round(last_canary, 2)
print(cold, out["rollback_last_canary_answer_after_s"])
save("canary.json", out)
kubectl("-n", "llm", "scale", "deploy/llm-canary", "--replicas=0")
