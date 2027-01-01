#!/usr/bin/env python3
"""Measurements for "Ollama: A Model Is a Package" (xCoreng, local AI 01/12).

Python 3 standard library only. Needs an Ollama server (default
http://127.0.0.1:11434) with qwen3:0.6b and all-minilm pulled.
Usage: python3 lab.py [registry|package|variants|parity|repeat|structured|shape|truncate|embed|all]
"""
import hashlib, json, math, random, sys, time, urllib.request, urllib.error

BASE = "http://127.0.0.1:11434"
REGISTRY = "https://registry.ollama.ai/v2/library"
MODEL = "qwen3:0.6b"


def call(path, body=None, method=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        return {"http_error": e.code, "body": e.read().decode()}
    return json.loads(raw) if raw else {}


def sha(s):
    return hashlib.sha256(s if isinstance(s, bytes) else s.encode()).hexdigest()


def save(name, obj):
    with open(f"results/{name}.json", "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
    print(json.dumps(obj, indent=2, sort_keys=True)[:6000])


def tags():
    return {m["name"]: m["digest"] for m in call("/api/tags")["models"]}


def package():
    out = {"server_version": call("/api/version")["version"], "models": {}}
    local = tags()
    for name in (MODEL, "all-minilm:latest"):
        repo, tag = name.split(":")
        with urllib.request.urlopen(f"{REGISTRY}/{repo}/manifests/{tag}", timeout=60) as r:
            raw = r.read()
        man = json.loads(raw)
        out["models"][name] = {
            "registry_manifest_sha256": sha(raw),
            "registry_manifest_bytes": len(raw),
            "api_tags_digest": local[name],
            "match": sha(raw) == local[name],
            "layers": [{"type": l["mediaType"].split(".")[-1], "bytes": l["size"],
                        "digest": l["digest"][7:19]} for l in man["layers"]],
        }
    show = call("/api/show", {"model": MODEL})
    out["show"] = {k: show.get(k) for k in
                   ("template_source", "renderer", "parser", "capabilities", "parameters")}
    save("package", out)


def create(name, **fields):
    r = call("/api/create", {"model": name, "from": MODEL, "stream": False, **fields})
    assert r.get("status") == "success", r


def layers_of(name):
    s = call("/api/show", {"model": name, "verbose": False})
    return {"id": tags()[name][:12], "parameters": s.get("parameters"),
            "system": s.get("system"), "template_sha": sha(s.get("template", ""))[:12],
            "weights": [l.split("sha256-")[-1][:12] for l in s["modelfile"].splitlines()
                        if l.startswith("FROM /")]}


def variants():
    params = {"temperature": 0, "num_ctx": 2048}
    system = "You are a trade desk assistant. Answer in one sentence."
    create("desk:v1", system=system, parameters=params)
    first = tags()["desk:v1"]
    create("desk:v1", system=system, parameters=params)
    create("desk:v2", system=system + " Never give advice.", parameters=params)
    call("/api/copy", {"source": MODEL, "destination": "gpt-4o:latest"})
    out = {n: layers_of(n) for n in (MODEL, "desk:v1", "desk:v2", "gpt-4o:latest")}
    out["rebuild_same_id"] = first == tags()["desk:v1"]
    out["v1_models_ids"] = sorted(m["id"] for m in call("/v1/models")["data"])
    call("/api/delete", {"model": "gpt-4o:latest"}, method="DELETE")
    save("variants", out)


Q = "In two sentences, what is a limit order?"


def native(options=None, model=MODEL, prompt=Q, **extra):
    body = {"model": model, "stream": False, "think": False,
            "messages": [{"role": "user", "content": prompt}], **extra}
    if options is not None:
        body["options"] = options
    return call("/api/chat", body)


def compat(model=MODEL, prompt=Q, **extra):
    return call("/v1/chat/completions", {"model": model, "reasoning_effort": "none",
                "messages": [{"role": "user", "content": prompt}], **extra})


def unload(model=MODEL):
    call("/api/generate", {"model": model, "keep_alive": 0})
    for _ in range(50):
        if model not in [m["name"] for m in call("/api/ps")["models"]]:
            return
        time.sleep(0.2)


def ctx():
    return {m["name"]: m["context_length"] for m in call("/api/ps")["models"]}


def parity():
    out = {}
    n = native({"temperature": 0, "seed": 7})
    c = compat(temperature=0, seed=7)
    out["same_text_t0_seed7"] = n["message"]["content"] == c["choices"][0]["message"]["content"]
    out["prompt_tokens"] = {"native": n["prompt_eval_count"], "openai": c["usage"]["prompt_tokens"]}
    out["completion_tokens"] = {"native": n["eval_count"], "openai": c["usage"]["completion_tokens"]}
    unload(); native({"num_ctx": 2048, "num_predict": 4}); a = ctx()
    unload(); compat(max_tokens=4); b = ctx()
    unload(); compat(max_tokens=4, options={"num_ctx": 2048}); d = ctx()
    unload(); compat(max_tokens=4, num_ctx=2048); e = ctx()
    out["context_length"] = {"native_num_ctx_2048": a, "openai_default": b,
                             "openai_options_num_ctx_2048": d, "openai_num_ctx_2048": e}
    # unknown or unsupported fields on the OpenAI surface: error or silently accepted?
    probe = {}
    for field, value in (("n", 3), ("logit_bias", {"1": 5}), ("tool_choice", "required"),
                         ("user", "u1"), ("made_up_field", 1)):
        r = compat(max_tokens=4, **{field: value})
        probe[field] = {"http_error": r["http_error"]} if "http_error" in r else {"choices": len(r["choices"])}
    out["openai_unsupported_fields"] = probe
    bad = native({"num_ctxx": 2048, "num_predict": 4})
    out["native_unknown_option"] = bad.get("http_error", "accepted")
    renders = {}
    for label, path, body in (
            ("native", "/api/chat", {"model": MODEL, "think": False, "stream": False,
             "messages": [{"role": "user", "content": Q}], "_debug_render_only": True}),
            ("openai", "/v1/chat/completions", {"model": MODEL, "reasoning_effort": "none",
             "messages": [{"role": "user", "content": Q}], "_debug_render_only": True}),
            ("desk_v1", "/api/chat", {"model": "desk:v1", "think": False, "stream": False,
             "messages": [{"role": "user", "content": Q}], "_debug_render_only": True})):
        r = call(path, body)
        renders[label] = r.get("_debug_info", {}).get("rendered_template", r)
    out["rendered_prompt"] = renders
    save("parity", out)


PROMPTS = [Q, "List three risks of running a trading model you cannot reproduce.",
           "Explain settlement in one short paragraph.", "Give a name for a fictional bank."]
N = 20


def repeat():
    out = {}
    cases = {
        "model_defaults": None,
        "seed_only": {"seed": 7},
        "temperature_0": {"temperature": 0},
        "temperature_0_seed": {"temperature": 0, "seed": 7},
        "seed_1_thread": {"temperature": 0, "seed": 7, "num_thread": 1},
    }
    base = {}
    for label, opts in cases.items():
        rows = []
        for i, p in enumerate(PROMPTS):
            o = None if opts is None else dict(opts, num_predict=80)
            if o is None:
                o = {"num_predict": 80}
            runs = N if label != "seed_1_thread" else 5
            texts = [native(o, prompt=p)["message"]["content"] for _ in range(runs)]
            rows.append({"prompt": i, "runs": runs, "distinct": len(set(texts))})
            if label == "temperature_0_seed":
                base[i] = texts[0]
            if label == "seed_1_thread":
                rows[-1]["same_as_default_threads"] = texts[0] == base[i]
        out[label] = rows
    cold = []
    for i, p in enumerate(PROMPTS):
        same = 0
        for _ in range(3):
            unload()
            same += native({"temperature": 0, "seed": 7, "num_predict": 80}, prompt=p)["message"]["content"] == base[i]
        cold.append({"prompt": i, "reloads": 3, "same_as_warm": same})
    out["after_reload"] = cold
    save("repeat", out)


SCHEMA = {"type": "object", "properties": {
    "side": {"type": "string", "enum": ["buy", "sell"]},
    "quantity": {"type": "integer"},
    "ticker": {"type": "string"},
    "limit_price": {"type": ["number", "null"]}},
    "required": ["side", "quantity", "ticker", "limit_price"]}
TICKERS = ["PETR4", "VALE3", "ITUB4", "AAPL", "MSFT", "SAP", "HSBA", "BHP"]


def orders(k=100, seed=42):
    rnd = random.Random(seed)
    forms = [
        "Please {verb} {q} shares of {t} at no more than {p}.",
        "{t}: {verb} {q}, limit {p}.",
        "Client wants to {verb} {q} {t} with limit price {p}.",
        "{verb} {q} {t} at market.",
        "Do NOT {other} anything; {verb} {q} {t} at market today.",
    ]
    rows = []
    for i in range(k):
        side = rnd.choice(["buy", "sell"])
        f = forms[i % len(forms)]
        q = rnd.choice([100, 200, 500, 1000, 2500, 15000])
        t = rnd.choice(TICKERS)
        p = None if "at market" in f else round(rnd.uniform(5, 400), 2)
        text = f.format(verb=side, other="sell" if side == "buy" else "buy", q=q, t=t, p=p)
        rows.append((text, {"side": side, "quantity": q, "ticker": t, "limit_price": p}))
    return rows


def valid(o):
    return (isinstance(o, dict) and set(SCHEMA["required"]) <= set(o)
            and o["side"] in ("buy", "sell") and type(o["quantity"]) is int
            and isinstance(o["ticker"], str)
            and (o["limit_price"] is None or type(o["limit_price"]) in (int, float)))


def structured():
    out = {}
    head = ("Extract the order as JSON with keys side (buy or sell), quantity (integer), "
            "ticker, limit_price (number, or null for a market order). Order: ")
    for label, fmt in (("prompt_only", None), ("json_mode", "json"), ("json_schema", SCHEMA)):
        s = {"cases": 0, "parses": 0, "schema_valid": 0, "all_fields_correct": 0,
             "valid_but_wrong": 0, "wrong_field": {}, "examples": []}
        t0 = time.time()
        for text, truth in orders():
            extra = {} if fmt is None else {"format": fmt}
            r = native({"temperature": 0, "seed": 7, "num_predict": 120}, prompt=head + text, **extra)
            raw = r["message"]["content"]
            s["cases"] += 1
            try:
                obj = json.loads(raw)
            except ValueError:
                obj = None
            s["parses"] += obj is not None
            ok = valid(obj)
            s["schema_valid"] += ok
            if ok:
                wrong = [k for k in truth if obj[k] != truth[k]]
                s["all_fields_correct"] += not wrong
                s["valid_but_wrong"] += bool(wrong)
                for k in wrong:
                    s["wrong_field"][k] = s["wrong_field"].get(k, 0) + 1
                if wrong and len(s["examples"]) < 4:
                    s["examples"].append({"order": text, "answer": obj})
        s["seconds"] = round(time.time() - t0, 1)
        out[label] = s
    save("structured", out)


def shape():
    """Why do prompt-only answers fail json.loads? Same cases as structured()."""
    head = ("Extract the order as JSON with keys side (buy or sell), quantity (integer), "
            "ticker, limit_price (number, or null for a market order). Order: ")
    s = {"cases": 0, "fenced": 0, "parses_after_strip": 0, "all_fields_correct_after_strip": 0,
         "example": None}
    for text, truth in orders():
        r = native({"temperature": 0, "seed": 7, "num_predict": 120}, prompt=head + text)
        raw = r["message"]["content"].strip()
        s["cases"] += 1
        s["example"] = s["example"] or raw
        if raw.startswith("```"):
            s["fenced"] += 1
            raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0]
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        s["parses_after_strip"] += 1
        s["all_fields_correct_after_strip"] += valid(obj) and all(obj[k] == v for k, v in truth.items())
    save("shape", s)


def embed():
    texts = ["buy 100 shares of PETR4", "purchase one hundred PETR4 shares", "the weather is sunny"]
    a = call("/api/embed", {"model": "all-minilm", "input": texts})["embeddings"]
    b = call("/api/embed", {"model": "all-minilm", "input": texts})["embeddings"]
    c = call("/v1/embeddings", {"model": "all-minilm", "input": texts})["data"]
    dot = lambda x, y: sum(i * j for i, j in zip(x, y))
    save("embed", {"dimensions": len(a[0]), "norms": [round(math.sqrt(dot(v, v)), 6) for v in a],
                   "identical_on_repeat": a == b,
                   "openai_surface_max_abs_diff": max(abs(i - j) for v, w in zip(a, c) for i, j in zip(v, w["embedding"])),
                   "cosine_paraphrase": round(dot(a[0], a[1]), 4), "cosine_unrelated": round(dot(a[0], a[2]), 4),
                   "manifest_digest": tags()["all-minilm:latest"][:12]})


def registry():
    """Public registry observations used in section 2 (read only)."""
    def get(path, accept=None):
        req = urllib.request.Request(f"{REGISTRY}/{path}", headers={"Accept": accept} if accept else {})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    lists = "application/vnd.ollama.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json"
    out = {}
    for ref, accept in (("qwen3/manifests/0.6b", None), ("qwen3/manifests/8b", None),
                        ("qwen3/manifests/latest", None), ("gemma4/manifests/latest", lists),
                        ("gemma4/manifests/latest", None), ("gemma4/manifests/cloud", None)):
        status, raw = get(ref, accept)
        m = json.loads(raw)
        row = {"status": status, "sha256": sha(raw), "media_type": m.get("mediaType"),
               "layers": len(m.get("layers") or []),
               "layer_bytes": sum(l["size"] for l in m.get("layers") or []),
               "weights_bytes": sum(l["size"] for l in m.get("layers") or [] if l["mediaType"].endswith(".model"))}
        if "manifests" in m:
            row["children"] = m["manifests"]
        if ref.endswith("cloud"):
            cfg = json.loads(get("gemma4/blobs/" + m["config"]["digest"])[1])
            row["config"] = {k: cfg.get(k) for k in ("remote_host", "remote_model")}
        out[ref + (" (accepting lists)" if accept else "")] = row
    status, _ = get("qwen3/manifests/sha256:" + out["qwen3/manifests/0.6b"]["sha256"])
    out["manifest_by_digest_status"] = status

    def by_digest(repo, digest):
        """The same digest asked of the manifests route and of the blobs route."""
        m_status, _ = get(f"{repo}/manifests/{digest}")
        b_status, raw = get(f"{repo}/blobs/{digest}")
        return {"digest": digest, "manifests_status": m_status, "blobs_status": b_status,
                "blobs_bytes_match_digest": "sha256:" + sha(raw) == digest}, raw

    out["by_digest"] = {}
    out["by_digest"]["qwen3:0.6b"] = by_digest("qwen3", "sha256:" + out["qwen3/manifests/0.6b"]["sha256"])[0]
    for child in out["gemma4/manifests/latest (accepting lists)"]["children"]:
        probe, raw = by_digest("gemma4", child["digest"])
        m = json.loads(raw)
        cfg = json.loads(get("gemma4/blobs/" + m["config"]["digest"])[1])
        types = {}
        for l in m["layers"]:
            kind = l["mediaType"].split(".")[-1]
            types[kind] = types.get(kind, 0) + 1
        out["by_digest"]["gemma4 " + child["runner"]] = probe
        out["gemma4 child " + child["runner"]] = {
            "layer_types": types, "layer_bytes": sum(l["size"] for l in m["layers"]),
            "config": {k: cfg.get(k) for k in ("model_format", "file_type", "renderer", "parser")}}

    small, big = (json.loads(get("qwen3/manifests/" + t)[1]) for t in ("0.6b", "8b"))
    layer = lambda m: {l["mediaType"].split(".")[-1]: l["digest"] for l in m["layers"]}
    out["qwen3_0.6b_and_8b_shared_layers"] = sorted(k for k, v in layer(small).items() if layer(big).get(k) == v)
    cfg = json.loads(get("qwen3/blobs/" + small["config"]["digest"])[1])
    position = [l["mediaType"].split(".")[-1] for l in small["layers"]].index("template")
    out["qwen3_0.6b_config"] = {
        "model_format": cfg.get("model_format"), "file_type": cfg.get("file_type"),
        "model_type": cfg.get("model_type"),
        "diff_ids_template_position": cfg["rootfs"]["diff_ids"][position],
        "manifest_template_layer": layer(small)["template"]}
    save("registry", out)


def truncate():
    """A schema constrains generation; it does not make a cut-off answer complete."""
    r = native({"temperature": 0, "seed": 7, "num_predict": 6}, format=SCHEMA,
               prompt="Extract the order as JSON. Order: MSFT: buy 100, limit 101.73.")
    text = r["message"]["content"]
    try:
        json.loads(text)
        parses = True
    except ValueError:
        parses = False
    save("truncate", {"num_predict": 6, "content": text, "done_reason": r.get("done_reason"),
                      "parses": parses})


STEPS = {"registry": registry, "package": package, "variants": variants, "parity": parity,
         "repeat": repeat, "structured": structured, "shape": shape,
         "truncate": truncate, "embed": embed}
if __name__ == "__main__":
    want = sys.argv[1] if len(sys.argv) > 1 else "all"
    for k, fn in STEPS.items():
        if want in (k, "all"):
            print("==", k, flush=True)
            fn()
