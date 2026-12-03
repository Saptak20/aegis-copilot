"""Orchestrator Engine: Coordinates the multi-agent investigation workflow."""

import time
import json
from typing import Any
from aegis.config import Settings
from aegis.db.database import Database, get_database
from aegis.services.conversation import ConversationService
from aegis.llm.openai_provider import AnthropicProvider
from aegis.llm.gemini_provider import GeminiProvider
from aegis.agents.triage import TriageAgent
from aegis.agents.investigation import InvestigationAgent
from aegis.agents.router import RouterAgent
from aegis.agents.action import ActionAgent
from aegis.models.evidence import Evidence, SourceRef, SourcePlatform, EvidenceType, ExecutionStatus


class Orchestrator:
    """Central coordinator for the AEGIS multi-agent investigation workflow."""

    def __init__(self, settings: Settings | None = None, db: Database | None = None) -> None:
        self._settings = settings or Settings.from_environment()
        self._db = db or get_database(self._settings.database_path)

        # Initialize LLM provider based on configuration
        if self._settings.llm_provider == "gemini":
            self._llm_provider = GeminiProvider(self._settings)
        else:
            self._llm_provider = AnthropicProvider(self._settings)

        self._conversation = ConversationService(self._llm_provider)

        # Initialize agents
        self._triage_agent = TriageAgent(self._conversation)
        self._investigation_agent = InvestigationAgent(self._conversation)
        self._router_agent = RouterAgent(self._conversation)
        self._action_agent = ActionAgent(self._conversation)

    def _create_evidence_from_issue(self, issue: dict[str, Any]) -> list:
        """Create initial evidence from issue data."""
        from aegis.models.evidence import Evidence, SourceRef, SourcePlatform, EvidenceType, ExecutionStatus

        evidence = []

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
            evidence.append(Evidence(
                source_ref=source_ref,
                evidence_type="issue_body",
                content=issue["body"],
                source_timestamp=issue.get("created_at"),
            ))

        # Issue title as evidence
        if issue.get("title"):
            evidence.append(Evidence(
                source_ref=source_ref,
                evidence_type="issue_title",
                content=issue["title"],
                source_timestamp=issue.get("created_at"),
            ))

        # Comments as evidence
        if issue.get("comments"):
            for i, comment in enumerate(issue["comments"][:5]):
                if comment.get("body"):
                    comment_ref = SourceRef(
                        platform="github" if issue.get("html_url") else "manual",
                        source_id=f"{issue.get('html_url', issue.get('title', 'unknown'))}#comment-{i}",
                        original_url=f"{issue.get('html_url', '')}#issuecomment-{comment.get('id', i)}" if issue.get("html_url") else None,
                        author=comment.get("author"),
                        original_timestamp=comment.get("created_at"),
                    )
                    evidence.append(Evidence(
                        source_ref=comment_ref,
                        evidence_type="issue_comment",
                        content=comment["body"],
                        source_timestamp=comment.get("created_at"),
                    ))

        # Labels as evidence
        if issue.get("labels"):
            evidence.append(Evidence(
                source_ref=SourceRef(platform="github", source_id=issue.get("html_url", "unknown")),
                evidence_type="issue_label",
                content=f"Labels: {', '.join(issue['labels'])}",
                source_timestamp=issue.get("created_at"),
            ))

        return evidence

    def _extract_structured_output(self, agent_output: dict) -> dict:
        """Extract structured_output from AgentOutput or return legacy dict as-is."""
        if "structured_output" in agent_output:
            return agent_output.get("structured_output", {})
        return agent_output

    def _get_agent_confidence(self, agent_output: dict) -> float:
        """Extract confidence from agent output."""
        if "structured_output" in agent_output:
            return agent_output.get("structured_output", {}).get("confidence", 0.5)
        return agent_output.get("confidence", 0.5)

    def run_investigation(self, issue: dict[str, Any], source_type: str = "github", source_ref: str | None = None) -> dict[str, Any]:
        """Execute the complete investigation workflow with standardized agent contracts."""
        # Create initial evidence from issue
        evidence = self._create_evidence_from_issue(issue)

        # Create initial investigation record
        case_data = {
            "source_type": source_type,
            "source_ref": source_ref,
            "issue_title": issue.get("title"),
            "issue_description": issue.get("body", issue.get("description")),
            "issue_state": issue.get("state"),
            "issue_labels": issue.get("labels", []),
            "issue_author": issue.get("author"),
            "issue_created_at": issue.get("created_at"),
            "issue_comments": issue.get("comments", []),
        }
        case_id = self._db.create_investigation(case_data)

        try:
            # Store initial evidence
            self._db.update_investigation(case_id, {"issue_evidence": evidence})

            # Step 1: Triage
            triage_agent_output = self._triage_agent.run(issue, evidence)
            triage_result = self._extract_structured_output(triage_agent_output)
            triage_confidence = self._get_agent_confidence(triage_agent_output)

            # Check execution status
            triage_status = triage_agent_output.get("execution_status", ExecutionStatus.SUCCESS.value)
            if triage_status == ExecutionStatus.FAILED.value:
                self._db.update_investigation(case_id, {
                    "triage_output": {"error": "Triage agent failed"},
                    "triage_agent_output": triage_agent_output,
                })
                return self._db.get_investigation(case_id)

            self._db.update_investigation(case_id, {
                "triage_output": triage_result,
                "triage_agent_output": triage_agent_output,
            })

            # Step 2: Investigation
            investigation_agent_output = self._investigation_agent.run(issue, triage_result)
            investigation_result = self._extract_structured_output(investigation_agent_output)
            investigation_confidence = self._get_agent_confidence(investigation_agent_output)

            # Check execution status
            investigation_status = investigation_agent_output.get("execution_status", ExecutionStatus.SUCCESS.value)
            if investigation_status == ExecutionStatus.FAILED.value:
                self._db.update_investigation(case_id, {
                    "investigation_output": {"error": "Investigation agent failed"},
                    "investigation_agent_output": investigation_agent_output,
                })
                return self._db.get_investigation(case_id)

            self._db.update_investigation(case_id, {
                "investigation_output": investigation_result,
                "investigation_agent_output": investigation_agent_output,
            })

            # Step 3: Router
            router_agent_output = self._router_agent.run(issue, investigation_result)
            router_result = self._extract_structured_output(router_agent_output)
            router_confidence = self._get_agent_confidence(router_agent_output)

            # Check execution status
            router_status = router_agent_output.get("execution_status", ExecutionStatus.SUCCESS.value)
            if router_status == ExecutionStatus.FAILED.value:
                self._db.update_investigation(case_id, {
                    "router_output": {"error": "Router agent failed"},
                    "router_agent_output": router_agent_output,
                })
                return self._db.get_investigation(case_id)

            self._db.update_investigation(case_id, {
                "router_output": router_result,
                "router_agent_output": router_agent_output,
            })

            # Step 4: Action
            action_agent_output = self._action_agent.run(issue, investigation_result, router_result)
            action_result = self._extract_structured_output(action_agent_output)
            action_confidence = self._get_agent_confidence(action_agent_output)

            # Check execution status
            action_status = action_agent_output.get("execution_status", ExecutionStatus.SUCCESS.value)
            if action_status == ExecutionStatus.FAILED.value:
                self._db.update_investigation(case_id, {
                    "action_output": {"error": "Action agent failed"},
                    "action_agent_output": action_agent_output,
                })
                return self._db.get_investigation(case_id)

            self._db.update_investigation(case_id, {
                "action_output": action_result,
                "action_agent_output": action_agent_output,
            })

            # Step 5: Prepare proposed action for approval
            approval_required = action_result.get("approval_required", True)
            proposed_action = {
                "recommended_action": action_result.get("recommended_action"),
                "reason": action_result.get("reason"),
                "responsible_department": action_result.get("responsible_department"),
                "expected_outcome": action_result.get("expected_outcome"),
                "risks": action_result.get("risks", []),
                "approval_required": approval_required,
            }
            # Set approval status based on whether human approval is required
            initial_approval_status = "PENDING" if approval_required else "NOT_REQUIRED"
            self._db.update_investigation(case_id, {
                "proposed_action": proposed_action,
                "approval_status": "PENDING" if approval_required else "NOT_REQUIRED",
            })

            # Generate final report
            final_report = self._generate_final_report(
                case_id, issue, triage_result, investigation_result, router_result, action_result
            )
            self._db.update_investigation(case_id, {"final_report": final_report})

            return self._db.get_investigation(case_id)

        except Exception as e:
            # Record error in investigation
            self._db.update_investigation(case_id, {
                "triage_output": {"error": str(e)},
            })
            raise

    def approve_investigation(self, case_id: str, comment: str = "") -> dict[str, Any]:
        """Approve the proposed action for an investigation."""
        import time
        investigation = self._db.get_investigation(case_id)
        if not investigation:
            raise ValueError(f"Investigation {case_id} not found")

        if investigation.get("approval_status") != "PENDING":
            raise ValueError(f"Investigation {case_id} is not in PENDING state (current: {investigation.get('approval_status')})")

        self._db.update_investigation(case_id, {
            "approval_status": "APPROVED",
            "approval_comment": comment,
            "approval_timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        })
        return self._db.get_investigation(case_id)

    def reject_investigation(self, case_id: str, comment: str = "") -> dict[str, Any]:
        """Reject the proposed action for an investigation."""
        import time
        investigation = self._db.get_investigation(case_id)
        if not investigation:
            raise ValueError(f"Investigation {case_id} not found")

        if investigation.get("approval_status") != "PENDING":
            raise ValueError(f"Investigation {case_id} is not in PENDING state (current: {investigation.get('approval_status')})")

        self._db.update_investigation(case_id, {
            "approval_status": "REJECTED",
            "approval_comment": comment,
            "approval_timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        })
        return self._db.get_investigation(case_id)

    def execute_action(self, case_id: str) -> dict[str, Any]:
        """Mark the approved action as executed (for this prototype, records execution internally)."""
        import time
        investigation = self._db.get_investigation(case_id)
        if not investigation:
            raise ValueError(f"Investigation {case_id} not found")

        approval_status = investigation.get("approval_status")
        if approval_status not in ("APPROVED", "NOT_REQUIRED"):
            raise ValueError(f"Investigation {case_id} is not approved or not requiring approval (current: {approval_status})")

        if investigation.get("execution_status") == "EXECUTED":
            raise ValueError(f"Investigation {case_id} has already been executed")

        self._db.update_investigation(case_id, {
            "execution_status": "EXECUTED",
            "execution_timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        })
        return self._db.get_investigation(case_id)

    def _generate_final_report(
        self,
        case_id: str,
        issue: dict[str, Any],
        triage: dict[str, Any],
        investigation: dict[str, Any],
        router: dict[str, Any],
        action: dict[str, Any],
    ) -> str:
        """Generate a human-readable final investigation report."""
        # Handle both new and legacy formats
        def get_field(d: dict, key: str, default: str = "N/A") -> str:
            return d.get(key, default)

        report = f"""# AEGIS Investigation Report

**Case ID:** {case_id}
**Generated:** {time.strftime("%Y-%m-%d %H:%M:%S")}
**Source:** {issue.get('title', 'Unknown Issue')}

---

## Issue Summary
**Title:** {get_field(issue, 'title')}
**Description:** {get_field(issue, 'body', get_field(issue, 'description'))}
**State:** {get_field(issue, 'state')}
**Labels:** {', '.join(issue.get('labels', [])) or 'None'}
**Author:** {get_field(issue, 'author')}
**Created:** {get_field(issue, 'created_at')}

---

## 1. Triage Results
**Category:** {get_field(triage, 'category')}
**Severity:** {get_field(triage, 'severity')}
**Priority:** {get_field(triage, 'priority')}
**Summary:** {get_field(triage, 'summary')}
**Symptoms:** {', '.join(triage.get('symptoms', []))}
**Potential Impact:** {get_field(triage, 'potential_impact')}
**Supporting Evidence:** {', '.join(triage.get('supporting_evidence_ids', triage.get('supporting_evidence', [])))}
**Confidence:** {triage.get('confidence', 0):.2f}

---

## 2. Investigation Results
**Summary:** {get_field(investigation, 'investigation_summary')}
**Observed Facts:** {', '.join(investigation.get('observed_facts', []))}
**Potential Root Causes:** {', '.join(investigation.get('potential_root_causes', []))}
**Supporting Evidence:** {', '.join(investigation.get('supporting_evidence_ids', investigation.get('supporting_evidence', [])))}
**Contradicting Evidence:** {', '.join(investigation.get('contradicting_evidence_ids', []))}
**Missing Information:** {', '.join(investigation.get('missing_information', []))}
**Recommended Next Steps:** {', '.join(investigation.get('recommended_investigation_steps', []))}
**Confidence:** {investigation.get('confidence', 0):.2f}

---

## 3. Routing Results
**Recommended Department:** {get_field(router, 'recommended_department')}
**Routing Reason:** {get_field(router, 'routing_reason')}
**Priority:** {get_field(router, 'priority')}
**Supporting Evidence:** {', '.join(router.get('supporting_evidence_ids', router.get('supporting_evidence', [])))}
**Confidence:** {router.get('confidence', 0):.2f}

---

## 4. Recommended Action
**Action:** {get_field(action, 'recommended_action')}
**Reason:** {get_field(action, 'reason')}
**Responsible Department:** {get_field(action, 'responsible_department')}
**Expected Outcome:** {get_field(action, 'expected_outcome')}
**Risks:** {', '.join(action.get('risks', []))}
**Approval Required:** {'Yes' if action.get('approval_required', True) else 'No'}
**Confidence:** {action.get('confidence', 0):.2f}

---

## 5. Approval Status
**Status:** {get_field(action, 'approval_status', 'PENDING')}
**Note:** {get_field(action, 'approval_note', 'This investigation requires human approval before any action can be taken.')}

---

*Report generated by AEGIS — Enterprise AI Knowledge & Business Automation Copilot*
*GitHub issues are used as a prototype data source; this is not connected to private enterprise systems.*
"""
        return report


def get_orchestrator(settings: Settings | None = None, db: Database | None = None) -> Orchestrator:
    """Get or create the orchestrator singleton."""
    return Orchestrator(settings, db)