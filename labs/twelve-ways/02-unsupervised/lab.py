"""Article 02: unsupervised learning on financial tweets, CPU only.
Labels are never used to fit a clustering; they are used only to score it (and in the clearly marked supervised reference).
Usage: python lab.py tfidf embed:minilm embed:qwen3 embed:qwen3_instr cluster supervised names transforms choose_k project novelty"""
import html, json, os, re, sys, time, platform, random
import numpy as np, torch
from datasets import load_dataset
from sklearn.cluster import KMeans, AgglomerativeClustering, HDBSCAN
from sklearn.decomposition import PCA, TruncatedSVD
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer, ENGLISH_STOP_WORDS
from sklearn.linear_model import LogisticRegression
from sklearn.manifold import TSNE
from sklearn.metrics import (normalized_mutual_info_score as nmi, adjusted_rand_score as ari, v_measure_score,
                             silhouette_score, calinski_harabasz_score, roc_auc_score, f1_score)
from sklearn.mixture import GaussianMixture
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import normalize

R = os.environ.get("OUT", "results"); K = 20; SEEDS = range(10)
torch.set_num_threads(int(os.environ.get("THREADS", 4)))
MODELS = {"minilm": ("sentence-transformers/all-MiniLM-L6-v2", "mean", ""),
          "qwen3": ("Qwen/Qwen3-Embedding-0.6B", "last", ""),
          "qwen3_instr": ("Qwen/Qwen3-Embedding-0.6B", "last", "Instruct: Identify the topic of this financial news headline\nQuery: ")}
REPS = os.environ.get("REPS", "tfidf minilm qwen3 qwen3_instr").split()

def save(name, obj):
    os.makedirs(R, exist_ok=True); json.dump(obj, open(f"{R}/{name}.json", "w"), indent=1)

def clean(t): return " ".join(re.sub(r"https?://\S+", " ", html.unescape(t)).split())

def data():
    d = load_dataset("zeroshot/twitter-financial-news-topic")
    out, seen, info = {}, set(), {}
    for split in ("train", "validation"):
        x, y, drop = [], [], 0
        for t, l in zip(d[split]["text"], d[split]["label"]):
            c = clean(t); k = c.lower()
            if not c or k in seen: drop += 1; continue
            seen.add(k); x.append(c); y.append(l)
        out[split] = (x, np.array(y)); info[split] = {"raw": len(d[split]), "kept": len(x), "dropped_empty_or_duplicate": drop,
                                                      "counts": np.bincount(y, minlength=K).tolist()}
    save("data", info)
    return out["train"][0], out["train"][1], out["validation"][0], out["validation"][1]

def do_embed(key):
    from transformers import AutoModel, AutoTokenizer
    name, pool, prefix = MODELS[key]
    tr, _, te, _ = data()
    tok = AutoTokenizer.from_pretrained(name, padding_side="left" if pool == "last" else "right")
    model = AutoModel.from_pretrained(name, dtype=torch.float32).eval()
    meta = {"model": name, "pooling": pool, "prefix": prefix, "parameters": sum(p.numel() for p in model.parameters())}
    for split, texts in (("train", tr), ("test", te)):
        order = np.argsort([len(t) for t in texts], kind="stable"); out = None; done = 0; spent = 0.0; part = f"{R}/part_{key}_{split}.npz"
        if os.path.exists(part):
            z = np.load(part); out, done, spent = z["out"], int(z["done"]), float(z["spent"])
        t0 = time.time() - spent
        for i in range(done, len(texts), 32):
            ids = order[i:i + 32]
            b = tok([prefix + texts[j] for j in ids], padding=True, truncation=True, max_length=128, return_tensors="pt")
            with torch.inference_mode(): h = model(**b).last_hidden_state
            if pool == "last": v = h[:, -1]
            else:
                m = b["attention_mask"].unsqueeze(-1); v = (h * m).sum(1) / m.sum(1)
            v = torch.nn.functional.normalize(v, dim=1).numpy()
            if out is None: out = np.zeros((len(texts), v.shape[1]), dtype="float32")
            out[ids] = v
            if i % 640 == 0 and i:
                np.savez(part + ".tmp.npz", out=out, done=i + 32, spent=time.time() - t0); os.replace(part + ".tmp.npz", part)
            if i % 3200 == 0: print(key, split, i, round(time.time() - t0), flush=True)
        np.save(f"{R}/emb_{key}_{split}.npy", out)
        meta[split + "_seconds"] = time.time() - t0; meta["dim"] = int(out.shape[1])
    save(f"embed_{key}", meta)

def do_tfidf():
    tr, _, te, _ = data()
    v = TfidfVectorizer(min_df=2, ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
    X = v.fit_transform(tr); svd = TruncatedSVD(200, random_state=0)
    np.save(f"{R}/emb_tfidf_train.npy", normalize(svd.fit_transform(X)).astype("float32"))
    np.save(f"{R}/emb_tfidf_test.npy", normalize(svd.transform(v.transform(te))).astype("float32"))
    save("embed_tfidf", {"vocabulary": len(v.vocabulary_), "dim": 200, "explained_variance": float(svd.explained_variance_ratio_.sum())})

def emb(r): return np.load(f"{R}/emb_{r}_train.npy"), np.load(f"{R}/emb_{r}_test.npy")

def purity(y, c):
    return float(sum(np.bincount(y[c == k]).max() for k in np.unique(c)) / len(y))

def score(y, c):
    return {"nmi": float(nmi(y, c)), "ari": float(ari(y, c)), "purity": purity(y, c), "v": float(v_measure_score(y, c)),
            "clusters": int(len(np.unique(c)))}

def agg(rows):
    return {k: {"mean": float(np.mean([r[k] for r in rows])), "sd": float(np.std([r[k] for r in rows])),
                "min": float(min(r[k] for r in rows)), "max": float(max(r[k] for r in rows))} for k in ("nmi", "ari", "purity", "v")}

def km(X, k=K, s=0): return KMeans(k, n_init=4, random_state=s).fit(X)

def do_cluster():
    _, y, _, yt = data(); out = {"majority_purity": float(np.bincount(y).max() / len(y))}
    rng = np.random.default_rng(0)
    out["random_labels"] = score(y, rng.integers(0, K, len(y)))
    for r in REPS:
        X, Xt = emb(r); t = time.time(); runs, test, pred = [], [], []
        for s in SEEDS:
            m = km(X, s=s); runs.append(score(y, m.labels_)); test.append(score(yt, m.predict(Xt))); pred.append(m.labels_)
        res = {"kmeans": agg(runs), "kmeans_new_data": agg(test), "kmeans_seconds": (time.time() - t) / 10,
               "kmeans_seed_agreement_ari": float(np.mean([ari(pred[i], pred[j]) for i in range(10) for j in range(i)]))}
        np.save(f"{R}/clusters_{r}.npy", pred[0])
        P = PCA(50, random_state=0).fit_transform(X)
        t = time.time(); res["ward"] = score(y, AgglomerativeClustering(K, linkage="ward").fit_predict(P)); res["ward_seconds"] = time.time() - t
        g = [score(y, GaussianMixture(K, covariance_type="diag", random_state=s).fit_predict(P)) for s in range(5)]
        res["gmm"] = agg(g)
        P10 = P[:, :10]; t = time.time()
        h = HDBSCAN(min_cluster_size=50, min_samples=10, copy=True).fit_predict(P10); keep = h >= 0
        res["hdbscan"] = {"seconds": time.time() - t, "noise_share": float((~keep).mean()), "clusters": int(h.max() + 1),
                          "on_assigned": score(y[keep], h[keep]) if keep.any() else None}
        out[r] = res; print(r, res["kmeans"]["nmi"], res["ward"]["nmi"], res["hdbscan"]["noise_share"], flush=True); save("cluster", out)

def do_transforms():
    _, y, _, _ = data(); out = {}
    for r in [x for x in REPS if x != "tfidf"]:
        X, _ = emb(r); p = PCA(100, random_state=0).fit(X); P = p.transform(X)
        W = P / np.sqrt(p.explained_variance_)
        variants = {"full": X, "pca2": P[:, :2], "pca5": P[:, :5], "pca10": P[:, :10], "pca50": P[:, :50], "pca100": P,
                    "pca50_normalised": normalize(P[:, :50]), "pca50_whitened": W[:, :50]}
        out[r] = {n: agg([score(y, KMeans(K, n_init=4, random_state=s).fit_predict(Z)) for s in range(3)]) for n, Z in variants.items()}
        out[r]["explained_variance"] = {str(n): float(p.explained_variance_ratio_[:n].sum()) for n in (2, 5, 10, 50, 100)}
        print(r, {n: round(v["nmi"]["mean"], 3) for n, v in out[r].items() if n != "explained_variance"}, flush=True); save("transforms", out)

def do_choose_k(rep="qwen3"):
    rep = os.environ.get("BEST", rep)
    _, y, _, _ = data(); X, _ = emb(rep); rng = np.random.default_rng(0); out = {"representation": rep, "rows": []}
    sub = rng.choice(len(X), 4000, replace=False)
    for k in (5, 10, 15, 20, 25, 30, 40, 60):
        m = km(X, k)
        stab = []
        for s in range(5):
            a = rng.choice(len(X), int(.8 * len(X)), replace=False); b = rng.choice(len(X), int(.8 * len(X)), replace=False)
            ma, mb = km(X[a], k, s), km(X[b], k, s + 100)
            stab.append(ari(ma.predict(X), mb.predict(X)))
        row = {"k": k, "inertia": float(m.inertia_), "silhouette": float(silhouette_score(X[sub], m.labels_[sub])),
               "calinski_harabasz": float(calinski_harabasz_score(X, m.labels_)), "stability_ari": float(np.mean(stab)),
               "stability_sd": float(np.std(stab)), **score(y, m.labels_)}
        out["rows"].append(row); print(row, flush=True); save("choose_k", out)

def do_names(rep="qwen3"):
    rep = os.environ.get("BEST", rep)
    tr, y, _, _ = data(); c = np.load(f"{R}/clusters_{rep}.npy")
    docs = [" ".join(t for t, k in zip(tr, c) if k == j) for j in range(K)]
    cv = CountVectorizer(stop_words=list(ENGLISH_STOP_WORDS) + ["rt", "https"], min_df=1, max_features=30000, token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]+\b")
    tf = cv.fit_transform(docs).toarray().astype(float)
    ct = tf / tf.sum(1, keepdims=True) * np.log1p(tf.sum() / K / np.maximum(tf.sum(0), 1))
    words = cv.get_feature_names_out(); rows = []
    for j in range(K):
        yy = y[c == j]; b = np.bincount(yy, minlength=K)
        rows.append({"cluster": j, "size": int(len(yy)), "terms": [str(words[i]) for i in ct[j].argsort()[::-1][:6]],
                     "top_label": int(b.argmax()), "top_label_share": float(b.max() / len(yy))})
    cm = np.zeros((K, K), int)
    for a, b in zip(c, y): cm[a, b] += 1
    save("names", {"representation": rep, "seed": 0, "rows": rows, "cluster_by_label": cm.tolist(),
                   "labels_covered_as_majority": len({r["top_label"] for r in rows})})

def do_novelty():
    tr, y, te, yt = data(); out = {}
    for r in REPS:
        X, Xt = emb(r); knn, iso = [], []
        for topic in range(K):
            target = yt == topic
            if r == "tfidf":
                # Word counts are fitted per held-out topic, so the topic's words and IDF never leak in.
                v = TfidfVectorizer(min_df=2, ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
                svd = TruncatedSVD(200, random_state=0)
                kept = [t for t, k in zip(tr, y) if k != topic]
                ref = normalize(svd.fit_transform(v.fit_transform(kept))).astype("float32")
                Xt = normalize(svd.transform(v.transform(te))).astype("float32")
            else:
                ref = X[y != topic]
            nn = NearestNeighbors(n_neighbors=10, metric="cosine").fit(ref)
            knn.append(float(roc_auc_score(target, nn.kneighbors(Xt)[0].mean(1))))
            f = IsolationForest(n_estimators=100, random_state=0).fit(ref)
            iso.append(float(roc_auc_score(target, -f.score_samples(Xt))))
            print(r, topic, round(knn[-1], 3), round(iso[-1], 3), flush=True)
        out[r] = {"knn_auroc": knn, "knn_mean": float(np.mean(knn)), "iforest_auroc": iso, "iforest_mean": float(np.mean(iso))}
        save("novelty", out)

def do_project():
    _, y, _, _ = data(); rng = np.random.default_rng(0); idx = rng.choice(len(y), 3000, replace=False); out = {"label": y[idx].tolist()}
    for r in ("tfidf", os.environ.get("BEST", "qwen3")):
        X, _ = emb(r)
        out[r] = {"pca3": PCA(3, random_state=0).fit_transform(X)[idx].round(4).tolist(),
                  "tsne2": TSNE(2, perplexity=30, init="pca", random_state=0).fit_transform(X[idx]).round(3).tolist(),
                  "cluster": np.load(f"{R}/clusters_{r}.npy")[idx].tolist()}
    save("project", out)

def do_supervised():
    """Reference only: the same vectors with labels."""
    _, y, _, yt = data(); out = {}
    for r in REPS:
        X, Xt = emb(r); m = LogisticRegression(C=10, max_iter=3000).fit(X, y); p = m.predict(Xt)
        out[r] = {"macro_f1": float(f1_score(yt, p, average="macro")), **score(yt, p)}
        print(r, out[r], flush=True)
    save("supervised", out)

if __name__ == "__main__":
    random.seed(0); np.random.seed(0); torch.manual_seed(0); os.makedirs(R, exist_ok=True)
    save("environment", {"python": platform.python_version(), "torch": torch.__version__,
                         "transformers": __import__("transformers").__version__, "scikit_learn": __import__("sklearn").__version__,
                         "cpu_threads": torch.get_num_threads(), "device": "cpu"})
    for step in sys.argv[1:]:
        t = time.time(); fn, _, arg = step.partition(":")
        f = globals()["do_" + fn]; f(arg) if arg else f()
        print("done", step, round(time.time() - t), flush=True)
