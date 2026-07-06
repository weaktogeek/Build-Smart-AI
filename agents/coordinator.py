"""Coordinator Agent for BuildSmart AI.

Phase 3: real Google ADK multi-agent orchestration. ``build_coordinator_agent``
returns the actual ADK "coordinator_agent": a ``SequentialAgent`` whose first
stage fans out to the four specialist agents concurrently (``ParallelAgent``)
and whose second stage runs the Report Agent, which reads their combined
findings back out of session state.

``CoordinatorAgent`` is the thin Python entry point the Streamlit UI calls -
it owns the ADK ``Runner``/session lifecycle and maps the final session state
into the ``AnalysisResult`` contract the UI already depends on (unchanged
since Phase 2).
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from google.adk.agents import SequentialAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.cost_agent import build_cost_agent
from agents.report_agent import build_report_agent
from agents.risk_agent import build_risk_agent
from agents.safety_agent import build_safety_agent
from agents.schedule_agent import build_schedule_agent
from config.settings import get_settings
from skills.report_formatter import generate_markdown_report
from utils.logging_config import get_logger

logger = get_logger(__name__)

ProgressCallback = Callable[[str], None]

_APP_NAME = "buildsmart_ai"

# Maps ADK agent name -> human-readable progress message, in the order they
# appear in the user workflow spec. Only leaf (LLM-calling) agents produce
# events; the Sequential/Parallel containers are orchestration-only.
_STAGE_LABELS: dict[str, str] = {
    "risk_analysis_agent": "Risk Agent analyzing report",
    "safety_analysis_agent": "Safety Agent analyzing report",
    "schedule_analysis_agent": "Schedule Agent analyzing report",
    "cost_analysis_agent": "Cost Agent analyzing report",
    "report_generation_agent": "Report Agent generating final report",
}


@dataclass
class AnalysisResult:
    """Consolidated output of a full multi-agent analysis run."""

    report_name: str
    executive_summary: str
    risks: str
    safety_findings: str
    schedule_analysis: str
    cost_analysis: str
    recommendations: str
    overall_health: str
    markdown_report: str
    generated_at: str


def build_coordinator_agent(model_name: str) -> SequentialAgent:
    """Build the ADK Coordinator Agent.

    Returns a ``SequentialAgent`` named ``coordinator_agent`` that:

    1. Runs the Risk, Safety, Schedule, and Cost Analysis Agents one after
       another (each writes to its own session state key).
    2. Runs the Report Generation Agent, which reads all four specialist
       outputs plus the original report text and synthesizes the final
       executive summary, recommendations, and health rating.

    Note: the specialist agents run sequentially rather than via
    ``ParallelAgent`` deliberately - four simultaneous Gemini calls
    routinely tripped free-tier per-minute/concurrency limits (429/503
    errors), even though each individual call succeeds fine on its own.

    Note: the installed ADK version flags ``SequentialAgent`` as deprecated
    in favor of the new graph-based ``google.adk.workflow.Workflow`` API. It
    is still fully functional and remains the pattern taught in ADK's own
    multi-agent documentation and courses, so this project uses it
    deliberately rather than adopting the newer, less-documented graph API
    this early in its lifecycle.
    """
    return SequentialAgent(
        name="coordinator_agent",
        description=(
            "Coordinator Agent: delegates report analysis to specialist agents, "
            "collects their findings, and hands them to the Report Agent."
        ),
        sub_agents=[
            build_risk_agent(model_name),
            build_safety_agent(model_name),
            build_schedule_agent(model_name),
            build_cost_agent(model_name),
            build_report_agent(model_name),
        ],
    )


class CoordinatorAgent:
    """Entry point the UI calls to run the full multi-agent analysis pipeline."""

    def __init__(self, model_name: str | None = None) -> None:
        settings = get_settings()
        self._model_name = model_name or settings.model_name
        self._session_service = InMemorySessionService()

    def run(
        self,
        *,
        report_text: str,
        report_name: str,
        on_progress: ProgressCallback | None = None,
    ) -> AnalysisResult:
        """Run the full analysis workflow over ``report_text`` (blocking)."""
        return asyncio.run(
            self._run_async(report_text=report_text, report_name=report_name, on_progress=on_progress)
        )

    async def _run_async(
        self,
        *,
        report_text: str,
        report_name: str,
        on_progress: ProgressCallback | None,
    ) -> AnalysisResult:
        user_id = "buildsmart_user"
        session_id = str(uuid.uuid4())

        logger.info("Coordinator starting analysis of '%s' (%d chars)", report_name, len(report_text))

        agent = build_coordinator_agent(self._model_name)
        runner = Runner(agent=agent, app_name=_APP_NAME, session_service=self._session_service)

        await self._session_service.create_session(
            app_name=_APP_NAME,
            user_id=user_id,
            session_id=session_id,
            state={"report_text": report_text, "report_name": report_name},
        )

        if on_progress:
            on_progress("Coordinator Agent received the report")
            on_progress("Coordinator delegating work to specialist agents")

        message = types.Content(
            role="user",
            parts=[types.Part(text=f"Analyze the uploaded construction project report '{report_name}'.")],
        )

        seen_agents: set[str] = set()
        async for event in runner.run_async(user_id=user_id, session_id=session_id, new_message=message):
            author = event.author
            if author in _STAGE_LABELS and author not in seen_agents:
                seen_agents.add(author)
                logger.info("Agent '%s' produced output for '%s'", author, report_name)
                if on_progress:
                    on_progress(_STAGE_LABELS[author])

        if on_progress:
            on_progress("Coordinator collecting agent outputs")

        session = await self._session_service.get_session(
            app_name=_APP_NAME, user_id=user_id, session_id=session_id
        )
        if session is None:
            raise RuntimeError(f"Session '{session_id}' was not found after the run completed.")

        logger.info("Coordinator finished analysis of '%s'", report_name)
        generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return self._build_result(state=session.state, report_name=report_name, generated_at=generated_at)

    @staticmethod
    def _build_result(*, state: dict[str, Any], report_name: str, generated_at: str) -> AnalysisResult:
        risks = state.get("risk_analysis") or "_Risk analysis unavailable._"
        safety_findings = state.get("safety_findings") or "_Safety findings unavailable._"
        schedule_analysis = state.get("schedule_analysis") or "_Schedule analysis unavailable._"
        cost_analysis = state.get("cost_analysis") or "_Cost analysis unavailable._"

        synthesis: dict[str, Any] = state.get("report_synthesis") or {}
        executive_summary = synthesis.get("executive_summary") or "_Executive summary unavailable._"
        recommendations = synthesis.get("recommendations") or "_Recommendations unavailable._"
        overall_health = synthesis.get("overall_project_health") or "Unknown"

        markdown_report = generate_markdown_report(
            report_name=report_name,
            executive_summary=executive_summary,
            risks=risks,
            safety_findings=safety_findings,
            schedule_analysis=schedule_analysis,
            cost_analysis=cost_analysis,
            recommendations=recommendations,
            overall_health=overall_health,
            generated_at=generated_at,
        )

        return AnalysisResult(
            report_name=report_name,
            executive_summary=executive_summary,
            risks=risks,
            safety_findings=safety_findings,
            schedule_analysis=schedule_analysis,
            cost_analysis=cost_analysis,
            recommendations=recommendations,
            overall_health=overall_health,
            markdown_report=markdown_report,
            generated_at=generated_at,
        )
