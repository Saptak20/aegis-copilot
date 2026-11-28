"""TriageResult model for the Triage Agent output contract."""

from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Any, List

from ..validation.validators import non_empty_str_validator
from .enums import IssueCategory, Priority
from .entity import Entity


class TriageResult(BaseModel):
    """Output contract for the Triage Agent.

    Attributes:
        issue_category: Classified issue category (one of 10 approved values).
        summary: Concise, meaning-preserving summary (non-empty, non-whitespace).
        entities: List of extracted entities with provenance.
        priority: Assigned priority level (P0-P3). No automatic fallback for UNCLEAR.
        missing_information: List of actionable information gaps (empty list allowed).
    """

    model_config = ConfigDict(
        extra="forbid",
    )

    issue_category: IssueCategory
    summary: str
    entities: List[Entity]
    priority: Priority
    missing_information: List[str] = Field(default_factory=list)

    @field_validator("summary", mode="before")
    @classmethod
    def validate_summary(cls, v: str) -> str:
        return non_empty_str_validator(v)

    @field_validator("entities", mode="before")
    @classmethod
    def validate_entities(cls, v: Any) -> List[Entity]:
        if not isinstance(v, list):
            raise ValueError("entities must be a list")
        return v

    @field_validator("missing_information", mode="before")
    @classmethod
    def validate_missing_information(cls, v: Any) -> List[str]:
        if not isinstance(v, list):
            raise ValueError("missing_information must be a list")
        for item in v:
            if not isinstance(item, str):
                raise ValueError("missing_information items must be strings")
            if not item.strip():
                raise ValueError("missing_information items must not be empty or whitespace-only")
        return v