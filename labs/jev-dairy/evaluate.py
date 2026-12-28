"""Score a System One endpoint (or the keyword baseline) on the labelled events."""
import json, os, statistics, sys, time
from collections import Counter

from typesafe_sdk import TypeSafeClient

from questions import NEXT_ACTION, TRIAGE

EVENTS = [json.loads(l) for l in open("data/events.jsonl")]
KEYWORDS = {
    "maintenance": ["pump", "leak", "broken", "sensor", "compressor", "belt", "gearbox", "probe"],
    "logistics": ["tanker", "delivery", "pallet", "queue", "truck", "litres"],
    "compliance": ["skipped", "signed", "positive", "manual", "jumper"],
    "customer_care": ["customer", "consumer", "retailer", "label", "complain"],
    "quality": ["sample", "test", "lab", "count", "mould", "sour"],
}


def baseline(note: str) -> dict:
    text = note.lower()
    hits = {k: sum(w in text for w in ws) for k, ws in KEYWORDS.items()}
    route = max(hits, key=hits.get) if any(hits.values()) else "none"
    risky = any(w in text for w in ["contam", "positive", "broken", "sour", "skipped", "mould", "leak"])
    doubt = any(w in text for w in ["sensor", "probe", "manual", "by hand", "error", "calibrat"])
    action = ("check_calibration" if doubt else "place_hold" if risky else
              "open_work_order" if route == "maintenance" else "close")
    return {"route": route, "risk": float(risky), "sensor_doubt": float(doubt),
            "urgency": 2.0 if risky else 0.0, "first_action": action, "route_confidence": 1.0, "ms": 0.0, "tokens": 0}


def ask(client, ev) -> dict:
    state = {"kind": ev["kind"], "note": ev["note"]}
    t0 = time.perf_counter()
    a = client.system_one(state=state, questions=TRIAGE)
    ms = (time.perf_counter() - t0) * 1000
    b = client.system_one(state=state | {"done": []}, questions=NEXT_ACTION)
    return {"route": a.choices["route"].choice, "route_confidence": a.choices["route"].confidence,
            "risk": a.nouls["risk"].noul, "sensor_doubt": a.nouls["sensor_doubt"].noul,
            "urgency": a.scores["urgency"].score, "route_probs": a.choices["route"].probabilities, "first_action": b.choices["action"].choice,
            "ms": ms, "tokens": a.usage.input_tokens, "model": a.model}


def auroc(y, p):
    pos = [s for s, t in zip(p, y) if t]
    neg = [s for s, t in zip(p, y) if not t]
    return sum((a > b) + 0.5 * (a == b) for a in pos for b in neg) / (len(pos) * len(neg))


def report(name, preds):
    gold = [e["gold"] for e in EVENTS]
    n = len(gold)
    out = {"name": name, "n": n,
           "route_acc": sum(p["route"] == g["route"] for p, g in zip(preds, gold)) / n,
           "action_acc": sum(p["first_action"] == g["first_action"] for p, g in zip(preds, gold)) / n,
           "urgency_mae": sum(abs(p["urgency"] - g["urgency"]) for p, g in zip(preds, gold)) / n}
    for key in ("risk", "sensor_doubt"):
        y = [g[key] for g in gold]
        s = [p[key] for p in preds]
        out[key] = {"acc": sum((a >= .5) == bool(t) for a, t in zip(s, y)) / n, "auroc": auroc(y, s),
                    "brier": sum((a - t) ** 2 for a, t in zip(s, y)) / n,
                    "missed": sum(t == 1 and a < .5 for a, t in zip(s, y)), "positives": sum(y)}
    # Selective automation: how often the route is right when the model is confident enough.
    out["selective"] = []
    for cut in (0.0, 0.2, 0.4, 0.6, 0.8):
        kept = [p["route"] == g["route"] for p, g in zip(preds, gold) if p["route_confidence"] >= cut]
        out["selective"].append({"cut": cut, "coverage": len(kept) / n, "acc": sum(kept) / len(kept) if kept else None})
    # The policy holds on risk OR doubt, so score that decision against "risky or doubtful".
    flag = [p["risk"] >= .5 or p["sensor_doubt"] >= .5 for p in preds]
    truth = [bool(g["risk"] or g["sensor_doubt"]) for g in gold]
    out["hold"] = {"positives": sum(truth), "missed": sum(t and not f for t, f in zip(truth, flag)),
                   "negatives": n - sum(truth), "false_alarms": sum(f and not t for t, f in zip(truth, flag))}
    closes = [(t) for p, f, t in zip(preds, flag, truth) if p["first_action"] == "close" and not f]
    out["proposed_close"] = {"total": len(closes), "risky_or_doubtful": sum(closes)}
    # Trivial baselines: always answer the most common label, or urgency 2.
    out["constant"] = {"route_acc": Counter(g["route"] for g in gold).most_common(1)[0][1] / n,
                       "action_acc": Counter(g["first_action"] for g in gold).most_common(1)[0][1] / n,
                       "urgency2_mae": sum(abs(2 - g["urgency"]) for g in gold) / n}
    times = sorted(p["ms"] for p in preds)
    out["p50_ms"] = statistics.median(times)
    out["p95_ms"] = times[int(.95 * (n - 1))]
    out["tokens_mean"] = sum(p["tokens"] or 0 for p in preds) / n
    return out


if __name__ == "__main__":
    name = sys.argv[1]
    if name == "keywords":
        preds = [baseline(e["note"]) for e in EVENTS]
    else:
        with TypeSafeClient(compression=False, timeout=600) as client:
            preds = [ask(client, e) for e in EVENTS]
    os.makedirs("results", exist_ok=True)
    with open(f"results/{name}.preds.jsonl", "w") as f:
        for e, p in zip(EVENTS, preds):
            f.write(json.dumps({"id": e["id"], **p}) + "\n")
    summary = report(name, preds)
    json.dump(summary, open(f"results/{name}.json", "w"), indent=1)
    print(json.dumps(summary, indent=1))
