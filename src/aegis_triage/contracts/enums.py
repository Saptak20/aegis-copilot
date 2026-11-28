"""Enumeration types for the AEGIS Triage Agent contracts.

All enum values are approved and must not be changed without team agreement.
"""

from enum import Enum


class IssueCategory(str, Enum):
    """Approved issue categories for complaint classification."""

    PAYMENT_ISSUE = "PAYMENT_ISSUE"
    DUPLICATE_PAYMENT = "DUPLICATE_PAYMENT"
    REFUND_DELAY = "REFUND_DELAY"
    ORDER_STATUS_OR_DELIVERY = "ORDER_STATUS_OR_DELIVERY"
    WRONG_OR_DAMAGED_ITEM = "WRONG_OR_DAMAGED_ITEM"
    ACCOUNT_OR_SECURITY = "ACCOUNT_OR_SECURITY"
    TECHNICAL_ISSUE = "TECHNICAL_ISSUE"
    INVOICE_OR_BILLING = "INVOICE_OR_BILLING"
    GENERAL_QUERY = "GENERAL_QUERY"
    UNCLEAR = "UNCLEAR"


class Priority(str, Enum):
    """Approved priority levels."""

    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class EntityType(str, Enum):
    """Approved entity types for extraction.

    Extensible through agreed contract change only.
    """

    # Identifiers
    ORDER_ID = "ORDER_ID"
    PAYMENT_ID = "PAYMENT_ID"
    CUSTOMER_ID = "CUSTOMER_ID"
    TRANSACTION_ID = "TRANSACTION_ID"
    INVOICE_ID = "INVOICE_ID"
    PRODUCT_ID = "PRODUCT_ID"
    # Values
    AMOUNT = "AMOUNT"
    CURRENCY = "CURRENCY"
    PAYMENT_STATUS = "PAYMENT_STATUS"
    ORDER_STATUS = "ORDER_STATUS"
    DATE = "DATE"
    TIME = "TIME"
    QUANTITY = "QUANTITY"


class EntitySource(str, Enum):
    """Provenance of an extracted entity."""

    COMPLAINT_TEXT = "complaint_text"
    AVAILABLE_CASE_INFO = "available_case_info"