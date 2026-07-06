"""Markdown report formatting skill, reusable across BuildSmart AI agents.

Kept as a single, deterministic formatting function so every part of the
system that renders a final report does so identically, rather than
each caller re-implementing its own Markdown assembly.
"""

from __future__ import annotations


def generate_markdown_report(
    *,
    report_name: str,
    executive_summary: str,
    risks: str,
    safety_findings: str,
    schedule_analysis: str,
    cost_analysis: str,
    recommendations: str,
    overall_health: str,
    generated_at: str,
) -> str:
    """Assemble the final BuildSmart AI Markdown report from its sections.

    Deliberately takes ``generated_at`` as a plain string parameter rather
    than calling a clock internally, so this stays a pure, deterministic
    function - the caller (CoordinatorAgent) is responsible for stamping
    the actual current time.

    Args:
        report_name: Original filename of the analyzed report.
        executive_summary: Synthesized executive summary text.
        risks: Markdown bullet list of risk findings.
        safety_findings: Markdown bullet list of safety findings.
        schedule_analysis: Markdown bullet list of schedule findings.
        cost_analysis: Markdown bullet list of cost findings.
        recommendations: Markdown bullet list of recommendations.
        overall_health: One of "On Track", "At Risk", "Critical", or "Unknown".
        generated_at: Human-readable generation timestamp, e.g.
            "2026-07-06 18:04:00".

    Returns:
        The full Markdown report as a single string.
    """
    return (
        f"# BuildSmart AI Report - {report_name}\n\n"
        f"*Generated {generated_at} by BuildSmart AI - Multi-Agent Construction "
        "Project Intelligence Assistant*\n\n"
        f"## Executive Summary\n{executive_summary}\n\n"
        f"## Risks\n{risks}\n\n"
        f"## Safety Findings\n{safety_findings}\n\n"
        f"## Schedule Analysis\n{schedule_analysis}\n\n"
        f"## Cost Analysis\n{cost_analysis}\n\n"
        f"## Recommendations\n{recommendations}\n\n"
        f"## Overall Project Health\n{overall_health}\n"
    )
