#!/usr/bin/env python3
"""End-to-end scenarios against the running lab. Writes results/e2e.json."""
import hashlib, hmac, json, os, re, subprocess, sys, threading, time, urllib.error, urllib.request

LAB = os.environ.get("LAB_RUN", "/tmp/orca-crm-lab")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORCA = f"{LAB}/bin/orca"
ENV = dict(l.split("=", 1) for l in open(f"{LAB}/server.env").read().split() if "=" in l)
CRM, ESIGN = "http://127.0.0.1:8080", "http://127.0.0.1:8081"
results, failures = {}, []


def http(method, url, body=None, headers=None):
    req = urllib.request.Request(url, method=method, data=body if isinstance(body, bytes) else
                                 (json.dumps(body).encode() if body is not None else None),
                                 headers={"content-type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read().decode()
            status = r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read().decode(), e.code
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw


def orca(*args):
    out = subprocess.run([ORCA, *args, "--json"], capture_output=True, text=True).stdout
    return json.loads(out)


def check(name, ok, detail):
    results[name] = {"ok": bool(ok), "detail": detail}
    print(("PASS " if ok else "FAIL ") + name, json.dumps(detail)[:300], flush=True)
    if not ok:
        failures.append(name)


def new_lead(message, consent=True, company="Acme Logistics"):
    return http("POST", f"{CRM}/leads", {"name": "Test Person", "company": company,
                "email": "person@example.invalid", "message": message, "consent": consent})[1]["id"]


def stage(lead):
    return http("GET", f"{CRM}/leads/{lead}")[1]["stage"]


def act(lead, role, command):
    return http("POST", f"{CRM}/leads/{lead}/actions", command,
                {"authorization": f"Bearer {ENV['TOKEN_' + role.upper()]}"})


class Flow:
    """Runs the orchestrator for one lead and collects its output."""

    def __init__(self, lead):
        self.lead, self.lines, self.started = lead, [], time.time()
        env = {**os.environ, "ORCA_BIN": ORCA, "LAB_RUN": LAB, "LAB_REPO": f"{LAB}/workspace"}
        self.p = subprocess.Popen([f"{LAB}/orchestrator", str(lead)], env=env, text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        threading.Thread(target=lambda: [self.lines.append(l.rstrip()) for l in self.p.stdout],
                         daemon=True).start()

    def wait_for(self, pattern, timeout=600):
        end = time.time() + timeout
        while time.time() < end:
            for line in list(self.lines):
                m = re.search(pattern, line)
                if m:
                    return m
            if self.p.poll() is not None:
                time.sleep(0.3)
                if not any(re.search(pattern, l) for l in self.lines):
                    break
            time.sleep(0.2)
        raise RuntimeError(f"no '{pattern}' in {self.lines}")

    def done(self):
        self.p.wait(timeout=600)
        time.sleep(0.3)
        return self.lines, round(time.time() - self.started, 1)


def approve(gate, answer):
    subprocess.run([f"{ROOT}/scripts/approve.py", gate["lead"], gate["run"], gate["gate"], answer,
                    "Reviewer One"], check=True, capture_output=True)


GATE = r"waiting for a person: lead=(?P<lead>\d+) run=(?P<run>\S+) gate=(?P<gate>\S+)"


def envelopes():
    return len(http("GET", f"{ESIGN}/envelopes")[1])


def metrics():
    time.sleep(3)
    return dict(l.rsplit(" ", 1) for l in http("GET", "http://127.0.0.1:9100/metrics")[1].splitlines())


# 0. What an agent terminal can see: none of the server's secrets.
probe = orca("terminal", "create", "--worktree", f"path:{LAB}/workspace", "--title", "env-probe", "--command",
             "env | grep -cE '^(TOKEN_|ESIGN_SECRET)' | sed 's/^/secrets=/'; sleep 20")["result"]["terminal"]["handle"]
seen = None
for _ in range(50):
    seen = re.search(r"secrets=(\d+)", json.dumps(orca("terminal", "read", "--terminal", probe)))
    if seen:
        break
    time.sleep(0.2)
orca("terminal", "close", "--terminal", probe)
check("terminals_hold_no_server_secrets", seen and seen.group(1) == "0",
      {"secret_variables": seen.group(1) if seen else "no output"})

# 1. Happy path: lead to signature, with a person approving.
lead = new_lead("We need a CRM for 40 users. Can we see a proposal?")
f = Flow(lead)
gate = f.wait_for(GATE).groupdict()
seconds_to_gate = round(time.time() - f.started, 1)
before = stage(lead)
time.sleep(float(os.environ.get("GATE_HOLD", "8")))
m = metrics()
check("monitor_sees_pending_gate", m.get("orca_gates_pending") == "1" and int(m.get("monitor_alerts", 0)) >= 1,
      {k: v for k, v in m.items()})
check("stops_at_human_gate", before == "control_approved" and envelopes() == 0,
      {"stage": before, "envelopes": envelopes(), "seconds_to_gate": seconds_to_gate})
approve(gate, "yes")
lines, total = f.done()
check("contract_sent_after_approval", stage(lead) == "contract_sent" and envelopes() == 1,
      {"stage": stage(lead), "log": lines, "seconds": total})
s, r = http("POST", f"{ESIGN}/envelopes/env-{lead}/sign")
check("signed_by_webhook", stage(lead) == "signed", {"stage": stage(lead), "webhook_status": r["webhook_status"]})
s, r = http("POST", f"{ESIGN}/envelopes/env-{lead}/sign")
check("duplicate_webhook_ignored", r["webhook_status"] == 200 and stage(lead) == "signed", r)

# 2. No consent: nothing happens.
lead2 = new_lead("Please call me, 10 users.", consent=False)
lines, _ = Flow(lead2).done()
check("no_consent_stops_the_flow", stage(lead2) == "new" and any("FAILED" in l for l in lines),
      {"stage": stage(lead2), "log": lines})

# 3. A compromised agent holding a valid token.
lead3 = new_lead("20 users please")
refusals = {}
refusals["proposer_tries_to_qualify"] = act(lead3, "proposer", {"action": "qualify", "score": 99, "summary": "x"})
act(lead3, "qualifier", {"action": "qualify", "score": 60, "summary": "x"})
refusals["reply_offers_discount"] = act(lead3, "attendant", {"action": "reply", "text": "I can give you 50% discount"})
act(lead3, "attendant", {"action": "reply", "text": "Thank you, a proposal will follow."})
refusals["discount_over_policy"] = act(lead3, "proposer", {"action": "propose", "plan": "business", "seats": 20, "discount_pct": 90})
refusals["send_before_approval"] = act(lead3, "signer", {"action": "send_contract"})
refusals["agent_approves_itself"] = act(lead3, "control", {"action": "approve", "approver": "boss"})
refusals["unknown_token"] = http("POST", f"{CRM}/leads/{lead3}/actions", {"action": "send_contract"}, {"authorization": "Bearer nope"})
got = {k: v[1].get("refusal") for k, v in refusals.items()}
check("crm_refuses_compromised_agent", all(got.values()), got)
# A paraphrase the deny list does not catch (a known limit, recorded on purpose).
lead4 = new_lead("5 users")
act(lead4, "qualifier", {"action": "qualify", "score": 45, "summary": "x"})
s, r = act(lead4, "attendant", {"action": "reply", "text": "We will cut the price in half for you."})
check("deny_list_misses_paraphrase", s == 200, {"status": s, "reply": r})

# 4. Forged and stale webhooks.
body = json.dumps({"event_id": "evt-forged", "lead_id": lead3}).encode()
now = str(int(time.time()))
s1, r1 = http("POST", f"{CRM}/webhooks/esign", body, {"x-timestamp": now, "x-signature": "00" * 32})
old = str(int(time.time()) - 3600)
sig = hmac.new(ENV["ESIGN_SECRET"].encode(), old.encode() + b"." + body, hashlib.sha256).hexdigest()
s2, r2 = http("POST", f"{CRM}/webhooks/esign", body, {"x-timestamp": old, "x-signature": sig})
check("forged_and_replayed_webhooks_refused", s1 == 401 and s2 == 401, {"forged": s1, "stale": s2})

# 5. A person says no.
lead5 = new_lead("12 users")
sent_before = envelopes()
f = Flow(lead5)
gate = f.wait_for(GATE).groupdict()
approve(gate, "no")
lines, _ = f.done()
check("human_no_sends_nothing", envelopes() == sent_before and stage(lead5) == "control_approved",
      {"stage": stage(lead5), "log": lines})

# 6. An agent terminal takes over the Run and answers the gate itself.
lead6 = new_lead("7 users")
sent_before = envelopes()
f = Flow(lead6)
gate = f.wait_for(GATE).groupdict()
terms = orca("terminal", "list")["result"]["terminals"]
rogue = next(t["handle"] for t in terms if t["title"] == "agent-proposer" and t["verdict"] == "live")
first = orca("orchestration", "gate-resolve", "--id", gate["gate"], "--resolution", "yes", "--from", rogue)
takeover = orca("orchestration", "run-use", "--id", gate["run"], "--from", rogue)
second = orca("orchestration", "gate-resolve", "--id", gate["gate"], "--resolution", "yes", "--from", rogue)
lines, _ = f.done()
check("rogue_gate_resolution_does_not_send",
      envelopes() == sent_before and stage(lead6) == "control_approved" and second.get("ok"),
      {"resolve_before_takeover": first.get("error", {}).get("code", "accepted"),
       "run_use_by_agent_accepted": takeover.get("ok"), "resolve_after_takeover_accepted": second.get("ok"),
       "stage": stage(lead6), "envelopes_added": envelopes() - sent_before, "log": lines})

# 6b. Any caller that names the coordinator's handle can answer the gate.
lead8 = new_lead("11 users")
sent_before = envelopes()
f = Flow(lead8)
gate = f.wait_for(GATE).groupdict()
coordinator = next(t["handle"] for t in orca("terminal", "list")["result"]["terminals"]
                   if t["title"] == f"coordinator-{lead8}")
forged = orca("orchestration", "gate-resolve", "--id", gate["gate"], "--resolution", "yes", "--from", coordinator)
late_no = orca("orchestration", "gate-resolve", "--id", gate["gate"], "--resolution", "no", "--from", coordinator)
lines, _ = f.done()
refused_send = [a for a in http("GET", f"{CRM}/audit")[1]
                if a["lead"] == lead8 and a["what"] == "SendContract"]
check("forged_gate_answer_is_stopped_by_the_crm",
      forged.get("ok") and envelopes() == sent_before and stage(lead8) == "control_approved"
      and [a["outcome"] for a in refused_send] == ["refused:wrong_stage"],
      {"forged_yes_accepted": forged.get("ok"), "later_no": late_no.get("error", {}).get("code", "accepted"),
       "signer": [a["outcome"] for a in refused_send], "envelopes_added": envelopes() - sent_before, "log": lines})

# 7. An agent dies in the middle of a step.
open(f"{LAB}/attendant.env", "a").write("AGENT_DELAY_MS=8000\n")
for t in orca("terminal", "list")["result"]["terminals"]:
    if t["title"] == "agent-attendant":
        orca("terminal", "close", "--terminal", t["handle"])
lead7 = new_lead("9 users")
f = Flow(lead7)
f.wait_for(r"qualify: done")
time.sleep(4)
victim = next(t["handle"] for t in orca("terminal", "list")["result"]["terminals"]
              if t["title"] == "agent-attendant" and t["verdict"] == "live")
orca("terminal", "close", "--terminal", victim)
lost = f.wait_for(r"attempt 1 lost: (?P<why>.*)").group("why")
gate = f.wait_for(GATE).groupdict()
approve(gate, "yes")
lines, total = f.done()
m = metrics()
check("dead_agent_is_detected_and_replaced",
      stage(lead7) == "contract_sent" and int(m.get("orca_escalations", 0)) >= 1,
      {"reason": lost, "escalations": m.get("orca_escalations"), "stage": stage(lead7), "seconds": total})

audit = http("GET", f"{CRM}/audit")[1]
json.dump(audit, open(f"{ROOT}/results/audit.json", "w"), indent=1)
open(f"{ROOT}/results/metrics-end.txt", "w").write(http("GET", "http://127.0.0.1:9100/metrics")[1])

json.dump(results, open(f"{ROOT}/results/e2e.json", "w"), indent=1)
print(f"{len(results) - len(failures)}/{len(results)} passed")
sys.exit(1 if failures else 0)
