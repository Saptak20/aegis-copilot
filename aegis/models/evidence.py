"""Common evidence models for AEGIS investigation system."""

from datetime import datetime, timezone
from enum import Enum
from hashlib import sha256
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator


class SourcePlatform(str, Enum):
    GITHUB = "github"
    GITLAB = "gitlab"
    MANUAL = "manual"
    AEGIS = "aegis"
    UNKNOWN = "unknown"


class EvidenceType(str, Enum):
    ISSUE_BODY = "issue_body"
    ISSUE_COMMENT = "issue_comment"
    ISSUE_LABEL = "issue_label"
    ISSUE_TITLE = "issue_title"
    TRIAGE_OUTPUT = "triage_output"
    COMMIT_MESSAGE = "commit_message"
    FILE_CONTENT = "file_content"
    LOG_EXCERPT = "log_excerpt"
    ERROR_MESSAGE = "error_message"
    OBSERVATION = "observation"
    USER_REPORT = "user_report"
    SYSTEM_METRIC = "system_metric"
    DOCUMENTATION = "documentation"
    OTHER = "other"


class FindingType(str, Enum):
    FACT = "fact"
    OBSERVATION = "observation"
    HYPOTHESIS = "hypothesis"
    UNKNOWN = "unknown"


class ExecutionStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    SKIPPED = "skipped"


def stable_evidence_id(
    platform: str,
    source_id: str,
    evidence_type: str,
    content: str,
) -> str:
    """Create a deterministic ID for the same source evidence across agents."""
    raw = "\x1f".join((platform, source_id, evidence_type, content))
    return f"ev-{sha256(raw.encode('utf-8')).hexdigest()[:12]}"


class SourceRef(BaseModel):
    """Reference to an external source record."""

    platform: SourcePlatform
    source_id: str
    original_url: Optional[str] = None
    author: Optional[str] = None
    original_timestamp: Optional[datetime] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Evidence(BaseModel):
    """A single piece of evidence collected during investigation."""

    evidence_id: str = Field(default_factory=lambda: f"ev-{uuid4().hex[:12]}")
    source_ref: SourceRef
    evidence_type: EvidenceType
    content: str
    excerpt: Optional[str] = None
    retrieval_timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    source_timestamp: Optional[datetime] = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("content")
    @classmethod
    def content_not_empty(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Evidence content cannot be empty")
        return value

    @model_validator(mode="after")
    def create_excerpt(self) -> "Evidence":
        if self.excerpt is None:
            self.excerpt = self.content[:200] + (
                "..." if len(self.content) > 200 else ""
            )
        return self


class Finding(BaseModel):
    """A finding derived from evidence."""

    finding_id: str = Field(default_factory=lambda: f"fn-{uuid4().hex[:12]}")
    description: str
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    contradicting_evidence_ids: list[str] = Field(default_factory=list)
    finding_type: FindingType = FindingType.UNKNOWN
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)

    @field_validator("description")
    @classmethod
    def description_not_empty(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Finding description cannot be empty")
        return value

    @field_validator("supporting_evidence_ids", "contradicting_evidence_ids")
    @classmethod
    def no_duplicate_evidence(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("Duplicate evidence IDs are not allowed")
        return values

    def validate_evidence_refs(self, available_evidence_ids: set[str]) -> list[str]:
        errors = []
        for evidence_id in self.supporting_evidence_ids:
            if evidence_id not in available_evidence_ids:
                errors.append(f"Supporting evidence ID not found: {evidence_id}")
        for evidence_id in self.contradicting_evidence_ids:
            if evidence_id not in available_evidence_ids:
                errors.append(f"Contradicting evidence ID not found: {evidence_id}")
        return errors


class AgentOutput(BaseModel):
    """Structured output from an agent."""

    agent_name: str
    execution_status: ExecutionStatus = ExecutionStatus.SUCCESS
    structured_output: dict[str, Any] = Field(default_factory=dict)
    referenced_evidence_ids: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    issues_encountered: list[str] = Field(default_factory=list)
    recommended_next_action: Optional[str] = None
    execution_timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    def validate_evidence_refs(self, available_evidence_ids: set[str]) -> list[str]:
        return [
            f"Referenced evidence ID not found: {evidence_id}"
            for evidence_id in self.referenced_evidence_ids
            if evidence_id not in available_evidence_ids
        ]
