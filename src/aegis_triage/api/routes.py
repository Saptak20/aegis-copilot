"""API routes for AEGIS Triage Agent."""

from fastapi import APIRouter

from ..contracts import CaseInput
from ..agent import run_triage
from .schemas import (
    TriageRequest,
    HealthResponse,
)


router = APIRouter(prefix="/api", tags=["triage"])


@router.get("/health", response_model=dict, tags=["health"])
async def health_check() -> dict:
    """Health check endpoint.
    
    Returns the status of the Triage Agent API service.
    """
    return HealthResponse(
        status="healthy",
        service="aegis-triage-agent",
    ).model_dump()


@router.post("/triage", response_model=dict, tags=["triage"])
async def triage_complaint(request: TriageRequest) -> dict:
    """Process a complaint through the triage agent.
    
    Args:
        request: The triage request containing case_id, complaint_text, and available_case_info.
        
    Returns:
        TriageResult with category, summary, entities, priority, and missing_information.
        
    Exceptions are handled by global exception handlers in main.py:
    - ValueError with UNCLEAR -> 422 UNCLEAR_CATEGORY
    - ValueError with technical unknown impact -> 422 TECHNICAL_UNKNOWN_IMPACT
    - ValueError (other) -> 422 VALIDATION_ERROR
    - RequestValidationError -> 422 VALIDATION_ERROR
    - Exception -> 500 INTERNAL_ERROR
    """
    # The request is already validated by Pydantic via TriageRequest
    case_input = CaseInput(
        case_id=request.case_id,
        complaint_text=request.complaint_text,
        available_case_info=request.available_case_info,
    )

    # Call the existing run_triage function
    # Exceptions are handled by global exception handlers in main.py
    result = run_triage(case_input)
    return result.model_dump(mode="json")