"""Does adding healthy sensor readings to the state change the judgement of the note?"""
import json, sys
from typesafe_sdk import TypeSafeClient
from questions import TRIAGE

events = [json.loads(l) for l in open("data/events.jsonl")]
healthy = {"temp_c": 4.1, "acidity": 0.16, "antibiotic": "negative", "freezing_c": -0.524}
rows = []
with TypeSafeClient(compression=False, timeout=600) as client:
    for e in events:
        state = {"kind": e["kind"], "readings": healthy, "note": e["note"]}
        a = client.system_one(state=state, questions={k: TRIAGE[k] for k in ("risk", "sensor_doubt")})
        rows.append({"id": e["id"], "risk": a.nouls["risk"].noul, "sensor_doubt": a.nouls["sensor_doubt"].noul,
                     "gold": e["gold"]})
out = {}
for k in ("risk", "sensor_doubt"):
    pos = [r for r in rows if r["gold"][k]]
    neg = [r for r in rows if not r["gold"][k]]
    out[k] = {"acc": sum((r[k] >= .5) == bool(r["gold"][k]) for r in rows) / len(rows),
              "missed": sum(r[k] < .5 for r in pos), "positives": len(pos),
              "false_alarms": sum(r[k] >= .5 for r in neg)}
json.dump({"summary": out, "events": rows}, open(f"results/{sys.argv[1]}.with_readings.json", "w"), indent=1)
print(json.dumps(out))
