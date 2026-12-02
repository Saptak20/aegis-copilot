"""Router Agent: Routes issues to the responsible department."""

from typing import Any
from aegis.services.conversation import ConversationService
from aegis.llm.provider import Message
from aegis.models.evidence import (
    SourceRef,
    SourcePlatform,
    EvidenceType,
    Evidence,
    AgentOutput,
    ExecutionStatus,
)


DEPARTMENTS = [
    "Engineering",
    "Backend",
    "Frontend",
    "DevOps",
    "Security",
    "Finance",
    "Customer Support",
    "QA",
]


ROUTER_SYSTEM_PROMPT = f"""You are the Router Agent for AEGIS, an enterprise AI investigation copilot.
Your job is to route investigated issues to the responsible department.

Available departments: {', '.join(DEPARTMENTS)}

You must return a JSON object with EXACTLY these fields:
{{
  "recommended_department": "string",   // Must be one of: {', '.join(DEPARTMENTS)}
  "routing_reason": "string",           // Why this department
  "priority": "string",                 // "P0", "P1", "P2", "P3"
  "supporting_evidence_ids": ["string"], // IDs of evidence supporting this routing
  "confidence": "number",                // 0.0 to 1.0
  "issues_encountered": ["string"]       // Any issues encountered during routing
}}"""

ROUTER_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "recommended_department": {"type": "string", "enum": DEPARTMENTS},
        "routing_reason": {"type": "string"},
        "priority": {"type": "string", "enum": ["P0", "P1", "P2", "P3"]},
        "supporting_evidence_ids": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "issues_encountered": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["recommended_department", "routing_reason", "priority", "supporting_evidence_ids", "confidence", "issues_encountered"],
    "additionalProperties": False
}


class RouterAgent:
    """Agent that routes issues to responsible departments."""

    def __init__(self, conversation) -> None:
        self._conversation = conversation
        self.agent_name = "RouterAgent"

    def _build_prompt(self, issue: dict, investigation: dict, evidence: list | None) -> str:
        """Build the prompt from issue, investigation, and evidence."""
        prompt_parts = [
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            f"Labels: {', '.join(issue.get('labels', [])) or 'None'}",
            "",
            "INVESTIGATION RESULTS:",
            f"Summary: {investigation.get('investigation_summary', 'N/A')}",
            f"Observed Facts: {', '.join(investigation.get('observed_facts', []))}",
            f"Potential Root Causes: {', '.join(investigation.get('potential_root_causes', []))}",
            f"Supporting Evidence IDs: {', '.join(investigation.get('supporting_evidence_ids', []))}",
            f"Contradicting Evidence IDs: {', '.join(investigation.get('contradicting_evidence_ids', []))}",
            f"Missing Information: {', '.join(investigation.get('missing_information', []))}",
        ]

        if issue.get("comments"):
            prompt_parts.append("")
            prompt_parts.append("Comments:")
            for c in issue["comments"][:5]:
                prompt_parts.append(f"  - {c.get('author')}: {c.get('body', '')[:300]}")

        prompt_parts.append("")
        prompt_parts.append("INSTRUCTIONS:")
        prompt_parts.append("1. Route the issue to the most appropriate department based on investigation results.")
        prompt_parts.append("2. Reference specific evidence IDs from the investigation in supporting_evidence_ids.")
        prompt_parts.append("3. Do not invent organizational ownership.")
        prompt_parts.append("4. If ownership is unclear, indicate ambiguity in confidence and issues_encountered.")
        prompt_parts.append("5. Return valid JSON matching the schema exactly.")

        return "\n".join(prompt_parts)

    def _validate_output(self, raw_output: dict, evidence_ids: set) -> dict:
        """Validate and repair router output."""
        # Handle legacy field: if supporting_evidence is provided but not supporting_evidence_ids, copy it
        if "supporting_evidence" in raw_output and "supporting_evidence_ids" not in raw_output:
            raw_output["supporting_evidence_ids"] = raw_output.get("supporting_evidence", [])
        # If both provided, prefer supporting_evidence_ids but keep supporting_evidence for compatibility
        elif "supporting_evidence" in raw_output and "supporting_evidence_ids" in raw_output:
            # Keep both, but ensure they're consistent
            pass

        # Validate required fields
        required_fields = ["recommended_department", "routing_reason", "priority", "supporting_evidence_ids", "confidence", "issues_encountered"]
        for field in required_fields:
            if field not in raw_output:
                if field in ["recommended_department", "routing_reason"]:
                    raw_output[field] = "Unknown"
                elif field == "priority":
                    raw_output[field] = "P2"
                elif field == "supporting_evidence_ids":
                    raw_output[field] = []
                elif field == "confidence":
                    raw_output[field] = 0.5
                elif field == "issues_encountered":
                    raw_output[field] = []

        # Validate department
        if raw_output.get("recommended_department") not in [
            "Engineering", "Backend", "Frontend", "DevOps", "Security",
            "Finance", "Customer Support", "QA"
        ]:
            raw_output["recommended_department"] = "Engineering"

        # Validate priority
        if raw_output.get("priority") not in ["P0", "P1", "P2", "P3"]:
            raw_output["priority"] = "P2"

        # Validate confidence bounds
        confidence = raw_output.get("confidence")
        if confidence is not None:
            try:
                conf_val = float(confidence)
                if not (0.0 <= conf_val <= 1.0):
                    raw_output["confidence"] = max(0.0, min(1.0, conf_val))
            except (ValueError, TypeError):
                raw_output["confidence"] = 0.5
        else:
            raw_output["confidence"] = 0.5

        # Ensure lists
        for field in ["supporting_evidence_ids", "issues_encountered"]:
            if field not in raw_output or not isinstance(raw_output[field], list):
                raw_output[field] = []

        # Validate evidence IDs - filter out invalid IDs and track issues
        supporting_ids = raw_output.get("supporting_evidence_ids", [])
        valid_supporting_ids = []
        issues = raw_output.get("issues_encountered", [])
        for eid in supporting_ids:
            if eid in evidence_ids:
                valid_supporting_ids.append(eid)
            else:
                issues.append(f"Referenced evidence ID not found: {eid}")
        raw_output["supporting_evidence_ids"] = valid_supporting_ids

        # Preserve legacy field for backward compatibility - keep in sync with filtered IDs
        if "supporting_evidence" in raw_output:
            # Ensure supporting_evidence_ids is also populated for consistency
            if "supporting_evidence_ids" not in raw_output or not raw_output["supporting_evidence_ids"]:
                raw_output["supporting_evidence_ids"] = raw_output.get("supporting_evidence", [])
        elif "supporting_evidence_ids" in raw_output and "supporting_evidence" not in raw_output:
            # If only new field exists, create legacy field for compatibility
            raw_output["supporting_evidence"] = raw_output.get("supporting_evidence_ids", [])

        # Sync legacy field with filtered IDs
        raw_output["supporting_evidence"] = raw_output.get("supporting_evidence_ids", [])

        return raw_output

    def run(self, issue: dict, investigation: dict) -> dict:
        """Route the issue based on investigation results."""
        prompt = self._build_prompt(issue, investigation, None)

        messages = [{"role": "user", "content": prompt}]
        try:
            raw_output = self._conversation.structured_response(
                messages=[{"role": "user", "content": prompt}],
                schema=ROUTER_JSON_SCHEMA,
                system_prompt=ROUTER_SYSTEM_PROMPT,
            )
        except Exception as e:
            return {
                "recommended_department": "Engineering",
                "routing_reason": f"Routing failed: {str(e)}",
                "priority": "P2",
                "supporting_evidence_ids": [],
                "confidence": 0.0,
                "issues_encountered": [str(e)],
            }

        # Validate and repair
        evidence_ids = set(investigation.get("supporting_evidence_ids", [])) | set(investigation.get("contradicting_evidence_ids", []))
        validated_output = self._validate_output(raw_output, evidence_ids)

        # Build AgentOutput model internally for validation/structure
        supporting_evidence = validated_output.get("supporting_evidence", validated_output.get("supporting_evidence_ids", []))
        supporting_evidence_ids = validated_output.get("supporting_evidence_ids", validated_output.get("supporting_evidence", []))

        # Determine execution status based on issues encountered
        issues_encountered = validated_output.get("issues_encountered", [])
        execution_status = ExecutionStatus.SUCCESS if not issues_encountered else ExecutionStatus.PARTIAL

        # Build AgentOutput model internally for validation/structure
        agent_output = AgentOutput(
            agent_name="RouterAgent",
            execution_status=ExecutionStatus.SUCCESS if not issues_encountered else ExecutionStatus.PARTIAL,
            structured_output=validated_output,
            referenced_evidence_ids=supporting_evidence_ids,
            missing_information=[],
            issues_encountered=validated_output.get("issues_encountered", []),
            recommended_next_action="Proceed to action planning",
        )

        # Convert to dict using model_dump
        output_dict = agent_output.model_dump()

        # Add all fields including legacy fields at top level for backward compatibility
        output_dict.update({
            "recommended_department": validated_output.get("recommended_department", "Engineering"),
            "routing_reason": validated_output.get("routing_reason", "Default routing"),
            "priority": validated_output.get("priority", "P2"),
            "supporting_evidence_ids": supporting_evidence_ids,
            "supporting_evidence": supporting_evidence,
            "confidence": validated_output.get("confidence", 0.5),
            "issues_encountered": validated_output.get("issues_encountered", []),
        })

        return output_dict


# Backward compatibility - keep the original for existing tests
ROUTER_SYSTEM_PROMPT = f"""You are the Router Agent for AEGIS, an enterprise AI investigation copilot.
Your job is to route investigated issues to the responsible department.

Available departments: {', '.join(DEPARTMENTS)}

You must return a JSON object with EXACTLY these fields:
{{
  "recommended_department": "string",   // Must be one of: {', '.join(DEPARTMENTS)}
  "routing_reason": "string",           // Why this department
  "priority": "string",                 // "P0", "P1", "P2", "P3"
  "supporting_evidence": ["string"],    // Evidence for the routing decision
  "confidence": "number"                // 0.0 to 1.0
}}"""

ROUTER_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "recommended_department": {"type": "string", "enum": DEPARTMENTS},
        "routing_reason": {"type": "string"},
        "priority": {"type": "string", "enum": ["P0", "P1", "P2", "P3"]},
        "supporting_evidence": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
    },
    "required": ["recommended_department", "routing_reason", "priority", "supporting_evidence", "confidence"],
    "additionalProperties": False
}


class RouterAgentLegacy:
    """Legacy wrapper for backward compatibility with existing tests."""

    def __init__(self, conversation) -> None:
        self._conversation = conversation

    def run(self, issue: dict, investigation: dict) -> dict:
        """Route the issue based on investigation results (legacy format)."""
        prompt_parts = [
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            f"Labels: {', '.join(issue.get('labels', [])) or 'None'}",
            "",
            "INVESTIGATION RESULTS:",
            f"Summary: {investigation.get('investigation_summary', 'N/A')}",
            f"Observed Facts: {', '.join(investigation.get('observed_facts', []))}",
            f"Potential Root Causes: {', '.join(investigation.get('potential_root_causes', []))}",
            f"Supporting Evidence: {', '.join(investigation.get('supporting_evidence', []))}",
            f"Missing Information: {', '.join(investigation.get('missing_information', []))}",
        ]

        user_message = "\n".join(prompt_parts)

        messages = [{"role": "user", "content": user_message}]
        result = self._conversation.structured_response(messages, ROUTER_JSON_SCHEMA, ROUTER_SYSTEM_PROMPT)
        return result