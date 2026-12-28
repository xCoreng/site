"""Hard limits. Numbers with a legal or food-safety limit are decided here, never by a model.

Fails closed: a missing or unreadable mandatory reading is a breach. This is an illustrative
subset (reception limits from Brazil's IN 76/2018, 72 C / 15 s HTST, a plant cold-store limit).
A real plant encodes every test of its approved food-safety plan.
"""
import math

REQUIRED = {"reception": ("temp_c", "acidity", "freezing_c", "antibiotic"),
            "pasteurizer": ("temp_c", "hold_s", "fdd_mode"),
            "cold_store": ("temp_c",)}


KINDS = ("reception", "pasteurizer", "cold_store", "cip", "lab", "maintenance", "complaint")


def valid(name: str, value) -> bool:
    if name in ("antibiotic", "fdd_mode"):
        return isinstance(value, str)
    return isinstance(value, (int, float)) and math.isfinite(value)


def check(kind: str, r: dict | None) -> list[str]:
    if kind not in KINDS:                       # a typo must not switch the rules off
        return [f"HOLD unknown event kind: {kind}"]
    r = r if isinstance(r, dict) else {}       # "n/a" or a list is no reading
    missing = [n for n in REQUIRED.get(kind, ()) if not valid(n, r.get(n))]
    bad = [f"HOLD missing or invalid reading: {n}" for n in missing]
    ok = {k: v for k, v in r.items() if k not in missing}
    if kind == "reception":
        if ok.get("antibiotic", "negative") != "negative":
            bad.append("REJECT antibiotic test is not negative")
        if ok.get("temp_c", 0) > 9.0:
            bad.append("REJECT reception temperature above 9 C")
        elif ok.get("temp_c", 0) > 7.0:
            bad.append("HOLD reception temperature above 7 C (law admits up to 9 C by exception)")
        if not 0.14 <= ok.get("acidity", 0.16) <= 0.18:
            bad.append("HOLD titratable acidity outside 0.14 to 0.18 g lactic acid/100 mL")
        if not -0.536 <= ok.get("freezing_c", -0.524) <= -0.512:
            bad.append("HOLD freezing point outside -0.512 to -0.536 C")
    if kind == "pasteurizer":
        if ok.get("temp_c", 72.0) < 72.0 or ok.get("hold_s", 15.0) < 15.0:
            bad.append("HOLD product processed below 72 C for 15 s")
        if ok.get("fdd_mode", "auto") != "auto":
            bad.append("HOLD flow diversion device was not in automatic mode")
    if kind == "cold_store" and ok.get("temp_c", 0) > 5.0:
        bad.append("HOLD cold store above 5 C")
    return bad
