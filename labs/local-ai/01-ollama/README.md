# Local AI 01: Ollama, a model is a package

Measurements behind the article at
https://xcoreng.com/blog/articles/b8fe9ca6-2e6b-4e3b-a878-12442cca110b/local-ai-ollama/

Needs Docker and Python 3 (standard library only).

```sh
docker compose up -d
docker compose exec ollama ollama pull qwen3:0.6b
docker compose exec ollama ollama pull all-minilm
python3 lab.py all
VOL=01-ollama_models ./offline.sh
```

Results are written to `results/`. `results/environment.json` was recorded by hand.
All numbers come from one CPU-only virtual machine on 1 January 2027 with Ollama 0.40.26.
