# BuildSmart AI

**Multi-Agent Construction Project Intelligence Assistant**

A production-quality, multi-agent AI application built with Google's Agent
Development Kit (ADK), the Model Context Protocol (MCP), and Streamlit. It
analyzes construction project reports — daily progress reports, safety
reports, delay reports, and more — and produces an actionable, structured
Markdown report covering risks, safety findings, schedule impact, cost
impact, recommendations, and overall project health.

Built as a Kaggle Capstone submission for the **Agents for Business** track.

---

## Table of Contents

- [Problem Statement](#problem-statement)
- [Solution](#solution)
- [Architecture](#architecture)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Folder Structure](#folder-structure)
- [Installation](#installation)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [Testing](#testing)
- [Screenshots](#screenshots)
- [Future Enhancements](#future-enhancements)
- [License](#license)

---

## Problem Statement

Construction project managers receive a large volume of project
documentation every day — daily progress reports, site safety reports,
delay reports, client feedback, meeting minutes, material issues, and
resource updates. Reviewing these documents manually is slow, and
important risks (a missed crane inspection, a quietly growing budget
overrun, a schedule slip buried in a paragraph) are easy to miss when a
manager is skimming dozens of pages a day.

## Solution

BuildSmart AI automates this review with a team of collaborating AI
agents, each with a single clear responsibility, coordinated by a central
Coordinator Agent:

1. A user uploads a report (or picks a bundled sample / previously
   uploaded report).
2. The report is validated and screened for prompt-injection attempts
   before it ever reaches an LLM.
3. The **Coordinator Agent** delegates the report to four specialist
   agents — **Risk**, **Safety**, **Schedule**, and **Cost** — which run
   **concurrently**, each grounding its analysis in a reusable, deterministic
   extraction skill.
4. The **Report Agent** synthesizes their findings into an executive
   summary, prioritized recommendations, and an overall health rating.
5. The Coordinator assembles everything into a single Markdown report,
   which is displayed in the UI, saved to the workspace via the MCP
   filesystem server, and available for download.

## Architecture

### System Architecture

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
```

Full diagram source: [`architecture/system_architecture.md`](architecture/system_architecture.md)

### Agent Workflow

See [`architecture/agent_workflow.md`](architecture/agent_workflow.md) for
the full sequence diagram covering upload → security checks → parallel
specialist analysis → report synthesis → save → display.

### Folder Structure Diagram

See [`architecture/folder_structure.md`](architecture/folder_structure.md)
for a Mermaid diagram of the layout described in [Folder Structure](#folder-structure)
below.

## Features

- **Real multi-agent orchestration** via Google ADK: a `SequentialAgent`
  (Coordinator) wrapping a `ParallelAgent` (Risk/Safety/Schedule/Cost run
  concurrently, not one-by-one) followed by the Report Agent.
- **MCP Filesystem Server**: a real Model Context Protocol server
  (`mcp_server/filesystem_server.py`, built with `FastMCP`) exposing
  `list_reports`, `read_report`, `save_upload`, and `save_output_report`
  tools, restricted entirely to the app's workspace directories with
  path-traversal protection. All upload persistence and report saving in
  the app flows through this server, not direct file I/O.
- **Reusable agent skills**: deterministic Python functions
  (`extract_risks`, `analyze_schedule`, `analyze_cost`,
  `summarize_document`, `generate_markdown_report`) registered as real ADK
  tools and deliberately shared across multiple agents — e.g.
  `extract_risks` is used by both the Risk and Safety agents.
- **Defense-in-depth security**: file extension whitelist, size limits,
  content-vs-extension sniffing (catching a disguised executable renamed
  to `.txt`), and prompt-injection pattern detection applied to every
  report before it reaches an LLM — whether freshly uploaded or loaded
  from storage.
- **Report history**: previously generated reports are saved to
  `output/` via the MCP server and browsable from the UI, not just
  write-once.
- **Sample reports**: three realistic bundled scenarios (delayed
  concrete/steel shortage, missing PPE/overdue crane inspection, budget
  overrun/contractor shortage) for immediate demoing without needing your
  own report.
- **68 automated tests** (98% production-code coverage), including tests
  that spawn a real MCP server subprocess and drive the actual Streamlit
  app via `AppTest` — not just mocks.

## Tech Stack

| Layer | Technology |
|---|---|
| UI | [Streamlit](https://streamlit.io/) |
| Agent orchestration | [Google Agent Development Kit (ADK)](https://github.com/google/adk-python) |
| LLM | Google Gemini (via `google-genai`) |
| Tool/resource protocol | [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) — `mcp` Python SDK, `FastMCP` |
| Configuration | `pydantic` / `pydantic-settings`, `.env` via `python-dotenv` |
| Document parsing | `pypdf` (PDF), `python-docx` (DOCX) |
| File content validation | `filetype` (magic-byte sniffing) |
| Testing | `pytest`, `pytest-cov`, `pytest-mock`, Streamlit's `AppTest` |
| Language | Python 3.11+ (developed and tested on 3.13) |

## Folder Structure

```
Build-Smart-AI/
├── app.py                    # Streamlit entry point
├── requirements.txt
├── .env.example
├── pytest.ini
├── LICENSE
│
├── agents/                   # ADK agent factories + Coordinator
│   ├── coordinator.py        # Coordinator Agent (SequentialAgent + ParallelAgent)
│   ├── risk_agent.py
│   ├── safety_agent.py
│   ├── schedule_agent.py
│   ├── cost_agent.py
│   └── report_agent.py
│
├── skills/                   # Reusable, deterministic agent skills
│   ├── summarizer.py
│   ├── risk_extractor.py
│   ├── schedule_skill.py
│   ├── cost_skill.py
│   └── report_formatter.py
│
├── mcp_server/                # MCP filesystem server + client
│   ├── filesystem_server.py  # FastMCP server (named mcp_server/, not
│   │                          # mcp/, to avoid shadowing the mcp SDK)
│   └── client.py              # stdio MCP client used by app.py
│
├── security/                 # Upload validation + prompt injection detection
│   ├── validator.py
│   └── prompt_guard.py
│
├── ui/                       # Streamlit rendering components
│   └── components.py
│
├── config/                   # Centralized environment-driven settings
│   └── settings.py
│
├── utils/                    # Logging config, file text extraction
│   ├── logging_config.py
│   └── file_reader.py
│
├── prompts/                  # One instruction template per agent
│   ├── risk_prompts.py
│   ├── safety_prompts.py
│   ├── schedule_prompts.py
│   ├── cost_prompts.py
│   └── report_prompts.py
│
├── sample_reports/           # Bundled realistic example reports
├── uploads/                  # Runtime: uploaded reports (gitignored contents)
├── output/                   # Runtime: generated reports (gitignored contents)
│
├── tests/                    # 68 tests: unit + integration
├── architecture/             # Mermaid architecture diagrams
└── docs/                     # Additional documentation
```

> **Note on `config/`, `utils/`, `prompts/`, and `ui/`:** these are small,
> deliberate additions beyond a minimal folder list, added to satisfy this
> project's own Clean Architecture requirement — separating configuration,
> utilities, prompt templates, and UI rendering from business logic rather
> than inlining them into `app.py` or `agents/`.

## Installation

**Prerequisites:** Python 3.11+ and a Google Gemini API key ([get one
here](https://aistudio.google.com/apikey)).

```bash
git clone https://github.com/weaktogeek/Build-Smart-AI.git
cd Build-Smart-AI

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

## Configuration

Copy the example environment file and fill in your API key:

```bash
cp .env.example .env   # Windows: copy .env.example .env
```

Edit `.env`:

```dotenv
# Required
GOOGLE_API_KEY=your_google_api_key_here

# Optional — override as needed
GOOGLE_GENAI_USE_VERTEXAI=False
BUILDSMART_MODEL_NAME=gemini-2.0-flash
BUILDSMART_MAX_UPLOAD_MB=10
BUILDSMART_ALLOWED_EXTENSIONS=.txt,.md,.pdf,.docx
BUILDSMART_LOG_LEVEL=INFO
```

See `.env.example` for the full list of supported variables (workspace
paths, upload limits, logging level). All configuration is environment-driven
via `config/settings.py` — no secret is ever hardcoded in source.

> If `gemini-2.0-flash` has been retired on your API key's account by the
> time you run this, update `BUILDSMART_MODEL_NAME` to whatever current
> Flash-tier model your key supports.

## Running the Application

```bash
streamlit run app.py
```

Then, in the browser tab that opens:

1. Upload a construction report (`.txt`, `.md`, `.pdf`, or `.docx`), **or**
   pick one of the three bundled sample reports / a previously uploaded
   report under **"Or Analyze a Stored Report."**
2. Click **Analyze Report** (or **Analyze Selected Report**).
3. Watch live per-agent progress, then review the tabbed results:
   Executive Summary, Risks, Safety, Schedule, Cost, Recommendations.
4. Download the Markdown report, or find it later under **Report History**.

## Testing

```bash
pytest -m "not integration"   # fast unit tests only, ~2.5s
pytest                         # full suite (68 tests, ~15s), including
                                # tests that spawn a real MCP server
                                # subprocess and drive app.py via AppTest
pytest --cov=agents --cov=app --cov=config --cov=mcp_server --cov=prompts \
       --cov=security --cov=skills --cov=ui --cov=utils --cov-report=term-missing
```

Tests requiring a live Gemini API call (real agent reasoning quality) are
intentionally out of scope for the automated suite — those are verified
against fakes/mocks of the LLM layer instead (see `tests/fakes.py`), so the
suite runs without any API key or network access. Test agent reasoning
quality yourself by running the app with a real key.

## Screenshots

*(Placeholder — add screenshots of the running application here, e.g.:)*

- `docs/screenshots/upload.png` — the upload screen
- `docs/screenshots/progress.png` — live multi-agent analysis progress
- `docs/screenshots/results.png` — tabbed analysis results
- `docs/screenshots/history.png` — the Report History browser

## Future Enhancements

- Migrate off the now-deprecated `ParallelAgent`/`SequentialAgent` ADK
  primitives to the newer `google.adk.workflow.Workflow` graph API once it
  has matured and stabilized in documentation and tooling.
- Add a persistent, non-subprocess-per-call MCP client session for lower
  latency at higher request volumes.
- Support additional report formats (e.g. `.csv`, `.xlsx`) with matching
  content-sniffing rules in `security/validator.py`.
- Add multi-report trend analysis (compare a project's reports over time).
- Add user authentication and per-user workspace isolation for multi-tenant
  deployment.
- Deploy to Streamlit Community Cloud or a container platform.

## License

Licensed under the [MIT License](LICENSE).
