"""Schedule Analysis Agent for BuildSmart AI.

Identifies concrete schedule impacts (delays, causes, overdue milestones)
evidenced in an uploaded construction report.
"""

from __future__ import annotations

from google.adk.agents import Agent

from prompts.schedule_prompts import SCHEDULE_AGENT_INSTRUCTION
from skills.schedule_skill import analyze_schedule


def build_schedule_agent(model_name: str) -> Agent:
    """Build the Schedule Analysis Agent.

    Reads ``report_text`` and ``report_name`` from session state (populated
    by the Coordinator) and writes its findings to ``schedule_analysis``.
    """
    return Agent(
        name="schedule_analysis_agent",
        model=model_name,
        description=(
            "Identifies schedule impacts (delays, causes of delay, overdue "
            "milestones) evidenced in the uploaded report."
        ),
        instruction=SCHEDULE_AGENT_INSTRUCTION,
        tools=[analyze_schedule],
        output_key="schedule_analysis",
    )
