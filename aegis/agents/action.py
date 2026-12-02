"""Action Agent: Recommends concrete actions based on investigation and routing."""

from typing import Any, Optional
from aegis.services.conversation import ConversationService
from aegis.llm.provider import Message
from aegis.models.evidence import AgentOutput, ExecutionStatus


ACTION_SYSTEM_PROMPT = """You are the Action Agent for AEGIS, an enterprise AI investigation copilot.
Your job is to recommend concrete, actionable steps based on the full investigation and routing.

You must return a JSON object with EXACTLY these fields:
{
  "recommended_action": "string",      // Specific action to take
  "reason": "string",                  // Why this action is recommended
  "responsible_department": "string",  // Department that should execute
  "expected_outcome": "string",        // What success looks like
  "risks": ["string"],                 // Potential risks of this action
  "approval_required": "boolean",      // Whether human approval is needed
  "confidence": "number",              // 0.0 to 1.0
  "issues_encountered": ["string"]      // Any issues encountered during action planning
}"""

ACTION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "recommended_action": {"type": "string"},
        "reason": {"type": "string"},
        "responsible_department": {"type": "string"},
        "expected_outcome": {"type": "string"},
        "risks": {"type": "array", "items": {"type": "string"}},
        "approval_required": {"type": "boolean"},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "issues_encountered": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["recommended_action", "reason", "responsible_department", "expected_outcome", "risks", "approval_required", "confidence", "issues_encountered"],
    "additionalProperties": False
}


class ActionAgent:
    """Agent that recommends concrete actions."""

    def __init__(self, conversation) -> None:
        self._conversation = conversation
        self.agent_name = "ActionAgent"

    def _build_prompt(self, issue: dict, investigation: dict, router: dict) -> str:
        """Build the prompt from issue, investigation, and router outputs."""
        prompt_parts = [
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            "",
            "INVESTIGATION RESULTS:",
            f"Summary: {investigation.get('investigation_summary', 'N/A')}",
            f"Potential Root Causes: {', '.join(investigation.get('potential_root_causes', []))}",
            f"Missing Information: {', '.join(investigation.get('missing_information', []))}",
            "",
            "ROUTING RESULTS:",
            f"Recommended Department: {router.get('recommended_department', 'N/A')}",
            f"Routing Reason: {router.get('routing_reason', 'N/A')}",
            f"Priority: {router.get('priority', 'N/A')}",
        ]

        prompt_parts.append("")
        prompt_parts.append("INSTRUCTIONS:")
        prompt_parts.append("1. Recommend a concrete, actionable step based on the full context.")
        prompt_parts.append("2. The responsible_department should match the router's recommendation where possible.")
        prompt_parts.append("3. Include specific risks and mitigation strategies.")
        prompt_parts.append("4. Indicate whether human approval is required.")
        prompt_parts.append("5. Do not execute production changes or claim an action has been completed.")
        prompt_parts.append("6. Return valid JSON matching the schema exactly.")

        return "\n".join(prompt_parts)

    def _validate_output(self, raw_output: dict) -> dict:
        """Validate and repair action output."""
        # Validate required fields
        required_fields = ["recommended_action", "reason", "responsible_department", "expected_outcome", "risks", "approval_required", "confidence", "issues_encountered"]
        for field in required_fields:
            if field not in raw_output:
                if field == "recommended_action":
                    raw_output[field] = "Investigate further"
                elif field == "reason":
                    raw_output[field] = "Action recommended based on investigation"
                elif field == "responsible_department":
                    raw_output[field] = "Engineering"
                elif field == "expected_outcome":
                    raw_output[field] = "Issue resolved"
                elif field == "risks":
                    raw_output[field] = []
                elif field == "approval_required":
                    raw_output[field] = True
                elif field == "confidence":
                    raw_output[field] = 0.5
                elif field == "issues_encountered":
                    raw_output[field] = []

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

        # Ensure approval_required is boolean
        approval = raw_output.get("approval_required")
        if not isinstance(approval, bool):
            raw_output["approval_required"] = True

        # Ensure lists
        if not isinstance(raw_output.get("risks"), list):
            raw_output["risks"] = []

        if not isinstance(raw_output.get("issues_encountered"), list):
            raw_output["issues_encountered"] = []

        return raw_output

    def run(self, issue: dict, investigation: dict, router: dict) -> dict:
        """Recommend an action based on full context."""
        prompt = self._build_prompt(issue, investigation, router)

        messages = [{"role": "user", "content": prompt}]
        try:
            raw_output = self._conversation.structured_response(
                messages=[{"role": "user", "content": prompt}],
                schema=ACTION_JSON_SCHEMA,
                system_prompt=ACTION_SYSTEM_PROMPT,
            )
        except Exception as e:
            return {
                "recommended_action": "Investigate further",
                "reason": f"Action planning failed: {str(e)}",
                "responsible_department": "Engineering",
                "expected_outcome": "Issue resolved",
                "risks": ["Unable to determine action due to planning failure"],
                "approval_required": True,
                "confidence": 0.0,
                "issues_encountered": [str(e)],
            }

        # Validate and repair
        validated_output = self._validate_output(raw_output)

        # Collect evidence IDs from inputs
        all_evidence_ids = []
        if investigation.get("supporting_evidence_ids"):
            all_evidence_ids.extend(investigation["supporting_evidence_ids"])
        if investigation.get("contradicting_evidence_ids"):
            all_evidence_ids.extend(investigation["contradicting_evidence_ids"])
        if router.get("supporting_evidence_ids"):
            all_evidence_ids.extend(router["supporting_evidence_ids"])
        # Deduplicate while preserving order
        referenced_evidence_ids = list(dict.fromkeys(all_evidence_ids))

        issues_encountered = validated_output.get("issues_encountered", [])
        execution_status = ExecutionStatus.SUCCESS if not issues_encountered else ExecutionStatus.PARTIAL

        # Build AgentOutput model internally for validation/structure
        agent_output = AgentOutput(
            agent_name="ActionAgent",
            execution_status=ExecutionStatus.SUCCESS if not issues_encountered else ExecutionStatus.PARTIAL,
            structured_output=validated_output,
            referenced_evidence_ids=referenced_evidence_ids,
            missing_information=[],
            issues_encountered=validated_output.get("issues_encountered", []),
            recommended_next_action="Proceed to execution",
        )

        # Convert to dict using model_dump
        output_dict = agent_output.model_dump()

        # Add legacy fields at top level for backward compatibility
        output_dict.update({
            "recommended_action": validated_output.get("recommended_action", "Investigate further"),
            "reason": validated_output.get("reason", "Action recommended based on investigation"),
            "responsible_department": validated_output.get("responsible_department", "Engineering"),
            "expected_outcome": validated_output.get("expected_outcome", "Issue resolved"),
            "risks": validated_output.get("risks", []),
            "approval_required": validated_output.get("approval_required", True),
            "confidence": validated_output.get("confidence", 0.5),
            "issues_encountered": validated_output.get("issues_encountered", []),
        })

        return output_dict


# Backward compatibility - keep the original for existing tests
ACTION_SYSTEM_PROMPT = """You are the Action Agent for AEGIS, an enterprise AI investigation copilot.
Your job is to recommend concrete, actionable steps based on the full investigation and routing.

You must return a JSON object with EXACTLY these fields:
{
  "recommended_action": "string",      // Specific action to take
  "reason": "string",                  // Why this action is recommended
  "responsible_department": "string",  // Department that should execute
  "expected_outcome": "string",        // What success looks like
  "risks": ["string"],                 // Potential risks of this action
  "approval_required": "boolean",      // Whether human approval is needed
  "confidence": "number"               // 0.0 to 1.0
}"""

ACTION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "recommended_action": {"type": "string"},
        "reason": {"type": "string"},
        "responsible_department": {"type": "string"},
        "expected_outcome": {"type": "string"},
        "risks": {"type": "array", "items": {"type": "string"}},
        "approval_required": {"type": "boolean"},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
    },
    "required": ["recommended_action", "reason", "responsible_department", "expected_outcome", "risks", "approval_required", "confidence"],
    "additionalProperties": False
}


class ActionAgentLegacy:
    """Legacy wrapper for backward compatibility with existing tests."""

    def __init__(self, conversation) -> None:
        self._conversation = conversation

    def run(self, issue: dict, investigation: dict, router: dict) -> dict:
        """Recommend an action based on full context (legacy format)."""
        prompt_parts = [
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            "",
            "INVESTIGATION RESULTS:",
            f"Summary: {investigation.get('investigation_summary', 'N/A')}",
            f"Potential Root Causes: {', '.join(investigation.get('potential_root_causes', []))}",
            f"Missing Information: {', '.join(investigation.get('missing_information', []))}",
            "",
            "ROUTING RESULTS:",
            f"Recommended Department: {router.get('recommended_department', 'N/A')}",
            f"Routing Reason: {router.get('routing_reason', 'N/A')}",
            f"Priority: {router.get('priority', 'N/A')}",
        ]

        user_message = "\n".join(prompt_parts)

        messages = [{"role": "user", "content": user_message}]
        result = self._conversation.structured_response(messages, ACTION_JSON_SCHEMA, ACTION_SYSTEM_PROMPT)
        return result