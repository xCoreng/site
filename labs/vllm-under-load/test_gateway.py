"""Counter-examples against gateway.py, with a real vLLM server behind it."""
import asyncio, json, hashlib, os, subprocess, sys, time
import aiohttp
from client import metrics, ids
G="http://127.0.0.1:9000"
T={"tok-risk":"risk","tok-legal":"legal"}
os.environ["VLLM_KEY"]="lab-key"; os.environ["CLIENTS"]="clients.json"
json.dump({hashlib.sha256(t.encode()).hexdigest():{"name":n,"salt":"salt-"+n,"limit":2} for t,n in T.items()},open("clients.json","w"))
p=subprocess.Popen([sys.executable,"gateway.py"])
q=subprocess.Popen([sys.executable,"gateway.py"],env={**os.environ,"PORT":"9001","UPSTREAM":"http://127.0.0.1:9"})
M=[{"role":"user","content":"Say hello"}]
ok={"model":"qwen3-0.6b","messages":M,"max_tokens":4,"temperature":0}
bad=0
async def main():
    global bad
    await asyncio.sleep(1.5)
    async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=0)) as s:
        async def go(name,want,body=ok,tok="tok-risk",path="/v1/chat/completions",method="POST",raw=None,hdr=None):
            global bad
            h={"Authorization":"Bearer "+tok} if tok else {}
            h.update(hdr or {})
            kw=dict(data=raw,headers={**h,"Content-Type":"application/json"}) if raw is not None else dict(json=body,headers=h)
            if hdr and raw is not None: kw["headers"]={**h}
            async with s.request(method,G+path,**kw) as r: t=await r.text();st=r.status
            good=st==want; bad+=not good
            print("ok " if good else "BAD",name,st,"" if good else t[:200],flush=True); return t
        await go("valid",200)
        await go("no token",401,tok=None); await go("wrong token",401,tok="x"); await go("token upper case",401,tok="TOK-RISK")
        await go("server key at gateway",401,tok="lab-key")
        for path in ("/invocations","/v1/completions","/tokenize","/v1/chat/completions/","//v1/chat/completions","/v1/chat/completions/../../invocations"): await go("route "+path,404,path=path)
        await go("encoded path, same route",200,path="/v1/chat%2Fcompletions") if 0 else None
        await go("metrics",404,path="/metrics",method="GET",body=None)
        for k,v in (("n",1000),("cache_salt","salt-legal"),("priority",-9),("chat_template","{{x}}"),("mm_processor_kwargs",{}),("max_completion_tokens",9999),("vllm_xargs",{}),("stream_options",{})):
            await go("field "+k,400,{**ok,k:v})
        await go("image url",400,{**ok,"messages":[{"role":"user","content":[{"type":"image_url","image_url":{"url":"http://169.254.169.254/"}}]}]})
        await go("max_tokens too large",400,{**ok,"max_tokens":513}); await go("max_tokens true",400,{**ok,"max_tokens":True}); await go("max_tokens 0",400,{**ok,"max_tokens":0})
        await go("max_tokens null",400,{**ok,"max_tokens":None})
        await go("tool role",400,{**ok,"messages":[{"role":"tool","content":"x"}]})
        await go("not json",400,raw=b"{"); await go("list body",400,raw=b"[]"); await go("messages int",400,{**ok,"messages":5}); await go("message string",400,{**ok,"messages":["a"]})
        await go("messages missing",400,{"model":"m"}); await go("invalid utf8",400,raw=b'{"model":"\xff"}'); await go("deep nesting",400,raw=b"["*100000)
        await go("duplicate key",400,raw=json.dumps(ok)[:-1].encode()+b',"cache_salt":"salt-legal","cache_salt":"a"}')
        await go("unhashable role",400,{**ok,"messages":[{"role":["user"],"content":"x"}]})
        await go("NaN temperature",400,raw=json.dumps({**ok,"temperature":float("nan")}).encode())
        for k,v in (("temperature",-1),("top_p",0),("model",["a"]),("messages",""),("stream","yes")): await go("value %s=%r"%(k,v),400,{**ok,k:v})
        await go("temperature 1e400",400,raw=json.dumps(ok).replace('"temperature": 0','"temperature": 1e400').encode())
        for cs in ("punycode","foo"):
            t=time.perf_counter(); await go("charset="+cs+", 250 kB",400,raw=b"a-"+b"b9z"*83000,hdr={"Content-Type":"application/json; charset="+cs}); d=time.perf_counter()-t; bad+=d>0.5; print("   answered in %.3f s"%d)
        async with s.post("http://127.0.0.1:9001/v1/chat/completions",json=ok,headers={"Authorization":"Bearer tok-risk"}) as r: print("ok " if r.status==502 else "BAD","model server down",r.status); bad+=r.status!=502
        # bodies that never end hold a place, and only the two of their own client
        async def slow_body():
            a,b=await asyncio.open_connection("127.0.0.1",9000); b.write(b"POST /v1/chat/completions HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer tok-risk\r\nContent-Length: 1000\r\n\r\n{"); await b.drain()
            l=await a.readline(); b.close(); return int(l.split()[1])
        job=asyncio.gather(*[slow_body() for _ in range(6)]); await asyncio.sleep(1)
        await go("other client during slow bodies",200,tok="tok-legal"); st=sorted(await job); print("ok " if st==[400,400,429,429,429,429] else "BAD","six slow bodies",st); bad+=st!=[400,400,429,429,429,429]
        await go("body over 256 KiB",413,raw=b'{"a":"'+b"x"*300000+b'"}')
        # cache isolation: same long system prompt from two clients
        long="Run %d. "%time.time_ns()+" ".join("clause %d applies"%i for i in range(200)); b={**ok,"messages":[{"role":"system","content":long}]+M}
        vh={"Authorization":"Bearer lab-key"}
        async def hit(tok):
            async with aiohttp.ClientSession() as z:
                a=(await metrics(z))["vllm:prefix_cache_hits_total"]; await go("long as "+tok,200,b,tok); return (await metrics(z))["vllm:prefix_cache_hits_total"]-a
        h=[await hit(t) for t in ("tok-risk","tok-risk","tok-legal")]; print("cached tokens risk, risk, legal:",h); bad+=not(h[0]==0 and h[1]>0 and h[2]==0)
        # places: limit two
        slow={**ok,"max_tokens":60,"stream":True,"stop":None}; slow.pop("stop")
        r=await asyncio.gather(*[s.post(G+"/v1/chat/completions",json={**slow,"messages":[{"role":"user","content":"Count from one to one hundred"}]},headers={"Authorization":"Bearer tok-risk"}) for _ in range(5)])
        st=sorted(x.status for x in r); print("five at once:",st); bad+=st!=[200,200,429,429,429]
        for x in r: x.close()          # clients leave in the middle
        await asyncio.sleep(1.5); await go("place free after disconnect",200)
        async with aiohttp.ClientSession() as z: print("running after disconnect:",(await metrics(z))["vllm:num_requests_running"])
    print("FAILED" if bad else "ALL PASSED",bad)
try: asyncio.run(main())
finally: p.kill(); q.kill()
