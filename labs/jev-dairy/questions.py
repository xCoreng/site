"""The questions asked to the decision model. One judgment per question."""
from typesafe_sdk import Choice, Noul, Score

VERSION = "dairy-2026-12-28"      # logged with every decision

TRIAGE = {
    "route": Choice(
        instructions="Which team must handle the event described in `note` first?",
        criteria={
            "quality": "product or raw material quality: tests, samples, contamination of a batch",
            "maintenance": "equipment, building or utilities need repair or calibration",
            "logistics": "transport, deliveries, stock levels, queues",
            "compliance": "a food-safety procedure or legal control was broken, skipped or falsified, or a public health report",
            "customer_care": "a customer or retailer request or complaint without a public health signal",
            "none": "routine record, nothing to do",
        }),
    "risk": Noul(instructions="Does `note` describe a condition that could contaminate product "
                              "or compromise a food-safety control?"),
    "sensor_doubt": Noul(instructions="Does `note` give a reason to distrust a recorded measurement "
                                      "or record, such as a faulty instrument, bad sample or manual edit?"),
    "urgency": Score(instructions="How urgent is the event in `note`?",
                     criteria=["no action needed", "plan it this week", "act in this shift", "act now"]),
}

ACTIONS = {
    "request_retest": "take a new sample or repeat a laboratory test",
    "check_calibration": "verify an instrument, probe, meter or scale",
    "open_work_order": "ask maintenance to repair equipment or building",
    "place_hold": "block the lot, load or line until quality decides",
    "query_trace": "find which lots, farms and customers are linked",
    "notify_supervisor": "tell the shift supervisor, a person must look",
    "close": "record only, nothing to do",
}

NEXT_ACTION = {
    "action": Choice(instructions="What is the best next step for the event in `note`, given `done`?",
                     criteria=ACTIONS),
}
