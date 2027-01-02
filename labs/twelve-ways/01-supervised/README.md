# 12 Ways a Machine Can Learn, 01: Supervised learning

Code and results behind the xCoreng article "Supervised Learning: What a Label Buys".

CPU only, four threads, about 16 GB of memory. The first run downloads the open models and the
dataset (`zeroshot/twitter-financial-news-sentiment`) from Hugging Face; no account is needed.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python lab.py tfidf frozen:distilbert frozen:modernbert frozen:granite frozen:smollm2 frozen:qwen3 \
  curves finetune:0 lora:0 prompt:qwen3 prompt:smollm2 finetune:1 finetune:2
python lab.py tfidf curves paired neardup
python prompt_variants.py
```

The full sequence takes several hours. Results are written to `results/`. Measured latencies and
fitting times depend on the machine.
