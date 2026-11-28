# AEGIS Triage Agent — Development Environment Setup

## Python Version
**Recommended**: Python 3.11 (64-bit) — chosen for broad package compatibility.  
*Note: This is a recommendation, not yet an officially mandated project requirement.*

## Virtual Environment
The project uses a local virtual environment at `.venv/`.

### Create (one-time)
```powershell
py -3.11 -m venv .venv
```

### Activate (per session)
```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, use the interpreter directly without activation:
```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest
```

### Deactivate
```powershell
deactivate
```

## Install Dependencies
```powershell
# With activated environment
pip install -r requirements.txt

# Or without activation
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Verify Setup
```powershell
# Check Python version and path
.venv\Scripts\python.exe --version
.venv\Scripts\python.exe -c "import sys; print(sys.executable)"

# Verify packages import
.venv\Scripts\python.exe -c "import pydantic; import pytest; print('OK:', pydantic.__version__, pytest.__version__)"

# Dependency consistency check
.venv\Scripts\python.exe -m pip check
```

## Run Tests
```powershell
# With activated environment
pytest

# Or without activation
.venv\Scripts\python.exe -m pytest
```

## Project Structure (after setup)
```
AEGIS-Triage Agent/
├── .venv/              # Virtual environment (git-ignored)
├── .gitignore          # Git ignore rules
├── requirements.txt    # Direct dependencies
└── SETUP.md           # This file
```

## Notes
- Do not commit `.venv/`, `__pycache__/`, `.pytest_cache/`, or `.env` files.
- FastAPI, LangGraph, and PostgreSQL are **deferred** to later milestones.
- All commands above use `.venv\Scripts\python.exe` explicitly to avoid activation issues.