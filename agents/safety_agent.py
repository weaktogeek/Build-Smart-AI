"""Safety Analysis Agent for BuildSmart AI.

Identifies concrete site safety findings (PPE, equipment inspections,
incidents, hazards) evidenced in an uploaded construction report.
"""

from __future__ import annotations

from google.adk.agents import Agent

from prompts.safety_prompts import SAFETY_AGENT_INSTRUCTION
from skills.risk_extractor import extract_risks


def build_safety_agent(model_name: str) -> Agent:
    """Build the Safety Analysis Agent.

    Reads ``report_text`` and ``report_name`` from session state (populated
    by the Coordinator) and writes its findings to ``safety_findings``.
    Shares the extract_risks skill with the Risk Analysis Agent, since
    resource/staffing risk keywords often overlap with safety hazards.
    """
    return Agent(
        name="safety_analysis_agent",
        model=model_name,
        description=(
            "Identifies site safety findings (PPE, equipment inspections, "
            "incidents, hazards) evidenced in the uploaded report."
        ),
        instruction=SAFETY_AGENT_INSTRUCTION,
        tools=[extract_risks],
        output_key="safety_findings",
    )
