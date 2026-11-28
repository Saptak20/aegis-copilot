"""Tests for CaseInput contract validation."""

import pytest
from pydantic import ValidationError

from src.aegis_triage.contracts import CaseInput


class TestCaseInputValid:
    """Tests for valid CaseInput payloads."""

    def test_minimal_valid_input(self):
        """Minimal valid input with empty available_case_info."""
        data = {
            "case_id": "CASE-2024-001234",
            "complaint_text": "My order is delayed.",
            "available_case_info": {},
        }
        model = CaseInput(**data)
        assert model.case_id == "CASE-2024-001234"
        assert model.complaint_text == "My order is delayed."
        assert model.available_case_info == {}

    def test_full_valid_input_with_nested_context(self):
        """Valid input with nested available_case_info."""
        data = {
            "case_id": "CASE-2024-001234",
            "complaint_text": "₹1,499 deducted but order ORD-1042 pending. Payment PAY-801 shows SUCCESS.",
            "available_case_info": {
                "payments": [
                    {"payment_id": "PAY-801", "amount": 1499, "status": "SUCCESS", "timestamp": "2024-01-15T10:30:00Z"}
                ],
                "orders": [
                    {"order_id": "ORD-1042", "status": "PENDING", "items": [{"sku": "SKU-555", "qty": 1}]}
                ],
                "customer": {"customer_id": "CUST-99001", "tier": "PREMIUM"},
            },
        }
        model = CaseInput(**data)
        assert model.case_id == "CASE-2024-001234"
        assert "PAY-801" in model.complaint_text
        assert "payments" in model.available_case_info
        assert "customer" in model.available_case_info

    def test_extra_fields_rejected(self):
        """Extra top-level fields should be rejected."""
        data = {
            "case_id": "CASE-2024-001234",
            "complaint_text": "Test complaint",
            "available_case_info": {},
            "extra_field": "not allowed",
        }
        with pytest.raises(ValidationError) as exc_info:
            CaseInput(**data)
        assert "extra_field" in str(exc_info.value)


class TestCaseInputInvalid:
    """Tests for invalid CaseInput payloads."""

    def test_empty_case_id_rejected(self):
        """Empty case_id should be rejected."""
        data = {"case_id": "", "complaint_text": "Valid complaint", "available_case_info": {}}
        with pytest.raises(ValidationError) as exc_info:
            CaseInput(**data)
        assert "case_id" in str(exc_info.value).lower()
        assert "empty" in str(exc_info.value).lower()

    def test_whitespace_only_case_id_rejected(self):
        """Whitespace-only case_id should be rejected."""
        data = {"case_id": "   ", "complaint_text": "Valid complaint", "available_case_info": {}}
        with pytest.raises(ValidationError) as exc_info:
            CaseInput(**data)
        assert "case_id" in str(exc_info.value).lower()
        assert "whitespace" in str(exc_info.value).lower()

    def test_empty_complaint_text_rejected(self):
        """Empty complaint_text should be rejected."""
        data = {"case_id": "CASE-123", "complaint_text": "", "available_case_info": {}}
        with pytest.raises(ValidationError) as exc_info:
            CaseInput(**data)
        assert "complaint_text" in str(exc_info.value).lower()
        assert "empty" in str(exc_info.value).lower()

    def test_whitespace_only_complaint_text_rejected(self):
        """Whitespace-only complaint_text should be rejected."""
        data = {"case_id": "CASE-123", "complaint_text": "  \t\n  ", "available_case_info": {}}
        with pytest.raises(ValidationError) as exc_info:
            CaseInput(**data)
        assert "complaint_text" in str(exc_info.value).lower()
        assert "whitespace" in str(exc_info.value).lower()

    def test_both_fields_whitespace_rejected(self):
        """Both fields whitespace should be rejected."""
        data = {"case_id": "  ", "complaint_text": "  ", "available_case_info": {}}
        with pytest.raises(ValidationError):
            CaseInput(**data)

    def test_non_string_case_id_rejected(self):
        """Non-string case_id should be rejected."""
        data = {"case_id": 12345, "complaint_text": "Valid", "available_case_info": {}}
        with pytest.raises(ValidationError):
            CaseInput(**data)

    def test_non_string_complaint_text_rejected(self):
        """Non-string complaint_text should be rejected."""
        data = {"case_id": "CASE-123", "complaint_text": 12345, "available_case_info": {}}
        with pytest.raises(ValidationError):
            CaseInput(**data)

    def test_missing_case_id_rejected(self):
        """Missing case_id should be rejected."""
        data = {"complaint_text": "Valid", "available_case_info": {}}
        with pytest.raises(ValidationError):
            CaseInput(**data)

    def test_missing_complaint_text_rejected(self):
        """Missing complaint_text should be rejected."""
        data = {"case_id": "CASE-123", "available_case_info": {}}
        with pytest.raises(ValidationError):
            CaseInput(**data)

    def test_missing_available_case_info_rejected(self):
        """Missing available_case_info should be rejected."""
        data = {"case_id": "CASE-123", "complaint_text": "Valid"}
        with pytest.raises(ValidationError):
            CaseInput(**data)

    def test_available_case_info_non_dict_rejected(self):
        """Non-dict available_case_info should be rejected."""
        data = {"case_id": "CASE-123", "complaint_text": "Valid", "available_case_info": "not a dict"}
        with pytest.raises(ValidationError):
            CaseInput(**data)

    def test_available_case_info_list_rejected(self):
        """List available_case_info should be rejected."""
        data = {"case_id": "CASE-123", "complaint_text": "Valid", "available_case_info": []}
        with pytest.raises(ValidationError):
            CaseInput(**data)