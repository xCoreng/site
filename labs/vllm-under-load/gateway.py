"""Identity, route and field gateway for a vLLM server that only this process can reach."""
import asyncio, hashlib, json, os
from aiohttp import ClientConnectionError, ClientSession, ClientTimeout, TCPConnector, web

UPSTREAM = os.environ.get("UPSTREAM", "http://127.0.0.1:8000")
HEADERS = {"Authorization": "Bearer " + os.environ["VLLM_KEY"]}
# sha256 of each client token -> name, secret cache salt, requests in flight
CLIENTS = json.load(open(os.environ["CLIENTS"]))
FIELDS = {"model": (str,), "messages": (list,), "max_tokens": (int,), "temperature": (int, float),
          "top_p": (int, float), "stop": (str, list), "stream": (bool,)}   # name -> JSON types
MAX_OUT, PLACES = 512, {k: asyncio.Semaphore(c["limit"]) for k, c in CLIENTS.items()}


def clean(body, salt):
    """Accept text chat with known fields only, and set the fields a client must not choose."""
    if not isinstance(body, dict) or any(type(v) not in FIELDS.get(k, ()) for k, v in body.items()):
        raise ValueError("unknown field or wrong type")
    if not 0 <= body.get("temperature", 0) <= 2 or not 0 < body.get("top_p", 1) <= 1:
        raise ValueError("sampling value out of range")
    for m in body["messages"]:
        if set(m) != {"role", "content"} or not isinstance(m["content"], str):
            raise ValueError("text messages only")
        if m["role"] not in ("system", "user", "assistant"):
            raise ValueError("unknown role")
    out = body.get("max_tokens", MAX_OUT)
    if type(out) is not int or not 1 <= out <= MAX_OUT:
        raise ValueError("max_tokens out of range")
    return {**body, "max_tokens": out, "n": 1, "cache_salt": salt}


async def chat(req):
    token = req.headers.get("Authorization", "").removeprefix("Bearer ")
    key = hashlib.sha256(token.encode("utf-8", "surrogateescape")).hexdigest()
    if key not in CLIENTS:
        return web.json_response({"error": "unauthorized"}, status=401)
    if PLACES[key].locked():
        return web.json_response({"error": "too many requests"}, status=429)
    async with PLACES[key]:            # taken before the body is read: a slow body costs a place
        try:
            async with asyncio.timeout(10):
                raw = await req.read()
            body = clean(json.loads(raw), CLIENTS[key]["salt"])
        except (ValueError, KeyError, TypeError, RecursionError, TimeoutError, web.RequestPayloadError):
            return web.json_response({"error": "invalid request"}, status=400)
        return await forward(req, body)


async def forward(req, body):
    res = None
    try:
        async with req.app["http"].post(
                UPSTREAM + "/v1/chat/completions", json=body, headers=HEADERS) as up:
            kind = up.headers.get("Content-Type", "application/json")
            res = web.StreamResponse(status=up.status, headers={"Content-Type": kind})
            await res.prepare(req)
            async for part in up.content.iter_any():
                await res.write(part)  # fails when the client has left, which frees the place
            await res.write_eof()
            return res
    except (ClientConnectionError, TimeoutError):
        if res is not None:            # already begun: break the connection, never fake an ending
            raise
        return web.json_response({"error": "model unavailable"}, status=502)


async def http(app):
    async with ClientSession(timeout=ClientTimeout(total=300), connector=TCPConnector(limit=0)) as s:
        app["http"] = s
        yield

app = web.Application(client_max_size=256 * 1024)
app.cleanup_ctx.append(http)
app.router.add_post("/v1/chat/completions", chat)   # every other route is 404 or 405
if __name__ == "__main__":
    web.run_app(app, host="127.0.0.1", port=int(os.environ.get("PORT", 9000)), handler_cancellation=True)
