"""E4 sixteen requests whose final length is twelve times the prompt, with a cache that fits or does not fit them."""
import asyncio, json, sys
from client import *

async def main():
    async with session() as s:
        await one(s, ids(64, 1), 8)
        m0 = await metrics(s); peak = 0; run = []
        job = asyncio.gather(*[one(s, ids(64, 500 + i), 320) for i in range(16)])
        while not job.done():
            await asyncio.sleep(0.25)
            m = await metrics(s); peak = max(peak, m["vllm:kv_cache_usage_perc"]); run.append(m["vllm:num_requests_running"])
        rs = await job; m1 = await metrics(s)
        wall = max(r["end"] for r in rs) - min(r["start"] for r in rs)
        g = [x for r in rs for x in r["gaps"]]
        o = dict(ok=sum(r["status"] == 200 for r in rs), preemptions=m1["vllm:num_preemptions_total"] - m0["vllm:num_preemptions_total"],
                 wall=round(wall, 1), tok_s=round(16 * 320 / wall, 1), worst_gap=round(max(g), 2), median_gap=round(pct(g, 50), 3),
                 peak_usage=round(peak, 3), max_running=max(run), texts=[r["text"] for r in rs])
        print({k: v for k, v in o.items() if k != "texts"}, flush=True)
    json.dump(o, open(sys.argv[1], "w"), indent=1)
asyncio.run(main())
