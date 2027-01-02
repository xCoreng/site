"""Sensitivity of prompting to wording and label order, on 200 development headlines (never the test set)."""
import torch, numpy as np
from sklearn.metrics import f1_score
from transformers import AutoTokenizer, AutoModelForCausalLM
from lab import data, CHAT, save

torch.set_num_threads(4)
_, _, dv_x, dv_y, _, _ = data(); x, y = dv_x[:200], dv_y[:200]
V = {  # (system prompt, answer words in class order Bearish, Bullish, Neutral)
    "original": ("You label financial news headlines for the effect on the company or market mentioned. Answer with exactly one word: Bearish, Bullish or Neutral.", ["Bearish", "Bullish", "Neutral"]),
    "reordered": ("You label financial news headlines for the effect on the company or market mentioned. Answer with exactly one word: Neutral, Bullish or Bearish.", ["Bearish", "Bullish", "Neutral"]),
    "plain_words": ("Is this financial news good, bad or neither for the company or market mentioned? Answer with exactly one word: Negative, Positive or Neutral.", ["Negative", "Positive", "Neutral"]),
}
out = {"n": 200, "class_counts": np.bincount(y).tolist()}
for key, name in CHAT.items():
    tok = AutoTokenizer.from_pretrained(name); m = AutoModelForCausalLM.from_pretrained(name, dtype=torch.float32).eval()
    for v, (sysmsg, words) in V.items():
        ids = [tok.encode(w, add_special_tokens=False) for w in words]; pred = []
        kw = {"enable_thinking": False} if key == "qwen3" else {}
        for s in x:
            p = tok.apply_chat_template([{"role": "system", "content": sysmsg}, {"role": "user", "content": "Headline: " + s}], tokenize=False, add_generation_prompt=True, **kw)
            base = tok.encode(p, add_special_tokens=False); sc = []
            with torch.no_grad():
                for w in ids:
                    lp = m(torch.tensor([base + w])).logits[0].log_softmax(-1)
                    sc.append(sum(lp[len(base) + k - 1, t].item() for k, t in enumerate(w)))
            pred.append(int(np.argmax(sc)))
        out[f"{key}/{v}"] = {"macro_f1": float(f1_score(y, pred, average="macro")), "predicted_counts": np.bincount(pred, minlength=3).tolist()}
        print(key, v, out[f"{key}/{v}"], flush=True); save("prompt_variants", out)
