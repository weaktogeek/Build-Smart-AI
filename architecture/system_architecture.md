# System Architecture

```mermaid
flowchart TB
    subgraph Client["Browser"]
        UI[Streamlit UI<br/>app.py]
    end

    subgraph Security["Security Layer"]
        VAL[security/validator.py<br/>extension + size + content sniffing]
        GUARD[security/prompt_guard.py<br/>prompt injection detection]
    end

    subgraph Agents["Google ADK Multi-Agent Pipeline"]
        COORD[Coordinator Agent<br/>SequentialAgent]
        PAR[Specialist Stage<br/>ParallelAgent]
        RISK[Risk Analysis Agent]
        SAFETY[Safety Analysis Agent]
        SCHED[Schedule Analysis Agent]
        COST[Cost Analysis Agent]
        REPORT[Report Generation Agent]
    end

    subgraph Skills["Reusable Skills (skills/)"]
        S1[extract_risks]
        S2[analyze_schedule]
        S3[analyze_cost]
        S4[summarize_document]
        S5[generate_markdown_report]
    end

    subgraph MCP["MCP Filesystem Server (mcp_server/)"]
        CLIENT[client.py<br/>stdio MCP client]
        SERVER[filesystem_server.py<br/>FastMCP server]
    end

    subgraph Workspace["Workspace Directories"]
        UP[(uploads/)]
        OUT[(output/)]
        SAMPLE[(sample_reports/)]
    end

    UI -->|1 upload bytes| VAL
    VAL -->|2 valid| GUARD
    GUARD -->|3 clean text| COORD
    COORD --> PAR
    PAR --> RISK & SAFETY & SCHED & COST
    RISK -.uses.-> S1 & S2 & S3
    SAFETY -.uses.-> S1
    SCHED -.uses.-> S2
    COST -.uses.-> S3
    RISK & SAFETY & SCHED & COST -->|session state| REPORT
    REPORT -.uses.-> S4
    COORD -.uses.-> S5
    COORD -->|AnalysisResult| UI

    UI <-->|save/read/list| CLIENT
    CLIENT <-->|stdio JSON-RPC| SERVER
    SERVER --> UP
    SERVER --> OUT
    SERVER --> SAMPLE

    style Agents fill:#1e293b,color:#fff
    style Skills fill:#334155,color:#fff
    style MCP fill:#0f766e,color:#fff
    style Security fill:#7c2d12,color:#fff
```

**Key design points:**

- Every byte from the user passes through the **Security Layer** before it can reach an LLM prompt or the filesystem.
- The **Coordinator Agent** is a real Google ADK `SequentialAgent` wrapping a `ParallelAgent` (the four specialists) followed by the Report Agent - not a hand-rolled orchestrator.
- **Skills** are plain, deterministic Python functions, deliberately shared across multiple agents (e.g. `extract_risks` is used by both the Risk and Safety agents) and registered as real ADK tools where an agent uses them, not decorative.
- All filesystem I/O (reading uploads, saving generated reports) goes through the **MCP Filesystem Server**, restricted to the workspace directories - never a direct `open()` call from the UI or agent code.
