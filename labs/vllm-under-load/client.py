"""Small streaming load client for the vLLM laboratory. Standard library and aiohttp only."""
import asyncio, json, random, re, time
import aiohttp

URL = "http://127.0.0.1:8000"
MODEL = "qwen3-0.6b"


def ids(n, seed):
    """n pseudo-random token ids, so the prompt length is exact and nothing is cached by accident."""
    r = random.Random(seed)
    return [r.randrange(1000, 100000) for _ in range(n)]


async def one(s, prompt, max_tokens, t0=None, extra=None, headers=None, path="/v1/completions"):
    """Send one streaming request. Returns status, ttft, inter-token gaps, token counts and text."""
    body = dict(model=MODEL, prompt=prompt, max_tokens=max_tokens, temperature=0, ignore_eos=True,
                stream=True, stream_options={"include_usage": True})
    body.update(extra or {})
    start = time.perf_counter()
    times, usage, text = [], None, []
    async with s.post(URL + path, json=body, headers=headers) as r:
        if r.status != 200:
            return dict(status=r.status, body=(await r.text())[:400], start=start, end=time.perf_counter())
        async for line in r.content:
            line = line.decode().strip()
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            d = json.loads(line[6:])
            if d.get("error"):      # an error can arrive inside a stream that began with status 200
                return dict(status=200, stream_error=d["error"], start=start, end=time.perf_counter(), ttft=None, gaps=[], times=times, usage=usage, text="".join(text))
            if d.get("usage"):
                usage = d["usage"]
            if d.get("choices") and (d["choices"][0].get("text") is not None):
                times.append(time.perf_counter())
                text.append(d["choices"][0]["text"])
    if not times:
        return dict(status=200, stream_error="empty stream", start=start, end=time.perf_counter(), ttft=None, gaps=[], times=times, usage=usage, text="")
    gaps = [b - a for a, b in zip(times, times[1:])]
    return dict(status=200, start=start, end=times[-1], ttft=times[0] - start, gaps=gaps, times=times,
                usage=usage, text="".join(text))


async def metrics(s):
    """Sum each vLLM metric over its labels."""
    async with s.get(URL + "/metrics") as r:
        txt = await r.text()
    out = {}
    for line in txt.splitlines():
        m = re.match(r"(vllm:[a-z_]+)(\{.*\})? ([-+0-9.eE]+)$", line)
        if m:
            out[m[1]] = out.get(m[1], 0) + float(m[3])
    return out


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, max(0, int(round(p / 100 * (len(v) - 1)))))] if v else None


def session():
    return aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=0),
                                 timeout=aiohttp.ClientTimeout(total=300))
