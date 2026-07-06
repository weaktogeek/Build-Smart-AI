"""Cost Analysis Agent for BuildSmart AI.

Identifies concrete cost impacts (budget overruns, unexpected expenses)
evidenced in an uploaded construction report.
"""

from __future__ import annotations

from google.adk.agents import Agent

from prompts.cost_prompts import COST_AGENT_INSTRUCTION
from skills.cost_skill import analyze_cost


def build_cost_agent(model_name: str) -> Agent:
    """Build the Cost Analysis Agent.

    Reads ``report_text`` and ``report_name`` from session state (populated
    by the Coordinator) and writes its findings to ``cost_analysis``.
    """
    return Agent(
        name="cost_analysis_agent",
        model=model_name,
        description=(
            "Identifies cost impacts (budget overruns, unexpected expenses, "
            "invoice/payment issues) evidenced in the uploaded report."
        ),
        instruction=COST_AGENT_INSTRUCTION,
        tools=[analyze_cost],
        output_key="cost_analysis",
    )
