"""Pydantic schemas for AEGIS API."""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class IssueInput(BaseModel):
    """Input for creating an investigation from a GitHub issue."""
    owner: str = Field(..., description="Repository owner")
    repo: str = Field(..., description="Repository name")
    issue_number: int = Field(..., gt=0, description="Issue number")


class ManualIssueInput(BaseModel):
    """Input for creating an investigation from manual entry."""
    title: str = Field(..., min_length=1, max_length=500)
    description: str = Field(default="")
    labels: list[str] = Field(default_factory=list)
    author: str = Field(default="manual")


class ApprovalInput(BaseModel):
    """Input for approving/rejecting an investigation."""
    comment: str = Field(default="")


class InvestigationResponse(BaseModel):
    """Response model for investigation data."""
    case_id: str
    source_type: str
    source_ref: Optional[str] = None
    issue_title: Optional[str] = None
    issue_description: Optional[str] = None
    issue_state: Optional[str] = None
    issue_labels: list[str] = Field(default_factory=list)
    issue_author: Optional[str] = None
    issue_created_at: Optional[str] = None
    issue_comments: list[dict] = Field(default_factory=list)
    triage_output: Optional[dict] = None
    investigation_output: Optional[dict] = None
    router_output: Optional[dict] = None
    action_output: Optional[dict] = None
    proposed_action: Optional[dict] = None
    approval_status: str
    approval_comment: Optional[str] = None
    approval_timestamp: Optional[str] = None
    execution_status: str
    execution_timestamp: Optional[str] = None
    final_report: Optional[str] = None
    created_at: float
    updated_at: float


class DashboardStats(BaseModel):
    """Dashboard statistics."""
    total_cases: int
    pending_approval: int
    approved: int
    rejected: int
    executed: int
    recent_cases: list[InvestigationResponse]