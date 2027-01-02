"""One fixed set of actions: failed sign-in, chat completion, save a chat, another user and the admin read it."""
from lab import *

a, ana, bruno = admin(), signin("ana@lab.test"), signin("bruno@lab.test")
call("/api/v1/auths/signin", {"email": "ana@lab.test", "password": "wrong-password"})
ask(ana, "Reply with the single word: audit")
m = {"id": "m1", "parentId": None, "childrenIds": [], "role": "user", "content": "audit test"}
chat = call("/api/v1/chats/new", {"chat": {"title": "audit", "messages": [m], "history": {"messages": {"m1": m}, "currentId": "m1"}, "models": [MODEL]}}, token=ana)[1]
call(f"/api/v1/chats/{chat['id']}", token=bruno)
call(f"/api/v1/chats/list/user/{chat['user_id']}", token=a)
call(f"/api/v1/chats/{chat['id']}", token=a)
