# Folder Structure

```mermaid
flowchart LR
    ROOT["Build-Smart-AI/"]

    ROOT --> APP["app.py<br/><i>Streamlit entry point</i>"]
    ROOT --> REQ["requirements.txt / .env.example / pytest.ini"]

    ROOT --> AGENTS["agents/"]
    AGENTS --> A1["coordinator.py<br/>Coordinator Agent"]
    AGENTS --> A2["risk_agent.py"]
    AGENTS --> A3["safety_agent.py"]
    AGENTS --> A4["schedule_agent.py"]
    AGENTS --> A5["cost_agent.py"]
    AGENTS --> A6["report_agent.py"]

    ROOT --> SKILLS["skills/"]
    SKILLS --> SK1["summarizer.py"]
    SKILLS --> SK2["risk_extractor.py"]
    SKILLS --> SK3["schedule_skill.py"]
    SKILLS --> SK4["cost_skill.py"]
    SKILLS --> SK5["report_formatter.py"]

    ROOT --> MCPD["mcp_server/"]
    MCPD --> M1["filesystem_server.py<br/>FastMCP server"]
    MCPD --> M2["client.py<br/>stdio MCP client"]

    ROOT --> SEC["security/"]
    SEC --> SE1["validator.py"]
    SEC --> SE2["prompt_guard.py"]

    ROOT --> UI["ui/"]
    UI --> U1["components.py"]

    ROOT --> CFG["config/"]
    CFG --> C1["settings.py"]

    ROOT --> UTILS["utils/"]
    UTILS --> UT1["file_reader.py"]
    UTILS --> UT2["logging_config.py"]

    ROOT --> PROMPTS["prompts/"]
    PROMPTS --> P1["*_prompts.py<br/>one per agent"]

    ROOT --> SAMPLES["sample_reports/"]
    ROOT --> UPLOADS["uploads/ <i>(runtime, gitignored)</i>"]
    ROOT --> OUTPUT["output/ <i>(runtime, gitignored)</i>"]

    ROOT --> TESTS["tests/"]
    TESTS --> T1["68 tests - unit + integration"]

    ROOT --> ARCH["architecture/"]
    ARCH --> AR1["Mermaid diagrams (this file and others)"]

    ROOT --> DOCS["docs/"]
```

**Note on naming:** the MCP server package is named `mcp_server/`, not `mcp/`, to avoid shadowing the `mcp` PyPI package (the official Model Context Protocol SDK) that it imports - a plain `import mcp` inside a package also named `mcp` would resolve to itself instead of the SDK.

`config/`, `utils/`, `prompts/`, and `ui/` are small additions beyond the originally specified folder list, added to satisfy the same spec's own Clean Architecture requirement to separate configuration, utilities, prompt templates, and UI rendering from business logic.
