"""E7 which routes answer without a key when the server runs with --api-key."""
import asyncio, json, sys
from client import *
B = dict(model=MODEL, prompt="Hello", max_tokens=4, temperature=0)
CASES = [("GET", "/v1/models", None), ("POST", "/v1/completions", B), ("POST", "/invocations", B), ("GET", "/metrics", None), ("GET", "/version", None),
         ("GET", "/health", None), ("GET", "/load", None), ("POST", "/tokenize", dict(model=MODEL, prompt="Hello")), ("GET", "/docs", None), ("GET", "/openapi.json", None),
         ("GET", "/server_info", None), ("POST", "/sleep", None), ("POST", "/reset_prefix_cache", None)]
async def main(base, key):
    out = []
    async with session() as s:
        for h in ({}, {"Authorization": "Bearer " + key}):
            for m, p, b in CASES:
                async with s.request(m, base + p, json=b, headers=h) as r:
                    t = await r.text()
                    out.append(dict(key=bool(h), route=p, status=r.status, generated='"text"' in t))
    for o in out: print(o)
    json.dump(out, open(sys.argv[1], "w"), indent=1)
asyncio.run(main(sys.argv[2], sys.argv[3]))
