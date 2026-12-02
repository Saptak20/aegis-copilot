"""Common evidence models for AEGIS investigation system."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class SourcePlatform(str, Enum):
    """Supported source platforms."""

    GITHUB = "github"
    GITLAB = "gitlab"
    MANUAL = "manual"
    UNKNOWN = "unknown"


class EvidenceType(str, Enum):
    """Types of evidence that can be collected."""

    ISSUE_BODY = "issue_body"
    ISSUE_COMMENT = "issue_comment"
    ISSUE_LABEL = "issue_label"
    ISSUE_TITLE = "issue_title"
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
    """Classification of a finding."""

    FACT = "fact"
    OBSERVATION = "observation"
    HYPOTHESIS = "hypothesis"
    UNKNOWN = "unknown"


class ExecutionStatus(str, Enum):
    """Agent execution status."""

    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    SKIPPED = "skipped"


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
    retrieval_timestamp: datetime = Field(default_factory=datetime.utcnow)
    source_timestamp: Optional[datetime] = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("content")
    @classmethod
    def content_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Evidence content cannot be empty")
        return v

    @field_validator("excerpt")
    @classmethod
    def excerpt_from_content(cls, v: Optional[str], info) -> Optional[str]:
        if v is None:
            # Use model_fields to get content if available
            # This validator runs before content is validated, so we can't access it via info
            pass
        return v

    def model_post_init(self, __context: Any) -> None:
        """Generate excerpt from content if not provided."""
        if self.excerpt is None and self.content:
            self.excerpt = self.content[:200] + ("..." if len(self.content) > 200 else "")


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
    def description_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Finding description cannot be empty")
        return v

    @field_validator("supporting_evidence_ids")
    @classmethod
    def no_duplicate_evidence(cls, v: list[str]) -> list[str]:
        seen = set()
        for eid in v:
            if eid in seen:
                raise ValueError(f"Duplicate evidence ID in supporting evidence: {eid}")
            seen.add(eid)
        return v

    @field_validator("contradicting_evidence_ids")
    @classmethod
    def no_duplicate_contradicting(cls, v: list[str]) -> list[str]:
        seen = set()
        for eid in v:
            if eid in seen:
                raise ValueError(f"Duplicate evidence ID in contradicting evidence: {eid}")
            seen.add(eid)
        return v

    def validate_evidence_refs(self, available_evidence_ids: set[str]) -> list[str]:
        """Validate that all referenced evidence IDs exist."""
        errors = []
        for eid in self.supporting_evidence_ids:
            if eid not in available_evidence_ids:
                errors.append(f"Supporting evidence ID not found: {eid}")
        for eid in self.contradicting_evidence_ids:
            if eid not in available_evidence_ids:
                errors.append(f"Contradicting evidence ID not found: {eid}")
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
    execution_timestamp: datetime = Field(default_factory=datetime.utcnow)

    def validate_evidence_refs(self, available_evidence_ids: set[str]) -> list[str]:
        """Validate that all referenced evidence IDs exist."""
        errors = []
        for eid in self.referenced_evidence_ids:
            if eid not in available_evidence_ids:
                errors.append(f"Referenced evidence ID not found: {eid}")
        return errors