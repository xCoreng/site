"""Shared helpers for the experiments: kubectl, load generation and percentiles.

Standard library only. The load generator runs on the host, so it competes for
the same CPUs as the cluster; see "Limits" in README.md.
"""
import base64, json, pathlib, subprocess, threading, time, urllib.error, urllib.request

LAB = pathlib.Path(__file__).resolve().parent.parent
RESULTS = LAB / "results"
URL = "http://127.0.0.1:30080/v1/chat/completions"


def kubectl(*args, check=True):
    p = subprocess.run(["kubectl", "--context", "kind-llmops", *args], capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError(f"kubectl {' '.join(args)}: {p.stderr.strip()}")
    return p.stdout


def kjson(*args):
    return json.loads(kubectl(*args, "-o", "json"))


def prom(query):
    """Instant query against the in-cluster Prometheus; returns a list of values."""
    import urllib.parse
    raw = kubectl("-n", "monitoring", "exec", "deploy/prometheus", "--", "wget", "-qO-",
                  "http://localhost:9090/api/v1/query?query=" + urllib.parse.quote(query))
    return [float(r["value"][1]) for r in json.loads(raw)["data"]["result"]]


def api_key():
    return base64.b64decode(kubectl("-n", "llm", "get", "secret", "llm-api", "-o", "jsonpath={.data.api-key}")).decode()


def pods(track="stable"):
    return kjson("-n", "llm", "get", "pods", "-l", f"app=llm,track={track}")["items"]


def ready(pod):
    return not pod["metadata"].get("deletionTimestamp") and any(
        c["type"] == "Ready" and c["status"] == "True" for c in pod["status"].get("conditions", []))


def save(name, data):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(json.dumps(data, indent=1) + "\n")
    print("saved results/" + name)


def pct(values, q):
    """Nearest-rank percentile; None for an empty list."""
    if not values:
        return None
    v = sorted(values)
    return round(v[min(len(v) - 1, max(0, int(round(q / 100 * len(v) + 0.5)) - 1))], 3)


def ask(key, max_tokens=64, prompt="Explain what a Kubernetes Deployment does.", timeout=300, url=URL):
    """One streaming request. Returns status, time to first token, total time and outcome."""
    body = {"messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens,
            "stream": True, "temperature": 0, "ignore_eos": True, "cache_prompt": False}
    req = urllib.request.Request(url, json.dumps(body).encode(),
                                 {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    r = {"start": time.time(), "status": 0, "ttft": None, "total": None, "ok": False, "chunks": 0, "model": None}
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            r["status"] = resp.status
            for line in resp:
                if not line.startswith(b"data: "):
                    continue
                if line.strip() == b"data: [DONE]":
                    r["ok"] = True     # a stream that ends without [DONE] was truncated
                    break
                chunk = json.loads(line[6:])
                r["model"] = chunk.get("model", r["model"])
                delta = (chunk.get("choices") or [{}])[0].get("delta", {})
                if delta.get("content"):
                    r["ttft"] = r["ttft"] or time.time() - r["start"]
                    r["chunks"] += 1
    except urllib.error.HTTPError as e:
        r["status"], r["error"] = e.code, e.read()[:200].decode(errors="replace")
    except Exception as e:          # connection reset, timeout, truncated chunked body
        r["error"] = f"{type(e).__name__}: {e}"[:200]
    r["total"] = time.time() - r["start"]
    return r


class Load:
    """Closed loop: `users` threads, each sends the next request when the previous one ends."""

    def __init__(self, key, users, **kw):
        self.results, self.stop_flag = [], threading.Event()

        def run():
            while not self.stop_flag.is_set():
                r = ask(key, **kw)
                self.results.append(r)
                if not r["ok"]:
                    time.sleep(0.5)   # do not turn an outage into a tight loop

        self.threads = [threading.Thread(target=run, daemon=True) for _ in range(users)]
        for t in self.threads:
            t.start()

    def stop(self):
        self.stop_flag.set()
        for t in self.threads:
            t.join()
        return self.results


def summary(results):
    ok = [r for r in results if r["ok"]]
    errors = {}
    for r in results:
        if not r["ok"]:
            k = f"{r['status']} {r.get('error', 'stream ended without [DONE]')}"[:120]
            errors[k] = errors.get(k, 0) + 1
    return {"requests": len(results), "ok": len(ok), "failed": len(results) - len(ok), "errors": errors,
            "ttft_s": {q: pct([r["ttft"] for r in ok if r["ttft"]], int(q[1:])) for q in ("p50", "p95", "p99")},
            "total_s": {q: pct([r["total"] for r in ok], int(q[1:])) for q in ("p50", "p95", "p99")}}
