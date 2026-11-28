"""API schemas for AEGIS Triage Agent.

This module defines the request/response models for the FastAPI endpoints,
reusing the existing Pydantic contracts from the contracts module.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from ..contracts import (
    CaseInput,
    TriageResult,
    Entity,
    IssueCategory,
    Priority,
    EntityType,
    EntitySource,
)


class TriageRequest(CaseInput):
    """Request model for the triage endpoint.
    
    Inherits from CaseInput to reuse validation logic.
    """
    pass


class ErrorDetail(BaseModel):
    """Structured error detail for error responses."""
    field: Optional[str] = None
    message: str
    code: str


class ErrorResponse(BaseModel):
    """Standardized error response format."""
    model_config = ConfigDict(extra="forbid")
    
    error: str
    message: str
    details: List[ErrorDetail] = Field(default_factory=list)
    request_id: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response."""
    model_config = ConfigDict(extra="forbid")
    
    status: str
    service: str


class TriageResponse(TriageResult):
    """Response model for the triage endpoint.
    
    Inherits from TriageResult to reuse the output contract.
    """
    pass


class SecurityAssessmentInput(BaseModel):
    """Input model for security assessment in available_case_info.
    
    This mirrors the expected structure for the security_assessment
    object in available_case_info.
    """
    model_config = ConfigDict(extra="forbid")
    
    confirmation_status: str
    is_active: bool
    severity: str
    evidence_ids: List[str]


class AvailableCaseInfoInput(BaseModel):
    """Input model for available_case_info structure.
    
    This defines the expected structure for system-provided context.
    """
    model_config = ConfigDict(extra="allow")
    
    payments: Optional[List[Dict[str, Any]]] = None
    orders: Optional[List[Dict[str, Any]]] = None
    customer: Optional[Dict[str, Any]] = None
    invoices: Optional[List[Dict[str, Any]]] = None
    security_assessment: Optional[SecurityAssessmentInput] = None