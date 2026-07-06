"""Report Generation Agent for BuildSmart AI.

Synthesizes the four specialist agents' findings into an executive
summary, prioritized recommendations, and an overall project health
rating.
"""

from __future__ import annotations

from typing import Literal

from google.adk.agents import Agent
from pydantic import BaseModel, Field

from prompts.report_prompts import REPORT_AGENT_INSTRUCTION
from skills.summarizer import summarize_document


class ReportSynthesis(BaseModel):
    """Structured output the Report Agent must return."""

    executive_summary: str = Field(
        description="3-5 sentence executive summary of overall project health."
    )
    recommendations: str = Field(
        description="Markdown bullet list of prioritized, actionable recommendations."
    )
    overall_project_health: Literal["On Track", "At Risk", "Critical"]


def build_report_agent(model_name: str) -> Agent:
    """Build the Report Generation Agent.

    Reads ``report_text`` plus the four specialist output keys
    (``risk_analysis``, ``safety_findings``, ``schedule_analysis``,
    ``cost_analysis``) from session state and writes its synthesis to
    ``report_synthesis`` as a dict matching :class:`ReportSynthesis`.
    """
    return Agent(
        name="report_generation_agent",
        model=model_name,
        description=(
            "Synthesizes specialist agent findings into an executive summary, "
            "recommendations, and an overall project health rating."
        ),
        instruction=REPORT_AGENT_INSTRUCTION,
        tools=[summarize_document],
        output_schema=ReportSynthesis,
        output_key="report_synthesis",
    )
