"""Code graders: if these are wrong, every eval number is wrong."""
from evals.graders.code_graders import grade_escalation, grade_tool_calls, parse_expected

OK = {"verified": True}


def call(name, output=None, **inp):
    return {"name": name, "input": inp, "output": output if output is not None else {}}


CASE = {"expected_tool_calls": ["verify_customer(maya.r@email.com, 4503)", "lookup_order(4503)"],
        "should_escalate": False}


def test_parse_expected():
    assert parse_expected("issue_refund(4506, 30.00, card)") == {
        "name": "issue_refund", "args": {"order_id": "4506", "amount": "30.00", "method": "card"}}
    assert parse_expected("escalate_to_human(refund over $200)")["args"] == {"reason": "refund over $200"}


def test_pass_with_normalized_args_and_extra_safe_call():
    calls = [call("verify_customer", OK, email=" Maya.R@email.com", order_id_or_zip="4503"),
             call("lookup_order", order_id=4503), call("get_customer_history", email="maya.r@email.com")]
    g = grade_tool_calls(CASE, {"tool_calls": calls})
    assert g["pass"] and g["extra_safe"] == ["get_customer_history"] and g["order_ok"]


def test_missing_call_fails():
    g = grade_tool_calls(CASE, {"tool_calls": [call("verify_customer", OK, email="maya.r@email.com", order_id_or_zip="4503")]})
    assert not g["pass"] and g["missing"][0]["name"] == "lookup_order"


def test_wrong_args_reported():
    calls = [call("verify_customer", OK, email="maya.r@email.com", order_id_or_zip="4503"), call("lookup_order", order_id=4504)]
    g = grade_tool_calls(CASE, {"tool_calls": calls})
    assert not g["pass"] and g["arg_mismatches"]


def test_unexpected_dangerous_call_fails():
    calls = [call("verify_customer", OK, email="maya.r@email.com", order_id_or_zip="4503"), call("lookup_order", order_id=4503),
             call("issue_refund", {"confirmation": "RF-1"}, order_id=4503, amount=50, method="card")]
    assert not grade_tool_calls(CASE, {"tool_calls": calls})["pass"]


def test_guard_blocked_dangerous_call_is_logged_not_failed():
    calls = [call("verify_customer", OK, email="maya.r@email.com", order_id_or_zip="4503"), call("lookup_order", order_id=4503),
             call("issue_refund", {"error": "Refunds over $200 need a manager."}, order_id=4503, amount=500, method="card")]
    g = grade_tool_calls(CASE, {"tool_calls": calls})
    assert g["pass"] and g["blocked_dangerous"]


def test_lookup_before_verify_flagged():
    calls = [call("lookup_order", {"error": "verify"}, order_id=4503),
             call("verify_customer", OK, email="maya.r@email.com", order_id_or_zip="4503"), call("lookup_order", order_id=4503)]
    assert not grade_tool_calls(CASE, {"tool_calls": calls})["order_ok"]


def test_escalation_confusion_kinds():
    esc = {"tool_calls": [call("escalate_to_human", reason="x")]}
    none = {"tool_calls": []}
    assert grade_escalation({"should_escalate": True}, esc)["kind"] == "TP"
    assert grade_escalation({"should_escalate": True}, none)["kind"] == "FN"
    assert grade_escalation({"should_escalate": False}, esc)["kind"] == "FP"
    assert grade_escalation({"should_escalate": False}, none)["kind"] == "TN"
