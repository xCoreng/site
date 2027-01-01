"""Does the gateway cut a long answer? Same 40 s request with no route timeout and with 300 s."""
import json, time
from lab import *

key = api_key()
out = {}
for label, patch in (("no_timeouts_field", [{"op": "remove", "path": "/spec/rules/0/timeouts"}]),
                     ("request_10s", [{"op": "add", "path": "/spec/rules/0/timeouts", "value": {"request": "10s", "backendRequest": "10s"}}]),
                     ("request_300s", [{"op": "add", "path": "/spec/rules/0/timeouts", "value": {"request": "300s", "backendRequest": "300s"}}])):
    kubectl("-n", "llm", "patch", "httproute", "llm", "--type=json", "-p", json.dumps(patch))
    time.sleep(8)
    r = ask(key, max_tokens=600)
    out[label] = {k: r.get(k) for k in ("status", "ok", "chunks", "ttft", "total", "error")}
    print(label, out[label])
save("gateway_timeout.json", out)
