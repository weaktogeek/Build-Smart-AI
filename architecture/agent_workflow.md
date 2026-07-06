# Agent Workflow

```mermaid
sequenceDiagram
    actor User
    participant UI as Streamlit UI
    participant Sec as Security Layer
    participant MCP as MCP Filesystem Server
    participant Coord as Coordinator Agent
    participant Risk as Risk Agent
    participant Safety as Safety Agent
    participant Sched as Schedule Agent
    participant Cost as Cost Agent
    participant Rep as Report Agent

    User->>UI: Upload report (or pick a stored/sample report)
    UI->>Sec: validate_upload() + detect_prompt_injection()
    alt validation or injection check fails
        Sec-->>UI: rejected - show error, stop
    else clean
        Sec-->>UI: report text
    end

    UI->>MCP: save_upload(filename, bytes)
    MCP-->>UI: saved path

    UI->>Coord: run(report_text, report_name)
    Coord->>Coord: seed session state (report_text, report_name)

    par Parallel specialist analysis
        Coord->>Risk: analyze (tools: extract_risks, analyze_schedule, analyze_cost)
        Risk-->>Coord: risk_analysis
    and
        Coord->>Safety: analyze (tool: extract_risks)
        Safety-->>Coord: safety_findings
    and
        Coord->>Sched: analyze (tool: analyze_schedule)
        Sched-->>Coord: schedule_analysis
    and
        Coord->>Cost: analyze (tool: analyze_cost)
        Cost-->>Coord: cost_analysis
    end

    Coord->>Rep: synthesize (reads all 4 findings + report_text)
    Rep-->>Coord: executive_summary, recommendations, overall_health

    Coord->>Coord: generate_markdown_report() (skills/report_formatter.py)
    Coord-->>UI: AnalysisResult

    UI->>MCP: save_output_report(filename, markdown)
    MCP-->>UI: saved path

    UI-->>User: render tabs + download button + workspace-saved confirmation
```

This mirrors the user workflow from the project spec: upload -> Coordinator receives -> delegates to Risk/Safety/Schedule/Cost (running concurrently, not sequentially) -> Coordinator collects outputs -> Report Agent generates the final synthesis -> display -> download. The Security Layer and MCP Filesystem Server steps were added during implementation (Phases 4 and 6) as concrete instances of the course's MCP Integration and Security requirements.
