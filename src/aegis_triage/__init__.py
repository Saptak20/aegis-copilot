"""AEGIS Triage Agent — Contract Definitions, Core Logic, and API."""

from .contracts import (
    IssueCategory,
    Priority,
    EntityType,
    EntitySource,
    Entity,
    CaseInput,
    TriageResult,
)
from .agent import run_triage
from .main import app

__all__ = [
    "IssueCategory",
    "Priority",
    "EntityType",
    "EntitySource",
    "Entity",
    "CaseInput",
    "TriageResult",
    "run_triage",
    "app",
]

__version__ = "0.1.0"