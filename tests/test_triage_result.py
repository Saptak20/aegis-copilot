"""Tests for TriageResult contract validation."""

import pytest
from pydantic import ValidationError

from src.aegis_triage.contracts import TriageResult, IssueCategory, Priority, Entity, EntityType, EntitySource


class TestTriageResultValid:
    """Tests for valid TriageResult payloads."""

    def test_minimal_valid_result(self):
        """Minimal valid TriageResult with empty entities and missing_information."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Customer reports payment deducted but order pending.",
            "entities": [],
            "priority": "P1",
            "missing_information": [],
        }
        result = TriageResult(**data)
        assert result.issue_category == IssueCategory.PAYMENT_ISSUE
        assert result.summary == "Customer reports payment deducted but order pending."
        assert result.entities == []
        assert result.priority == Priority.P1
        assert result.missing_information == []

    def test_full_valid_result(self):
        """Full valid TriageResult with entities and missing information."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Customer reports ₹1,499 deducted (PAY-801 SUCCESS) but order ORD-1042 remains PENDING.",
            "entities": [
                {"type": "PAYMENT_ID", "value": "PAY-801", "source": "complaint_text"},
                {"type": "ORDER_ID", "value": "ORD-1042", "source": "complaint_text"},
                {"type": "AMOUNT", "value": "1499", "source": "complaint_text"},
                {"type": "CURRENCY", "value": "INR", "source": "complaint_text"},
                {"type": "PAYMENT_STATUS", "value": "SUCCESS", "source": "available_case_info"},
                {"type": "ORDER_STATUS", "value": "PENDING", "source": "available_case_info"},
            ],
            "priority": "P1",
            "missing_information": [
                "Confirmation whether PAY-801 is linked to ORD-1042",
                "Order creation timestamp for ORD-1042",
            ],
        }
        result = TriageResult(**data)
        assert result.issue_category == IssueCategory.PAYMENT_ISSUE
        assert len(result.entities) == 6
        assert result.priority == Priority.P1
        assert len(result.missing_information) == 2

    def test_unclear_category_with_non_p3_priority_accepted(self):
        """UNCLEAR category with non-P3 priority should be accepted (no auto-P3 rule)."""
        data = {
            "issue_category": "UNCLEAR",
            "summary": "Cannot determine issue from complaint.",
            "entities": [],
            "priority": "P2",  # Not forced to P3
            "missing_information": [],
        }
        result = TriageResult(**data)
        assert result.issue_category == IssueCategory.UNCLEAR
        assert result.priority == Priority.P2

    def test_all_categories_accepted(self):
        """All approved issue categories should be accepted."""
        for cat in IssueCategory:
            data = {
                "issue_category": cat.value,
                "summary": "Test summary",
                "entities": [],
                "priority": "P3",
                "missing_information": [],
            }
            result = TriageResult(**data)
            assert result.issue_category == cat

    def test_all_priorities_accepted(self):
        """All approved priorities should be accepted."""
        for pri in Priority:
            data = {
                "issue_category": "GENERAL_QUERY",
                "summary": "Test summary",
                "entities": [],
                "priority": pri.value,
                "missing_information": [],
            }
            result = TriageResult(**data)
            assert result.priority == pri

    def test_empty_missing_information_default(self):
        """missing_information defaults to empty list."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test summary",
            "entities": [],
            "priority": "P1",
        }
        result = TriageResult(**data)
        assert result.missing_information == []

    def test_enum_values_used_in_json_serialization(self):
        """Enum values should be string values when using JSON serialization mode."""
        result = TriageResult(
            issue_category=IssueCategory.REFUND_DELAY,
            summary="Test",
            entities=[],
            priority=Priority.P0,
        )
        # Use mode="json" to get string values for enums
        dumped = result.model_dump(mode="json")
        assert dumped["issue_category"] == "REFUND_DELAY"
        assert dumped["priority"] == "P0"

    def test_enum_attributes_are_enum_instances(self):
        """Enum attributes should be enum instances, not strings."""
        result = TriageResult(
            issue_category=IssueCategory.REFUND_DELAY,
            summary="Test",
            entities=[],
            priority=Priority.P0,
        )
        assert isinstance(result.issue_category, IssueCategory)
        assert isinstance(result.priority, Priority)
        assert result.issue_category == IssueCategory.REFUND_DELAY
        assert result.priority == Priority.P0

    def test_missing_information_default_is_independent(self):
        """Each TriageResult instance should get its own independent missing_information list."""
        result1 = TriageResult(
            issue_category=IssueCategory.PAYMENT_ISSUE,
            summary="Test 1",
            entities=[],
            priority=Priority.P1,
        )
        result2 = TriageResult(
            issue_category=IssueCategory.PAYMENT_ISSUE,
            summary="Test 2",
            entities=[],
            priority=Priority.P1,
        )
        result1.missing_information.append("Item for result1")
        assert result1.missing_information == ["Item for result1"]
        assert result2.missing_information == []


class TestTriageResultInvalid:
    """Tests for invalid TriageResult payloads."""

    def test_invalid_category_rejected(self):
        """Invalid issue category should be rejected."""
        data = {
            "issue_category": "INVALID_CATEGORY",
            "summary": "Test summary",
            "entities": [],
            "priority": "P1",
        }
        with pytest.raises(ValidationError) as exc_info:
            TriageResult(**data)
        assert "issue_category" in str(exc_info.value).lower()

    def test_invalid_priority_rejected(self):
        """Invalid priority should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test summary",
            "entities": [],
            "priority": "P5",
        }
        with pytest.raises(ValidationError) as exc_info:
            TriageResult(**data)
        assert "priority" in str(exc_info.value).lower()

    def test_empty_summary_rejected(self):
        """Empty summary should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "",
            "entities": [],
            "priority": "P1",
        }
        with pytest.raises(ValidationError) as exc_info:
            TriageResult(**data)
        assert "summary" in str(exc_info.value).lower()
        assert "empty" in str(exc_info.value).lower()

    def test_whitespace_only_summary_rejected(self):
        """Whitespace-only summary should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "  \t\n  ",
            "entities": [],
            "priority": "P1",
        }
        with pytest.raises(ValidationError) as exc_info:
            TriageResult(**data)
        assert "summary" in str(exc_info.value).lower()
        assert "whitespace" in str(exc_info.value).lower()

    def test_non_string_summary_rejected(self):
        """Non-string summary should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": 12345,
            "entities": [],
            "priority": "P1",
        }
        with pytest.raises(ValidationError):
            TriageResult(**data)

    def test_entities_not_list_rejected(self):
        """Non-list entities should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test",
            "entities": "not a list",
            "priority": "P1",
        }
        with pytest.raises(ValidationError):
            TriageResult(**data)

    def test_invalid_entity_in_list_rejected(self):
        """Invalid entity in entities list should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test",
            "entities": [{"type": "INVALID", "value": "ORD-1042", "source": "complaint_text"}],
            "priority": "P1",
        }
        with pytest.raises(ValidationError):
            TriageResult(**data)

    def test_missing_information_not_list_rejected(self):
        """Non-list missing_information should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test",
            "entities": [],
            "priority": "P1",
            "missing_information": "not a list",
        }
        with pytest.raises(ValidationError):
            TriageResult(**data)

    def test_missing_information_non_string_items_rejected(self):
        """Non-string items in missing_information should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test",
            "entities": [],
            "priority": "P1",
            "missing_information": ["valid", 123, "also valid"],
        }
        with pytest.raises(ValidationError):
            TriageResult(**data)

    def test_missing_information_empty_string_rejected(self):
        """Empty string in missing_information should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test",
            "entities": [],
            "priority": "P1",
            "missing_information": ["valid", "", "also valid"],
        }
        with pytest.raises(ValidationError) as exc_info:
            TriageResult(**data)
        assert "missing_information" in str(exc_info.value).lower()
        assert "empty" in str(exc_info.value).lower()

    def test_missing_information_whitespace_only_rejected(self):
        """Whitespace-only string in missing_information should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test",
            "entities": [],
            "priority": "P1",
            "missing_information": ["valid", "  \t\n  ", "also valid"],
        }
        with pytest.raises(ValidationError) as exc_info:
            TriageResult(**data)
        assert "missing_information" in str(exc_info.value).lower()
        assert "whitespace" in str(exc_info.value).lower()

    def test_missing_information_all_whitespace_rejected(self):
        """All whitespace missing_information should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test",
            "entities": [],
            "priority": "P1",
            "missing_information": ["   ", "\t", "\n"],
        }
        with pytest.raises(ValidationError):
            TriageResult(**data)

    def test_missing_information_valid_strings_accepted(self):
        """Valid non-empty strings in missing_information should be accepted."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test",
            "entities": [],
            "priority": "P1",
            "missing_information": ["  valid with spaces  ", "another item"],
        }
        result = TriageResult(**data)
        assert result.missing_information == ["  valid with spaces  ", "another item"]

    def test_missing_required_fields_rejected(self):
        """Missing required fields should be rejected."""
        data = {"summary": "Test", "entities": [], "priority": "P1"}
        with pytest.raises(ValidationError):
            TriageResult(**data)

    def test_extra_fields_rejected(self):
        """Extra top-level fields should be rejected."""
        data = {
            "issue_category": "PAYMENT_ISSUE",
            "summary": "Test",
            "entities": [],
            "priority": "P1",
            "extra_field": "not allowed",
        }
        with pytest.raises(ValidationError):
            TriageResult(**data)