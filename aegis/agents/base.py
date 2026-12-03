"""Base agent class with standardized input/output contracts."""

from abc import ABC, abstractmethod
from typing import Any, Optional

from aegis.services.conversation import ConversationService
from aegis.models.evidence import AgentOutput, Evidence, ExecutionStatus


class AgentInput:
    """Base input container for agents with evidence support."""

    def __init__(
        self,
        issue: dict[str, Any],
        evidence: list[Any] | None = None,
        **kwargs: Any,
    ) -> None:
        self.issue = issue
        self.evidence = evidence if evidence is not None else []
        self.evidence_map: dict[str, Any] = {}
        for item in self.evidence:
            evidence_id = (
                item.get("evidence_id")
                if isinstance(item, dict)
                else getattr(item, "evidence_id", None)
            )
            if evidence_id:
                self.evidence_map[evidence_id] = item
        for key, value in kwargs.items():
            setattr(self, key, value)

    def get_evidence_by_id(self, evidence_id: str) -> Optional[Any]:
        """Retrieve evidence by ID."""
        return self.evidence_map.get(evidence_id)

    def get_evidence_ids(self) -> set[str]:
        """Return IDs available to this agent."""
        return set(self.evidence_map)


class BaseAgent(ABC):
    """Base class for agents using standardized contracts."""

    def __init__(self, conversation: ConversationService, agent_name: str) -> None:
        self._conversation = conversation
        self.agent_name = agent_name

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        pass

    @property
    @abstractmethod
    def output_schema(self) -> dict:
        pass

    @abstractmethod
    def build_prompt(self, agent_input: AgentInput) -> str:
        pass

    def validate_output(
        self,
        raw_output: dict[str, Any],
        evidence_ids: set[str],
    ) -> tuple[dict[str, Any], list[str]]:
        """Validate common output fields without silently accepting bad references."""
        if not isinstance(raw_output, dict):
            return {}, ["LLM output must be a JSON object"]

        output = dict(raw_output)
        issues: list[str] = []

        confidence = output.get("confidence")
        if confidence is not None:
            try:
                value = float(confidence)
                if not 0.0 <= value <= 1.0:
                    issues.append(f"Confidence out of range [0,1]: {confidence}")
                    value = min(1.0, max(0.0, value))
                output["confidence"] = value
            except (TypeError, ValueError, OverflowError):
                issues.append(f"Invalid confidence value: {confidence}")
                output["confidence"] = 0.5

        refs = output.get("referenced_evidence_ids", [])
        if not isinstance(refs, list):
            issues.append("referenced_evidence_ids must be a list")
            output["referenced_evidence_ids"] = []
        else:
            valid_refs = []
            for evidence_id in refs:
                if evidence_id in evidence_ids:
                    valid_refs.append(evidence_id)
                else:
                    issues.append(f"Referenced evidence ID not found: {evidence_id}")
            output["referenced_evidence_ids"] = list(dict.fromkeys(valid_refs))

        return output, issues

    def run(self, agent_input: AgentInput) -> dict[str, Any]:
        """Execute the agent with standardized input/output."""
        evidence_ids = agent_input.get_evidence_ids()

        try:
            prompt = self.build_prompt(agent_input)
            raw_output = self._conversation.structured_response(
                messages=[{"role": "user", "content": prompt}],
                schema=self.output_schema,
                system_prompt=self.system_prompt,
            )
        except Exception as exc:
            return AgentOutput(
                agent_name=self.agent_name,
                execution_status=ExecutionStatus.FAILED,
                missing_information=[f"LLM call failed: {exc}"],
                issues_encountered=[str(exc)],
                recommended_next_action="Retry agent or check LLM connectivity",
            ).model_dump()

        validated, issues = self.validate_output(raw_output, evidence_ids)
        status = ExecutionStatus.PARTIAL if issues else ExecutionStatus.SUCCESS
        return AgentOutput(
            agent_name=self.agent_name,
            execution_status=status,
            structured_output=validated,
            referenced_evidence_ids=validated.get("referenced_evidence_ids", []),
            missing_information=validated.get("missing_information", []),
            issues_encountered=issues,
            recommended_next_action="Review validation issues" if issues else None,
        ).model_dump()


class TriageInput(AgentInput):
    """Input for Triage Agent."""


class InvestigationInput(AgentInput):
    """Input for Investigation Agent."""

    def __init__(
        self,
        issue: dict[str, Any],
        triage: dict[str, Any],
        evidence: list[Any] | None = None,
    ) -> None:
        super().__init__(issue, evidence)
        self.triage = triage


class RouterInput(AgentInput):
    """Input for Router Agent."""

    def __init__(
        self,
        issue: dict[str, Any],
        investigation: dict[str, Any],
        evidence: list[Any] | None = None,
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
        evidence: list[Any] | None = None,
    ) -> None:
        super().__init__(issue, evidence)
        self.investigation = investigation
        self.router = router
