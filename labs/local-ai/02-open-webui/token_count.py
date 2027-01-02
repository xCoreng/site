"""Token length of each corpus section under the two small embedding models.
Usage: python3 token_count.py MiniLM-L6-tokenizer.json multilingual-L12-tokenizer.json (needs: pip install "tokenizers<0.23")"""
import json, re, statistics, sys
from tokenizers import Tokenizer
from corpus import FACTS, documents

out = {}
for name, path, limit in (("all-MiniLM-L6-v2", sys.argv[1], 256), ("paraphrase-multilingual-MiniLM-L12-v2", sys.argv[2], 128)):
    tok = Tokenizer.from_file(path)
    if hasattr(tok, "no_truncation"):
        tok.no_truncation(); tok.no_padding()
    else:  # tokenizers 1.x
        tok.truncation = None; tok.padding = None
    sizes, after = [], {}
    for fn, text in documents().items():
        for sec in re.split(r"(?m)^(?=## )", text):
            if not sec.startswith("## "):
                continue
            sizes.append(len(tok.encode(sec.strip()).ids))
            fact = next(f[3] for f in FACTS if f"{f[0]}.md" == fn)
            if fact in sec:
                s = sec.strip()
                start = s.index(fact)
                after[fn] = [len(tok.encode(s[:start]).ids) - 1, len(tok.encode(s[:start + len(fact)]).ids) - 1]
    out[name] = {"limit": limit, "sections": len(sizes), "min": min(sizes), "median": statistics.median(sizes), "max": max(sizes),
                 "over_limit": sum(n > limit for n in sizes),
                 "facts_starting_after_limit": [k for k, v in after.items() if v[0] >= limit],
                 "facts_cut_by_limit": [k for k, v in after.items() if v[0] < limit < v[1]]}
print(json.dumps(out, indent=2))
