"""With default settings, can an ordinary user erase their own record?"""
from lab import *

a, ana = admin(), signin("ana@lab.test")
m = {"id": "m1", "parentId": None, "childrenIds": [], "role": "user", "content": "order note to keep"}
chat = call("/api/v1/chats/new", {"chat": {"title": "retention", "messages": [m], "history": {"messages": {"m1": m}, "currentId": "m1"}, "models": [MODEL]}}, token=ana)[1]
cid = chat["id"]
m2 = dict(m, content="rewritten by the user")
code, _ = call(f"/api/v1/chats/{cid}", {"chat": {"messages": [m2], "history": {"messages": {"m1": m2}, "currentId": "m1"}}}, token=ana)
out = {"user_edits_message_http": code, "admin_sees_original_after_edit": "order note to keep" in json.dumps(call(f"/api/v1/chats/{cid}", token=a)[1])}
out["user_deletes_chat_http"] = call(f"/api/v1/chats/{cid}", token=ana, method="DELETE")[0]
code, _ = call(f"/api/v1/chats/{cid}", token=a)
out["admin_reads_after_delete_http"] = code
save("retention", out)
