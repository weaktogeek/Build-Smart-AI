"""Cost-impact extraction skill, reusable across BuildSmart AI agents."""

from __future__ import annotations

import re

COST_KEYWORDS = [
    "overrun",
    "over budget",
    "budget overrun",
    "unexpected expense",
    "cost increase",
    "additional cost",
    "expedited freight",
]

_PERCENTAGE_RE = re.compile(r"\b\d{1,3}(?:\.\d+)?\s?%")
_CURRENCY_RE = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def analyze_cost(text: str) -> dict[str, object]:
    """Extract cost-impact signals from report text.

    Args:
        text: The report text to scan.

    Returns:
        A dict with:
            - ``cost_mentions``: count of sentences containing cost-impact keywords.
            - ``percentages_found``: list of percentage figures found (e.g. "9%").
            - ``amounts_found``: list of currency amounts found (e.g. "$64,000").
            - ``flagged_sentences``: sentences that mention a cost impact.
    """
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]
    flagged = [s for s in sentences if any(keyword in s.lower() for keyword in COST_KEYWORDS)]

    return {
        "cost_mentions": len(flagged),
        "percentages_found": _PERCENTAGE_RE.findall(text),
        "amounts_found": _CURRENCY_RE.findall(text),
        "flagged_sentences": flagged,
    }
