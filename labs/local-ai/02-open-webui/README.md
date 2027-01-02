# Open WebUI lab (xCoreng, Run AI locally 02/12)

Open WebUI 0.14.3 and Ollama 0.40.26 in Docker, CPU only. Everything is done through the HTTP API.
All accounts, passwords and documents are synthetic and only for this lab. Do not reuse the password.

    docker compose up -d
    docker compose exec ollama ollama pull qwen3:0.6b
    docker compose exec ollama ollama pull qwen3:1.7b
    python3 lab.py all            # needs a fresh Open WebUI volume; downloads the reranker and embedding models
    python3 retention.py          # default settings: run before any override

    # second pass: privacy and audit settings
    docker compose -f docker-compose.yml -f docker-compose.privacy-audit.yml up -d webui
    TAG=hardened python3 privacy_audit.py
    docker compose exec webui cat /app/backend/data/audit.log

    docker compose up -d --force-recreate webui   # back to default settings
    sh audit_run.sh               # four audit configurations, excerpts in results/audit_*.log
    sh offline.sh                 # restart with no network and query the knowledge base

The measured run (2 January 2027, 4 vCPU, 15 GiB RAM) is in results/. Timings depend on hardware.
