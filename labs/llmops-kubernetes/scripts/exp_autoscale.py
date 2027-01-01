"""CPU HPA against queue HPA, same traffic.

Scenario "single": one user sending long requests (no queue; the pod has a free slot).
Scenario "burst": 12 concurrent users (10 more than one pod has slots).
For each autoscaler and scenario, sample desired/ready replicas and queue depth every 5 s.
"""
import sys, time
from lab import *

# optional arguments: result file name, then the scenarios to run
OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "autoscale.json"
ONLY = sys.argv[2:]

key = api_key()
SCALERS = {"cpu": ("50-hpa-cpu.yaml", "llm-cpu"), "queue": ("51-keda-queue.yaml", "llm-queue")}
SCENARIOS = {"single": (1, 120, 200), "burst": (12, 200, 48)}   # users, seconds, max_tokens


def reset():
    kubectl("-n", "llm", "delete", "scaledobject", "llm-queue", "--ignore-not-found")
    kubectl("-n", "llm", "delete", "hpa", "llm-cpu", "llm-queue", "--ignore-not-found")
    kubectl("-n", "llm", "scale", "deploy/llm", "--replicas=1")
    kubectl("-n", "llm", "rollout", "status", "deploy/llm", "--timeout=300s")
    time.sleep(60)   # let CPU samples and queue gauges fall back to idle


out = {}
for scaler, (manifest, hpa) in SCALERS.items():
    for scenario, (users, seconds, tokens) in SCENARIOS.items():
        if ONLY and scenario not in ONLY:
            continue
        reset()
        kubectl("apply", "-f", str(LAB / "manifests" / manifest))
        time.sleep(30)
        t0, samples = time.time(), []
        load = Load(key, users, max_tokens=tokens)
        while time.time() - t0 < seconds:
            ps = pods()
            h = kjson("-n", "llm", "get", "hpa", hpa)
            samples.append({
                "t": round(time.time() - t0, 1),
                "desired": h["status"].get("desiredReplicas"),
                "pods": len(ps), "ready": sum(map(ready, ps)),
                "in_flight": prom('sum(llamacpp:requests_processing{track="stable"})'),
                "waiting": prom('sum(llamacpp:requests_deferred{track="stable"})'),
                "hpa_current": h["status"].get("currentMetrics"),
            })
            time.sleep(5)
        res = load.stop()
        first = lambda cond: next((s["t"] for s in samples if cond(s)), None)
        late = [r for r in res if r["start"] - t0 >= seconds / 2]
        out[f"{scaler}_{scenario}"] = {
            "users": users, "seconds": seconds, "max_tokens": tokens,
            "first_scale_decision_s": first(lambda s: (s["desired"] or 1) > 1),
            "second_pod_ready_s": first(lambda s: s["ready"] >= 2),
            "third_pod_ready_s": first(lambda s: s["ready"] >= 3),
            "max_ready": max(s["ready"] for s in samples),
            "all": summary(res), "second_half": summary(late), "samples": samples}
        o = out[f"{scaler}_{scenario}"]
        print(scaler, scenario, {k: o[k] for k in o if k not in ("samples",)}, flush=True)
        save(OUTPUT, out)
reset()
