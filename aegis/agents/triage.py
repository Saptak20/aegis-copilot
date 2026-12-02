"""Triage Agent: Classifies and prioritizes incoming issues."""

import json
from typing import Any
from aegis.services.conversation import ConversationService
from aegis.llm.provider import Message
from aegis.agents.base import BaseAgent, TriageInput
from aegis.models.evidence import (
    AgentOutput,
    Evidence,
    SourceRef,
    SourcePlatform,
    EvidenceType,
    ExecutionStatus,
)


TRIAGE_SYSTEM_PROMPT = """You are the Triage Agent for AEGIS, an enterprise AI investigation copilot.
Your job is to analyze incoming issues (GitHub issues, customer complaints, etc.) and classify them.

You must return a JSON object with EXACTLY these fields:
{
  "category": "string",          // e.g., "bug", "feature_request", "security", "performance", "usability", "documentation", "infrastructure"
  "severity": "string",          // "critical", "high", "medium", "low"
  "priority": "string",          // "P0", "P1", "P2", "P3"
  "summary": "string",           // One-sentence summary of the issue
  "symptoms": ["string"],        // Observable symptoms/behaviors
  "potential_impact": "string",  // Business/technical impact if unresolved
  "supporting_evidence_ids": ["string"], // IDs of evidence supporting this triage
  "confidence": "number",         // 0.0 to 1.0
  "missing_information": ["string"], // What additional info would help
  "issues_encountered": ["string"]  // Any issues encountered during triage
}"""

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
    "required": ["category", "severity", "priority", "summary", "symptoms", "potential_impact", "supporting_evidence_ids", "confidence", "missing_information", "issues_encountered"],
    "additionalProperties": False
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

    def _build_evidence(self, issue: dict[str, Any], evidence: list[dict] | None) -> list[Evidence]:
        """Create Evidence objects from issue data."""
        evidence_list = []

        # Create source reference for the issue
        source_ref = SourceRef(
            platform="github" if issue.get("html_url") else "manual",
            source_id=issue.get("html_url", issue.get("title", "unknown")),
            original_url=issue.get("html_url"),
            author=issue.get("author"),
            original_timestamp=issue.get("created_at"),
        )

        # Issue body as evidence
        if issue.get("body"):
            evidence_list.append(Evidence(
                source_ref=source_ref,
                evidence_type="issue_body",
                content=issue["body"],
                source_timestamp=issue.get("created_at"),
            ))

        # Issue title as evidence
        if issue.get("title"):
            evidence_list.append(Evidence(
                source_ref=source_ref,
                evidence_type="issue_title",
                content=issue["title"],
                source_timestamp=issue.get("created_at"),
            ))

        # Comments as evidence
        if issue.get("comments"):
            for i, comment in enumerate(issue["comments"][:5]):  # Limit to first 5
                comment_ref = SourceRef(
                    platform="github" if issue.get("html_url") else "manual",
                    source_id=f"{source_ref.source_id}#comment-{i}",
                    original_url=f"{source_ref.original_url}#issuecomment-{comment.get('id', i)}" if source_ref.original_url else None,
                    author=comment.get("author"),
                    original_timestamp=comment.get("created_at"),
                )
                if comment.get("body"):
                    evidence_list.append(Evidence(
                        source_ref=comment_ref,
                        evidence_type="issue_comment",
                        content=comment["body"],
                        source_timestamp=comment.get("created_at"),
                    ))

        # Labels as evidence
        if issue.get("labels"):
            evidence_list.append(Evidence(
                source_ref=source_ref,
                evidence_type="issue_label",
                content=f"Labels: {', '.join(issue['labels'])}",
                source_timestamp=issue.get("created_at"),
            ))

        # Add any additional evidence passed in
        if evidence:
            evidence_list.extend(evidence)

        return evidence_list

    def _extract_evidence_ids(self, evidence_list: list[Evidence]) -> list[str]:
        """Extract evidence IDs from evidence list."""
        return [e.evidence_id for e in evidence_list]

    def _build_prompt(self, agent_input) -> str:
        """Build the prompt from issue data and evidence."""
        issue = agent_input.issue
        evidence = getattr(agent_input, 'evidence', None)

        # Build evidence objects
        evidence_list = self._build_evidence(issue, evidence)
        evidence_ids = self._extract_evidence_ids(evidence_list)

        # Build evidence summary for prompt
        evidence_summary = []
        for ev in evidence_list:
            evidence_summary.append(f"[{ev.evidence_id}] {ev.evidence_type}: {ev.excerpt or ev.content[:100]}")

        prompt_parts = [
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            f"State: {issue.get('state', 'N/A')}",
            f"Labels: {', '.join(issue.get('labels', [])) or 'None'}",
            f"Author: {issue.get('author', 'N/A')}",
            f"Created: {issue.get('created_at', 'N/A')}",
        ]

        if evidence_summary:
            prompt_parts.append("")
            prompt_parts.append("AVAILABLE EVIDENCE:")
            prompt_parts.extend(evidence_summary)
            prompt_parts.append("")
            prompt_parts.append(f"Available Evidence IDs: {', '.join(evidence_ids)}")

        if issue.get("comments"):
            prompt_parts.append("Comments (raw):")
            for c in issue["comments"][:5]:
                prompt_parts.append(f"  - {c.get('author')}: {c.get('body', '')[:200]}")

        prompt_parts.append("")
        prompt_parts.append("INSTRUCTIONS:")
        prompt_parts.append("1. Analyze the issue and classify it.")
        prompt_parts.append("2. Reference specific evidence IDs in your supporting_evidence_ids field.")
        prompt_parts.append("3. Only use evidence IDs that were provided in the Available Evidence IDs list.")
        prompt_parts.append("4. Do not invent evidence, severity, impact, or affected components.")
        prompt_parts.append("5. Report missing information and any issues encountered.")
        prompt_parts.append("6. Return valid JSON matching the schema exactly.")

        return "\n".join(prompt_parts)

    def _validate_output(self, raw_output: dict[str, Any], evidence_ids: set[str]) -> tuple[dict, list[str]]:
        """Validate and repair triage output."""
        issues = []

        # Validate required fields
        required_fields = ["category", "severity", "priority", "summary", "symptoms", "potential_impact", "supporting_evidence_ids", "confidence"]
        for field in required_fields:
            if field not in raw_output:
                issues.append(f"Missing required field: {field}")
                raw_output[field] = None if field != "symptoms" else []

        # Validate severity enum
        if raw_output.get("severity") not in ["critical", "high", "medium", "low"]:
            issues.append(f"Invalid severity: {raw_output.get('severity')}")
            raw_output["severity"] = "medium"

        # Validate priority enum
        if raw_output.get("priority") not in ["P0", "P1", "P2", "P3"]:
            issues.append(f"Invalid priority: {raw_output.get('priority')}")
            raw_output["priority"] = "P2"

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
        else:
            raw_output["confidence"] = 0.5

        # Validate supporting evidence IDs
        supporting_ids = raw_output.get("supporting_evidence_ids", [])
        if not isinstance(supporting_ids, list):
            issues.append("supporting_evidence_ids must be a list")
            raw_output["supporting_evidence_ids"] = []
        else:
            # Validate each evidence ID exists
            for eid in supporting_ids:
                if eid not in evidence_ids:
                    issues.append(f"Referenced evidence ID not found: {eid}")

        # Ensure missing_information and issues_encountered are lists
        for field in ["missing_information", "issues_encountered"]:
            if field not in raw_output or not isinstance(raw_output[field], list):
                raw_output[field] = []
                if field not in raw_output:
                    issues.append(f"Missing field: {field}")

        return raw_output, issues

    def run(self, issue: dict[str, Any], evidence: list | None = None) -> dict[str, Any]:
        """Analyze the issue and return triage results as AgentOutput.

        Args:
            issue: The issue to triage
            evidence: Optional list of evidence (Evidence objects or dicts)

        Returns:
            AgentOutput dict with standardized format
        """
        # Build evidence for validation
        evidence_list = self._build_evidence(issue, evidence)
        evidence_ids = set()
        for e in evidence_list:
            if hasattr(e, 'evidence_id'):
                evidence_ids.add(e.evidence_id)
            elif isinstance(e, dict) and 'evidence_id' in e:
                evidence_ids.add(e['evidence_id'])

        # Build prompt - handle both new and legacy call patterns
        if hasattr(agent_input, 'issue') if 'agent_input' in locals() else False:
            prompt = self._build_prompt(agent_input)
        else:
            # Legacy compatibility: build prompt directly from issue
            agent_input_obj = type('AgentInput', (), {'issue': issue, 'evidence': evidence or []})()
            prompt = self._build_prompt(agent_input_obj)

        # Call LLM
        messages = [{"role": "user", "content": prompt}]
        try:
            raw_output = self._conversation.structured_response(
                messages=messages,
                schema=TRIAGE_JSON_SCHEMA,
                system_prompt=TRIAGE_SYSTEM_PROMPT,
            )
        except Exception as e:
            return {
                "agent_name": "TriageAgent",
                "execution_status": "failed",
                "structured_output": {},
                "referenced_evidence_ids": [],
                "missing_information": [f"LLM call failed: {str(e)}"],
                "issues_encountered": [str(e)],
                "recommended_next_action": "Retry agent or check LLM connectivity",
            }

        # Validate and repair
        evidence_ids = set()
        for e in self._build_evidence(issue, evidence):
            if hasattr(e, 'evidence_id'):
                evidence_ids.add(e.evidence_id)
            elif isinstance(e, dict) and 'evidence_id' in e:
                evidence_ids.add(e['evidence_id'])

        validated_output, issues = self._validate_output(raw_output, evidence_ids)

        # Convert to AgentOutput
        evidence_ids_referenced = raw_output.get("supporting_evidence_ids", [])
        valid_evidence_ids = [eid for eid in evidence_ids_referenced if eid in evidence_ids]

        # Build AgentOutput model internally for validation/structure
        agent_output = AgentOutput(
            agent_name="TriageAgent",
            execution_status=ExecutionStatus.SUCCESS if not issues else ExecutionStatus.PARTIAL,
            structured_output=validated_output,
            referenced_evidence_ids=valid_evidence_ids,
            missing_information=raw_output.get("missing_information", []),
            issues_encountered=issues,
            recommended_next_action="Proceed to investigation" if not issues else "Review issues and re-run triage",
        )

        # Convert to dict using model_dump
        output_dict = agent_output.model_dump()

        # Add legacy fields at top level for backward compatibility
        output_dict.update({
            "category": validated_output.get("category"),
            "severity": validated_output.get("severity"),
            "priority": validated_output.get("priority"),
            "summary": validated_output.get("summary"),
            "symptoms": validated_output.get("symptoms", []),
            "potential_impact": validated_output.get("potential_impact", ""),
            "supporting_evidence": validated_output.get("supporting_evidence_ids", []),
            "confidence": validated_output.get("confidence", 0.5),
        })

        return output_dict


# Backward compatibility - keep the original TRIAGE_SYSTEM_PROMPT and TRIAGE_JSON_SCHEMA for existing tests
TRIAGE_SYSTEM_PROMPT = """You are the Triage Agent for AEGIS, an enterprise AI investigation copilot.
Your job is to analyze incoming issues (GitHub issues, customer complaints, etc.) and classify them.

You must return a JSON object with EXACTLY these fields:
{
  "category": "string",          // e.g., "bug", "feature_request", "security", "performance", "usability", "documentation", "infrastructure"
  "severity": "string",          // "critical", "high", "medium", "low"
  "priority": "string",          // "P0", "P1", "P2", "P3"
  "summary": "string",           // One-sentence summary of the issue
  "symptoms": ["string"],        // Observable symptoms/behaviors
  "potential_impact": "string",  // Business/technical impact if unresolved
  "supporting_evidence": ["string"], // Specific quotes/references from the issue
  "confidence": "number"         // 0.0 to 1.0
}"""

TRIAGE_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "category": {"type": "string"},
        "severity": {"type": "string", "enum": ["critical", "high", "medium", "low"]},
        "priority": {"type": "string", "enum": ["P0", "P1", "P2", "P3"]},
        "summary": {"type": "string"},
        "symptoms": {"type": "array", "items": {"type": "string"}},
        "potential_impact": {"type": "string"},
        "supporting_evidence": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
    },
    "required": ["category", "severity", "priority", "summary", "symptoms", "potential_impact", "supporting_evidence", "confidence"],
    "additionalProperties": False
}


class TriageAgentLegacy:
    """Legacy wrapper for backward compatibility with existing tests."""

    def __init__(self, conversation: ConversationService) -> None:
        self._conversation = conversation

    def run(self, issue: dict[str, Any]) -> dict[str, Any]:
        """Analyze the issue and return triage results (legacy format)."""
        prompt_parts = [
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            f"State: {issue.get('state', 'N/A')}",
            f"Labels: {', '.join(issue.get('labels', [])) or 'None'}",
            f"Author: {issue.get('author', 'N/A')}",
            f"Created: {issue.get('created_at', 'N/A')}",
        ]

        if issue.get("comments"):
            prompt_parts.append("Comments:")
            for c in issue["comments"][:5]:
                prompt_parts.append(f"  - {c.get('author')}: {c.get('body', '')[:200]}")

        user_message = "\n".join(prompt_parts)

        messages = [{"role": "user", "content": user_message}]
        result = self._conversation.structured_response(messages, TRIAGE_JSON_SCHEMA, TRIAGE_SYSTEM_PROMPT)
        return result