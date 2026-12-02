"""Tests for AEGIS evidence models."""

import unittest
from datetime import datetime
from uuid import uuid4

from aegis.models.evidence import (
    SourceRef,
    SourcePlatform,
    Evidence,
    EvidenceType,
    Finding,
    FindingType,
    AgentOutput,
    ExecutionStatus,
)


class TestSourceRef(unittest.TestCase):
    def test_valid_source_ref_creation(self):
        ref = SourceRef(
            platform=SourcePlatform.GITHUB,
            source_id="microsoft/vscode#12345",
            original_url="https://github.com/microsoft/vscode/issues/12345",
            author="testuser",
            original_timestamp=datetime.utcnow(),
        )
        self.assertEqual(ref.platform, SourcePlatform.GITHUB)
        self.assertEqual(ref.source_id, "microsoft/vscode#12345")
        self.assertEqual(ref.author, "testuser")

    def test_source_ref_without_optional_fields(self):
        ref = SourceRef(
            platform=SourcePlatform.MANUAL,
            source_id="manual-001",
        )
        self.assertEqual(ref.platform, SourcePlatform.MANUAL)
        self.assertEqual(ref.source_id, "manual-001")
        self.assertIsNone(ref.original_url)
        self.assertIsNone(ref.author)
        self.assertIsNone(ref.original_timestamp)
        self.assertEqual(ref.metadata, {})


class TestEvidence(unittest.TestCase):
    def setUp(self):
        self.source_ref = SourceRef(
            platform=SourcePlatform.GITHUB,
            source_id="microsoft/vscode#12345",
            original_url="https://github.com/microsoft/vscode/issues/12345",
            author="testuser",
        )

    def test_valid_evidence_creation(self):
        evidence = Evidence(
            source_ref=self.source_ref,
            evidence_type=EvidenceType.ISSUE_BODY,
            content="Users report login fails on Safari 16+",
            excerpt="Users report login fails on Safari 16+",
        )
        self.assertTrue(evidence.evidence_id.startswith("ev-"))
        self.assertEqual(evidence.source_ref, self.source_ref)
        self.assertEqual(evidence.evidence_type, EvidenceType.ISSUE_BODY)
        self.assertEqual(evidence.content, "Users report login fails on Safari 16+")
        self.assertIsInstance(evidence.retrieval_timestamp, datetime)

    def test_evidence_auto_generates_excerpt(self):
        long_content = "A" * 300
        evidence = Evidence(
            source_ref=self.source_ref,
            evidence_type=EvidenceType.ISSUE_COMMENT,
            content=long_content,
        )
        self.assertIsNotNone(evidence.excerpt)
        self.assertEqual(len(evidence.excerpt), 203)  # 200 + "..."
        self.assertTrue(evidence.excerpt.endswith("..."))

    def test_evidence_rejects_empty_content(self):
        with self.assertRaises(ValueError) as ctx:
            Evidence(
                source_ref=self.source_ref,
                evidence_type=EvidenceType.ISSUE_BODY,
                content="",
            )
        self.assertIn("cannot be empty", str(ctx.exception))

    def test_evidence_rejects_whitespace_only_content(self):
        with self.assertRaises(ValueError):
            Evidence(
                source_ref=self.source_ref,
                evidence_type=EvidenceType.ISSUE_BODY,
                content="   ",
            )

    def test_evidence_metadata(self):
        evidence = Evidence(
            source_ref=self.source_ref,
            evidence_type=EvidenceType.LOG_EXCERPT,
            content="Error: connection timeout",
            metadata={"line_number": 42, "file": "auth.py"},
        )
        self.assertEqual(evidence.metadata["line_number"], 42)
        self.assertEqual(evidence.metadata["file"], "auth.py")

    def test_evidence_source_timestamp(self):
        ts = datetime(2024, 1, 15, 10, 30, 0)
        evidence = Evidence(
            source_ref=self.source_ref,
            evidence_type=EvidenceType.ISSUE_BODY,
            content="Test content",
            source_timestamp=ts,
        )
        self.assertEqual(evidence.source_timestamp, ts)


class TestFinding(unittest.TestCase):
    def setUp(self):
        self.evidence_ids = [f"ev-{uuid4().hex[:12]}" for _ in range(3)]

    def test_valid_finding_creation(self):
        finding = Finding(
            description="Login fails on Safari due to WebAuthn API change",
            supporting_evidence_ids=[self.evidence_ids[0], self.evidence_ids[1]],
            finding_type=FindingType.FACT,
            confidence=0.95,
        )
        self.assertTrue(finding.finding_id.startswith("fn-"))
        self.assertEqual(finding.description, "Login fails on Safari due to WebAuthn API change")
        self.assertEqual(len(finding.supporting_evidence_ids), 2)
        self.assertEqual(finding.finding_type, FindingType.FACT)
        self.assertEqual(finding.confidence, 0.95)
        self.assertEqual(finding.contradicting_evidence_ids, [])

    def test_finding_with_contradicting_evidence(self):
        finding = Finding(
            description="Issue may be Safari-specific",
            supporting_evidence_ids=[self.evidence_ids[0]],
            contradicting_evidence_ids=[self.evidence_ids[2]],
            finding_type=FindingType.HYPOTHESIS,
            confidence=0.7,
        )
        self.assertEqual(len(finding.contradicting_evidence_ids), 1)
        self.assertEqual(finding.finding_type, FindingType.HYPOTHESIS)

    def test_finding_rejects_empty_description(self):
        with self.assertRaises(ValueError) as ctx:
            Finding(
                description="",
                supporting_evidence_ids=[self.evidence_ids[0]],
            )
        self.assertIn("cannot be empty", str(ctx.exception))

    def test_finding_rejects_duplicate_supporting_evidence(self):
        with self.assertRaises(ValueError) as ctx:
            Finding(
                description="Test finding",
                supporting_evidence_ids=[self.evidence_ids[0], self.evidence_ids[0]],
            )
        self.assertIn("Duplicate evidence ID", str(ctx.exception))

    def test_finding_rejects_duplicate_contradicting_evidence(self):
        with self.assertRaises(ValueError) as ctx:
            Finding(
                description="Test finding",
                contradicting_evidence_ids=[self.evidence_ids[0], self.evidence_ids[0]],
            )
        self.assertIn("Duplicate evidence ID", str(ctx.exception))

    def test_finding_validate_evidence_refs_valid(self):
        finding = Finding(
            description="Test finding",
            supporting_evidence_ids=[self.evidence_ids[0], self.evidence_ids[1]],
            contradicting_evidence_ids=[self.evidence_ids[2]],
        )
        errors = finding.validate_evidence_refs(set(self.evidence_ids))
        self.assertEqual(errors, [])

    def test_finding_validate_evidence_refs_invalid(self):
        finding = Finding(
            description="Test finding",
            supporting_evidence_ids=[self.evidence_ids[0], "ev-nonexistent"],
        )
        errors = finding.validate_evidence_refs(set(self.evidence_ids))
        self.assertEqual(len(errors), 1)
        self.assertIn("not found", errors[0])

    def test_finding_confidence_bounds(self):
        with self.assertRaises(ValueError):
            Finding(
                description="Test",
                confidence=1.5,
            )
        with self.assertRaises(ValueError):
            Finding(
                description="Test",
                confidence=-0.1,
            )


class TestAgentOutput(unittest.TestCase):
    def setUp(self):
        self.evidence_ids = [f"ev-{uuid4().hex[:12]}" for _ in range(2)]

    def test_valid_agent_output(self):
        output = AgentOutput(
            agent_name="TriageAgent",
            execution_status=ExecutionStatus.SUCCESS,
            structured_output={"category": "bug", "severity": "high"},
            referenced_evidence_ids=[self.evidence_ids[0]],
            missing_information=["Exact Safari version"],
            issues_encountered=[],
            recommended_next_action="Investigate WebAuthn polyfill",
        )
        self.assertEqual(output.agent_name, "TriageAgent")
        self.assertEqual(output.execution_status, ExecutionStatus.SUCCESS)
        self.assertEqual(output.structured_output["category"], "bug")
        self.assertEqual(output.referenced_evidence_ids, [self.evidence_ids[0]])
        self.assertEqual(output.missing_information, ["Exact Safari version"])

    def test_agent_output_partial_status(self):
        output = AgentOutput(
            agent_name="InvestigationAgent",
            execution_status=ExecutionStatus.PARTIAL,
            structured_output={"facts": ["fact 1"]},
            issues_encountered=["Missing Safari version info"],
            recommended_next_action="Get Safari version from reporter",
        )
        self.assertEqual(output.execution_status, ExecutionStatus.PARTIAL)
        self.assertEqual(len(output.issues_encountered), 1)

    def test_agent_output_validate_evidence_refs_valid(self):
        output = AgentOutput(
            agent_name="RouterAgent",
            referenced_evidence_ids=[self.evidence_ids[0], self.evidence_ids[1]],
        )
        errors = output.validate_evidence_refs(set(self.evidence_ids))
        self.assertEqual(errors, [])

    def test_agent_output_validate_evidence_refs_invalid(self):
        output = AgentOutput(
            agent_name="ActionAgent",
            referenced_evidence_ids=[self.evidence_ids[0], "ev-nonexistent"],
        )
        errors = output.validate_evidence_refs(set(self.evidence_ids))
        self.assertEqual(len(errors), 1)
        self.assertIn("not found", errors[0])

    def test_agent_output_defaults(self):
        output = AgentOutput(agent_name="TestAgent")
        self.assertEqual(output.execution_status, ExecutionStatus.SUCCESS)
        self.assertEqual(output.structured_output, {})
        self.assertEqual(output.referenced_evidence_ids, [])
        self.assertEqual(output.missing_information, [])
        self.assertEqual(output.issues_encountered, [])
        self.assertIsNone(output.recommended_next_action)
        self.assertIsInstance(output.execution_timestamp, datetime)


if __name__ == "__main__":
    unittest.main()