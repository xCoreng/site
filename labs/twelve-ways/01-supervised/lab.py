"""Supervised learning lab: the same labels, from TF-IDF to LoRA. CPU only."""
import json, os, re, sys, time, random, platform
import numpy as np, torch
from datasets import load_dataset
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, recall_score, confusion_matrix, accuracy_score
from sklearn.model_selection import train_test_split
from transformers import AutoTokenizer, AutoModel, AutoModelForCausalLM, AutoModelForSequenceClassification

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results"); os.makedirs(R, exist_ok=True)
torch.set_num_threads(4)
NAMES = ["Bearish", "Bullish", "Neutral"]
ENC = {"qwen3": "Qwen/Qwen3-0.6B", "smollm2": "HuggingFaceTB/SmolLM2-360M", "granite": "ibm-granite/granite-4.0-350m",
       "modernbert": "answerdotai/ModernBERT-base", "distilbert": "distilbert-base-uncased"}
CHAT = {"qwen3": "Qwen/Qwen3-0.6B", "smollm2": "HuggingFaceTB/SmolLM2-360M-Instruct"}

def seed(s): random.seed(s); np.random.seed(s); torch.manual_seed(s)
def norm(t): return " ".join(re.sub(r"https?://\S+", "", t).lower().split())
def save(name, obj):
    json.dump(obj, open(f"{R}/{name}.json", "w"), indent=1)

def data():
    d = load_dataset("zeroshot/twitter-financial-news-sentiment")
    test_x, test_y = list(d["validation"]["text"]), np.array(d["validation"]["label"])
    seen, x, y = {norm(t) for t in test_x}, [], []
    leak = dup = 0
    train_seen = set()
    for t, l in zip(d["train"]["text"], d["train"]["label"]):
        k = norm(t)
        if k in seen: leak += 1; continue
        if k in train_seen: dup += 1; continue
        train_seen.add(k); x.append(t); y.append(l)
    tr_x, dv_x, tr_y, dv_y = train_test_split(x, np.array(y), test_size=1000, random_state=0, stratify=y)
    info = {"train_raw": len(d["train"]), "test": len(test_x), "removed_train_in_test": leak, "removed_train_duplicates": dup,
            "train": len(tr_x), "dev": len(dv_x), "train_counts": np.bincount(tr_y).tolist(), "test_counts": np.bincount(test_y).tolist(),
            "test_internal_duplicates": len(test_x) - len({norm(t) for t in test_x})}
    save("data", info)
    return tr_x, tr_y, dv_x, dv_y, test_x, test_y

def template(t):
    t = re.sub(r"\$[A-Za-z.]+", " ", norm(t))          # cashtags
    return " ".join(re.sub(r"[^a-z ]", " ", t).split())  # numbers and punctuation

def do_neardup():
    tr_x, _, _, _, test_x, _ = data()
    seen = {template(t) for t in tr_x} - {""}
    hits = sum(template(t) in seen for t in test_x)
    save("neardup", {"test": len(test_x), "test_rows_matching_a_training_template": hits, "share": hits / len(test_x)})
    print(hits, len(test_x), hits / len(test_x))

def ece(p, y, bins=15):
    conf, pred = p.max(1), p.argmax(1); e = 0.0; rel = []
    for lo in np.linspace(0, 1, bins + 1)[:-1]:
        m = (conf > lo) & (conf <= lo + 1 / bins)
        if m.any():
            a, c = (pred[m] == y[m]).mean(), conf[m].mean(); e += m.mean() * abs(a - c); rel.append([float(c), float(a), int(m.sum())])
    return float(e), rel

def temperature(dev_logits, dev_y):
    ts = np.exp(np.linspace(np.log(0.05), np.log(20), 300))
    nll = [torch.nn.functional.cross_entropy(torch.tensor(dev_logits / t), torch.tensor(dev_y)).item() for t in ts]
    return float(ts[int(np.argmin(nll))])

def softmax(z): return torch.softmax(torch.tensor(z), 1).numpy()

def evaluate(name, test_logits, y, dev_logits=None, dv_y=None, extra=None):
    pred = test_logits.argmax(1); rng = np.random.default_rng(0)
    boot = [f1_score(y[i], pred[i], average="macro") for i in (rng.integers(0, len(y), len(y)) for _ in range(2000))]
    p = softmax(test_logits); e, rel = ece(p, y)
    out = {"macro_f1": float(f1_score(y, pred, average="macro")), "ci95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
           "accuracy": float(accuracy_score(y, pred)), "recall": recall_score(y, pred, average=None).tolist(),
           "confusion": confusion_matrix(y, pred).tolist(), "ece": e, "reliability": rel}
    if dev_logits is not None:
        t = temperature(dev_logits, dv_y); e2, rel2 = ece(softmax(test_logits / t), y)
        out.update({"temperature": t, "ece_scaled": e2, "reliability_scaled": rel2})
    out.update(extra or {})
    save("run_" + name, out); np.save(f"{R}/pred_{name}.npy", pred)
    print(name, round(out["macro_f1"], 4), out["ci95"], round(e, 3), flush=True)

def tfidf_fit(x, y, C=4.0):
    v = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True); m = v.fit_transform([norm(t) for t in x])
    return v, LogisticRegression(C=C, max_iter=3000).fit(m, y)

def do_tfidf():
    tr_x, tr_y, dv_x, dv_y, te_x, te_y = data()
    dvn = [norm(s) for s in dv_x]; grid = {}
    for C in (0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0):
        v, c = tfidf_fit(tr_x, tr_y, C); grid[C] = f1_score(dv_y, c.predict(v.transform(dvn)), average="macro")
    best = max(grid, key=grid.get)
    t = time.time(); v, c = tfidf_fit(tr_x, tr_y, best); fit = time.time() - t
    z = c.decision_function(v.transform([norm(s) for s in te_x]))
    t = time.time()
    for s in te_x[:500]: c.decision_function(v.transform([norm(s)]))
    inf = (time.time() - t) / 500
    evaluate("tfidf", z, te_y, c.decision_function(v.transform([norm(s) for s in dv_x])), dv_y,
             {"train_s": fit, "ms_per_headline": inf * 1000, "features": len(v.vocabulary_), "C": best, "dev_grid": grid})
    maj = np.zeros((len(te_y), 3)); maj[:, np.bincount(tr_y).argmax()] = 1
    evaluate("majority", maj, te_y)

@torch.no_grad()
def embed(key, texts, batch=32):
    tok = AutoTokenizer.from_pretrained(ENC[key]); m = AutoModel.from_pretrained(ENC[key], dtype=torch.float32).eval()
    if tok.pad_token is None: tok.pad_token = tok.eos_token
    tok.padding_side = "right"
    order = np.argsort([len(s) for s in texts]); out = None
    for i in range(0, len(texts), batch):
        ix = order[i:i + batch]
        e = tok([texts[j] for j in ix], padding=True, truncation=True, max_length=96, return_tensors="pt")
        h = m(**e).last_hidden_state; mask = e["attention_mask"].unsqueeze(-1)
        pooled = ((h * mask).sum(1) / mask.sum(1)).numpy()
        if out is None: out = np.zeros((len(texts), pooled.shape[1]), np.float32)
        out[ix] = pooled
    # single-headline latency
    t = time.time()
    for s in texts[:50]: m(**tok(s, truncation=True, max_length=96, return_tensors="pt"))
    return out, (time.time() - t) / 50 * 1000, int(sum(p.numel() for p in m.parameters()))

def head_fit(X, y, dvX, dvy):
    mu, sd = X.mean(0), X.std(0) + 1e-6; best = None
    for C in (0.001, 0.003, 0.01, 0.03, 0.1, 1.0):
        c = LogisticRegression(C=C, max_iter=4000).fit((X - mu) / sd, y)
        s = f1_score(dvy, c.predict((dvX - mu) / sd), average="macro")
        if best is None or s > best[0]: best = (s, C, c)
    return mu, sd, best[1], best[2]

def do_frozen(key):
    tr_x, tr_y, dv_x, dv_y, te_x, te_y = data()
    t = time.time(); X, ms, n = embed(key, tr_x + dv_x + te_x); emb_s = time.time() - t
    a, b = len(tr_x), len(tr_x) + len(dv_x); np.save(f"{R}/emb_{key}.npy", X)
    t = time.time(); mu, sd, C, c = head_fit(X[:a], tr_y, X[a:b], dv_y); fit = time.time() - t
    evaluate("frozen_" + key, c.decision_function((X[b:] - mu) / sd), te_y, c.decision_function((X[a:b] - mu) / sd), dv_y,
             {"embed_s": emb_s, "train_s": fit, "C": C, "ms_per_headline": ms, "params": n})

@torch.no_grad()
def do_prompt(key):
    tr_x, tr_y, dv_x, dv_y, te_x, te_y = data()
    tok = AutoTokenizer.from_pretrained(CHAT[key]); m = AutoModelForCausalLM.from_pretrained(CHAT[key], dtype=torch.float32).eval()
    sysmsg = "You label financial news headlines for the effect on the company or market mentioned. Answer with exactly one word: Bearish, Bullish or Neutral."
    ids = [tok.encode(n, add_special_tokens=False) for n in NAMES]
    def score(s):
        kw = {"enable_thinking": False} if key == "qwen3" else {}
        p = tok.apply_chat_template([{"role": "system", "content": sysmsg}, {"role": "user", "content": "Headline: " + s}],
                                    tokenize=False, add_generation_prompt=True, **kw)
        base = tok.encode(p, add_special_tokens=False); out = []
        for w in ids:
            seq = torch.tensor([base + w]); lp = m(seq).logits[0].log_softmax(-1)
            out.append(sum(lp[len(base) + k - 1, t].item() for k, t in enumerate(w)))
        return out
    t = time.time(); z = np.array([score(s) for s in te_x]); ms = (time.time() - t) / len(te_x) * 1000
    dz = np.array([score(s) for s in dv_x])
    evaluate("prompt_" + key, z, te_y, dz, dv_y, {"ms_per_headline": ms, "tokens_per_label": [len(w) for w in ids]})

def train_torch(model, tok, x, y, epochs, lr, batch, log):
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=lr, weight_decay=0.01)
    steps = epochs * ((len(x) + batch - 1) // batch)
    sch = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min((s + 1) / max(1, steps // 10), (steps - s) / max(1, steps - steps // 10)))
    model.train(); t = time.time(); losses = []; k = 0
    for ep in range(epochs):
        order = np.random.permutation(len(x))
        for i in range(0, len(x), batch):
            ix = order[i:i + batch]
            e = tok([x[j] for j in ix], padding=True, truncation=True, max_length=64, return_tensors="pt")
            out = model(**e, labels=torch.tensor(y[ix])); out.loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); sch.step(); opt.zero_grad()
            losses.append(out.loss.item()); k += 1
            if k % 50 == 0: print(log, k, steps, round(float(np.mean(losses[-50:])), 3), round(time.time() - t), flush=True)
    return time.time() - t, losses

@torch.no_grad()
def logits(model, tok, x, batch=32):
    model.eval(); out = []
    for i in range(0, len(x), batch):
        e = tok(x[i:i + batch], padding=True, truncation=True, max_length=64, return_tensors="pt")
        out.append(model(**e).logits.float().numpy())
    return np.concatenate(out)

def latency(model, tok, x):
    model.eval(); t = time.time()
    with torch.no_grad():
        for s in x[:100]: model(**tok(s, truncation=True, max_length=64, return_tensors="pt"))
    return (time.time() - t) / 100 * 1000

def do_finetune(s):
    seed(s); tr_x, tr_y, dv_x, dv_y, te_x, te_y = data()
    name = ENC["distilbert"]; tok = AutoTokenizer.from_pretrained(name)
    m = AutoModelForSequenceClassification.from_pretrained(name, num_labels=3, dtype=torch.float32)
    sec, losses = train_torch(m, tok, tr_x, tr_y, 2, 3e-5, 16, f"ft{s}")
    evaluate(f"finetune_distilbert_s{s}", logits(m, tok, te_x), te_y, logits(m, tok, dv_x), dv_y,
             {"train_s": sec, "ms_per_headline": latency(m, tok, te_x), "trainable": int(sum(p.numel() for p in m.parameters())), "loss": losses[::10]})

def do_lora(s):
    from peft import LoraConfig, get_peft_model
    seed(s); tr_x, tr_y, dv_x, dv_y, te_x, te_y = data()
    name = ENC["qwen3"]; tok = AutoTokenizer.from_pretrained(name); tok.padding_side = "right"
    base = AutoModelForSequenceClassification.from_pretrained(name, num_labels=3, dtype=torch.float32)
    base.config.pad_token_id = tok.pad_token_id
    m = get_peft_model(base, LoraConfig(task_type="SEQ_CLS", r=8, lora_alpha=16, lora_dropout=0.05,
                                         target_modules=["q_proj", "v_proj"]))
    tr = int(sum(p.numel() for p in m.parameters() if p.requires_grad))
    sec, losses = train_torch(m, tok, tr_x, tr_y, 2, 5e-4, 16, f"lora{s}")
    evaluate(f"lora_qwen3_s{s}", logits(m, tok, te_x), te_y, logits(m, tok, dv_x), dv_y,
             {"train_s": sec, "ms_per_headline": latency(m, tok, te_x), "trainable": tr,
              "params": int(sum(p.numel() for p in m.parameters())), "loss": losses[::10]})

def do_curves():
    tr_x, tr_y, dv_x, dv_y, te_x, te_y = data()
    embs = {k: np.load(f"{R}/emb_{k}.npy") for k in ENC}
    C = {k: json.load(open(f"{R}/run_frozen_{k}.json"))["C"] for k in ENC}
    a, b = len(tr_x), len(tr_x) + len(dv_x)
    def run(ix, y):
        out = {}
        v, c = tfidf_fit([tr_x[i] for i in ix], y, json.load(open(f"{R}/run_tfidf.json"))["C"])
        out["tfidf"] = f1_score(te_y, c.predict(v.transform([norm(s) for s in te_x])), average="macro")
        for k, X in embs.items():
            mu, sd = X[ix].mean(0), X[ix].std(0) + 1e-6
            c = LogisticRegression(C=C[k], max_iter=4000).fit((X[ix] - mu) / sd, y)
            out[k] = f1_score(te_y, c.predict((X[b:] - mu) / sd), average="macro")
        return out
    curve, noise = {}, {}
    for n in (60, 150, 300, 600, 1200, 2400, 4800, a):
        runs = []
        for s in range(5 if n < a else 1):
            ix = np.arange(a) if n == a else train_test_split(np.arange(a), train_size=n, stratify=tr_y, random_state=s)[0]
            runs.append(run(ix, tr_y[ix]))
        curve[n] = {k: [float(r[k]) for r in runs] for k in runs[0]}; print("curve", n, flush=True); save("curve", curve)
    for rate in (0.0, 0.1, 0.2, 0.3, 0.4):
        runs = []
        for s in range(3):
            rng = np.random.default_rng(s); y = tr_y.copy(); flip = rng.random(a) < rate
            y[flip] = (y[flip] + rng.integers(1, 3, flip.sum())) % 3
            runs.append(run(np.arange(a), y))
        noise[rate] = {k: [float(r[k]) for r in runs] for k in runs[0]}; print("noise", rate, flush=True); save("noise", noise)

def do_paired():
    """Paired bootstrap of the macro F1 difference (method minus TF-IDF) on the same test rows."""
    *_, te_x, te_y = data()
    base = np.load(f"{R}/pred_tfidf.npy"); out = {}
    for f in sorted(os.listdir(R)):
        name = f[5:-4]
        if not (f.startswith("pred_") and name not in ("tfidf", "majority")): continue
        pred = np.load(f"{R}/{f}"); rng = np.random.default_rng(0); d = []
        for _ in range(2000):
            i = rng.integers(0, len(te_y), len(te_y))
            d.append(f1_score(te_y[i], pred[i], average="macro") - f1_score(te_y[i], base[i], average="macro"))
        out[name] = {"diff": float(f1_score(te_y, pred, average="macro") - f1_score(te_y, base, average="macro")),
                     "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]}
        print(name, out[name], flush=True)
    save("paired", out)

if __name__ == "__main__":
    seed(0)
    save("environment", {"python": platform.python_version(), "torch": torch.__version__,
                          "transformers": __import__("transformers").__version__, "peft": __import__("peft").__version__,
                          "cpu_threads": torch.get_num_threads(), "device": "cpu"})
    for step in sys.argv[1:]:
        t = time.time(); fn, _, arg = step.partition(":")
        f = globals()["do_" + fn]
        f(int(arg)) if fn in ("finetune", "lora") else f(arg) if arg else f()
        print("done", step, round(time.time() - t), flush=True)
