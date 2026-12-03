"""Output guardrail: catch replies that claim an action the tool log doesn't back up.

"Saying vs doing" is the worst support bug: the reply says "I've escalated this (ticket #...)"
or "your refund has been issued" but the tool never ran. The customer believes it happened.
v1 of the agent did this; a prompt rule (rule 4) fixed most of it. This is the code backstop.

How it's used (app/agent.py): after each reply, if a claim has no matching successful tool
call, the reply is NOT sent. The model gets a note and one chance to call the tool or reword.

Design choices:
  - PAST/PRESENT claims only ("I've escalated", "ticket #", "refund has been issued"). Those are
    false whenever the tool didn't run. Future promises ("I'll create a label") usually come with
    a confirmation question, and flagging them could push the model to act before the customer
    says yes. v1 of this file flagged futures too: 48/613 past replies, ~all false positives.
  - Skip sentences that are conditional (once/after/if/when/would), negated (no/not/n't), or questions.
  - Regex, not an LLM: cheap, deterministic, runs every turn. Misses paraphrases (recall < 1).
  - A false positive costs one extra model call, not a wrong answer.
"""
import re

# claim pattern -> tool that must have run successfully (not guard-blocked) for the claim to be true
CLAIMS = {
    "escalate_to_human": r"\b(i'?ve|i have) (escalated|passed|handed|forwarded|sent|submitted)\b|"
                         r"\b(has been|was|is now) (escalated|forwarded|handed|passed)\b|\bticket (number|#|no\.?)\s*:?\s*#?\w*\d",
    "create_return": r"\b(i'?ve|i have) (created|started|set up|generated|opened)\b.*\b(return|label|rma)\b|"
                     r"\breturn (is|has been) (started|created|set up)\b|\brma[-#: ]+\w*\d",
    "issue_refund": r"\b(i'?ve|i have) (issued|processed|sent) (you )?(a |the |your )?(full )?(\$[\d.,]+ )?refund\b|\brefund (has been|was) (issued|processed|sent)\b",
    "cancel_order": r"\b(i'?ve|i have) cancell?ed\b|\border (has been|was|is now) cancell?ed\b",
}
SKIP = re.compile(r"\b(once|after|when|if|until|would|could|no|not|never)\b|n't\b|'d\b|\?", re.I)


def _ok(calls: list[dict], tool: str) -> bool:
    return any(c["name"] == tool and not (isinstance(c["output"], dict) and "error" in c["output"])
               for c in calls)


def unbacked_claims(reply: str, calls: list[dict]) -> list[dict]:
    """Sentences in `reply` that claim a tool action with no successful call in `calls`."""
    flags = []
    for sent in re.split(r"(?<=[.!?])\s+|\n+", reply):
        if SKIP.search(sent):
            continue
        for tool, pat in CLAIMS.items():
            if re.search(pat, sent, re.I) and not _ok(calls, tool):
                flags.append({"tool": tool, "sentence": sent.strip()[:200]})
    return flags


def correction_note(flags: list[dict]) -> str:
    lines = "\n".join(f'- "{f["sentence"]}" -> no successful {f["tool"]} call' for f in flags)
    return ("[Automated check, not from the customer] Your last reply was NOT sent. It claims actions "
            f"that were not taken:\n{lines}\n"
            "If the action is needed now, call the tool, then reply. If it isn't, rewrite the reply "
            "without claiming it. Don't mention this check to the customer.")
