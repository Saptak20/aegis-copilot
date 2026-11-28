"""CaseInput model for the Triage Agent input contract."""

from pydantic import BaseModel, ConfigDict, field_validator
from typing import Any, Dict

from ..validation.validators import non_empty_str_validator


class CaseInput(BaseModel):
    """Input contract for the Triage Agent.

    Attributes:
        case_id: Unique case identifier (non-empty, non-whitespace).
        complaint_text: Raw customer complaint (non-empty, non-whitespace).
        available_case_info: System-provided context (required, empty dict valid).
    """

    model_config = ConfigDict(
        extra="forbid",
    )

    case_id: str
    complaint_text: str
    available_case_info: Dict[str, Any]

    @field_validator("case_id", mode="before")
    @classmethod
    def validate_case_id(cls, v: str) -> str:
        return non_empty_str_validator(v)

    @field_validator("complaint_text", mode="before")
    @classmethod
    def validate_complaint_text(cls, v: str) -> str:
        return non_empty_str_validator(v)

    @field_validator("available_case_info", mode="before")
    @classmethod
    def validate_available_case_info(cls, v: Any) -> Dict[str, Any]:
        if not isinstance(v, dict):
            raise ValueError("available_case_info must be a dictionary")
        return v