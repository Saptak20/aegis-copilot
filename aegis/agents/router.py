"""Router Agent: Routes investigated issues to the responsible department."""

import re

from aegis.models.evidence import AgentOutput, ExecutionStatus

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

# Modern schema: the agent must return actual evidence IDs.
ROUTER_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "recommended_department": {
            "type": "string",
            "enum": DEPARTMENTS,
        },
        "routing_reason": {"type": "string"},
        "priority": {
            "type": "string",
            "enum": ["P0", "P1", "P2", "P3"],
        },
        "supporting_evidence_ids": {
            "type": "array",
            "items": {"type": "string"},
        },
        "confidence": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0,
        },
        "issues_encountered": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": [
        "recommended_department",
        "routing_reason",
        "priority",
        "supporting_evidence_ids",
        "confidence",
        "issues_encountered",
    ],
    "additionalProperties": False,
}

# Separate legacy schema. It must never overwrite the modern schema.
ROUTER_LEGACY_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "recommended_department": {
            "type": "string",
            "enum": DEPARTMENTS,
        },
        "routing_reason": {"type": "string"},
        "priority": {
            "type": "string",
            "enum": ["P0", "P1", "P2", "P3"],
        },
        "supporting_evidence": {
            "type": "array",
            "items": {"type": "string"},
        },
        "confidence": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0,
        },
    },
    "required": [
        "recommended_department",
        "routing_reason",
        "priority",
        "supporting_evidence",
        "confidence",
    ],
    "additionalProperties": False,
}

ROUTER_SYSTEM_PROMPT = f"""You are the Router Agent for AEGIS,
an enterprise AI investigation copilot.

Your responsibility is to recommend the department best suited
to handle an investigated issue.

Available departments: {', '.join(DEPARTMENTS)}

Rules:
1. Select only from the available departments.
2. Base routing on investigation findings and evidence.
3. Never invent organizational ownership.
4. Reference ONLY actual evidence IDs provided in the input.
5. Never put evidence descriptions or sentences in supporting_evidence_ids.
6. If ownership is unclear, lower confidence and explain the ambiguity.
7. Return valid JSON matching the supplied schema exactly.
"""


class RouterAgent:
    """Routes investigated issues to responsible departments."""

    def __init__(self, conversation) -> None:
        self._conversation = conversation
        self.agent_name = "RouterAgent"

    @staticmethod
    def _as_list(value):
        """Normalize optional list fields."""
        return value if isinstance(value, list) else []

    def _build_prompt(
        self,
        issue: dict,
        investigation: dict,
        evidence: list | None = None,
    ) -> str:
        """Build a routing prompt with explicitly available evidence IDs."""

        supporting_ids = self._as_list(
            investigation.get("supporting_evidence_ids")
        )
        contradicting_ids = self._as_list(
            investigation.get("contradicting_evidence_ids")
        )

        available_ids = list(dict.fromkeys(
            supporting_ids + contradicting_ids
        ))

        labels = issue.get("labels", [])
        if not isinstance(labels, list):
            labels = []

        observed_facts = self._as_list(
            investigation.get("observed_facts")
        )
        root_causes = self._as_list(
            investigation.get("potential_root_causes")
        )
        missing_information = self._as_list(
            investigation.get("missing_information")
        )

        prompt_parts = [
            "ORIGINAL ISSUE:",
            f"Title: {issue.get('title', 'N/A')}",
            f"Description: {issue.get('body', issue.get('description', 'N/A'))}",
            f"Labels: {', '.join(map(str, labels)) or 'None'}",
            "",
            "INVESTIGATION RESULTS:",
            f"Summary: {investigation.get('investigation_summary', 'N/A')}",
            f"Observed Facts: {'; '.join(map(str, observed_facts))}",
            f"Potential Root Causes: {'; '.join(map(str, root_causes))}",
            f"Missing Information: {'; '.join(map(str, missing_information))}",
            "",
            "AVAILABLE EVIDENCE IDS:",
            *[str(eid) for eid in available_ids],
            "",
            "INSTRUCTIONS:",
            "1. Route the issue to the most appropriate department.",
            "2. Use only the exact evidence IDs listed above.",
            "3. Return evidence IDs, NOT evidence descriptions.",
            "4. Do not invent evidence IDs.",
            "5. Do not invent organizational ownership.",
            "6. If evidence is insufficient, reflect that in confidence.",
            "7. Return valid JSON matching the schema exactly.",
        ]

        comments = issue.get("comments", [])
        if isinstance(comments, list) and comments:
            prompt_parts.extend(["", "ISSUE COMMENTS:"])
            for comment in comments[:5]:
                if isinstance(comment, dict):
                    prompt_parts.append(
                        f"- {comment.get('author', 'Unknown')}: "
                        f"{comment.get('body', '')[:300]}"
                    )

        return "\n".join(prompt_parts)

    def _validate_output(
        self,
        raw_output: dict,
        evidence_ids: set,
    ) -> dict:
        """Validate routing output and remove invalid evidence references."""

        if not isinstance(raw_output, dict):
            raw_output = {}

        output = dict(raw_output)
        issues = self._as_list(output.get("issues_encountered"))

        # Normalize required fields.
        if not isinstance(output.get("recommended_department"), str):
            output["recommended_department"] = "Engineering"

        if output["recommended_department"] not in DEPARTMENTS:
            output["recommended_department"] = "Engineering"
            issues.append("Invalid department; defaulted to Engineering.")

        if output.get("priority") not in ["P0", "P1", "P2", "P3"]:
            output["priority"] = "P2"
            issues.append("Invalid priority; defaulted to P2.")

        if not isinstance(output.get("routing_reason"), str):
            output["routing_reason"] = "Routing reason unavailable."

        try:
            confidence = float(output.get("confidence", 0.5))
            if not 0.0 <= confidence <= 1.0:
                raise ValueError
        except (TypeError, ValueError):
            confidence = 0.5
            issues.append("Invalid confidence; defaulted to 0.5.")

        output["confidence"] = confidence

        # Read modern evidence IDs first.
        candidate_ids = output.get("supporting_evidence_ids")

        # Legacy fallback is permitted only when values are actual IDs.
        if candidate_ids is None:
            candidate_ids = output.get("supporting_evidence", [])

        if not isinstance(candidate_ids, list):
            candidate_ids = []
            issues.append("Supporting evidence must be a list.")

        valid_ids = []
        seen = set()

        for candidate in candidate_ids:
            if not isinstance(candidate, str):
                issues.append(
                    f"Invalid evidence reference rejected: {candidate}"
                )
                continue

            # Some models return a complete evidence sentence even when
            # the schema asks for IDs only. Extract IDs, then validate each
            # one against the investigation's actual evidence set.
            extracted_ids = re.findall(r"\bev-[A-Za-z0-9_-]+\b", candidate)

            # Preserve compatibility with responses containing a bare ID.
            if not extracted_ids and candidate in evidence_ids:
                extracted_ids = [candidate]

            accepted_from_candidate = False
            for evidence_id in extracted_ids:
                if evidence_id in evidence_ids:
                    accepted_from_candidate = True
                    if evidence_id not in seen:
                        valid_ids.append(evidence_id)
                        seen.add(evidence_id)

            if not accepted_from_candidate:
                issues.append(
                    f"Invalid evidence reference rejected: {candidate}"
                )

        output["supporting_evidence_ids"] = valid_ids

        # Keep the legacy field synchronized.
        output["supporting_evidence"] = valid_ids
        output["issues_encountered"] = issues

        return output

    def run(self, issue: dict, investigation: dict) -> dict:
        """Route an issue using investigation results."""

        prompt = self._build_prompt(issue, investigation)

        evidence_ids = set(
            self._as_list(
                investigation.get("supporting_evidence_ids")
            )
            + self._as_list(
                investigation.get("contradicting_evidence_ids")
            )
        )

        try:
            raw_output = self._conversation.structured_response(
                messages=[
                    {"role": "user", "content": prompt}
                ],
                schema=ROUTER_JSON_SCHEMA,
                system_prompt=ROUTER_SYSTEM_PROMPT,
            )
        except Exception as exc:
            error = str(exc)
            failed_output = {
                "recommended_department": "Engineering",
                "routing_reason": f"Routing failed: {error}",
                "priority": "P2",
                "supporting_evidence_ids": [],
                "supporting_evidence": [],
                "confidence": 0.0,
                "issues_encountered": [error],
            }

            agent_output = AgentOutput(
                agent_name=self.agent_name,
                execution_status=ExecutionStatus.FAILED,
                structured_output=failed_output,
                referenced_evidence_ids=[],
                missing_information=[],
                issues_encountered=[error],
                recommended_next_action="Retry routing after resolving the error.",
            )

            result = agent_output.model_dump()
            result.update(failed_output)
            return result

        validated = self._validate_output(
            raw_output,
            evidence_ids,
        )

        issues = validated["issues_encountered"]

        execution_status = (
            ExecutionStatus.SUCCESS
            if not issues
            else ExecutionStatus.PARTIAL
        )

        agent_output = AgentOutput(
            agent_name=self.agent_name,
            execution_status=execution_status,
            structured_output=validated,
            referenced_evidence_ids=validated[
                "supporting_evidence_ids"
            ],
            missing_information=[],
            issues_encountered=issues,
            recommended_next_action="Proceed to action planning.",
        )

        result = agent_output.model_dump()

        # Preserve the established top-level output structure.
        result.update({
            "recommended_department": validated["recommended_department"],
            "routing_reason": validated["routing_reason"],
            "priority": validated["priority"],
            "supporting_evidence_ids": validated[
                "supporting_evidence_ids"
            ],
            "supporting_evidence": validated["supporting_evidence"],
            "confidence": validated["confidence"],
            "issues_encountered": issues,
        })

        return result


class RouterAgentLegacy:
    """Backward-compatible router for the original output schema."""

    def __init__(self, conversation) -> None:
        self._conversation = conversation

    def run(self, issue: dict, investigation: dict) -> dict:
        """Route an issue using the legacy schema."""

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

        return self._conversation.structured_response(
            messages=[
                {
                    "role": "user",
                    "content": "\n".join(prompt_parts),
                }
            ],
            schema=ROUTER_LEGACY_JSON_SCHEMA,
            system_prompt=ROUTER_SYSTEM_PROMPT,
        )
