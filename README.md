# AEGIS

![AEGIS Banner](https://img.shields.io/badge/AEGIS-Issue%20Investigation%20Platform-00d4aa?style=for-the-badge&logo=github&logoColor=white)

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Pydantic](https://img.shields.io/badge/Pydantic-2.0%2B-E92063?style=flat-square&logo=pydantic&logoColor=white)](https://pydantic.dev)
[![SQLite](https://img.shields.io/badge/SQLite-3-003B57?style=flat-square&logo=sqlite&logoColor=white)](https://sqlite.org)
[![Tests](https://img.shields.io/badge/Tests-67%20Passed-brightgreen?style=flat-square&logo=pytest&logoColor=white)](https://pytest.org)

> **One investigation engine. Multiple application modules.**

---

## Table of Contents

- [What is AEGIS?](#what-is-aegis)
- [Product Architecture](#product-architecture)
- [Current Module --- GitHub Issue Investigation](#current-module---github-issue-investigation)
- [Four-Agent Architecture](#four-agent-architecture)
- [Agent Orchestration](#agent-orchestration)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Environment Configuration](#environment-configuration)
- [Running Tests](#running-tests)
- [API Reference](#api-reference)
- [Deployment](#deployment)
- [Roadmap](#roadmap)
- [Screenshots](#screenshots)
- [Security Considerations](#security-considerations)
- [Contributing](#contributing)
- [License](#license)
- [Acknowledgements](#acknowledgements)

---

## What is AEGIS?

### Problem Statement

Modern organizations have information scattered across GitHub repositories, databases, communication systems, business applications, and cloud platforms.

Finding information is one problem.

**Turning that information into actionable decisions is another.**

### Product Purpose

AEGIS is a modular, multi-agent AI platform designed to investigate issues, identify responsible teams, and recommend appropriate actions.

Its long-term vision is an **Enterprise AI Knowledge & Business Automation Copilot** --- an AI system that understands natural-language requests, retrieves organizational knowledge, queries structured business data, reasons over information, coordinates specialized AI agents, and executes authorized business workflows through connected tools.

Instead of being another chatbot that only generates text, AEGIS is designed to become an **AI-powered digital employee for enterprise operations**.

### Long-Term Vision

```mermaid
graph TD
    USER[User Request] --> AEGIS[AEGIS Copilot]
    AEGIS --> UNDERSTAND[Understand Request]
    UNDERSTAND --> PLAN[Plan & Reason]
    PLAN --> KNOWLEDGE[Knowledge Retrieval]
    AEGIS --> AGENTS[Specialized Agents]
    AEGIS --> TOOLS[Tools & APIs]
    AEGIS --> ACTION[Business Action]
```

---

## Product Architecture

AEGIS follows a **modular, multi-agent architecture** with a reusable Core Investigation Engine at its core.

```mermaid
graph TB
    subgraph CORE[Core Investigation Engine]
        Triage[Triage Agent]
        Investigation[Investigation Agent]
        Router[Router Agent]
        Action[Action Agent]
    end
    
    subgraph MODULES[Application Modules]
        GitHub[GitHub Module<br/>(Current)]
        Business[Business Module<br/>(Planned)]
    end
    
    CORE --> GitHub
    CORE --> Business
    
    classDef core fill:#0d1117,stroke:#00d4aa,stroke-width:2px,color:#00d4aa
    classDef module fill:#161b22,stroke:#0066ff,stroke-width:2px,color:#0066ff
    class Triage,Investigation,Router,Action core
    class GitHub,Business module
```

### Core Investigation Engine (Implemented)

The core engine consists of four specialized AI agents that work sequentially:

| Agent | Responsibility | Input | Output |
|-------|---------------|-------|--------|
| **Triage** | Classify & prioritize issues | Issue + Evidence | Category, Severity, Priority, Summary |
| **Investigation** | Analyze root causes | Issue + Triage + Evidence | Facts, Hypotheses, Evidence IDs |
| **Router** | Assign responsible team | Investigation + Evidence | Department, Priority, Reason |
| **Action** | Recommend concrete steps | Full Context | Action, Risks, Approval |

---

## Current Module --- GitHub Issue Investigation

**Status: Implemented and Verified**

The GitHub Module processes GitHub issues (or manual submissions) through the four-agent pipeline.

### Capabilities

| Feature | Status | Description |
|---------|--------|-------------|
| GitHub Issue Fetching | ✅ | REST API with ETag caching |
| Manual Issue Entry | ✅ | Fallback when GitHub unavailable |
| Evidence Collection | ✅ | Issue body, comments, labels, title |
| Evidence Caching | ✅ | SQLite + ETag/TTL |
| Human Approval Workflow | ✅ | Approve / Reject / Execute |
| Investigation History | ✅ | SQLite persistence |
| Final Report Generation | ✅ | Markdown report |

### Workflow

```mermaid
sequenceDiagram
    participant User
    participant Triage
    participant Investigation
    participant Router
    participant Action
    participant Human
    
    User->>Triage: Issue + Evidence
    Triage-->>Investigation: Category, Severity, Priority
    Investigation->>Investigation: Facts, Hypotheses, Evidence
    Investigation->>Router: Facts + Hypotheses
    Router->>Action: Department + Priority
    Action->>Human: Recommended Action
    Human->>Action: Approve / Reject
    Action->>Database: Execution Status
```

### What Works Today

| Feature | Implementation |
|---------|----------------|
| GitHub Issue Fetching | REST API with ETag caching |
| Manual Issue Entry | Fallback form |
| Evidence Caching | SQLite + ETag/TTL |
| Human Approval Workflow | Approve / Reject / Execute |
| Evidence Chain | SQLite + AgentOutput wrapper |
| Final Report | Markdown generation |
| History Dashboard | Paginated, searchable |

---

## Four-Agent Architecture

### 1. Triage Agent

**Responsibility**: Classify and prioritize incoming issues.

| Input | Output |
|-------|--------|
| Issue + Evidence | Category, Severity, Priority, Summary, Symptoms, Impact, Evidence IDs, Confidence |

**Responsibilities:**
- Classify issue category (bug, feature, security, performance, etc.)
- Assign severity (critical/high/medium/low) and priority (P0-P3)
- Identify observable symptoms and potential business impact
- Reference specific evidence IDs from provided evidence
- Report missing information and confidence level

**Validation**: JSON schema enforcement + enum validation + evidence ID verification

### 2. Investigation Agent

**Responsibility**: Analyze root causes based on triage results and evidence.

| Input | Output |
|-------|--------|
| Issue + Triage + Evidence | Facts, Hypotheses, Evidence IDs, Missing Info, Next Steps |

**Responsibilities:**
- Distinguish observed facts from hypotheses
- Generate root-cause hypotheses with supporting/contradicting evidence
- Identify missing information and recommended next steps
- Never present unverified hypotheses as confirmed causes

### 3. Router Agent

**Responsibility**: Assign issue to responsible department.

| Input | Output |
|-------|--------|
| Issue + Investigation | Department, Reason, Priority, Evidence IDs |

**Departments**: Engineering, Backend, Frontend, DevOps, Security, Finance, Customer Support, QA

**Responsibilities:**
- Map investigation findings to responsible department
- Provide routing rationale with evidence references
- Indicate ambiguity when ownership is unclear
- Never invent organizational structure

### 4. Action Agent

**Responsibility**: Recommend concrete, actionable steps.

| Input | Output |
|-------|--------|
| Issue + Investigation + Router | Action, Reason, Department, Outcome, Risks, Approval |

**Responsibilities:**
- Recommend concrete, actionable steps
- Match responsible department to router's recommendation
- Include specific risks and mitigation strategies
- Indicate whether human approval is required
- **Never** execute production changes or claim completion

---

## Agent Orchestration

The orchestrator (`aegis/orchestrator/engine.py`) manages the sequential pipeline:

```mermaid
flowchart TD
    Start([Start]) --> Triage[Triage Agent]
    Triage -->|SUCCESS| Investigation
    Triage -->|FAILED| End[(Stop & Record Error)]
    Triage -->|PARTIAL| Investigation
    Investigation -->|SUCCESS| Router
    Investigation -->|PARTIAL| Router
    Investigation -->|FAILED| Stop[(Stop & Record Error)]
    Router -->|SUCCESS| Action
    Router -->|FAILED| Stop
    Action -->|SUCCESS| Report
    Action -->|PARTIAL| Report
    Action -->|FAILED| Report
    
    style FAILED fill:#f85149,color:#fff
    style PARTIAL fill:#d29922,color:#000
    style SUCCESS fill:#3fb950,color:#fff
```

### Status Handling

| Status | Behavior |
|--------|----------|
| `SUCCESS` | Continue normally |
| `PARTIAL` | Continue (warnings preserved in DB) |
| `FAILED` | Stop workflow, return error recorded in DB |

### Data Preservation

All agent outputs (including `PARTIAL` and `FAILED` states) are persisted to SQLite:

```python
# Each agent output stored with metadata
{
    "agent_name": "TriageAgent",
    "execution_status": "SUCCESS",
    "structured_output": {...},
    "referenced_evidence_ids": [...],
    "issues_encountered": [...],
    "recommended_next_action": "..."
}
```

---

## System Architecture

```mermaid
graph TB
    subgraph FE[Frontend]
        UI[Static Dashboard<br/>HTML/CSS/JS]
    end
    
    subgraph BE[Backend - FastAPI]
        API[REST API<br/>aegis/api/routes.py]
        ORCH[Orchestrator<br/>aegis/orchestrator/engine.py]
        
        subgraph AGENTS[Agents]
            Triage[Triage Agent]
            Investigation[Investigation Agent]
            Router[Router Agent]
            Action[Action Agent]
        end
        
        GITHUB[GitHub Client<br/>ETag + Cache]
        CACHE[Cache Manager<br/>SQLite + ETag/TTL]
        DB[(SQLite DB)]
    end
    
    subgraph LLM[LLM Providers]
        GEMINI[Gemini Provider<br/>google-genai]
        ANTHROPIC[Anthropic Provider<br/>Messages API]
    end
    
    subgraph GITHUB[GitHub API]
        GH[GitHub REST API<br/>ETag + Cache]
    end
    
    FE --> API
    API --> ORCH
    ORCH --> AGENTS
    AGENTS --> LLM
    AGENTS --> CACHE
    AGENTS --> DB
    API --> GITHUB
    CACHE --> DB
    GITHUB --> CACHE
```

### Component Responsibilities

| Layer | Component | Responsibility |
|-------|-----------|----------------|
| Frontend | `static/index.html` + `app.js` | SPA dashboard, agent tabs, approval UI |
| API | `aegis/api/routes.py` | REST endpoints, static files |
| Orchestrator | `aegis/orchestrator/engine.py` | Workflow coordination, status handling |
| Agents | `agents/*.py` | Specialized reasoning |
| LLM Providers | `llm/` | Anthropic / Gemini adapters |
| GitHub Client | `services/github.py` | REST + ETag caching |
| Cache | `cache.py` | SQLite + ETag/TTL |
| Database | `database.py` | SQLite persistence |

---

## Technology Stack

| Layer | Technology | Version | Purpose |
|-------|------------|---------|---------|
| **Language** | Python | 3.11+ | Core implementation |
| **Web Framework** | FastAPI | 0.100+ | REST API |
| **Validation** | Pydantic | 2.0+ | Data modeling |
| **Database** | SQLite | 3.x | Persistence |
| **Cache** | SQLite + ETag | Custom | Caching |
| **LLM Providers** | Anthropic / Google | Latest | LLM integration |
| **HTTP Client** | httpx | 0.25+ | Async HTTP |
| **Frontend** | HTML/CSS/JS | Vanilla | Dashboard |
| **Testing** | pytest | 7.0+ | Testing |
| **Packaging** | pip/pyproject.toml | Modern | Packaging |

### Key Dependencies (`requirements.txt`)

```txt
# LLM & HTTP
anthropic>=0.18.0
openai>=1.0.0
httpx>=0.25.0
google-genai>=0.3.0

# Configuration & Validation
python-dotenv>=1.0.0
pydantic>=2.0.0

# Backend & Web Server
fastapi>=0.100.0
uvicorn>=0.20.0
jinja2>=3.0.0

# Testing
pytest>=7.0.0
```

---

## Project Structure

```
aegis-copilot/
├── app.py                      # FastAPI entry point
├── requirements.txt            # Dependencies
├── pyproject.toml              # Package config
├── .env.example                # Environment template
├── RENDER_DEPLOYMENT.md        # Deployment guide
├── aegis/
│   ├── __init__.py
│   ├── config.py               # Settings management
│   ├── api/
│   │   ├── routes.py           # FastAPI routes
│   │   ├── schemas.py          # Pydantic API schemas
│   │   └── __init__.py
│   ├── agents/
│   │   ├── base.py             # Base classes
│   │   ├── triage.py           # Triage Agent
│   │   ├── investigation.py    # Investigation Agent
│   │   ├── router.py           # Router Agent
│   │   ├── action.py           # Action Agent
│   │   ├── base.py             # BaseAgent, AgentInput
│   │   └── __init__.py
│   ├── api/
│   │   ├── routes.py           # FastAPI routes
│   │   ├── schemas.py          # Pydantic API schemas
│   │   └── __init__.py
│   ├── orchestrator/
│   │   ├── engine.py           # Orchestrator engine
│   │   └── __init__.py
│   ├── agents/
│   │   ├── triage.py
│   │   ├── investigation.py
│   │   ├── router.py
│   │   ├── action.py
│   │   ├── base.py
│   │   └── __init__.py
│   ├── config.py               # Settings management
│   ├── db/
│   │   ├── database.py         # SQLite persistence
│   │   └── __init__.py
│   ├── llm/
│   │   ├── provider.py         # LLMProvider protocol
│   │   ├── openai_provider.py  # Anthropic implementation
│   │   ├── gemini_provider.py  # Google Gemini
│   │   └── __init__.py
│   ├── models/
│   │   └── evidence.py         # Pydantic models
│   ├── services/
│   │   ├── github.py           # GitHub API client
│   │   ├── conversation.py     # LLM wrapper
│   │   ├── cache.py            # SQLite cache
│   │   └── __init__.py
│   ├── orchestrator/
│   │   ├── engine.py           # Orchestrator engine
│   │   └── __init__.py
│   └── config.py
├── static/
│   ├── index.html              # SPA dashboard
│   ├── app.js                  # Frontend logic
│   └── style.css               # Dark theme styles
├── tests/                      # 67 passing tests
│   ├── test_agents.py
│   ├── test_cache.py
│   ├── test_conversation.py
│   ├── test_core.py
│   ├── test_evidence.py
│   ├── test_github.py
│   └── test_orchestrator.py
├── requirements.txt
├── pyproject.toml
├── .env.example
├── RENDER_DEPLOYMENT.md
├── app.py
└── README.md
```

---

## Getting Started

### Prerequisites

- Python 3.11+
- Git
- GitHub account (for GitHub issues)
- LLM API key (Gemini or Anthropic)

### Quick Start

```bash
# 1. Clone repository
git clone https://github.com/Saptak20/aegis-copilot.git
cd aegis-copilot

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 6. Start server (use port 8002 - 8000/8001 reserved)
PORT=8002 python app.py
# Server runs at http://127.0.0.1:8002

# 7. Open dashboard
open http://127.0.0.1:8002
```

### Port Configuration

| Port | Service |
|------|---------|
| 8000 | Reserved (FinDoc-RAG) |
| 8001 | Occupied |
| **8002** | **AEGIS (use this)** |

```bash
# Quick start with port 8002
PORT=8002 python app.py
```

---

## Environment Configuration

```bash
cp .env.example .env
# Edit .env with your API keys
```

### Required Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `LLM_PROVIDER` | Yes | `gemini` or `anthropic` |
| `GEMINI_API_KEY` | If Gemini | Google AI Studio key |
| `LLM_API_KEY` / `ANTHROPIC_AUTH_TOKEN` | If Anthropic | API key |
| `GEMINI_MODEL` | Optional | Default: `gemini-3.5-flash-lite` |
| `LLM_MODEL` | Optional | Default: `claude-3-5-sonnet-latest` |
| `LLM_BASE_URL` | Optional | Custom endpoint |
| `GITHUB_TOKEN` | Optional | GitHub PAT for higher limits |
| `DATABASE_PATH` | Optional | Default: `aegis.db` |
| `ENVIRONMENT` | Optional | `production` disables reload |

### Provider Configuration

| Provider | Required Variables | Free Tier |
|----------|-------------------|-----------|
| **Gemini** | `GEMINI_API_KEY` | Yes (AI Studio) |
| **Anthropic** | `ANTHROPIC_AUTH_TOKEN` or `LLM_API_KEY` | Paid |

> **Important**: Never commit `.env` to version control. It's in `.gitignore`.

---

## Running Tests

```bash
# Run all tests
pytest -q

# Run specific test file
pytest tests/test_agents.py -v

# Run with coverage
pytest --cov=aegis --cov-report=term-missing
```

### Test Results

```bash
pytest -q
# 67 passed, 78 warnings in 7.95s
```

### Test Coverage

| Module | Tests | Status |
|--------|-------|--------|
| Agents | 4 | ✅ |
| Cache | 16 | ✅ |
| Conversation | 2 | ✅ |
| Core | 2 | ✅ |
| Evidence | 21 | ✅ |
| GitHub | 14 | ✅ |
| Orchestrator | 7 | ✅ |
| Conversation | 2 | ✅ |
| Core | 2 | ✅ |
| Evidence | 21 | ✅ |
| **Total** | **67** | **✅ Passed** |

### Warnings

```
78 warnings (primarily datetime.utcnow() deprecation in Pydantic)
```

> **Note**: Warnings are primarily `datetime.utcnow()` deprecation in Pydantic v2. Not actionable for this prototype.

---

## API Reference

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check |
| `GET` | `/api/dashboard` | Dashboard statistics |
| `POST` | `/api/investigations` | Create from GitHub issue |
| `POST` | `/api/investigations/manual` | Create from manual entry |
| `GET` | `/api/investigations` | List investigations |
| `GET` | `/api/investigations/{id}` | Get investigation |
| `POST` | `/api/investigations/{id}/approve` | Approve action |
| `POST` | `/api/investigations/{id}/reject` | Reject action |
| `POST` | `/api/investigations/{id}/execute` | Mark executed |

### Request/Response Examples

#### Create Investigation (GitHub)

```bash
POST /api/investigations
{
  "owner": "microsoft",
  "repo": "vscode",
  "issue_number": 12345
}
```

**Response:**
```json
{
  "case_id": "case-1795990311279-3e79765d",
  "source_type": "github",
  "source_ref": "microsoft/vscode#12345",
  "issue_title": "Login fails on Safari",
  "approval_status": "PENDING",
  "triage_output": {...},
  "investigation_output": {...},
  "router_output": {...},
  "action_output": {...},
  "final_report": "# AEGIS Investigation Report
..."
}
```

#### Create Investigation (Manual)

```bash
POST /api/investigations/manual
{
  "title": "Login timeout on mobile",
  "description": "Users experience timeout on iOS Safari",
  "labels": ["bug", "mobile"]
}
```

### Approve / Reject / Execute

```bash
# Approve
POST /api/investigations/{case_id}/approve
{"comment": "Approved for development"}

# Reject
POST /api/investigations/{case_id}/reject
{"comment": "Not a valid issue"}

# Execute
POST /api/investigations/{case_id}/execute
```

---

## Deployment

### Render Deployment

See detailed guide: [RENDER_DEPLOYMENT.md](RENDER_DEPLOYMENT.md)

#### Quick Deploy

1. Push to GitHub
2. Create Web Service on Render
3. Build: `pip install -r requirements.txt`
4. Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`
5. Add environment variables in Render dashboard

#### Required Environment Variables

```bash
# For Gemini
LLM_PROVIDER=gemini
GEMINI_API_KEY=<your-google-ai-studio-key>
GEMINI_MODEL=gemini-3.5-flash-lite
GITHUB_TOKEN=<optional>

# For Anthropic
LLM_PROVIDER=anthropic
LLM_API_KEY=<your-key>
LLM_BASE_URL=https://api.anthropic.com
LLM_MODEL=claude-3-5-sonnet-latest
GITHUB_TOKEN=<optional>
```

#### Build & Start Commands

```bash
# Build
pip install -r requirements.txt

# Start
uvicorn app:app --host 0.0.0.0 --port $PORT
```

#### Health Check

```
GET /health
```

Returns: `{"status":"healthy","service":"AEGIS Copilot"}`

### SQLite Limitation on Render

> ⚠️ **Important**: Render's free tier uses ephemeral storage. The SQLite database (`aegis.db`) will be reset on every deploy/restart. Investigation history will not persist across deploys.

**Persistence limitation**: AEGIS currently supports SQLite only. PostgreSQL support requires a database-layer migration and is not implemented yet.

---

## Roadmap

### Phase 1 --- GitHub Module (Current)

| Area | Tasks |
|------|-------|
| **Configuration** | Environment validation, provider selection |
| **Agent Reliability** | Retry logic, structured output validation |
| **GitHub Integration** | Pagination, webhook support, PR support |
| **Orchestration** | PARTIAL status handling, retry logic |
| **Backend** | Retry logic, health checks, observability |
| **Frontend** | Real-time updates, keyboard shortcuts |
| **Testing** | Integration tests, load testing |
| **Security** | Input validation, rate limiting, audit logs |

### Phase 2 --- Business Module (Planned)

| Feature | Description |
|---------|-------------|
| Customer Complaint Input | Email/CRM/web form intake |
| Business Data Integration | CRM, order DB, knowledge base |
| Enterprise Routing | Department/team ownership |
| CRM/Communication | Slack, email, ticketing integration |
| Workflow Automation | Business process orchestration |
| Human-in-the-Loop | Approval chains, escalation |

---

## Screenshots

> **Note**: Screenshots will be added after the next UI iteration. The current dashboard includes:
> - Dark theme dashboard with stats bar
> - Tabbed agent results (Triage/Investigation/Router/Action/Report)
> - Approval workflow (Approve/Reject/Execute)
> - Investigation history with status badges
> - Final markdown report with all agent outputs

---

## Security Considerations

| Aspect | Current Implementation |
|--------|------------------------|
| API Credentials | Loaded through environment variables or a local `.env` file |
| GitHub Token | Optional; sent through the HTTP Authorization header |
| Token Logging | No explicit logging statements found in the inspected application code |
| Input Validation | Pydantic schemas validate request bodies; query parameter validation is limited |
| SQL Injection | Parameterized SQLite queries in the database layer |
| Error Handling | Some API responses expose exception messages; production error sanitization is needed |
| GitHub Rate Limits | HTTP 403/429 detection; automatic retry and backoff are not implemented |
| API Authentication | Application-level authentication and authorization are not currently implemented |

---

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes with tests
4. Run `pytest tests/ -q` (must pass)
5. Submit PR with description

### Code Style

- Python: Black formatting, type hints
- JavaScript: ES6+, no build step
- CSS: Custom properties, BEM-ish naming

---

## License

**License: Not yet specified.** No license file is currently included in this repository.

---

## Acknowledgements

- **Anthropic** --- Claude API for agent reasoning
- **Google** --- Gemini API for agent reasoning
- **GitHub** --- REST API for issue data
- **FastAPI** --- Modern web framework
- **Pydantic** --- Data validation
- **SQLite** --- Embedded database
- **pytest** --- Testing framework

---

<div align="center">

**Built with ❤️ for developers who want AI that actually investigates.**

**[Repository](https://github.com/Saptak20/aegis-copilot)** · **[Issues](https://github.com/Saptak20/aegis-copilot/issues)** · **[Deployment Guide](RENDER_DEPLOYMENT.md)**

</div>
