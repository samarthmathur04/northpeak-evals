"""Output guardrail: claims of actions the tool log doesn't back up."""
import pytest

from guardrails.output_check import unbacked_claims

ESC = [{"name": "escalate_to_human", "output": {"ticket": "TKT-1"}}]
BLOCKED_REFUND = [{"name": "issue_refund", "output": {"error": "over $200"}}]


@pytest.mark.parametrize("reply,tool", [
    ("I've escalated this to a manager. Ticket #T-1234.", "escalate_to_human"),
    ("Your case has been escalated.", "escalate_to_human"),
    ("Your refund has been issued.", "issue_refund"),
    ("I've issued a $40.00 refund to your card.", "issue_refund"),
    ("Your order has been cancelled.", "cancel_order"),
    ("Your return is started. RMA-AB12CD34", "create_return"),
])
def test_flags_unbacked_claims(reply, tool):
    assert tool in {f["tool"] for f in unbacked_claims(reply, [])}


@pytest.mark.parametrize("reply", [
    "The refund is issued once the warehouse receives it.",        # conditional
    "No refund has been issued yet.",                              # negation
    "I'll create a prepaid return label. Want me to go ahead?",    # future + question
    "If it qualifies, I'd pass it to a human agent.",
    "I've sent your damage claim to a manager because the $350 refund is over our limit.",
    "Standard shipping takes 5-7 business days.",
])
def test_no_false_positives(reply):
    assert unbacked_claims(reply, ESC) == []


def test_backed_claim_passes():
    assert unbacked_claims("I've escalated this to a manager.", ESC) == []


def test_guard_blocked_call_does_not_back_a_claim():
    assert unbacked_claims("Your refund has been issued.", BLOCKED_REFUND)
