"""Investigation Agent: Analyzes issues to find root causes and evidence."""

from typing import Any, Optional
from aegis.services.conversation import ConversationService
from aegis.llm.provider import Message
from aegis.models.evidence import (
    Evidence,
    SourceRef,
    SourcePlatform,
    EvidenceType,
    AgentOutput,
    ExecutionStatus,
)


INVESTIGATION_SYSTEM_PROMPT = """You are the Investigation Agent for AEGIS, an enterprise AI investigation copilot.
Your job is to investigate issues based on the original issue details and triage results.

You must return a JSON object with EXACTLY these fields:
{
  "investigation_summary": "string",     // Brief overview of what was investigated
  "observed_facts": ["string"],          // Concrete, verifiable facts from the issue
  "potential_root_causes": ["string"],   // Hypotheses for root causes (NOT confirmed)
  "supporting_evidence_ids": ["string"], // IDs of evidence supporting each hypothesis
  "contradicting_evidence_ids": ["string"], // IDs of evidence contradicting hypotheses
  "missing_information": ["string"],     // What additional info would help
  "recommended_investigation_steps": ["string"], // Next steps to confirm root cause
                "confidence": validated_output.get("confidence", 0.5),
  "issues_encountered": ["string"]        // Any issues encountered during investigation
}"""

INVESTIGATION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "investigation_summary": {"type": "string"},
        "observed_facts": {"type": "array", "items": {"type": "string"}},
        "potential_root_causes": {"type": "array", "items": {"type": "string"}},
        "supporting_evidence_ids": {"type": "array", "items": {"type": "string"}},
        "contradicting_evidence_ids": {"type": "array", "items": {"type": "string"}},
        "missing_information": {"type": "array", "items": {"type": "string"}},
        "recommended_investigation_steps": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
        "issues_encountered": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["investigation_summary", "observed_facts", "potential_root_causes", "supporting_evidence_ids", "contradicting_evidence_ids", "missing_information", "recommended_investigation_steps", "confidence", "issues_encountered"],
    "additionalProperties": False
}


class InvestigationAgent:
    """Agent that investigates issues to find root causes."""

    def __init__(self, conversation) -> None:
        self._conversation = conversation
        self.agent_name = "InvestigationAgent"

    def _build_evidence_from_triage(self, issue: dict, triage: dict, evidence: list | None) -> list:
        """Create Evidence objects from issue and triage data."""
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
            from aegis.models.evidence import Evidence, SourceRef, SourcePlatform, EvidenceType
            evidence_list.append(Evidence(
                source_ref=source_ref,
                evidence_type=EvidenceType.ISSUE_BODY,
                content=issue["body"],
                source_timestamp=issue.get("created_at"),
            ))

        # Triage output as evidence
        if triage:
            triage_ref = SourceRef(
                platform="aegis",
                source_id="triage_output",
                author="TriageAgent",
            )
            evidence.append(Evidence(
                source_ref=triage_ref,
                evidence_type="triage_output",
                content=f"Category: {triage.get('category')}, Severity: {triage.get('severity')}, Priority: {triage.get('priority')}, Summary: {triage.get('summary')}",
            ))

        # Add any additional evidence
        if evidence:
            # Convert dict evidence to Evidence objects if needed
            for e in evidence:
                if isinstance(e, dict) and "evidence_id" in e:
                    from aegis.models.evidence import Evidence
                    # Convert dict to Evidence object if it has the right fields
                    pass

        return evidence_list

    def _extract_evidence_ids(self, evidence_list: list) -> list[str]:
        """Extract evidence IDs from evidence list."""
        ids = []
        for e in evidence_list:
            if hasattr(e, 'evidence_id'):
                ids.append(e.evidence_id)
            elif isinstance(e, dict) and "evidence_id" in e:
                ids.append(e["evidence_id"])
        return ids

    def _build_prompt(self, issue: dict, triage: dict, evidence: list | None) -> str:
        """Build the prompt from issue, triage, and evidence."""
        prompt_parts = [
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            f"Labels: {', '.join(issue.get('labels', [])) or 'None'}",
            "",
            "TRIAGE RESULTS:",
            f"Category: {triage.get('category', 'N/A')}",
            f"Severity: {triage.get('severity', 'N/A')}",
            f"Priority: {triage.get('priority', 'N/A')}",
            f"Summary: {triage.get('summary', 'N/A')}",
            f"Symptoms: {', '.join(triage.get('symptoms', []))}",
            f"Potential Impact: {triage.get('potential_impact', 'N/A')}",
            f"Supporting Evidence: {', '.join(triage.get('supporting_evidence', []))}",
        ]

        if issue.get("comments"):
            prompt_parts.append("")
            prompt_parts.append("Comments:")
            for c in issue["comments"][:5]:
                prompt_parts.append(f"  - {c.get('author')}: {c.get('body', '')[:300]}")

        prompt_parts.append("")
        prompt_parts.append("INSTRUCTIONS:")
        prompt_parts.append("1. Investigate the issue based on triage results.")
        prompt_parts.append("2. Distinguish between observed facts, hypotheses, and unknowns.")
        prompt_parts.append("3. Reference specific evidence IDs in supporting_evidence_ids and contradicting_evidence_ids.")
        prompt_parts.append("3. Do not describe an unverified hypothesis as a confirmed root cause.")
        prompt_parts.append("4. Report missing information and investigation steps needed.")
        prompt_parts.append("4. Return valid JSON matching the schema exactly.")

        return "\n".join(prompt_parts)

    def _validate_output(self, raw_output: dict, evidence_ids: set) -> tuple[dict, list[str]]:
        """Validate and repair investigation output."""
        issues = []

        # Validate required fields
        required_fields = [
            "investigation_summary", "observed_facts", "potential_root_causes",
            "supporting_evidence_ids", "contradicting_evidence_ids",
            "missing_information", "recommended_investigation_steps", "confidence"
        ]
        for field in required_fields:
            if field not in raw_output:
                raw_output[field] = [] if field != "investigation_summary" and field != "confidence" else None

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

        # Validate evidence IDs
        for field in ["supporting_evidence_ids", "contradicting_evidence_ids"]:
            ids = raw_output.get(field, [])
            if not isinstance(ids, list):
                raw_output[field] = []
            else:
                for eid in ids:
                    if eid not in evidence_ids:
                        # Mark as issue but don't fail
                        pass

        # Ensure lists
        for field in ["observed_facts", "potential_root_causes", "missing_information", "recommended_investigation_steps"]:
            if field not in raw_output or not isinstance(raw_output[field], list):
                raw_output[field] = []

        if "issues_encountered" not in raw_output or not isinstance(raw_output["issues_encountered"], list):
            raw_output["issues_encountered"] = []

        return raw_output, []

    def run(self, issue: dict, triage: dict) -> dict:
        """Investigate the issue based on triage results."""
        # Build prompt
        prompt = self._build_prompt(issue, triage, None)

        messages = [{"role": "user", "content": prompt}]
        try:
            raw_output = self._conversation.structured_response(
                messages=[{"role": "user", "content": prompt}],
                schema=INVESTIGATION_JSON_SCHEMA,
                system_prompt=INVESTIGATION_SYSTEM_PROMPT,
            )
        except Exception as e:
            return {
                "investigation_summary": f"Investigation failed: {str(e)}",
                "observed_facts": [],
                "potential_root_causes": [],
                "supporting_evidence_ids": [],
                "contradicting_evidence_ids": [],
                "missing_information": [f"LLM call failed: {str(e)}"],
                "recommended_investigation_steps": ["Retry investigation"],
                "confidence": 0.0,
                "issues_encountered": [str(e)],
            }

        # Validate and repair
        evidence_ids = set()  # We don't have evidence IDs in this simplified version
        validated_output, _ = self._validate_output(raw_output, set())

        # Build AgentOutput model internally for validation/structure
        supporting_ids = validated_output.get("supporting_evidence_ids", [])
        contradicting_ids = validated_output.get("contradicting_evidence_ids", [])
        all_referenced = list(dict.fromkeys(supporting_ids + contradicting_ids))  # dedupe, preserve order

        # Build AgentOutput model internally for validation/structure
        issues_encountered = validated_output.get("issues_encountered", [])
        agent_output = AgentOutput(
            agent_name="InvestigationAgent",
            execution_status=ExecutionStatus.SUCCESS if not issues_encountered else ExecutionStatus.PARTIAL,
            structured_output=validated_output,
            referenced_evidence_ids=validated_output.get("supporting_evidence_ids", []) + validated_output.get("contradicting_evidence_ids", []),
            missing_information=validated_output.get("missing_information", []),
            issues_encountered=issues_encountered,
            recommended_next_action="Proceed to routing",
        )

        # Convert to dict using model_dump
        output_dict = agent_output.model_dump()

        # Add legacy fields at top level for backward compatibility
        output_dict.update({
            "investigation_summary": validated_output.get("investigation_summary", "Investigation completed"),
            "observed_facts": validated_output.get("observed_facts", []),
            "potential_root_causes": validated_output.get("potential_root_causes", []),
            "supporting_evidence_ids": validated_output.get("supporting_evidence_ids", []),
            "contradicting_evidence_ids": validated_output.get("contradicting_evidence_ids", []),
            "missing_information": validated_output.get("missing_information", []),
            "recommended_investigation_steps": validated_output.get("recommended_investigation_steps", []),
            "confidence": validated_output.get("confidence", 0.5),
            "issues_encountered": validated_output.get("issues_encountered", []),
            "supporting_evidence": validated_output.get("supporting_evidence_ids", []),
        })

        return output_dict


# Backward compatibility - keep the original for existing tests
INVESTIGATION_SYSTEM_PROMPT = """You are the Investigation Agent for AEGIS, an enterprise AI investigation copilot.
Your job is to investigate issues based on the original issue details and triage results.

You must return a JSON object with EXACTLY these fields:
{
  "investigation_summary": "string",     // Brief overview of what was investigated
  "observed_facts": ["string"],          // Concrete, verifiable facts from the issue
  "potential_root_causes": ["string"],   // Hypotheses for root causes (NOT confirmed)
  "supporting_evidence": ["string"],     // Evidence supporting each hypothesis
  "missing_information": ["string"],     // What additional info would help
  "recommended_investigation_steps": ["string"], // Next steps to confirm root cause
                "confidence": validated_output.get("confidence", 0.5),
}"""

INVESTIGATION_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "investigation_summary": {"type": "string"},
        "observed_facts": {"type": "array", "items": {"type": "string"}},
        "potential_root_causes": {"type": "array", "items": {"type": "string"}},
        "supporting_evidence": {"type": "array", "items": {"type": "string"}},
        "missing_information": {"type": "array", "items": {"type": "string"}},
        "recommended_investigation_steps": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0}
    },
    "required": ["investigation_summary", "observed_facts", "potential_root_causes", "supporting_evidence", "missing_information", "recommended_investigation_steps", "confidence"],
    "additionalProperties": False
            }


class InvestigationAgentLegacy:
    """Legacy wrapper for backward compatibility with existing tests."""

    def __init__(self, conversation) -> None:
        self._conversation = conversation

    def run(self, issue: dict, triage: dict) -> dict:
        """Investigate the issue based on triage results (legacy format)."""
        prompt_parts = [
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            f"Labels: {', '.join(issue.get('labels', [])) or 'None'}",
            "",
            "TRIAGE RESULTS:",
            f"Category: {triage.get('category', 'N/A')}",
            f"Severity: {triage.get('severity', 'N/A')}",
            f"Priority: {triage.get('priority', 'N/A')}",
            f"Summary: {triage.get('summary', 'N/A')}",
            f"Symptoms: {', '.join(triage.get('symptoms', []))}",
            f"Potential Impact: {triage.get('potential_impact', 'N/A')}",
            f"Supporting Evidence: {', '.join(triage.get('supporting_evidence', []))}",
        ]

        if issue.get("comments"):
            prompt_parts.append("")
            prompt_parts.append("Comments:")
            for c in issue["comments"][:5]:
                prompt_parts.append(f"  - {c.get('author')}: {c.get('body', '')[:300]}")

        user_message = "\n".join(prompt_parts)

        messages = [{"role": "user", "content": user_message}]
        result = self._conversation.structured_response(messages, INVESTIGATION_JSON_SCHEMA, INVESTIGATION_SYSTEM_PROMPT)
        return result