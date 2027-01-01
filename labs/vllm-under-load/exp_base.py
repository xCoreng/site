"""E1 throughput by concurrency, E2 KV accounting, E3 prefix cache, E8 oversized prompt, E10 greedy repeatability."""
import asyncio, json, sys, time
from client import *

async def main():
    res = {}
    async with session() as s:
        await one(s, ids(64, 1), 8)
        # E1
        res["e1"] = []
        for c, n in ((1, 3), (4, 8), (16, 32), (32, 64)):
            sem = asyncio.Semaphore(c)
            async def go(i):
                async with sem:
                    return await one(s, ids(128, 10_000 * c + i), 64)
            rs = await asyncio.gather(*[go(i) for i in range(n)])
            wall = max(r["end"] for r in rs) - min(r["start"] for r in rs)
            g = [x for r in rs for x in r["gaps"]]
            res["e1"].append(dict(conc=c, n=n, tok_s=round(n * 64 / wall, 1), ttft50=round(pct([r["ttft"] for r in rs], 50), 3),
                                  itl50=round(pct(g, 50), 4), itl99=round(pct(g, 99), 4)))
            print(res["e1"][-1], flush=True)
        # E3
        res["e3"] = []
        for L in (512, 2048):
            pre = ids(L, 77 + L)
            for name, p, ex in (("cold", pre + ids(40, 1), {}), ("warm, other question", pre + ids(40, 2), {}),
                                ("warm, other salt", pre + ids(40, 3), {"cache_salt": "tenant-b"}),
                                ("same salt again", pre + ids(40, 4), {"cache_salt": "tenant-b"})):
                m0 = await metrics(s); r = await one(s, p, 4, extra=ex); m1 = await metrics(s)
                d = m1["vllm:prefix_cache_hits_total"] - m0["vllm:prefix_cache_hits_total"]
                res["e3"].append(dict(prefix=L, case=name, ttft=round(r["ttft"], 3), hit_tokens=d)); print(res["e3"][-1], flush=True)
        # E8
        r = await one(s, ids(6000, 5), 50); res["e8"] = dict(status=r["status"], body=r.get("body")); print(res["e8"], flush=True)
        r = await one(s, ids(4000, 6), 200); res["e8b"] = dict(status=r["status"], body=r.get("body")); print(res["e8b"], flush=True)
        # E10
        ps = [f"Question {i}: explain in plain words why {t} matters to a bank. Answer:" for i, t in enumerate(
            ["liquidity", "collateral", "settlement", "custody", "netting", "margin", "credit risk", "market risk",
             "model risk", "audit", "latency", "encryption", "backup", "compliance", "reporting", "hedging"])]
        alone = [(await one(s, p, 48, extra={"cache_salt": "x%d" % i}))["text"] for i, p in enumerate(ps)]
        again = [(await one(s, p, 48, extra={"cache_salt": "y%d" % i}))["text"] for i, p in enumerate(ps)]
        tog = [r["text"] for r in await asyncio.gather(*[one(s, p, 48, extra={"cache_salt": "z%d" % i}) for i, p in enumerate(ps)])]
        res["e10"] = dict(n=16, alone_twice_equal=sum(a == b for a, b in zip(alone, again)), alone_vs_batch_equal=sum(a == b for a, b in zip(alone, tog)))
        print(res["e10"], flush=True)
    json.dump(res, open(sys.argv[1], "w"), indent=1)

asyncio.run(main())
