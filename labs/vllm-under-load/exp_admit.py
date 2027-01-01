"""E6 a burst of 40 requests, streamed and not streamed: how many are answered, how many refused and how."""
import asyncio, collections, json, sys
from client import *

async def plain(s, prompt, n, path="/v1/completions"):
    t = time.perf_counter()
    async with s.post(URL + path, json=dict(model=MODEL, prompt=prompt, max_tokens=n, temperature=0, ignore_eos=True)) as r:
        b = await r.text()
    return dict(status=r.status, body=b[:300], start=t, end=time.perf_counter(), ttft=None)

async def main():
    out = []
    async with session() as s:
        await one(s, ids(64, 1), 8)
        for rep in range(int(sys.argv[2])):
            for mode, f in (("plain", plain), ("stream", one)):
                rs = await asyncio.gather(*[f(s, ids(64, 1000 * rep + i + (500 if f is one else 0)), 24) for i in range(40)])
                bad = [r for r in rs if r["status"] != 200 or r.get("stream_error")]
                good = [r for r in rs if r not in bad]
                out.append(dict(mode=mode, answered=len(good), refused=len(bad), http=dict(collections.Counter(r["status"] for r in rs)),
                                last_answer=round(max(r["end"] - r["start"] for r in good), 2), last_first_token=round(max(r["ttft"] for r in good), 2) if f is one else None,
                                slowest_refusal=round(max(r["end"] - r["start"] for r in bad), 3) if bad else None,
                                example=str(bad[0].get("body") or bad[0].get("stream_error")) if bad else None))
                print(out[-1], flush=True)
        m = await metrics(s); print({k: v for k, v in m.items() if "rejections_total" in k}, flush=True)
    json.dump(out, open(sys.argv[1], "w"), indent=1)
asyncio.run(main())
