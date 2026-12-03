"""Investigation Agent: analyzes issues to identify evidence-based hypotheses."""

from typing import Any

from aegis.services.conversation import ConversationService
from aegis.models.evidence import (
    AgentOutput,
    Evidence,
    EvidenceType,
    ExecutionStatus,
    SourcePlatform,
    SourceRef,
    stable_evidence_id,
)


INVESTIGATION_SYSTEM_PROMPT = """You are the Investigation Agent for AEGIS.
Investigate the issue using the issue details, triage results, and available evidence.
Separate verifiable observed facts from unconfirmed root-cause hypotheses.
Never present a hypothesis as a confirmed cause. Use only supplied evidence IDs.
Return one JSON object matching the supplied schema."""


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
    "required": [
        "investigation_summary", "observed_facts", "potential_root_causes",
        "supporting_evidence_ids", "contradicting_evidence_ids",
        "missing_information", "recommended_investigation_steps",
        "confidence", "issues_encountered",
    ],
    "additionalProperties": False,
}


INVESTIGATION_LEGACY_SYSTEM_PROMPT = """You are the Investigation Agent for AEGIS.
Return JSON with investigation_summary, observed_facts, potential_root_causes,
supporting_evidence, missing_information, recommended_investigation_steps, and confidence.
Clearly distinguish facts from hypotheses."""


INVESTIGATION_LEGACY_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "investigation_summary": {"type": "string"},
        "observed_facts": {"type": "array", "items": {"type": "string"}},
        "potential_root_causes": {"type": "array", "items": {"type": "string"}},
        "supporting_evidence": {"type": "array", "items": {"type": "string"}},
        "missing_information": {"type": "array", "items": {"type": "string"}},
        "recommended_investigation_steps": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
    },
    "required": [
        "investigation_summary", "observed_facts", "potential_root_causes",
        "supporting_evidence", "missing_information",
        "recommended_investigation_steps", "confidence",
    ],
    "additionalProperties": False,
}


class InvestigationAgent:
    """Agent that investigates issues and validates evidence references."""

    def __init__(self, conversation: ConversationService) -> None:
        self._conversation = conversation
        self.agent_name = "InvestigationAgent"

    def _build_evidence_from_triage(
        self, issue: dict[str, Any], triage: dict[str, Any], evidence: list[Any] | None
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
        result: list[Evidence] = []

        def add(kind: EvidenceType, content: str, ref: SourceRef = source_ref,
                timestamp: Any = None) -> None:
            if isinstance(content, str) and content.strip():
                result.append(Evidence(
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
        label_names = [x.get("name", "") if isinstance(x, dict) else str(x) for x in labels]
        if label_names:
            add(EvidenceType.ISSUE_LABEL, f"Labels: {', '.join(label_names)}")

        triage_summary = (
            f"Category: {triage.get('category', 'N/A')}; "
            f"Severity: {triage.get('severity', 'N/A')}; "
            f"Priority: {triage.get('priority', 'N/A')}; "
            f"Summary: {triage.get('summary', 'N/A')}"
        )
        triage_ref = SourceRef(platform=SourcePlatform.AEGIS, source_id="triage_output", author="TriageAgent")
        add(EvidenceType.TRIAGE_OUTPUT, triage_summary, triage_ref)

        for item in evidence or []:
            try:
                parsed = item if isinstance(item, Evidence) else Evidence.model_validate(item)
                if parsed.evidence_id not in {x.evidence_id for x in result}:
                    result.append(parsed)
            except Exception:
                continue
        return result

    def _extract_evidence_ids(self, evidence_list: list[Any]) -> list[str]:
        return [
            item.evidence_id if isinstance(item, Evidence) else item["evidence_id"]
            for item in evidence_list
            if (isinstance(item, Evidence) and item.evidence_id)
            or (isinstance(item, dict) and item.get("evidence_id"))
        ]

    def _build_prompt(
        self, issue: dict[str, Any], triage: dict[str, Any],
        evidence: list[Evidence] | None = None,
    ) -> str:
        lines = [
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            f"Labels: {', '.join(str(x.get('name', '')) if isinstance(x, dict) else str(x) for x in issue.get('labels', [])) or 'None'}",
            "",
            "TRIAGE RESULTS:",
            f"Category: {triage.get('category', 'N/A')}",
            f"Severity: {triage.get('severity', 'N/A')}",
            f"Priority: {triage.get('priority', 'N/A')}",
            f"Summary: {triage.get('summary', 'N/A')}",
            f"Symptoms: {', '.join(triage.get('symptoms', []))}",
            f"Potential Impact: {triage.get('potential_impact', 'N/A')}",
            "",
            "AVAILABLE EVIDENCE:",
        ]
        for item in evidence or []:
            lines.append(f"[{item.evidence_id}] {item.evidence_type.value}: {item.excerpt or item.content[:200]}")
        lines.extend([
            "",
            "INSTRUCTIONS:",
            "1. Investigate using the supplied issue, triage, and evidence.",
            "2. Separate observed facts, hypotheses, and unknowns.",
            "3. Reference only IDs from AVAILABLE EVIDENCE.",
            "4. Do not describe an unverified hypothesis as a confirmed root cause.",
            "5. Report missing information and next investigation steps.",
            "6. Return valid JSON matching the schema exactly.",
        ])
        return "\n".join(lines)

    def _validate_output(
        self, raw_output: dict[str, Any], evidence_ids: set[str]
    ) -> tuple[dict[str, Any], list[str]]:
        output = dict(raw_output) if isinstance(raw_output, dict) else {}
        issues: list[str] = []
        defaults: dict[str, Any] = {
            "investigation_summary": "Investigation output incomplete",
            "observed_facts": [],
            "potential_root_causes": [],
            "supporting_evidence_ids": [],
            "contradicting_evidence_ids": [],
            "missing_information": [],
            "recommended_investigation_steps": [],
            "confidence": 0.5,
            "issues_encountered": [],
        }
        for field, default in defaults.items():
            if field not in output or output[field] is None:
                issues.append(f"Missing or null required field: {field}")
                output[field] = default

        list_fields = (
            "observed_facts", "potential_root_causes", "supporting_evidence_ids",
            "contradicting_evidence_ids", "missing_information",
            "recommended_investigation_steps", "issues_encountered",
        )
        for field in list_fields:
            if not isinstance(output[field], list):
                issues.append(f"{field} must be a list")
                output[field] = []

        for field in ("supporting_evidence_ids", "contradicting_evidence_ids"):
            valid_ids = []
            for evidence_id in output[field]:
                if evidence_id in evidence_ids:
                    valid_ids.append(evidence_id)
                else:
                    issues.append(f"{field} contains unknown evidence ID: {evidence_id}")
            output[field] = list(dict.fromkeys(valid_ids))

        try:
            confidence = float(output["confidence"])
            if not 0.0 <= confidence <= 1.0:
                issues.append(f"Confidence out of range [0,1]: {confidence}")
                confidence = min(1.0, max(0.0, confidence))
            output["confidence"] = confidence
        except (TypeError, ValueError, OverflowError):
            issues.append(f"Invalid confidence value: {output['confidence']}")
            output["confidence"] = 0.5
        return output, issues

    def run(
        self, issue: dict[str, Any], triage: dict[str, Any],
        evidence: list[Any] | None = None,
    ) -> dict[str, Any]:
        """Investigate the issue; optional evidence preserves compatibility with old callers."""
        evidence_list = self._build_evidence_from_triage(issue, triage, evidence)
        evidence_ids = {item.evidence_id for item in evidence_list}
        prompt = self._build_prompt(issue, triage, evidence_list)

        try:
            raw_output = self._conversation.structured_response(
                messages=[{"role": "user", "content": prompt}],
                schema=INVESTIGATION_JSON_SCHEMA,
                system_prompt=INVESTIGATION_SYSTEM_PROMPT,
            )
        except Exception as exc:
            return AgentOutput(
                agent_name=self.agent_name,
                execution_status=ExecutionStatus.FAILED,
                missing_information=[f"LLM call failed: {exc}"],
                issues_encountered=[str(exc)],
                recommended_next_action="Retry investigation",
            ).model_dump()

        validated, validation_issues = self._validate_output(raw_output, evidence_ids)
        referenced = list(dict.fromkeys(
            validated["supporting_evidence_ids"] + validated["contradicting_evidence_ids"]
        ))
        all_issues = validation_issues + validated["issues_encountered"]
        agent_output = AgentOutput(
            agent_name=self.agent_name,
            execution_status=ExecutionStatus.PARTIAL if all_issues else ExecutionStatus.SUCCESS,
            structured_output=validated,
            referenced_evidence_ids=referenced,
            missing_information=validated["missing_information"],
            issues_encountered=all_issues,
            recommended_next_action="Review investigation validation issues" if all_issues else "Proceed to routing",
        ).model_dump()
        agent_output.update(validated)
        agent_output["supporting_evidence"] = validated["supporting_evidence_ids"]
        return agent_output


class InvestigationAgentLegacy:
    """Legacy wrapper retained for callers using the original evidence-text schema."""

    def __init__(self, conversation: ConversationService) -> None:
        self._conversation = conversation

    def run(self, issue: dict[str, Any], triage: dict[str, Any]) -> dict[str, Any]:
        prompt = "\n".join([
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            "",
            "TRIAGE RESULTS:",
            f"Category: {triage.get('category', 'N/A')}",
            f"Severity: {triage.get('severity', 'N/A')}",
            f"Priority: {triage.get('priority', 'N/A')}",
            f"Summary: {triage.get('summary', 'N/A')}",
        ])
        return self._conversation.structured_response(
            [{"role": "user", "content": prompt}],
            INVESTIGATION_LEGACY_JSON_SCHEMA,
            INVESTIGATION_LEGACY_SYSTEM_PROMPT,
        )
