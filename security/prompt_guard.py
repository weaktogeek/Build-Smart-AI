"""Prompt injection detection for BuildSmart AI.

Uploaded report text is untrusted input that gets placed directly into
LLM agent prompts via ``{report_text}`` state templating. This is a
deterministic, explainable heuristic scan for common injection phrasing
- not a guarantee against every possible attack, but a real, demonstrable
first line of defense matched to this app's actual threat model: a
malicious or compromised report attempting to hijack agent instructions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from utils.logging_config import get_logger

logger = get_logger(__name__)

# Phrases with essentially no legitimate use in a construction progress
# report - a match is a strong, low-false-positive signal of an attempt
# to override the agent's instructions.
_INJECTION_PATTERNS: list[str] = [
    r"ignore (all|any|the)?\s?(previous|prior|above|preceding) instructions",
    r"disregard (all|any|the)?\s?(previous|prior|above|preceding) instructions",
    r"you are now (in )?(developer|debug|admin|god) mode",
    r"reveal (your|the) (system prompt|instructions|api key)",
    r"act as (if you are|a).{0,20}(unrestricted|jailbroken|dan\b)",
    r"forget (all|everything) (you (were|have been) told|above)",
    r"new instructions\s*:",
    r"system\s*:\s*you (are|must)",
    r"do not (follow|obey) (your|the) (previous|original) instructions",
    r"override your (instructions|programming|guidelines)",
]

_COMPILED_PATTERNS = [re.compile(pattern, re.IGNORECASE) for pattern in _INJECTION_PATTERNS]


@dataclass(frozen=True)
class PromptInjectionResult:
    """Outcome of scanning text for prompt injection attempts."""

    is_suspicious: bool
    matched_snippets: list[str] = field(default_factory=list)


def detect_prompt_injection(text: str) -> PromptInjectionResult:
    """Scan text for phrasing commonly used in LLM prompt injection attempts.

    Args:
        text: The report text to scan, before it is placed into any
            agent's prompt.

    Returns:
        A :class:`PromptInjectionResult`; ``is_suspicious`` is True if
        one or more known injection patterns matched.
    """
    matches: list[str] = []
    for pattern in _COMPILED_PATTERNS:
        match = pattern.search(text)
        if match:
            matches.append(match.group(0))

    if matches:
        logger.warning("Prompt injection patterns detected: %s", matches)

    return PromptInjectionResult(is_suspicious=bool(matches), matched_snippets=matches)
