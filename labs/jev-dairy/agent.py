"""Event -> hard rules -> decision model -> bounded agent loop -> human queue -> audit log."""
import json, time, uuid
from datetime import datetime, timezone

from typesafe_sdk import TypeSafeClient

from questions import ACTIONS, NEXT_ACTION, TRIAGE, VERSION
from rules import check

RISK_HOLD = 0.50        # risk OR sensor doubt at or above this: hold first, ask later (untuned)
MIN_CONFIDENCE = 0.40   # below: stop and ask a person (untuned)
MAX_STEPS = 3


def tool(name: str, event: dict) -> str:
    """Simulated plant systems. Replace with LIMS, CMMS, ERP and MES adapters."""
    return {
        "request_retest": "retest ordered in LIMS",
        "check_calibration": "calibration check created in CMMS",
        "open_work_order": "work order opened in CMMS",
        "place_hold": "lot status set to HOLD in ERP",
        "query_trace": "traceability report attached: linked lots and customers listed",
        "notify_supervisor": "supervisor notified",
        "close": "closure proposed, waits for end-of-shift sign-off",
    }[name]


def write(log, record: dict) -> None:
    log.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds")} | record) + "\n")
    log.flush()


def handle(client: TypeSafeClient, event: dict, log) -> dict:
    readings = event.get("readings") or {}
    note = event.get("note", "")
    breaches = check(event["kind"], readings)
    trace = {"run": uuid.uuid4().hex[:8], "event": event["id"], "kind": event["kind"], "note": note,
             "readings": readings, "breaches": breaches, "questions": VERSION,
             "thresholds": {"hold": RISK_HOLD, "confidence": MIN_CONFIDENCE}, "steps": []}
    done: list[str] = []

    def act(name: str, by: str, **extra) -> None:
        done.append(name)
        trace["steps"].append({"action": name, "by": by, "result": tool(name, event)} | extra)

    # 1. Rules act and are logged before any network call, so an outage cannot lose a breach.
    if breaches:
        act("place_hold", "rule")
        write(log, trace | {"stage": "rule_hold"})

    # 2. Only the free text goes to the model. Readings belong to rules.py.
    state = {"kind": event["kind"], "note": note}
    t0 = time.perf_counter()
    try:
        first = client.system_one(state=state, questions=TRIAGE)
        risk, doubt = first.nouls["risk"].noul, first.nouls["sensor_doubt"].noul
        route = first.choices["route"]
        trace.update(model=first.model, route=route.choice, route_confidence=round(route.confidence, 3),
                     risk=round(risk, 3), sensor_doubt=round(doubt, 3),
                     urgency=round(first.scores["urgency"].score, 2))
        if max(risk, doubt) >= RISK_HOLD and "place_hold" not in done:
            act("place_hold", "policy")        # reversible, but not free: quality must lift it

        for _ in range(MAX_STEPS):
            # A held lot cannot be closed by the loop.
            options = {k: v for k, v in ACTIONS.items()
                       if k not in done and not (k == "close" and "place_hold" in done)}
            question = NEXT_ACTION["action"].model_copy(update={"criteria": options})
            answer = client.system_one(state=state | {"done": done},
                                       questions={"action": question}).choices["action"]
            if answer.confidence < MIN_CONFIDENCE:
                trace["steps"].append({"action": "ask_human", "by": "low confidence",
                                       "suggestion": answer.choice, "confidence": round(answer.confidence, 3)})
                break
            act(answer.choice, "model", confidence=round(answer.confidence, 3))
            if answer.choice in ("close", "notify_supervisor"):
                break
    except Exception as error:      # timeout, 429, outage, bad response: a person takes over
        trace["steps"].append({"action": "ask_human", "by": "model call failed", "error": type(error).__name__})

    # 3. Every event ends in a person's queue. The loop never releases, rejects, dumps or diverts.
    last = trace["steps"][-1]["action"] if trace["steps"] else "ask_human"
    trace["queue"] = ("quality-now" if "place_hold" in done else
                      "shift-sign-off" if last == "close" else "supervisor")
    trace["ms"] = round((time.perf_counter() - t0) * 1000)
    write(log, trace | {"stage": "final"})
    return trace
