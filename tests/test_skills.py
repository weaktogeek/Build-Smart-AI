"""Unit tests for the reusable BuildSmart AI agent skills (skills/)."""

from __future__ import annotations

from skills.cost_skill import analyze_cost
from skills.report_formatter import generate_markdown_report
from skills.risk_extractor import extract_risks
from skills.schedule_skill import analyze_schedule
from skills.summarizer import summarize_document

SAMPLE_REPORT = (
    "Concrete delivery was delayed by two days due to a supplier shortage. "
    "One worker was observed without proper PPE near the crane. "
    "The budget shows a cost overrun of 5% driven by expedited freight, "
    "an additional $4,200 in charges. "
    "The subcontractor has indicated a crew shortage for next week. "
    "No further issues were noted on site today."
)


def test_summarize_document_returns_unchanged_text_when_short() -> None:
    short_text = "Short report. All good. Nothing else."
    assert summarize_document(short_text, max_sentences=5) == short_text


def test_summarize_document_shortens_long_text() -> None:
    summary = summarize_document(SAMPLE_REPORT, max_sentences=2)
    sentence_count = summary.count(". ") + 1
    assert sentence_count <= 2
    assert len(summary) < len(SAMPLE_REPORT)


def test_summarize_document_preserves_original_sentence_order() -> None:
    summary = summarize_document(SAMPLE_REPORT, max_sentences=3)
    # Whichever sentences are chosen, "delayed" evidence should still
    # precede "crew shortage" evidence since it appears earlier in the text.
    if "delayed" in summary and "crew shortage" in summary:
        assert summary.index("delayed") < summary.index("crew shortage")


def test_extract_risks_finds_expected_categories() -> None:
    findings = extract_risks(SAMPLE_REPORT)
    categories = {f["category"] for f in findings}

    assert "schedule" in categories  # "delayed"
    assert "resource" in categories  # "shortage"
    assert "contractor" in categories  # "crew shortage"
    assert "financial" in categories  # "overrun"


def test_extract_risks_returns_empty_list_for_clean_report() -> None:
    assert extract_risks("Everything proceeded as planned today.") == []


def test_analyze_schedule_counts_delay_mentions_and_durations() -> None:
    result = analyze_schedule(SAMPLE_REPORT)

    assert result["delay_mentions"] == 1
    assert "two days" in result["durations_found"]
    assert any("delayed" in s for s in result["flagged_sentences"])


def test_analyze_cost_finds_percentages_and_amounts() -> None:
    result = analyze_cost(SAMPLE_REPORT)

    assert result["cost_mentions"] >= 1
    assert "5%" in result["percentages_found"]
    assert "$4,200" in result["amounts_found"]


def test_generate_markdown_report_includes_all_sections() -> None:
    markdown = generate_markdown_report(
        report_name="sample.txt",
        executive_summary="Summary text.",
        risks="- Risk 1",
        safety_findings="- Safety 1",
        schedule_analysis="- Schedule 1",
        cost_analysis="- Cost 1",
        recommendations="- Do X",
        overall_health="At Risk",
        generated_at="2026-07-06 18:04:00",
    )

    for expected_heading in (
        "# BuildSmart AI Report - sample.txt",
        "## Executive Summary",
        "## Risks",
        "## Safety Findings",
        "## Schedule Analysis",
        "## Cost Analysis",
        "## Recommendations",
        "## Overall Project Health",
    ):
        assert expected_heading in markdown
    assert "At Risk" in markdown
    assert "2026-07-06 18:04:00" in markdown
