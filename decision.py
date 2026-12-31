"""Choose troubleshooting questions using observations from the fixed drills."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def inventory_routes(measured):
    from sqlite.lab import verdict

    witness = measured["witness"]
    cards = json.loads((ROOT / "sqlite/routes.json").read_bytes())
    for name, observed in measured["copies"].items():
        outcome = verdict(witness, observed)
        yield name, outcome, cards[outcome]
    # This is an explicitly synthetic negative control, not a sixth physical copy.
    incomplete = dict(measured["copies"]["writer"])
    del incomplete["revision"]
    outcome = verdict(witness, incomplete)
    if outcome != "UNKNOWN":
        raise ValueError("Missing revision did not suspend the decision")
    yield "control (revision removed)", outcome, cards[outcome]


def archive_routes(measured):
    # A single ZIP cannot tell us about uncommitted edits. The drill records
    # the producing steps and deliberately pairs them with their controls.
    cases = {case["id"]: case for case in measured["cases"]}
    baseline = cases["broken"]
    for name, case in cases.items():
        result = case["result"]
        same_commit = case["expected_commit"] == baseline["expected_commit"]
        if case["source_test"] != "PASS":
            raise ValueError("Source check failed. Investigate that before the ZIP.")
        if result["missing"] and result["status"] == "FAIL":
            if name == "dirty" and same_commit and result == baseline["result"]:
                yield name, "edits did not change the export", "dirty"
            else:
                yield name, "required file missing", "missing"
        elif (case["target"] == "tree" and result["status"] == "FAIL"
              and result["stamp"] == "literal" and result["comment"] == "absent"):
            yield name, "revision left unexpanded", "tree"
        elif (result["status"] == "PASS" and not result["missing"]
              and result["stamp"] == result["comment"] == "match"):
            if case["worktree_attributes"] and same_commit and baseline["result"]["missing"]:
                yield name, "same revision, different membership", "override"
            elif not case["worktree_attributes"] and result["optional_absent"]:
                yield name, "only optional files absent", "optional"
            else:
                raise ValueError("No matching positive control for " + name)
        else:
            raise ValueError("Unrecognized archive evidence for " + name)


def browser_routes(measured):
    """Ask questions only when the new observed cells support each contrast."""
    cases = {case["id"]: case for case in measured["cases"]}
    def get(case, key):
        return cases[case][key]
    def booked(case, day):
        return (get(case, "click") == "delivered" and
                get(case, "result") == "Booked " + day)
    if (booked("wed-desktop", "Wed") and get("thu-desktop", "kind") == "intercepted"
            and get("thu-desktop", "noticeOwnsHit") is True):
        yield "wed vs thu", "date changes target column", "weekday"
    if (get("thu-desktop", "click") == "timed-out" and booked("thu-dismissed", "Thu")
            and booked("wed-desktop", "Wed") and booked("wed-dismissed", "Wed")):
        yield "before/after dismissal", "same slot regains input", "dismiss"
    if (get("thu-narrow", "panel") and booked("thu-narrow", "Thu")
            and get("thu-desktop", "kind") == "intercepted" and booked("thu-dismissed", "Thu")
            and booked("thu-narrow-dismissed", "Thu")):
        yield "narrow vs desktop", "visible notice changes position", "narrow"
    if all(get(c, "click") == "timed-out" and get(c, "result") == "Not booked"
           and get(c, "kind") == k for c, k in [("locked", "disabled"), ("missing", "absent"),
                                                  ("thu-desktop", "intercepted")]):
        yield "three timeouts", "absent, disabled and intercepted are different", "controls"
    passed = [c for c in cases.values() if c["click"] == "delivered"]
    if len(passed) == 7 and all(c["relation"] == "descendant" for c in passed):
        yield "all seven successful clicks", "child of button is not a foreign blocker", "descendant"


def consult(name, measured, questions):
    routes = {"sqlite": inventory_routes, "git": archive_routes, "browser": browser_routes}
    selected = {}
    for case, reason, card in routes[name](measured):
        print(f"  {case} -> {reason} -> {name}/cards/{card}.md")
        selected[card] = questions[card]
    if selected.keys() != questions.keys():
        raise ValueError("The experiment did not exercise every explanation")
    return selected
