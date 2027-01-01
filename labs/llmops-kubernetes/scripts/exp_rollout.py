"""Rolling update while 4 users send long streaming requests to 2 replicas.

llama-server does not have to finish open requests when it receives SIGTERM, so the
only thing that protects them here is the preStop sleep. Three settings are compared.
A stream counts as failed when it ends without "data: [DONE]".
"""
import json, time
from lab import *

key = api_key()


def set_prestop(seconds):
    patch = [{"op": "replace", "path": "/spec/template/spec/containers/0/lifecycle/preStop/sleep/seconds", "value": seconds}]
    kubectl("-n", "llm", "patch", "deploy", "llm", "--type=json", "-p", json.dumps(patch))


def wait_rollout():
    kubectl("-n", "llm", "rollout", "status", "deploy/llm", "--timeout=400s")
    while any(p["metadata"].get("deletionTimestamp") for p in pods()):
        time.sleep(2)


kubectl("-n", "llm", "scale", "deploy/llm", "--replicas=2")
out = {}
for prestop in (1, 10, 45):
    set_prestop(prestop)
    wait_rollout()
    time.sleep(10)
    load = Load(key, 4, max_tokens=200)
    time.sleep(25)
    t0 = time.time()
    kubectl("-n", "llm", "rollout", "restart", "deploy/llm")
    wait_rollout()
    duration = time.time() - t0
    time.sleep(20)
    res = load.stop()
    out[f"preStop_{prestop}s"] = {"rollout_and_termination_s": round(duration, 1), **summary(res)}
    print(prestop, out[f"preStop_{prestop}s"], flush=True)
    save("rollout.json", out)
set_prestop(10)
wait_rollout()
