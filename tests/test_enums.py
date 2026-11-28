"""Tests for enum definitions."""

from src.aegis_triage.contracts.enums import (
    IssueCategory,
    Priority,
    EntityType,
    EntitySource,
)


class TestIssueCategory:
    """Tests for IssueCategory enum."""

    def test_all_approved_categories_exist(self):
        expected = {
            "PAYMENT_ISSUE",
            "DUPLICATE_PAYMENT",
            "REFUND_DELAY",
            "ORDER_STATUS_OR_DELIVERY",
            "WRONG_OR_DAMAGED_ITEM",
            "ACCOUNT_OR_SECURITY",
            "TECHNICAL_ISSUE",
            "INVOICE_OR_BILLING",
            "GENERAL_QUERY",
            "UNCLEAR",
        }
        actual = {cat.name for cat in IssueCategory}
        assert actual == expected

    def test_values_match_names(self):
        for cat in IssueCategory:
            assert cat.value == cat.name


class TestPriority:
    """Tests for Priority enum."""

    def test_all_priorities_exist(self):
        expected = {"P0", "P1", "P2", "P3"}
        actual = {pri.name for pri in Priority}
        assert actual == expected

    def test_values_match_names(self):
        for pri in Priority:
            assert pri.value == pri.name


class TestEntityType:
    """Tests for EntityType enum."""

    def test_all_approved_types_exist(self):
        expected = {
            "ORDER_ID",
            "PAYMENT_ID",
            "CUSTOMER_ID",
            "TRANSACTION_ID",
            "INVOICE_ID",
            "PRODUCT_ID",
            "AMOUNT",
            "CURRENCY",
            "PAYMENT_STATUS",
            "ORDER_STATUS",
            "DATE",
            "TIME",
            "QUANTITY",
        }
        actual = {etype.name for etype in EntityType}
        assert actual == expected

    def test_values_match_names(self):
        for etype in EntityType:
            assert etype.value == etype.name


class TestEntitySource:
    """Tests for EntitySource enum."""

    def test_both_sources_exist(self):
        expected = {"COMPLAINT_TEXT", "AVAILABLE_CASE_INFO"}
        actual = {src.name for src in EntitySource}
        assert actual == expected

    def test_values_match_expected(self):
        assert EntitySource.COMPLAINT_TEXT.value == "complaint_text"
        assert EntitySource.AVAILABLE_CASE_INFO.value == "available_case_info"