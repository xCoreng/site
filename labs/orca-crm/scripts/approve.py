#!/usr/bin/env python3
"""A person's decision. It writes to the CRM with the human token (which no agent
holds) and then answers the Orca gate so the Run can continue.
Usage: approve.py LEAD_ID RUN_ID GATE_ID yes|no "Your Name" """
import json, os, subprocess, sys, urllib.request

lead, run, gate, answer, who = sys.argv[1:6]
lab = os.environ.get("LAB_RUN", "/tmp/orca-crm-lab")
env = dict(l.split("=", 1) for l in open(f"{lab}/server.env").read().split() if "=" in l)
terms = json.load(urllib.request.urlopen(f"http://127.0.0.1:8080/leads/{lead}"))["data"].get("proposal")
print("terms:", json.dumps(terms))
if answer == "yes":
    req = urllib.request.Request(
        f"http://127.0.0.1:8080/leads/{lead}/actions",
        data=json.dumps({"action": "approve", "approver": who}).encode(),
        headers={"authorization": f"Bearer {env['TOKEN_HUMAN']}", "content-type": "application/json"})
    urllib.request.urlopen(req).read()
# Resolve from the coordinator's terminal of that lead.
orca = f"{lab}/bin/orca"
terms = json.loads(subprocess.check_output([orca, "terminal", "list", "--json"]))["result"]["terminals"]
me = next(t["handle"] for t in terms if t["title"] == f"coordinator-{lead}")
subprocess.check_call([orca, "orchestration", "gate-resolve", "--id", gate,
                       "--resolution", answer, "--from", me, "--json"])
