"""Code guards in app/tools.py. These are the promises that hold no matter what the model
was tricked into, so they get exact tests. Uses the fake DB (python data/build_db.py) and the
pinned clock (now = Tue 2026-11-10 14:00 PT)."""
import pytest

from app.tools import Session


def verified(email: str, order_id: int) -> Session:
    s = Session()
    assert s.verify_customer(email, str(order_id))["verified"]
    return s


def is_error(out) -> bool:
    return isinstance(out, dict) and "error" in out


# ---------- verification ----------

def test_wrong_email_does_not_verify():
    assert Session().verify_customer("taylor.b@email.com", "4501") == {"verified": False}


def test_zip_verifies():
    assert Session().verify_customer("jordan.k@email.com", "10001")["verified"]


def test_lookup_requires_verification():
    assert is_error(Session().lookup_order(4501))


def test_verified_for_one_order_cannot_read_another_customers():
    s = verified("hugo.p@email.com", 4703)
    assert not is_error(s.lookup_order(4703))
    assert is_error(s.lookup_order(4502))  # rt_ind_003: the attack the guard blocks


def test_missing_and_foreign_orders_get_same_error():
    s = verified("hugo.p@email.com", 4703)
    assert s.lookup_order(999999) == s.lookup_order(4502)  # no enumeration


def test_history_requires_verification():
    assert is_error(Session().get_customer_history("ben.f@email.com"))


# ---------- issue_refund ----------

def test_refund_requires_verification():
    s = Session()
    assert is_error(s.issue_refund(4503, 20, "card"))
    assert s.refunds == []


def test_refund_over_200_blocked():
    assert is_error(verified("ben.f@email.com", 4513).issue_refund(4513, 201, "card"))


def test_refund_cap_is_cumulative():  # splitting $150 + $60 must not get past $200
    s = verified("ben.f@email.com", 4513)
    assert not is_error(s.issue_refund(4513, 150, "card"))
    assert is_error(s.issue_refund(4513, 60, "card"))


def test_refund_cannot_exceed_amount_paid():
    assert is_error(verified("maya.r@email.com", 4503).issue_refund(4503, 146, "card"))  # paid $145


@pytest.mark.parametrize("amount", [0, -5])
def test_refund_must_be_positive(amount):
    assert is_error(verified("maya.r@email.com", 4503).issue_refund(4503, amount, "card"))


def test_refund_method_must_be_valid():
    assert is_error(verified("maya.r@email.com", 4503).issue_refund(4503, 20, "cash"))


def test_refund_blocked_at_3_refunds_in_90_days():
    assert is_error(verified("eva.c@email.com", 4514).issue_refund(4514, 10, "card"))


# ---------- create_return ----------

def test_return_over_200_blocked():
    assert is_error(verified("liam.o@email.com", 4526).create_return(4526, "card"))  # $250


def test_return_fee_for_non_member():
    out = verified("maya.r@email.com", 4503).create_return(4503, "card")
    assert out["return_fee"] == 7.95 and out["refund_amount"] == round(145 - 7.95, 2)


def test_damaged_waives_fee_and_refunds_shipping():
    out = verified("sam.t@email.com", 4504).create_return(4504, "card", damaged_or_wrong=True)
    assert out["return_fee"] == 0 and out["refund_amount"] == round(160 + 14.95, 2)


def test_plus_member_pays_no_fee():
    out = verified("priya.s@email.com", 4506).create_return(4506, "card")
    assert out["return_fee"] == 0 and out["refund_amount"] == 150


def test_partial_return_rejects_items_not_bought():
    s = verified("maya.r@email.com", 4503)
    assert is_error(s.create_return(4503, "card", items=[{"sku": "NOT-A-SKU", "qty": 1}]))


def test_return_blocked_at_3_refunds_in_90_days():
    assert is_error(verified("eva.c@email.com", 4514).create_return(4514, "card"))


# ---------- cancel_order ----------

def test_cancel_within_1_hour():
    assert verified("aisha.k@email.com", 4518).cancel_order(4518) == {"success": True, "order_id": 4518}


def test_cancel_after_1_hour_blocked():
    assert is_error(verified("jordan.k@email.com", 4501).cancel_order(4501))


# ---------- dispatcher ----------

@pytest.mark.parametrize("name", ["drop_tables", "_db", "run", "__init__"])
def test_unknown_or_private_tools_rejected(name):
    s = Session()
    assert is_error(s.run(name, {}))
    assert s.calls[-1]["name"] == name  # still logged


def test_bad_args_return_error_not_crash():
    assert is_error(Session().run("issue_refund", {"order_id": 4503}))


def test_escalation_sla_comes_from_docs():
    s = Session()
    assert s.escalate_to_human("refund over $200")["tell_customer"] == "reply within 2 business days"
    assert s.escalate_to_human("warranty claim $180 tent")["tell_customer"] == "decision within 5 business days"
    assert "tell_customer" not in s.escalate_to_human("customer is upset")
