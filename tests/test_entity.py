"""Tests for Entity contract validation."""

import pytest
from pydantic import ValidationError

from src.aegis_triage.contracts import Entity, EntityType, EntitySource


class TestEntityValid:
    """Tests for valid Entity payloads."""

    def test_minimal_valid_entity(self):
        """Minimal valid entity."""
        data = {
            "type": "ORDER_ID",
            "value": "ORD-1042",
            "source": "complaint_text",
        }
        entity = Entity(**data)
        assert entity.type == EntityType.ORDER_ID
        assert entity.value == "ORD-1042"
        assert entity.source == EntitySource.COMPLAINT_TEXT

    def test_all_entity_types_accepted(self):
        """All approved entity types should be accepted."""
        for etype in EntityType:
            data = {"type": etype.value, "value": "test-value", "source": "complaint_text"}
            entity = Entity(**data)
            assert entity.type == etype

    def test_both_sources_accepted(self):
        """Both entity sources should be accepted."""
        for source in EntitySource:
            data = {"type": "ORDER_ID", "value": "ORD-1042", "source": source.value}
            entity = Entity(**data)
            assert entity.source == source

    def test_enum_values_used_in_json_serialization(self):
        """Enum values should be string values when using JSON serialization mode."""
        entity = Entity(type=EntityType.PAYMENT_ID, value="PAY-801", source=EntitySource.AVAILABLE_CASE_INFO)
        dumped = entity.model_dump(mode="json")
        assert dumped["type"] == "PAYMENT_ID"
        assert dumped["source"] == "available_case_info"

    def test_enum_attributes_are_enum_instances(self):
        """Enum attributes should be enum instances, not strings."""
        entity = Entity(type=EntityType.PAYMENT_ID, value="PAY-801", source=EntitySource.AVAILABLE_CASE_INFO)
        assert isinstance(entity.type, EntityType)
        assert isinstance(entity.source, EntitySource)
        assert entity.type == EntityType.PAYMENT_ID
        assert entity.source == EntitySource.AVAILABLE_CASE_INFO


class TestEntityInvalid:
    """Tests for invalid Entity payloads."""

    def test_invalid_type_rejected(self):
        """Invalid entity type should be rejected."""
        data = {"type": "INVALID_TYPE", "value": "ORD-1042", "source": "complaint_text"}
        with pytest.raises(ValidationError) as exc_info:
            Entity(**data)
        assert "type" in str(exc_info.value).lower()

    def test_invalid_source_rejected(self):
        """Invalid entity source should be rejected."""
        data = {"type": "ORDER_ID", "value": "ORD-1042", "source": "invalid_source"}
        with pytest.raises(ValidationError) as exc_info:
            Entity(**data)
        assert "source" in str(exc_info.value).lower()

    def test_empty_value_rejected(self):
        """Empty entity value should be rejected."""
        data = {"type": "ORDER_ID", "value": "", "source": "complaint_text"}
        with pytest.raises(ValidationError) as exc_info:
            Entity(**data)
        assert "value" in str(exc_info.value).lower()
        assert "empty" in str(exc_info.value).lower()

    def test_whitespace_only_value_rejected(self):
        """Whitespace-only entity value should be rejected."""
        data = {"type": "ORDER_ID", "value": "  \t\n  ", "source": "complaint_text"}
        with pytest.raises(ValidationError) as exc_info:
            Entity(**data)
        assert "value" in str(exc_info.value).lower()
        assert "whitespace" in str(exc_info.value).lower()

    def test_non_string_value_rejected(self):
        """Non-string entity value should be rejected."""
        data = {"type": "AMOUNT", "value": 1499, "source": "complaint_text"}
        with pytest.raises(ValidationError):
            Entity(**data)

    def test_missing_type_rejected(self):
        """Missing type should be rejected."""
        data = {"value": "ORD-1042", "source": "complaint_text"}
        with pytest.raises(ValidationError):
            Entity(**data)

    def test_missing_value_rejected(self):
        """Missing value should be rejected."""
        data = {"type": "ORDER_ID", "source": "complaint_text"}
        with pytest.raises(ValidationError):
            Entity(**data)

    def test_missing_source_rejected(self):
        """Missing source should be rejected."""
        data = {"type": "ORDER_ID", "value": "ORD-1042"}
        with pytest.raises(ValidationError):
            Entity(**data)

    def test_extra_fields_rejected(self):
        """Extra fields should be rejected."""
        data = {"type": "ORDER_ID", "value": "ORD-1042", "source": "complaint_text", "extra": "field"}
        with pytest.raises(ValidationError):
            Entity(**data)