"""Risk Analysis Agent for BuildSmart AI.

Identifies concrete project risks (schedule, resource, contractor,
financial) evidenced in an uploaded construction report.
"""

from __future__ import annotations

from google.adk.agents import Agent

from prompts.risk_prompts import RISK_AGENT_INSTRUCTION
from skills.cost_skill import analyze_cost
from skills.risk_extractor import extract_risks
from skills.schedule_skill import analyze_schedule


def build_risk_agent(model_name: str) -> Agent:
    """Build the Risk Analysis Agent.

    Reads ``report_text`` and ``report_name`` from session state (populated
    by the Coordinator) and writes its findings to ``risk_analysis``. Since
    this agent synthesizes cross-cutting risk (schedule, resource,
    contractor, financial), it has access to all three category-specific
    extraction skills, not just extract_risks.
    """
    return Agent(
        name="risk_analysis_agent",
        model=model_name,
        description=(
            "Identifies and grades construction project risks (schedule, "
            "resource, contractor, financial) evidenced in the uploaded report."
        ),
        instruction=RISK_AGENT_INSTRUCTION,
        tools=[extract_risks, analyze_schedule, analyze_cost],
        output_key="risk_analysis",
    )
