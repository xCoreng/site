"""E5 long prompt arriving while eight streams decode: effect of the per-step token budget."""
import asyncio, json, sys
from client import *

async def main():
    out = []
    async with session() as s:
        await one(s, ids(64, 1), 8)
        for rep in range(3):
            dec = [asyncio.create_task(one(s, ids(64, 100 * rep + i), 90)) for i in range(8)]
            await asyncio.sleep(2.0)
            r = await one(s, ids(3500, 9000 + rep), 4)
            rs = await asyncio.gather(*dec)
            # token gaps of the eight streams that overlap the long prefill
            lo, hi = r["start"], r["start"] + r["ttft"]
            g = [b - a for x in rs for a, b in zip(x["times"], x["times"][1:]) if b > lo and a < hi]
            base = [b - a for x in rs for a, b in zip(x["times"], x["times"][1:]) if b <= lo]
            out.append(dict(ttft_long=round(r["ttft"], 2), max_gap=round(max(g), 3), median_gap_during=round(pct(g, 50), 3),
                            median_gap_before=round(pct(base, 50), 3)))
            print(out[-1], flush=True)
    json.dump(out, open(sys.argv[1], "w"), indent=1)
asyncio.run(main())
