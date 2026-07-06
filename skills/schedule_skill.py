"""Schedule-impact extraction skill, reusable across BuildSmart AI agents."""

from __future__ import annotations

import re

DELAY_KEYWORDS = ["delay", "delayed", "behind schedule", "overdue", "postponed", "pushed back", "slip"]

_NUMBER_WORDS = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
_DURATION_RE = re.compile(
    rf"\b(\d+|{_NUMBER_WORDS})\s+(day|days|week|weeks|month|months)\b",
    re.IGNORECASE,
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def analyze_schedule(text: str) -> dict[str, object]:
    """Extract schedule-impact signals from report text.

    Args:
        text: The report text to scan.

    Returns:
        A dict with:
            - ``delay_mentions``: count of sentences containing delay keywords.
            - ``durations_found``: list of matched duration phrases (e.g. "two days").
            - ``flagged_sentences``: sentences that mention a schedule delay.
    """
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]
    flagged = [s for s in sentences if any(keyword in s.lower() for keyword in DELAY_KEYWORDS)]
    durations = [f"{match.group(1)} {match.group(2)}" for match in _DURATION_RE.finditer(text)]

    return {
        "delay_mentions": len(flagged),
        "durations_found": durations,
        "flagged_sentences": flagged,
    }
