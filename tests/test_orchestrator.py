"""Tests for the orchestrator and full workflow."""

import unittest
from unittest.mock import Mock, patch, MagicMock
import tempfile
import os

from aegis.db.database import Database, reset_database
from aegis.orchestrator.engine import Orchestrator
from aegis.config import Settings


class MockSettings:
    def __init__(self, db_path):
        self.database_path = db_path
        self.api_key = "test-key"
        self.model = "test-model"
        self.base_url = "http://localhost:31415"
        self.github_token = None
        self.llm_provider = "anthropic"
        self.gemini_api_key = ""
        self.gemini_model = "gemini-3.5-flash-lite"


class MockConversationService:
    """Mock conversation service that returns predefined responses."""
    def __init__(self):
        self.call_sequence = []

    def structured_response(self, messages, schema, system_prompt=None):
        # Return appropriate mock based on what's being called
        # Check the schema to determine which agent is calling
        required_fields = schema.get("required", [])

        if "category" in required_fields and "severity" in required_fields:
            # Triage agent
            return {
                "category": "bug",
                "severity": "high",
                "priority": "P1",
                "summary": "Test issue summary",
                "symptoms": ["symptom 1"],
                "potential_impact": "Test impact",
                "supporting_evidence": ["evidence 1"],
                "confidence": 0.9,
            }
        elif "investigation_summary" in required_fields:
            # Investigation agent
            return {
                "investigation_summary": "Test investigation",
                "observed_facts": ["fact 1"],
                "potential_root_causes": ["cause 1"],
                "supporting_evidence": ["evidence 1"],
                "missing_information": ["missing 1"],
                "recommended_investigation_steps": ["step 1"],
                "confidence": 0.85,
            }
        elif "recommended_department" in required_fields:
            # Router agent
            return {
                "recommended_department": "Frontend",
                "routing_reason": "Test reason",
                "priority": "P1",
                "supporting_evidence": ["evidence 1"],
                "confidence": 0.9,
            }
        elif "recommended_action" in required_fields:
            # Action agent
            return {
                "recommended_action": "Test action",
                "reason": "Test reason",
                "responsible_department": "Frontend",
                "expected_outcome": "Test outcome",
                "risks": ["risk 1"],
                "approval_required": True,
                "confidence": 0.88,
            }
        return {}


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test.db")
        reset_database(self.db_path)
        self.db = Database(self.db_path)

    def tearDown(self):
        reset_database(self.db_path)

    def test_create_and_get_investigation(self):
        case_id = self.db.create_investigation({
            "source_type": "test",
            "issue_title": "Test Issue",
        })
        self.assertTrue(case_id.startswith("case-"))

        investigation = self.db.get_investigation(case_id)
        self.assertIsNotNone(investigation)
        self.assertEqual(investigation["issue_title"], "Test Issue")
        self.assertEqual(investigation["approval_status"], "PENDING")

    def test_update_investigation(self):
        case_id = self.db.create_investigation({"source_type": "test"})
        self.db.update_investigation(case_id, {
            "triage_output": {"category": "bug"},
            "approval_status": "APPROVED",
        })
        investigation = self.db.get_investigation(case_id)
        self.assertEqual(investigation["triage_output"]["category"], "bug")
        self.assertEqual(investigation["approval_status"], "APPROVED")

    def test_list_investigations(self):
        self.db.create_investigation({"source_type": "test", "issue_title": "Issue 1"})
        self.db.create_investigation({"source_type": "test", "issue_title": "Issue 2"})
        cases = self.db.list_investigations()
        self.assertEqual(len(cases), 2)


class TestOrchestrator(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test.db")
        reset_database(self.db_path)
        self.settings = MockSettings(self.db_path)
        self.db = Database(self.db_path)

    def tearDown(self):
        reset_database(self.db_path)

    @patch('aegis.orchestrator.engine.AnthropicProvider')
    def test_triage_failure_stops_workflow(self, mock_provider_class):
        """Test that a FAILED Triage agent stops the workflow immediately."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        with patch('aegis.orchestrator.engine.ConversationService') as mock_convo_class:
            # Create a mock conversation that raises an exception (simulating LLM failure)
            mock_convo = Mock()
            mock_convo.structured_response.side_effect = RuntimeError("Simulated LLM failure")
            mock_convo_class.return_value = mock_convo

            orch = Orchestrator(self.settings, self.db)

            issue = {"title": "Test", "body": "Desc", "labels": [], "author": "user", "created_at": "2024-01-01", "comments": []}

            # Execute - should stop at Triage
            result = orch.run_investigation(issue, source_type="test", source_ref="test/1")

            # Verify result contains the failed triage
            self.assertIn("triage_output", result)
            self.assertEqual(result["triage_output"].get("error"), "Triage agent failed")

            # Verify Investigation, Router, and Action agents were NOT called
            investigation = self.db.get_investigation(result["case_id"])
            self.assertIsNone(investigation.get("investigation_output"))
            self.assertIsNone(investigation.get("router_output"))
            self.assertIsNone(investigation.get("action_output"))
            self.assertIsNone(investigation.get("proposed_action"))
            self.assertIsNone(investigation.get("final_report"))

    @patch('aegis.orchestrator.engine.AnthropicProvider')
    def test_full_workflow(self, mock_provider_class):
        # Setup mock provider
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        # We'll mock the ConversationService at the orchestrator level
        with patch('aegis.orchestrator.engine.ConversationService') as mock_convo_class:
            mock_convo = MockConversationService()
            mock_convo_class.return_value = mock_convo

            orch = Orchestrator(self.settings, self.db)

            issue = {
                "title": "Test Issue",
                "body": "Test description",
                "labels": ["bug"],
                "author": "testuser",
                "created_at": "2024-01-01T00:00:00Z",
                "comments": [],
            }

            result = orch.run_investigation(issue, source_type="test", source_ref="test/1")

            # Verify all agent outputs are present
            self.assertIn("triage_output", result)
            self.assertIn("investigation_output", result)
            self.assertIn("router_output", result)
            self.assertIn("action_output", result)
            self.assertIn("proposed_action", result)
            self.assertIn("final_report", result)
            self.assertEqual(result["approval_status"], "PENDING")

            # Verify case_id
            self.assertTrue(result["case_id"].startswith("case-"))

    @patch('aegis.orchestrator.engine.AnthropicProvider')
    def test_approve_reject_workflow(self, mock_provider_class):
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        with patch('aegis.orchestrator.engine.ConversationService') as mock_convo_class:
            mock_convo = MockConversationService()
            mock_convo_class.return_value = mock_convo

            orch = Orchestrator(self.settings, self.db)

            issue = {"title": "Test", "body": "Desc", "labels": [], "author": "user", "created_at": "2024-01-01", "comments": []}
            result = orch.run_investigation(issue)
            case_id = result["case_id"]

            # Approve
            approved = orch.approve_investigation(case_id, "Looks good")
            self.assertEqual(approved["approval_status"], "APPROVED")
            self.assertEqual(approved["approval_comment"], "Looks good")

            # Execute
            executed = orch.execute_action(case_id)
            self.assertEqual(executed["execution_status"], "EXECUTED")

            # Try duplicate execute - should fail
            with self.assertRaises(ValueError) as ctx:
                orch.execute_action(case_id)
            self.assertIn("already been executed", str(ctx.exception))

    @patch('aegis.orchestrator.engine.AnthropicProvider')
    def test_reject_workflow(self, mock_provider_class):
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        with patch('aegis.orchestrator.engine.ConversationService') as mock_convo_class:
            mock_convo = MockConversationService()
            mock_convo_class.return_value = mock_convo

            orch = Orchestrator(self.settings, self.db)

            issue = {"title": "Test", "body": "Desc", "labels": [], "author": "user", "created_at": "2024-01-01", "comments": []}
            result = orch.run_investigation(issue)
            case_id = result["case_id"]

            # Reject
            rejected = orch.reject_investigation(case_id, "Not valid")
            self.assertEqual(rejected["approval_status"], "REJECTED")
            self.assertEqual(rejected["approval_comment"], "Not valid")

            # Cannot approve after reject
            with self.assertRaises(ValueError) as ctx:
                orch.approve_investigation(case_id)
            self.assertIn("not in PENDING state", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()