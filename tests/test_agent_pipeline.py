"""Tests for the real Google ADK multi-agent pipeline (Phase 3).

``test_build_coordinator_agent_structure`` checks the orchestration shape
(who runs in parallel, who runs after, which state keys are wired) without
needing a model at all. ``test_full_pipeline_end_to_end`` actually drives
the pipeline through ADK's Runner using ``FakeLlm`` (see tests/fakes.py),
proving the real orchestration code - not a mock of it - works: parallel
fan-out, per-agent session-state isolation, {state_key} instruction
templating, and output_schema-validated structured output.
"""

from __future__ import annotations

import agents.coordinator as coordinator_module
from agents.coordinator import AnalysisResult, CoordinatorAgent, build_coordinator_agent
from agents.report_agent import ReportSynthesis
from tests.fakes import FakeLlm, patch_agent_models

SAMPLE_REPORT = (
    "Daily Progress Report - Site 4\n\n"
    "Concrete delivery was delayed by two days due to a supplier shortage. "
    "One worker was observed without proper PPE near the crane, which has "
    "not been inspected this month. The budget shows a cost overrun of 5% "
    "driven by expedited freight charges."
)


def _fake_responder(system_instruction: str) -> object:
    if "Risk Analysis Agent" in system_instruction:
        return "- **High** Supplier shortage delayed concrete delivery."
    if "Safety Analysis Agent" in system_instruction:
        return "- **High** Worker observed without PPE near an uninspected crane."
    if "Schedule Analysis Agent" in system_instruction:
        return "- **Medium** Concrete delivery delayed by two days."
    if "Cost Analysis Agent" in system_instruction:
        return "- **Medium** 5% cost overrun from expedited freight."
    if "Report Generation Agent" in system_instruction:
        return {
            "executive_summary": "The project faces a supplier-driven delay, an active safety gap, and a moderate cost overrun.",
            "recommendations": "- Expedite crane inspection immediately.\n- Source a backup concrete supplier.",
            "overall_project_health": "At Risk",
        }
    raise AssertionError(f"Unrecognized agent instruction: {system_instruction[:200]!r}")


def _tool_names(agent) -> set[str]:
    return {getattr(tool, "__name__", str(tool)) for tool in agent.tools}


def test_build_coordinator_agent_structure() -> None:
    root = build_coordinator_agent("gemini-2.0-flash")

    assert root.name == "coordinator_agent"
    assert len(root.sub_agents) == 2

    specialist_stage, report_stage = root.sub_agents
    assert specialist_stage.name == "specialist_analysis_stage"

    specialists = {agent.name: agent for agent in specialist_stage.sub_agents}
    assert specialists.keys() == {
        "risk_analysis_agent",
        "safety_analysis_agent",
        "schedule_analysis_agent",
        "cost_analysis_agent",
    }
    output_keys = {agent.output_key for agent in specialist_stage.sub_agents}
    assert output_keys == {"risk_analysis", "safety_findings", "schedule_analysis", "cost_analysis"}

    assert report_stage.name == "report_generation_agent"
    assert report_stage.output_key == "report_synthesis"
    assert report_stage.output_schema is ReportSynthesis

    # Phase 5: skills are wired in as real ADK tools, with extract_risks/
    # analyze_schedule/analyze_cost deliberately reused across agents.
    assert _tool_names(specialists["risk_analysis_agent"]) == {
        "extract_risks",
        "analyze_schedule",
        "analyze_cost",
    }
    assert _tool_names(specialists["safety_analysis_agent"]) == {"extract_risks"}
    assert _tool_names(specialists["schedule_analysis_agent"]) == {"analyze_schedule"}
    assert _tool_names(specialists["cost_analysis_agent"]) == {"analyze_cost"}
    assert _tool_names(report_stage) == {"summarize_document"}


def test_full_pipeline_end_to_end(monkeypatch) -> None:
    fake_llm = FakeLlm(model="fake-model", responder=_fake_responder)

    original_build = coordinator_module.build_coordinator_agent

    def build_with_fake_model(model_name: str):
        agent = original_build(model_name)
        patch_agent_models(agent, fake_llm)
        return agent

    monkeypatch.setattr(coordinator_module, "build_coordinator_agent", build_with_fake_model)

    coordinator = CoordinatorAgent(model_name="fake-model")
    progress_log: list[str] = []

    result = coordinator.run(
        report_text=SAMPLE_REPORT,
        report_name="daily_report.txt",
        on_progress=progress_log.append,
    )

    assert isinstance(result, AnalysisResult)
    assert result.report_name == "daily_report.txt"
    assert "Supplier shortage" in result.risks
    assert "PPE" in result.safety_findings
    assert "delayed by two days" in result.schedule_analysis
    assert "cost overrun" in result.cost_analysis
    assert result.overall_health == "At Risk"
    assert "crane inspection" in result.recommendations.lower()
    assert "Executive Summary" in result.markdown_report
    assert "Overall Project Health" in result.markdown_report
    assert result.generated_at  # non-empty: stamped by the real Coordinator, not hardcoded
    assert result.generated_at in result.markdown_report

    for expected_stage in (
        "Risk Agent analyzing report",
        "Safety Agent analyzing report",
        "Schedule Agent analyzing report",
        "Cost Agent analyzing report",
        "Report Agent generating final report",
    ):
        assert expected_stage in progress_log


def test_build_result_handles_missing_state_gracefully() -> None:
    result = CoordinatorAgent._build_result(state={}, report_name="empty.txt", generated_at="2026-07-06 18:04:00")

    assert result.overall_health == "Unknown"
    assert "unavailable" in result.risks
    assert "unavailable" in result.executive_summary
