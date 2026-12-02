"""Base agent class with standardized input/output contracts."""

from abc import ABC, abstractmethod
from typing import Any, Optional
from aegis.services.conversation import ConversationService
from aegis.models.evidence import (
    AgentOutput,
    Evidence,
    Finding,
    SourceRef,
    ExecutionStatus,
    FindingType,
)


class AgentInput:
    """Base input container for agents with evidence support."""

    def __init__(
        self,
        issue: dict[str, Any],
        evidence: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> None:
        self.issue = issue
        self.evidence = evidence or []
        self.evidence_map = {e.get("evidence_id"): e for e in self.evidence if e.get("evidence_id")}
        # Allow extra attributes for agent-specific context
        for k, v in kwargs.items():
            setattr(self, k, v)

    def get_evidence_by_id(self, evidence_id: str) -> Optional[dict[str, Any]]:
        """Retrieve evidence by ID."""
        return self.evidence_map.get(evidence_id)

    def get_evidence_ids(self) -> set[str]:
        """Get all available evidence IDs."""
        return set(self.evidence_map.keys())


class BaseAgent(ABC):
    """Base class for all AEGIS agents with standardized contracts."""

    def __init__(self, conversation: ConversationService, agent_name: str) -> None:
        self._conversation = conversation
        self.agent_name = agent_name

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """System prompt for the agent."""
        pass

    @property
    @abstractmethod
    def output_schema(self) -> dict:
        """JSON schema for the agent's structured output."""
        pass

    @abstractmethod
    def build_prompt(self, agent_input: AgentInput) -> str:
        """Build the user prompt from structured input."""
        pass

    def validate_output(
        self,
        raw_output: dict[str, Any],
        evidence_ids: set[str],
    ) -> tuple[dict[str, Any], list[str]]:
        """Validate and repair agent output. Returns (validated_output, issues)."""
        issues = []

        # Validate confidence bounds
        confidence = raw_output.get("confidence")
        if confidence is not None:
            try:
                conf_val = float(confidence)
                if not (0.0 <= conf_val <= 1.0):
                    issues.append(f"Confidence out of range [0,1]: {confidence}")
                    raw_output["confidence"] = max(0.0, min(1.0, conf_val))
            except (ValueError, TypeError):
                issues.append(f"Invalid confidence value: {confidence}")
                raw_output["confidence"] = 0.5

        return raw_output, issues

    def run(self, agent_input: AgentInput) -> dict[str, Any]:
        """Execute the agent with standardized input/output."""
        evidence_ids = agent_input.get_evidence_ids()

        # Build prompt
        prompt = self.build_prompt(agent_input)
        messages: list[dict[str, str]] = [{"role": "user", "content": prompt}]

        # Call LLM with structured output
        try:
            raw_output = self._conversation.structured_response(
                messages=messages,
                schema=self.output_schema,
                system_prompt=self.system_prompt,
            )
        except Exception as e:
            # Return structured failure output
            return {
                "agent_name": self.agent_name,
                "execution_status": "failed",
                "structured_output": {},
                "referenced_evidence_ids": [],
                "missing_information": [f"LLM call failed: {str(e)}"],
                "issues_encountered": [str(e)],
                "recommended_next_action": "Retry agent or check LLM connectivity",
            }

        # Validate and repair output
        validated_output, validation_issues = self.validate_output(raw_output, set())

        # Convert to AgentOutput
        agent_output = {
            "agent_name": self.agent_name,
            "execution_status": "success" if not validation_issues else "partial",
            "structured_output": validated_output,
            "referenced_evidence_ids": [],
            "missing_information": [],
            "issues_encountered": validation_issues,
            "recommended_next_action": None,
        }

        return agent_output


class TriageInput(AgentInput):
    """Input for Triage Agent."""

    def __init__(self, issue: dict[str, Any], evidence: list[dict[str, Any]] | None = None) -> None:
        super().__init__(issue, evidence)


class InvestigationInput(AgentInput):
    """Input for Investigation Agent."""

    def __init__(
        self,
        issue: dict[str, Any],
        triage: dict[str, Any],
        evidence: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(issue, evidence)
        self.triage = triage


class RouterInput(AgentInput):
    """Input for Router Agent."""

    def __init__(
        self,
        issue: dict[str, Any],
        investigation: dict[str, Any],
        evidence: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(issue, evidence)
        self.investigation = investigation


class ActionInput(AgentInput):
    """Input for Action Agent."""

    def __init__(
        self,
        issue: dict[str, Any],
        investigation: dict[str, Any],
        router: dict[str, Any],
        evidence: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(issue, evidence)
        self.investigation = investigation
        self.router = router