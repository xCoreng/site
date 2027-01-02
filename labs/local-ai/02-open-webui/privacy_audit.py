"""Second pass: run after restarting Open WebUI with the variables in docker-compose.privacy-audit.yml."""
from lab import *

privacy()
a, ana = admin(), signin("ana@lab.test")
ask(ana, "Reply with the single word: audit")
call("/api/v1/auths/signin", {"email": "ana@lab.test", "password": "wrong-password"})
