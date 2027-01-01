"""Self-healing: what each failure costs the callers.

delete      2 replicas, one pod deleted with kubectl
crash_1     1 replica, llama-server killed with SIGKILL (same effect as a crash or OOM kill)
hang_2      2 replicas, one llama-server frozen with SIGSTOP (a deadlock: process alive, not answering),
            without and with a probe-level terminationGracePeriodSeconds on the liveness probe
"""
import subprocess, time
from lab import *

key = api_key()


def scale(n):
    kubectl("-n", "llm", "scale", "deploy/llm", f"--replicas={n}")
    kubectl("-n", "llm", "rollout", "status", "deploy/llm", "--timeout=400s")
    while len(pods()) != n or not all(map(ready, pods())):
        time.sleep(2)


def signal(pod, sig):
    node = pod["spec"]["nodeName"]
    cid = next(c for c in pod["status"]["containerStatuses"] if c["name"] == "llama")["containerID"].split("//")[1]
    sh = lambda *a: subprocess.run(["docker", "exec", node, *a], capture_output=True, text=True, check=True).stdout
    pid = sh("crictl", "inspect", "--output", "go-template", "--template", "{{.info.pid}}", cid).strip()
    sh("kill", "-" + sig, pid)


def liveness_grace(seconds):
    """Set or remove livenessProbe.terminationGracePeriodSeconds (None removes it)."""
    import json
    path = "/spec/template/spec/containers/0/livenessProbe/terminationGracePeriodSeconds"
    has = "terminationGracePeriodSeconds" in kjson("-n", "llm", "get", "deploy", "llm")["spec"]["template"]["spec"]["containers"][0]["livenessProbe"]
    if seconds is None and has:
        kubectl("-n", "llm", "patch", "deploy", "llm", "--type=json", "-p", json.dumps([{"op": "remove", "path": path}]))
    elif seconds is not None:
        kubectl("-n", "llm", "patch", "deploy", "llm", "--type=json", "-p", json.dumps([{"op": "add", "path": path, "value": seconds}]))


def observe(name, replicas, users, action, window=90):
    scale(replicas)
    load = Load(key, users, max_tokens=48, timeout=90)
    time.sleep(20)
    victim = pods()[0]
    vname = victim["metadata"]["name"]
    t0 = time.time()
    action(victim)
    events, last = [], None
    while time.time() - t0 < window:
        ps = pods()
        v = next((p for p in ps if p["metadata"]["name"] == vname), None)
        state = {"ready_pods": sum(map(ready, ps)),
                 "victim_ready": bool(v and ready(v)),
                 "victim_restarts": v["status"]["containerStatuses"][0]["restartCount"] if v else None}
        if state != last:
            events.append({"t": round(time.time() - t0, 1), **state})
            last = state
        time.sleep(1)
    res = load.stop()
    after = [r for r in res if r["start"] + r["total"] >= t0]
    ok_after = [r for r in after if r["ok"]]
    out[name] = {"replicas": replicas, "users": users, "events": events,
                 "requests_ending_after_fault": summary(after),
                 "slowest_ok_s": round(max((r["total"] for r in ok_after), default=0), 1),
                 "window_s": window,
                 "victim_last_exit": [{k: c["lastState"]["terminated"].get(k) for k in ("reason", "exitCode")}
                                      for p in pods() if p["metadata"]["name"] == vname
                                      for c in p["status"]["containerStatuses"] if c["restartCount"]]}
    print(name, {k: v for k, v in out[name].items()}, flush=True)
    save("selfheal.json", out)


out = {}
liveness_grace(None)
observe("delete_pod_2_replicas", 2, 4, lambda p: kubectl("-n", "llm", "delete", "pod", p["metadata"]["name"], "--wait=false"))
observe("crash_1_replica", 1, 2, lambda p: signal(p, "KILL"))
observe("hang_2_replicas", 2, 4, lambda p: signal(p, "STOP"), window=180)
liveness_grace(10)
observe("hang_2_replicas_probe_grace_10s", 2, 4, lambda p: signal(p, "STOP"), window=180)
