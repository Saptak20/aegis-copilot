"""FastAPI routes for AEGIS."""

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
from pathlib import Path

from aegis.config import Settings, ConfigurationError
from aegis.db.database import get_database, reset_database
from aegis.orchestrator.engine import Orchestrator, get_orchestrator
from aegis.services.github import GitHubClient, GitHubError
from aegis.api.schemas import (
    IssueInput,
    ManualIssueInput,
    ApprovalInput,
    InvestigationResponse,
    DashboardStats,
)


app = FastAPI(title="AEGIS Copilot", version="1.0.0")

# Static files and templates
BASE_DIR = Path(__file__).resolve().parent.parent.parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "static"  # We'll use static for both

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# Initialize services lazily
_settings: Settings | None = None
_orchestrator: Orchestrator | None = None
_github_client: GitHubClient | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        try:
            _settings = Settings.from_environment()
        except ConfigurationError as e:
            raise HTTPException(status_code=500, detail=str(e))
    return _settings


def get_orch() -> Orchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = get_orchestrator(get_settings())
    return _orchestrator


def get_github() -> GitHubClient:
    global _github_client
    if _github_client is None:
        _github_client = GitHubClient(get_settings())
    return _github_client


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "AEGIS Copilot"}


@app.get("/api/dashboard", response_model=DashboardStats)
async def get_dashboard():
    """Get dashboard statistics and recent cases."""
    db = get_database(get_settings().database_path)
    cases = db.list_investigations(limit=20)
    total = db.list_investigations(limit=1000)

    pending = sum(1 for c in total if c.get("approval_status") == "PENDING")
    approved = sum(1 for c in total if c.get("approval_status") == "APPROVED")
    rejected = sum(1 for c in total if c.get("approval_status") == "REJECTED")
    executed = sum(1 for c in total if c.get("execution_status") == "EXECUTED")

    return DashboardStats(
        total_cases=len(total),
        pending_approval=pending,
        approved=approved,
        rejected=rejected,
        executed=executed,
        recent_cases=[InvestigationResponse(**c) for c in cases],
    )


@app.post("/api/investigations", response_model=InvestigationResponse)
async def create_investigation(input_data: IssueInput):
    """Create a new investigation from a GitHub issue."""
    try:
        github = get_github()
        issue = github.fetch_issue(input_data.owner, input_data.repo, input_data.issue_number)
        source_ref = f"{input_data.owner}/{input_data.repo}#{input_data.issue_number}"
    except GitHubError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"GitHub error: {str(e)}")

    orch = get_orch()
    try:
        investigation = orch.run_investigation(issue, source_type="github", source_ref=source_ref)
        return InvestigationResponse(**investigation)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Investigation failed: {str(e)}")


@app.post("/api/investigations/manual", response_model=InvestigationResponse)
async def create_manual_investigation(input_data: ManualIssueInput):
    """Create a new investigation from manual entry (fallback when GitHub unavailable)."""
    issue = {
        "title": input_data.title,
        "body": input_data.description,
        "state": "open",
        "labels": input_data.labels,
        "author": input_data.author,
        "created_at": datetime.now().isoformat(),
        "comments": [],
    }

    orch = get_orch()
    try:
        investigation = orch.run_investigation(issue, source_type="manual", source_ref=None)
        return InvestigationResponse(**investigation)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Investigation failed: {str(e)}")


@app.get("/api/investigations", response_model=list[InvestigationResponse])
async def list_investigations(limit: int = 50, offset: int = 0):
    """List all investigations."""
    db = get_database(get_settings().database_path)
    cases = db.list_investigations(limit=limit, offset=offset)
    return [InvestigationResponse(**c) for c in cases]


@app.get("/api/investigations/{case_id}", response_model=InvestigationResponse)
async def get_investigation(case_id: str):
    """Get a single investigation by case ID."""
    db = get_database(get_settings().database_path)
    investigation = db.get_investigation(case_id)
    if not investigation:
        raise HTTPException(status_code=404, detail="Investigation not found")
    return InvestigationResponse(**investigation)


@app.post("/api/investigations/{case_id}/approve", response_model=InvestigationResponse)
async def approve_investigation(case_id: str, input_data: ApprovalInput):
    """Approve an investigation's proposed action."""
    orch = get_orch()
    try:
        investigation = orch.approve_investigation(case_id, input_data.comment)
        return InvestigationResponse(**investigation)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/investigations/{case_id}/reject", response_model=InvestigationResponse)
async def reject_investigation(case_id: str, input_data: ApprovalInput):
    """Reject an investigation's proposed action."""
    orch = get_orch()
    try:
        investigation = orch.reject_investigation(case_id, input_data.comment)
        return InvestigationResponse(**investigation)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/investigations/{case_id}/execute", response_model=InvestigationResponse)
async def execute_investigation(case_id: str):
    """Mark an approved investigation as executed."""
    orch = get_orch()
    try:
        investigation = orch.execute_action(case_id)
        return InvestigationResponse(**investigation)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Serve the frontend
@app.get("/", response_class=HTMLResponse)
async def serve_frontend(request: Request):
    """Serve the main dashboard HTML."""
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return HTMLResponse(content=index_path.read_text())
    return HTMLResponse(content="<h1>AEGIS Copilot</h1><p>Frontend not built. Run setup to generate static files.</p>")

# Need datetime import
from datetime import datetime