# 12 Ways a Machine Can Learn, 02: Unsupervised learning

Code and results behind the xCoreng article "Unsupervised Learning: Structure Without Answers".

CPU only, four threads, about 16 GB of memory. The first run downloads the two embedding models and the
dataset (`zeroshot/twitter-financial-news-topic`) from Hugging Face; no account is needed.
Topic labels are used only to score the clusterings and for one clearly marked supervised reference.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python lab.py tfidf embed:minilm embed:qwen3 embed:qwen3_instr \
  cluster supervised names transforms choose_k project novelty
```

Embedding with Qwen3-Embedding-0.6B takes hours on a CPU (the instructed run is the slowest).
Embeddings are checkpointed in `results/part_*.npz`, so an interrupted run resumes.
Results are written to `results/`. Timings depend on the machine.
