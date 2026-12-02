"""Tests for AEGIS agents."""

import unittest
from unittest.mock import Mock, patch
from aegis.services.conversation import ConversationService
from aegis.agents.triage import TriageAgent, TRIAGE_JSON_SCHEMA
from aegis.agents.investigation import InvestigationAgent, INVESTIGATION_JSON_SCHEMA
from aegis.agents.router import RouterAgent, ROUTER_JSON_SCHEMA
from aegis.agents.action import ActionAgent, ACTION_JSON_SCHEMA


class MockConversationService:
    """Mock conversation service that returns predefined responses."""
    def __init__(self, responses):
        self.responses = responses
        self.call_count = 0

    def structured_response(self, messages, schema, system_prompt=None):
        response = self.responses[self.call_count % len(self.responses)]
        self.call_count += 1
        return response


# Sample test data
SAMPLE_ISSUE = {
    "title": "Login page crashes on Safari",
    "body": "Users report that the login page crashes immediately on Safari 16+ when clicking the sign-in button. Error: TypeError: undefined is not an object (evaluating 'navigator.credentials.get')",
    "labels": ["bug", "frontend", "safari"],
    "author": "user123",
    "created_at": "2024-01-15T10:30:00Z",
    "comments": [
        {"author": "dev1", "body": "Reproduced on Safari 16.1", "created_at": "2024-01-15T11:00:00Z"},
        {"author": "dev2", "body": "Related to WebAuthn API", "created_at": "2024-01-15T11:30:00Z"},
    ],
}

MOCK_TRIAGE = {
    "category": "bug",
    "severity": "high",
    "priority": "P1",
    "summary": "Login page crashes on Safari due to WebAuthn API incompatibility",
    "symptoms": ["Page crashes on sign-in button click", "TypeError: undefined is not an object"],
    "potential_impact": "All Safari users unable to log in",
    "supporting_evidence": ["Error mentions navigator.credentials.get", "Safari 16+ affected"],
    "confidence": 0.9,
}

MOCK_INVESTIGATION = {
    "investigation_summary": "Investigated Safari WebAuthn compatibility issue",
    "observed_facts": ["Error references navigator.credentials.get", "Only affects Safari 16+", "WebAuthn is used for login"],
    "potential_root_causes": ["Missing polyfill for WebAuthn", "Safari-specific API differences"],
    "supporting_evidence": ["Error stack trace points to WebAuthn call", "Safari 16 changed WebAuthn behavior"],
    "missing_information": ["Exact Safari version where regression started", "Whether polyfill was removed"],
    "recommended_investigation_steps": ["Check WebAuthn polyfill status", "Test on Safari 15 vs 16"],
    "confidence": 0.85,
}

MOCK_ROUTER = {
    "recommended_department": "Frontend",
    "routing_reason": "Issue is in Safari-specific frontend WebAuthn integration",
    "priority": "P1",
    "supporting_evidence": ["Error occurs in browser", "Frontend code handles WebAuthn"],
    "confidence": 0.9,
}

MOCK_ACTION = {
    "recommended_action": "Add WebAuthn polyfill and feature detection for Safari compatibility",
    "reason": "Safari 16+ has partial WebAuthn support causing crashes",
    "responsible_department": "Frontend",
    "expected_outcome": "Login works on Safari without crashing",
    "risks": ["Polyfill may increase bundle size", "Feature detection may miss edge cases"],
    "approval_required": True,
    "confidence": 0.88,
}


class TestTriageAgent(unittest.TestCase):
    def test_triage_agent_output_structure(self):
        mock_convo = MockConversationService([MOCK_TRIAGE])
        agent = TriageAgent(mock_convo)
        result = agent.run(SAMPLE_ISSUE)

        # Verify all required fields
        for field in TRIAGE_JSON_SCHEMA["required"]:
            self.assertIn(field, result)

        self.assertEqual(result["category"], "bug")
        self.assertEqual(result["severity"], "high")
        self.assertEqual(result["priority"], "P1")
        self.assertGreaterEqual(result["confidence"], 0.0)
        self.assertLessEqual(result["confidence"], 1.0)


class TestInvestigationAgent(unittest.TestCase):
    def test_investigation_agent_output_structure(self):
        mock_convo = MockConversationService([MOCK_INVESTIGATION])
        agent = InvestigationAgent(mock_convo)
        result = agent.run(SAMPLE_ISSUE, MOCK_TRIAGE)

        for field in INVESTIGATION_JSON_SCHEMA["required"]:
            self.assertIn(field, result)

        self.assertIsInstance(result["observed_facts"], list)
        self.assertIsInstance(result["potential_root_causes"], list)
        self.assertGreaterEqual(result["confidence"], 0.0)
        self.assertLessEqual(result["confidence"], 1.0)


class TestRouterAgent(unittest.TestCase):
    def test_router_agent_output_structure(self):
        mock_convo = MockConversationService([MOCK_ROUTER])
        agent = RouterAgent(mock_convo)
        result = agent.run(SAMPLE_ISSUE, MOCK_INVESTIGATION)

        for field in ROUTER_JSON_SCHEMA["required"]:
            self.assertIn(field, result)

        self.assertIn(result["recommended_department"], [
            "Engineering", "Backend", "Frontend", "DevOps", "Security",
            "Finance", "Customer Support", "QA"
        ])
        self.assertIn(result["priority"], ["P0", "P1", "P2", "P3"])
        self.assertGreaterEqual(result["confidence"], 0.0)
        self.assertLessEqual(result["confidence"], 1.0)

    def test_router_agent_evidence_reference_validation(self):
        """Test that RouterAgent validates evidence references and filters invalid ones."""
        # Investigation with valid evidence IDs
        investigation = {
            "investigation_summary": "Test investigation",
            "observed_facts": [],
            "potential_root_causes": [],
            "supporting_evidence_ids": ["EV-001", "EV-002"],
            "contradicting_evidence_ids": [],
            "missing_information": [],
            "recommended_investigation_steps": [],
            "confidence": 0.8,
            "issues_encountered": [],
        }

        # Mock LLM response with one valid and one invalid evidence reference
        mock_router_response = {
            "recommended_department": "Frontend",
            "routing_reason": "Test routing",
            "priority": "P1",
            "supporting_evidence_ids": ["EV-001", "EV-999"],  # EV-999 is invalid
            "confidence": 0.9,
            "issues_encountered": [],
        }

        mock_convo = MockConversationService([mock_router_response])
        agent = RouterAgent(mock_convo)

        result = agent.run(
            {"title": "Test Issue", "body": "Test description", "labels": [], "author": "test", "created_at": "2024-01-01", "comments": []},
            investigation
        )

        # Only valid evidence ID should be in supporting_evidence_ids
        self.assertEqual(result["supporting_evidence_ids"], ["EV-001"])
        # Legacy field should also be filtered
        self.assertEqual(result["supporting_evidence"], ["EV-001"])
        # Invalid reference should be reported in issues_encountered
        self.assertTrue(any("EV-999" in issue for issue in result["issues_encountered"]))


class TestActionAgent(unittest.TestCase):
    def test_action_agent_output_structure(self):
        mock_convo = MockConversationService([MOCK_ACTION])
        agent = ActionAgent(mock_convo)
        result = agent.run(SAMPLE_ISSUE, MOCK_INVESTIGATION, MOCK_ROUTER)

        for field in ACTION_JSON_SCHEMA["required"]:
            self.assertIn(field, result)

        self.assertIsInstance(result["risks"], list)
        self.assertIsInstance(result["approval_required"], bool)
        self.assertGreaterEqual(result["confidence"], 0.0)
        self.assertLessEqual(result["confidence"], 1.0)


if __name__ == "__main__":
    unittest.main()