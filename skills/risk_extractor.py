"""Risk extraction skill, reusable across BuildSmart AI agents.

A fast, deterministic keyword pre-scan intended to ground an LLM agent's
risk analysis in concrete textual evidence - it flags candidate
sentences by category, but leaves severity judgement and final wording
to the calling agent.
"""

from __future__ import annotations

import re

RISK_CATEGORIES: dict[str, list[str]] = {
    "schedule": ["delay", "delayed", "behind schedule", "overdue", "postponed", "pushed back"],
    "resource": ["shortage", "unavailable", "out of stock", "supply", "insufficient"],
    "contractor": ["subcontractor", "contractor shortage", "staffing", "crew shortage", "cannot staff"],
    "financial": ["overrun", "over budget", "cost increase", "unexpected expense", "additional cost"],
}

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def extract_risks(text: str) -> list[dict[str, str]]:
    """Scan report text for sentences matching known risk-category keywords.

    Args:
        text: The report text to scan.

    Returns:
        A list of ``{"category": str, "keyword": str, "sentence": str}``
        dicts, one per matched (category, sentence) pair. A sentence
        matching multiple categories or keywords produces multiple
        entries.
    """
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]
    findings: list[dict[str, str]] = []

    for sentence in sentences:
        lowered = sentence.lower()
        for category, keywords in RISK_CATEGORIES.items():
            for keyword in keywords:
                if keyword in lowered:
                    findings.append({"category": category, "keyword": keyword, "sentence": sentence})

    return findings
