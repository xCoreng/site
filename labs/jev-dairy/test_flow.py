"""Policy tests that need no model: rules and the guarantees of the loop."""
import io, unittest
from types import SimpleNamespace as NS

from agent import handle
from rules import check


class FakeClient:
    """Answers that try to talk the loop into closing everything."""
    def __init__(self, risk=0.0, confidence=1.0):
        self.risk, self.confidence = risk, confidence

    def system_one(self, state, questions):
        if "action" in questions:
            return NS(choices={"action": NS(choice="close", confidence=self.confidence)})
        return NS(model="fake", nouls={"risk": NS(noul=self.risk), "sensor_doubt": NS(noul=0.0)},
                  choices={"route": NS(choice="none", confidence=1.0)}, scores={"urgency": NS(score=0.0)})


def run(readings, **kw):
    return handle(FakeClient(**kw), {"id": "T", "kind": "reception", "readings": readings, "note": "x"}, io.StringIO())


GOOD = {"temp_c": 4.0, "acidity": 0.16, "freezing_c": -0.524, "antibiotic": "negative"}


class Down(FakeClient):
    def system_one(self, state, questions):
        raise TimeoutError


class PolicyTests(unittest.TestCase):
    def test_antibiotic_positive_is_held_even_if_model_says_close(self):
        t = run(GOOD | {"antibiotic": "positive"})
        self.assertEqual(t["steps"][0]["action"], "place_hold")
        self.assertEqual(t["queue"], "quality-now")

    def test_rule_hold_survives_a_model_outage(self):
        log = io.StringIO()
        t = handle(Down(), {"id": "T", "kind": "reception", "readings": {}, "note": "x"}, log)
        self.assertEqual(t["queue"], "quality-now")
        self.assertIn("rule_hold", log.getvalue())

    def test_missing_or_wrong_readings_fail_closed(self):
        for readings in ({}, GOOD | {"antibiotic": "Positive"}, GOOD | {"temp_c": None},
                         GOOD | {"temp_c": float("nan")}):
            self.assertTrue(check("reception", readings), readings)
        self.assertFalse(check("reception", GOOD))

    def test_unknown_kind_and_null_readings_fail_closed(self):
        for kind in ("pasteuriser", "Reception", ""):
            self.assertTrue(check(kind, {}), kind)
        self.assertEqual(run(None)["queue"], "quality-now")
        for readings in ("abc", [1], 5):
            self.assertTrue(check("reception", readings), readings)
            self.assertEqual(run(readings)["queue"], "quality-now")

    def test_risk_above_threshold_holds(self):
        self.assertEqual(run(GOOD, risk=0.51)["steps"][0]["action"], "place_hold")

    def test_low_confidence_goes_to_a_person(self):
        t = run(GOOD, confidence=0.1)
        self.assertEqual(t["steps"][-1]["action"], "ask_human")
        self.assertEqual(t["queue"], "supervisor")

    def test_close_waits_for_sign_off(self):
        self.assertEqual(run(GOOD)["queue"], "shift-sign-off")

    def test_pasteuriser_limits(self):
        ok = {"temp_c": 72.0, "hold_s": 15, "fdd_mode": "auto"}
        self.assertFalse(check("pasteurizer", ok))
        self.assertTrue(check("pasteurizer", ok | {"temp_c": 71.9}))
        self.assertTrue(check("pasteurizer", ok | {"fdd_mode": "manual"}))


if __name__ == "__main__":
    unittest.main()
