"""Triage Agent: classifies and prioritizes incoming issues."""

from typing import Any

from aegis.services.conversation import ConversationService
from aegis.agents.base import TriageInput
from aegis.models.evidence import (
    AgentOutput,
    Evidence,
    EvidenceType,
    ExecutionStatus,
    SourcePlatform,
    SourceRef,
    stable_evidence_id,
)


TRIAGE_SYSTEM_PROMPT = """You are the Triage Agent for AEGIS, an enterprise AI investigation copilot.
Analyze the supplied issue and classify it using only the provided information.
Return one JSON object matching the supplied schema. Do not invent facts or evidence IDs.
Use only evidence IDs present in the prompt. Report unknowns in missing_information."""


TRIAGE_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "category": {"type": "string"},
        "severity": {"type": "string", "enum": ["critical", "high", "medium", "low"]},
        "priority": {"type": "string", "enum": ["P0", "P1", "P2", "P3"]},
        "summary": {"type": "string"},
        "symptoms": {"type": "array", "items": {"type": "string"}},
        "potential_impact": {"type": "string"},
        "supporting_evidence_ids": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "missing_information": {"type": "array", "items": {"type": "string"}},
        "issues_encountered": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "category", "severity", "priority", "summary", "symptoms",
        "potential_impact", "supporting_evidence_ids", "confidence",
        "missing_information", "issues_encountered",
    ],
    "additionalProperties": False,
}


TRIAGE_LEGACY_SYSTEM_PROMPT = """You are the Triage Agent for AEGIS.
Return JSON with category, severity, priority, summary, symptoms, potential_impact,
supporting_evidence, and confidence. Do not invent facts."""


TRIAGE_LEGACY_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "category": {"type": "string"},
        "severity": {"type": "string", "enum": ["critical", "high", "medium", "low"]},
        "priority": {"type": "string", "enum": ["P0", "P1", "P2", "P3"]},
        "summary": {"type": "string"},
        "symptoms": {"type": "array", "items": {"type": "string"}},
        "potential_impact": {"type": "string"},
        "supporting_evidence": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
    },
    "required": [
        "category", "severity", "priority", "summary", "symptoms",
        "potential_impact", "supporting_evidence", "confidence",
    ],
    "additionalProperties": False,
}


class TriageAgent:
    """Agent that classifies and triages incoming issues."""

    def __init__(self, conversation: ConversationService) -> None:
        self._conversation = conversation
        self.agent_name = "TriageAgent"

    @property
    def system_prompt(self) -> str:
        return TRIAGE_SYSTEM_PROMPT

    @property
    def output_schema(self) -> dict:
        return TRIAGE_JSON_SCHEMA

    def _build_evidence(
        self, issue: dict[str, Any], evidence: list[Any] | None
    ) -> list[Evidence]:
        platform = SourcePlatform.GITHUB if issue.get("html_url") else SourcePlatform.MANUAL
        source_id = str(issue.get("html_url") or issue.get("number") or issue.get("title") or "unknown")
        source_ref = SourceRef(
            platform=platform,
            source_id=source_id,
            original_url=issue.get("html_url"),
            author=issue.get("author"),
            original_timestamp=issue.get("created_at"),
        )
        items: list[Evidence] = []

        def add(kind: EvidenceType, content: str, ref: SourceRef = source_ref,
                timestamp: Any = None) -> None:
            if not isinstance(content, str) or not content.strip():
                return
            items.append(Evidence(
                evidence_id=stable_evidence_id(ref.platform.value, ref.source_id, kind.value, content),
                source_ref=ref,
                evidence_type=kind,
                content=content,
                source_timestamp=timestamp,
            ))

        add(EvidenceType.ISSUE_TITLE, issue.get("title", ""), timestamp=issue.get("created_at"))
        add(EvidenceType.ISSUE_BODY, issue.get("body", issue.get("description", "")), timestamp=issue.get("created_at"))

        for index, comment in enumerate((issue.get("comments") or [])[:5]):
            comment_ref = SourceRef(
                platform=platform,
                source_id=f"{source_id}#comment-{comment.get('id', index)}",
                original_url=(
                    f"{issue.get('html_url')}#issuecomment-{comment.get('id', index)}"
                    if issue.get("html_url") else None
                ),
                author=comment.get("author"),
                original_timestamp=comment.get("created_at"),
            )
            add(EvidenceType.ISSUE_COMMENT, comment.get("body", ""), comment_ref, comment.get("created_at"))

        labels = issue.get("labels") or []
        label_names = [
            label.get("name", "") if isinstance(label, dict) else str(label)
            for label in labels
        ]
        if label_names:
            add(EvidenceType.ISSUE_LABEL, f"Labels: {', '.join(label_names)}")

        for item in evidence or []:
            try:
                if isinstance(item, Evidence):
                    parsed = item
                elif isinstance(item, dict):
                    parsed = Evidence.model_validate(item)
                else:
                    continue
                if parsed.evidence_id not in {e.evidence_id for e in items}:
                    items.append(parsed)
            except Exception:
                # Malformed external evidence is not passed to the LLM.
                continue
        return items

    def _extract_evidence_ids(self, evidence_list: list[Evidence]) -> list[str]:
        return [item.evidence_id for item in evidence_list]

    def _build_prompt(self, agent_input: Any, evidence_list: list[Evidence] | None = None) -> str:
        issue = agent_input.issue
        evidence_list = evidence_list if evidence_list is not None else self._build_evidence(
            issue, getattr(agent_input, "evidence", None)
        )
        lines = [
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            f"State: {issue.get('state', 'N/A')}",
            f"Labels: {', '.join(str(x.get('name', '')) if isinstance(x, dict) else str(x) for x in issue.get('labels', [])) or 'None'}",
            f"Author: {issue.get('author', 'N/A')}",
            "",
            "AVAILABLE EVIDENCE:",
        ]
        lines.extend(
            f"[{item.evidence_id}] {item.evidence_type.value}: {item.excerpt or item.content[:200]}"
            for item in evidence_list
        )
        lines.extend([
            "",
            "INSTRUCTIONS:",
            "1. Classify the issue and explain its likely impact.",
            "2. Use only the evidence IDs listed above.",
            "3. Distinguish observed symptoms from assumptions.",
            "4. Report missing information and issues encountered.",
            "5. Return JSON matching the schema exactly.",
        ])
        return "\n".join(lines)

    def _validate_output(
        self, raw_output: dict[str, Any], evidence_ids: set[str]
    ) -> tuple[dict[str, Any], list[str]]:
        output = dict(raw_output) if isinstance(raw_output, dict) else {}
        issues: list[str] = []
        defaults: dict[str, Any] = {
            "category": "unknown", "severity": "medium", "priority": "P2",
            "summary": "Triage output incomplete", "symptoms": [],
            "potential_impact": "Unknown", "supporting_evidence_ids": [],
            "confidence": 0.5, "missing_information": [],
            "issues_encountered": [],
        }
        for field, default in defaults.items():
            if field not in output or output[field] is None:
                issues.append(f"Missing or null required field: {field}")
                output[field] = default

        if output["severity"] not in {"critical", "high", "medium", "low"}:
            issues.append(f"Invalid severity: {output['severity']}")
            output["severity"] = "medium"
        if output["priority"] not in {"P0", "P1", "P2", "P3"}:
            issues.append(f"Invalid priority: {output['priority']}")
            output["priority"] = "P2"

        for field in ("symptoms", "supporting_evidence_ids", "missing_information", "issues_encountered"):
            if not isinstance(output[field], list):
                issues.append(f"{field} must be a list")
                output[field] = []

        try:
            confidence = float(output["confidence"])
            if not 0.0 <= confidence <= 1.0:
                issues.append(f"Confidence out of range [0,1]: {confidence}")
                confidence = min(1.0, max(0.0, confidence))
            output["confidence"] = confidence
        except (TypeError, ValueError, OverflowError):
            issues.append(f"Invalid confidence value: {output['confidence']}")
            output["confidence"] = 0.5

        valid_ids = []
        for evidence_id in output["supporting_evidence_ids"]:
            if evidence_id in evidence_ids:
                valid_ids.append(evidence_id)
            else:
                issues.append(f"Referenced evidence ID not found: {evidence_id}")
        output["supporting_evidence_ids"] = list(dict.fromkeys(valid_ids))
        return output, issues

    def run(self, issue: dict[str, Any] | TriageInput, evidence: list[Any] | None = None) -> dict[str, Any]:
        """Run triage; accepts both the current issue/evidence API and TriageInput."""
        if isinstance(issue, TriageInput):
            agent_input = issue
            issue_data = agent_input.issue
            supplied_evidence = agent_input.evidence
        else:
            issue_data = issue
            supplied_evidence = evidence or []
            agent_input = TriageInput(issue_data, supplied_evidence)

        evidence_list = self._build_evidence(issue_data, supplied_evidence)
        evidence_ids = {item.evidence_id for item in evidence_list}
        prompt = self._build_prompt(agent_input, evidence_list)

        try:
            raw_output = self._conversation.structured_response(
                messages=[{"role": "user", "content": prompt}],
                schema=TRIAGE_JSON_SCHEMA,
                system_prompt=TRIAGE_SYSTEM_PROMPT,
            )
        except Exception as exc:
            return AgentOutput(
                agent_name=self.agent_name,
                execution_status=ExecutionStatus.FAILED,
                missing_information=[f"LLM call failed: {exc}"],
                issues_encountered=[str(exc)],
                recommended_next_action="Retry agent or check LLM connectivity",
            ).model_dump()

        validated, issues = self._validate_output(raw_output, evidence_ids)
        valid_refs = validated["supporting_evidence_ids"]
        agent_output = AgentOutput(
            agent_name=self.agent_name,
            execution_status=ExecutionStatus.PARTIAL if issues else ExecutionStatus.SUCCESS,
            structured_output=validated,
            referenced_evidence_ids=valid_refs,
            missing_information=validated["missing_information"],
            issues_encountered=issues + validated["issues_encountered"],
            recommended_next_action="Review triage validation issues" if issues else "Proceed to investigation",
        ).model_dump()
        agent_output.update({
            "category": validated["category"],
            "severity": validated["severity"],
            "priority": validated["priority"],
            "summary": validated["summary"],
            "symptoms": validated["symptoms"],
            "potential_impact": validated["potential_impact"],
            "supporting_evidence": valid_refs,
            "supporting_evidence_ids": valid_refs,
            "confidence": validated["confidence"],
            "missing_information": validated["missing_information"],
            "issues_encountered": agent_output["issues_encountered"],
        })
        return agent_output


class TriageAgentLegacy:
    """Legacy wrapper retained for callers using the original output schema."""

    def __init__(self, conversation: ConversationService) -> None:
        self._conversation = conversation

    def run(self, issue: dict[str, Any]) -> dict[str, Any]:
        prompt = "\n".join([
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            f"State: {issue.get('state', 'N/A')}",
            f"Labels: {', '.join(str(x) for x in issue.get('labels', [])) or 'None'}",
            f"Author: {issue.get('author', 'N/A')}",
            f"Created: {issue.get('created_at', 'N/A')}",
        ])
        return self._conversation.structured_response(
            [{"role": "user", "content": prompt}],
            TRIAGE_LEGACY_JSON_SCHEMA,
            TRIAGE_LEGACY_SYSTEM_PROMPT,
        )
