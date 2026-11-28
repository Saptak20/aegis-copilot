"""Tests for the Triage Agent core logic."""

import pytest
from pydantic import ValidationError

from src.aegis_triage.contracts import CaseInput, IssueCategory, Priority, EntityType, EntitySource
from src.aegis_triage.agent import run_triage


class TestPaymentIssue:
    """Tests for PAYMENT_ISSUE classification and P1 priority."""

    def test_payment_deducted_order_pending_p1(self):
        """Payment deducted but order pending → PAYMENT_ISSUE, P1."""
        case = CaseInput(
            case_id="CASE-001",
            complaint_text="₹1,499 was deducted from my account but order ORD-1042 is still showing as pending. Payment ID PAY-801 shows SUCCESS.",
            available_case_info={
                "payments": [{"payment_id": "PAY-801", "amount": 1499, "status": "SUCCESS", "timestamp": "2024-01-15T10:30:00Z"}],
                "orders": [{"order_id": "ORD-1042", "status": "PENDING", "items": [{"sku": "SKU-555", "qty": 1}]}],
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.PAYMENT_ISSUE
        assert result.priority == Priority.P1
        assert "₹1,499" in result.summary or "1499" in result.summary
        assert "PAY-801" in result.summary or "payment" in result.summary.lower()
        assert "ORD-1042" in result.summary or "order" in result.summary.lower()

        # Check entities from both sources
        entity_types = {e.type for e in result.entities}
        assert EntityType.PAYMENT_ID in entity_types
        assert EntityType.ORDER_ID in entity_types
        assert EntityType.AMOUNT in entity_types

        # Check source attribution
        payment_ids = [e for e in result.entities if e.type == EntityType.PAYMENT_ID]
        assert any(e.source == EntitySource.COMPLAINT_TEXT for e in payment_ids)
        assert any(e.source == EntitySource.AVAILABLE_CASE_INFO for e in payment_ids)

        # Missing information should include payment-order linkage
        missing = result.missing_information
        assert any("linked" in m.lower() or "linkage" in m.lower() for m in missing)

    def test_payment_failed_but_charged(self):
        """Payment failed but amount charged → PAYMENT_ISSUE, P1."""
        case = CaseInput(
            case_id="CASE-002",
            complaint_text="My payment failed but ₹2,500 was still deducted from my card. Transaction TXN-998877.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.PAYMENT_ISSUE
        assert result.priority == Priority.P1
        assert "2500" in result.summary or "2,500" in result.summary


class TestDuplicatePayment:
    """Tests for DUPLICATE_PAYMENT classification and P1 priority."""

    def test_charged_twice_for_same_order(self):
        """Charged twice for same order → DUPLICATE_PAYMENT, P1."""
        case = CaseInput(
            case_id="CASE-003",
            complaint_text="I was charged twice for order ORD-2001. Two payments PAY-100 and PAY-101 for the same amount.",
            available_case_info={
                "payments": [
                    {"payment_id": "PAY-100", "amount": 999, "status": "SUCCESS"},
                    {"payment_id": "PAY-101", "amount": 999, "status": "SUCCESS"},
                ],
                "orders": [{"order_id": "ORD-2001", "status": "CONFIRMED"}],
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.DUPLICATE_PAYMENT
        assert result.priority == Priority.P1
        assert "duplicate" in result.summary.lower() or "twice" in result.summary.lower()


class TestRefundDelay:
    """Tests for REFUND_DELAY classification and P2 priority."""

    def test_refund_not_received(self):
        """Refund not received after return → REFUND_DELAY, P2."""
        case = CaseInput(
            case_id="CASE-004",
            complaint_text="I returned order ORD-3005 on 2024-01-10 but haven't received my refund of ₹3,200 yet. It's been 15 days.",
            available_case_info={
                "orders": [{"order_id": "ORD-3005", "status": "RETURNED", "items": [{"sku": "SKU-777", "qty": 1}]}],
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.REFUND_DELAY
        assert result.priority == Priority.P2
        assert "refund" in result.summary.lower()


class TestOrderStatusOrDelivery:
    """Tests for ORDER_STATUS_OR_DELIVERY classification and P2 priority."""

    def test_order_not_delivered(self):
        """Order shipped but not delivered → ORDER_STATUS_OR_DELIVERY, P2."""
        case = CaseInput(
            case_id="CASE-005",
            complaint_text="Order ORD-4001 shows shipped since 2024-01-05 but not delivered yet. Tracking not updating.",
            available_case_info={
                "orders": [{"order_id": "ORD-4001", "status": "SHIPPED", "items": [{"sku": "SKU-888", "qty": 2}]}],
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ORDER_STATUS_OR_DELIVERY
        assert result.priority == Priority.P2
        assert "order" in result.summary.lower() or "delivery" in result.summary.lower()


class TestWrongOrDamagedItem:
    """Tests for WRONG_OR_DAMAGED_ITEM classification and P2 priority."""

    def test_wrong_item_received(self):
        """Wrong item received → WRONG_OR_DAMAGED_ITEM, P2."""
        case = CaseInput(
            case_id="CASE-006",
            complaint_text="I ordered SKU-999 but received SKU-111 instead. Order ORD-5002 has the wrong item.",
            available_case_info={
                "orders": [{"order_id": "ORD-5002", "status": "DELIVERED", "items": [{"sku": "SKU-999", "qty": 1}]}],
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.WRONG_OR_DAMAGED_ITEM
        assert result.priority == Priority.P2
        assert "wrong" in result.summary.lower() or "item" in result.summary.lower()


class TestAccountOrSecurity:
    """Tests for ACCOUNT_OR_SECURITY classification and P1 priority (without assessment)."""

    def test_account_hacked_without_assessment_p1(self):
        """Account hacked without security assessment -> P1 (suspected)."""
        case = CaseInput(
            case_id="CASE-007",
            complaint_text="My account was hacked! Someone else logged in and changed my password. Unauthorized access detected.",
            available_case_info={
                "customer": {"customer_id": "CUST-12345", "tier": "PREMIUM"},
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1  # No assessment = suspected = P1


class TestTechnicalIssue:
    """Tests for TECHNICAL_ISSUE classification and impact-based priority."""

    def test_app_crashing_during_checkout_p2(self):
        """App crashing during checkout -> TECHNICAL_ISSUE, P2 (individual user blocked from important feature)."""
        case = CaseInput(
            case_id="CASE-008",
            complaint_text="The app keeps crashing when I try to checkout. Error code ERR-500 appears.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.TECHNICAL_ISSUE
        assert result.priority == Priority.P2
        assert "technical" in result.summary.lower() or "app" in result.summary.lower()


class TestInvoiceOrBilling:
    """Tests for INVOICE_OR_BILLING classification and P2 priority."""

    def test_incorrect_invoice_amount(self):
        """Wrong invoice amount → INVOICE_OR_BILLING, P2."""
        case = CaseInput(
            case_id="CASE-009",
            complaint_text="Invoice INV-2024-001 shows ₹5,000 but my order was only ₹3,500. Billing discrepancy.",
            available_case_info={
                "invoices": [{"invoice_id": "INV-2024-001", "amount": 5000}],
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.INVOICE_OR_BILLING
        assert result.priority == Priority.P2
        assert "invoice" in result.summary.lower() or "billing" in result.summary.lower()


class TestGeneralQuery:
    """Tests for GENERAL_QUERY classification and P3 priority."""

    def test_how_to_return(self):
        """General question → GENERAL_QUERY, P3."""
        case = CaseInput(
            case_id="CASE-010",
            complaint_text="How do I return an item? What is the return policy?",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.GENERAL_QUERY
        assert result.priority == Priority.P3
        assert "inquiry" in result.summary.lower() or "question" in result.summary.lower() or "general" in result.summary.lower()


class TestUnclearCategory:
    """Tests for UNCLEAR classification and the unresolved priority boundary."""

    def test_unclear_raises_error(self):
        """Unclear complaint should raise ValueError (no priority fallback)."""
        case = CaseInput(
            case_id="CASE-011",
            complaint_text="Something is wrong but I don't know what. Help me.",
            available_case_info={},
        )
        with pytest.raises(ValueError) as exc_info:
            run_triage(case)
        assert "UNCLEAR" in str(exc_info.value)
        assert "priority" in str(exc_info.value).lower()

    def test_vague_complaint_unclear(self):
        """Vague complaint without specific issue → UNCLEAR."""
        case = CaseInput(
            case_id="CASE-012",
            complaint_text="This is bad. I am unhappy.",
            available_case_info={},
        )
        with pytest.raises(ValueError) as exc_info:
            run_triage(case)
        assert "UNCLEAR" in str(exc_info.value)


class TestEntityExtraction:
    """Tests for entity extraction from both sources."""

    def test_entities_from_complaint_text(self):
        """Entities extracted from complaint_text have correct source."""
        case = CaseInput(
            case_id="CASE-013",
            complaint_text="Payment PAY-999 for order ORD-888 was deducted but order shows pending. Amount ₹5,000.",
            available_case_info={},
        )
        result = run_triage(case)

        payment_ids = [e for e in result.entities if e.type == EntityType.PAYMENT_ID]
        order_ids = [e for e in result.entities if e.type == EntityType.ORDER_ID]
        amounts = [e for e in result.entities if e.type == EntityType.AMOUNT]

        assert len(payment_ids) >= 1
        assert all(e.source == EntitySource.COMPLAINT_TEXT for e in payment_ids)
        assert len(order_ids) >= 1
        assert all(e.source == EntitySource.COMPLAINT_TEXT for e in order_ids)
        assert len(amounts) >= 1
        assert all(e.source == EntitySource.COMPLAINT_TEXT for e in amounts)

    def test_entities_from_available_case_info(self):
        """Entities extracted from available_case_info have correct source."""
        case = CaseInput(
            case_id="CASE-014",
            complaint_text="My order is pending.",
            available_case_info={
                "orders": [{"order_id": "ORD-777", "status": "PENDING", "items": [{"sku": "SKU-111", "qty": 3}]}],
                "customer": {"customer_id": "CUST-999"},
            },
        )
        result = run_triage(case)

        order_ids = [e for e in result.entities if e.type == EntityType.ORDER_ID]
        order_statuses = [e for e in result.entities if e.type == EntityType.ORDER_STATUS]
        product_ids = [e for e in result.entities if e.type == EntityType.PRODUCT_ID]
        quantities = [e for e in result.entities if e.type == EntityType.QUANTITY]
        customer_ids = [e for e in result.entities if e.type == EntityType.CUSTOMER_ID]

        assert len(order_ids) >= 1
        # ORDER_ID only from available_case_info (not in complaint text)
        assert all(e.source == EntitySource.AVAILABLE_CASE_INFO for e in order_ids)
        assert len(order_statuses) >= 1
        # ORDER_STATUS may come from both sources (complaint says "pending")
        # At least one should be from available_case_info
        assert any(e.source == EntitySource.AVAILABLE_CASE_INFO for e in order_statuses)
        assert len(product_ids) >= 1
        assert all(e.source == EntitySource.AVAILABLE_CASE_INFO for e in product_ids)
        assert len(quantities) >= 1
        assert all(e.source == EntitySource.AVAILABLE_CASE_INFO for e in quantities)
        assert len(customer_ids) >= 1
        assert all(e.source == EntitySource.AVAILABLE_CASE_INFO for e in customer_ids)

    def test_no_duplicate_entities(self):
        """Same entity from both sources should not be duplicated."""
        case = CaseInput(
            case_id="CASE-015",
            complaint_text="Order ORD-123 is pending.",
            available_case_info={
                "orders": [{"order_id": "ORD-123", "status": "PENDING"}],
            },
        )
        result = run_triage(case)

        order_ids = [e for e in result.entities if e.type == EntityType.ORDER_ID and e.value == "ORD-123"]
        # Should have at most 2 (one from each source) but not more
        assert len(order_ids) <= 2

    def test_no_invented_entities(self):
        """Entities not present in input should not be invented."""
        case = CaseInput(
            case_id="CASE-016",
            complaint_text="I have a question about my order.",
            available_case_info={},
        )
        result = run_triage(case)

        # Should not have invented order IDs, payment IDs, etc.
        for entity in result.entities:
            assert entity.value in case.complaint_text.upper() or str(entity.value) in str(case.available_case_info)


class TestSummaryGeneration:
    """Tests for summary generation quality."""

    def test_summary_non_empty(self):
        """Summary must be non-empty."""
        case = CaseInput(
            case_id="CASE-017",
            complaint_text="Payment deducted but order pending.",
            available_case_info={},
        )
        result = run_triage(case)
        assert result.summary
        assert result.summary.strip()

    def test_summary_preserves_customer_meaning(self):
        """Summary should reflect customer's stated issue."""
        case = CaseInput(
            case_id="CASE-018",
            complaint_text="₹10,000 charged for order ORD-999 but order not confirmed.",
            available_case_info={},
        )
        result = run_triage(case)
        assert "10000" in result.summary or "10,000" in result.summary
        assert "ORD-999" in result.summary

    def test_summary_includes_system_context_when_relevant(self):
        """Summary should include system context when clearly attributed."""
        case = CaseInput(
            case_id="CASE-019",
            complaint_text="Payment deducted but order pending.",
            available_case_info={
                "payments": [{"payment_id": "PAY-111", "status": "SUCCESS"}],
            },
        )
        result = run_triage(case)
        # Should mention system context
        assert "system context" in result.summary.lower() or "PAY-111" in result.summary or "SUCCESS" in result.summary


class TestMissingInformation:
    """Tests for missing information identification."""

    def test_missing_payment_id_when_relevant(self):
        """Missing payment ID should be flagged for payment issues."""
        case = CaseInput(
            case_id="CASE-020",
            complaint_text="Money was deducted but order not placed.",
            available_case_info={},
        )
        result = run_triage(case)
        missing = result.missing_information
        assert any("payment" in m.lower() and "id" in m.lower() for m in missing)

    def test_missing_order_id_when_relevant(self):
        """Missing order ID should be flagged for order issues."""
        case = CaseInput(
            case_id="CASE-021",
            complaint_text="My order hasn't arrived yet.",
            available_case_info={},
        )
        result = run_triage(case)
        missing = result.missing_information
        assert any("order" in m.lower() and "id" in m.lower() for m in missing)

    def test_info_already_supplied_not_marked_missing(self):
        """Information already in available_case_info should not be marked missing."""
        case = CaseInput(
            case_id="CASE-022",
            complaint_text="Payment PAY-222 for order ORD-222 deducted but order pending.",
            available_case_info={
                "payments": [{"payment_id": "PAY-222", "amount": 1000, "status": "SUCCESS"}],
                "orders": [{"order_id": "ORD-222", "status": "PENDING"}],
            },
        )
        result = run_triage(case)
        missing = result.missing_information
        # Should NOT ask for payment ID or order ID since they're provided
        payment_id_missing = any("payment" in m.lower() and "id" in m.lower() for m in missing)
        order_id_missing = any("order" in m.lower() and "id" in m.lower() for m in missing)
        assert not payment_id_missing or "linkage" in str(missing).lower()
        assert not order_id_missing

    def test_empty_missing_when_all_info_present(self):
        """Empty missing_information list when no relevant gaps."""
        case = CaseInput(
            case_id="CASE-023",
            complaint_text="How do I track my order?",
            available_case_info={},
        )
        result = run_triage(case)
        # GENERAL_QUERY may have empty missing_information
        assert isinstance(result.missing_information, list)


class TestMultipleIssuesHighestPriority:
    """Tests for multiple issues → highest applicable priority."""

    def test_security_and_payment_issue_p1_wins(self):
        """Security issue (P1) and payment issue (P1) -> P1."""
        case = CaseInput(
            case_id="CASE-024",
            complaint_text="My account was hacked and someone made a payment PAY-333 for order ORD-333 that I didn't authorize.",
            available_case_info={
                "payments": [{"payment_id": "PAY-333", "amount": 5000, "status": "SUCCESS"}],
                "orders": [{"order_id": "ORD-333", "status": "CONFIRMED"}],
            },
        )
        result = run_triage(case)
        # Should classify as ACCOUNT_OR_SECURITY (first matching rule) with P1 (no assessment)
        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1


class TestInvalidInput:
    """Tests for invalid input handling."""

    def test_empty_case_id_rejected(self):
        """Empty case_id should be rejected by CaseInput validation."""
        with pytest.raises(ValidationError):
            CaseInput(case_id="", complaint_text="Test", available_case_info={})

    def test_empty_complaint_text_rejected(self):
        """Empty complaint_text should be rejected by CaseInput validation."""
        with pytest.raises(ValidationError):
            CaseInput(case_id="CASE-1", complaint_text="", available_case_info={})

    def test_whitespace_complaint_text_rejected(self):
        """Whitespace-only complaint_text should be rejected."""
        with pytest.raises(ValidationError):
            CaseInput(case_id="CASE-1", complaint_text="   ", available_case_info={})


class TestValidOutputStructure:
    """Tests ensuring valid TriageResult output structure."""

    def test_all_required_fields_present(self):
        """All TriageResult fields must be populated."""
        case = CaseInput(
            case_id="CASE-025",
            complaint_text="Payment deducted but order pending.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category is not None
        assert result.summary is not None
        assert result.summary.strip()
        assert isinstance(result.entities, list)
        assert result.priority is not None
        assert isinstance(result.missing_information, list)

    def test_entities_are_valid_entity_objects(self):
        """All entities must be valid Entity objects with required fields."""
        case = CaseInput(
            case_id="CASE-026",
            complaint_text="Order ORD-444 pending.",
            available_case_info={},
        )
        result = run_triage(case)

        for entity in result.entities:
            assert entity.type in EntityType
            assert entity.value
            assert entity.value.strip()
            assert entity.source in EntitySource

    def test_missing_information_items_non_empty(self):
        """All missing_information items must be non-empty strings."""
        case = CaseInput(
            case_id="CASE-027",
            complaint_text="Payment deducted but order pending.",
            available_case_info={},
        )
        result = run_triage(case)

        for item in result.missing_information:
            assert isinstance(item, str)
            assert item.strip()


# =============================================================================
# New Priority Boundary Tests (Prompt 07)
# =============================================================================


class TestTechnicalIssuePriorityBoundaries:
    """Tests for TECHNICAL_ISSUE impact-based priority boundaries."""

    def test_system_wide_outage_p0(self):
        """System-wide outage -> TECHNICAL_ISSUE, P0."""
        case = CaseInput(
            case_id="TECH-001",
            complaint_text="The entire platform is down! System-wide outage affecting all users.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.TECHNICAL_ISSUE
        assert result.priority == Priority.P0

    def test_checkout_unavailable_for_many_users_p1(self):
        """Checkout unavailable for many users -> TECHNICAL_ISSUE, P1."""
        case = CaseInput(
            case_id="TECH-002",
            complaint_text="Many customers reporting checkout is unavailable. Payment gateway down for multiple users.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.TECHNICAL_ISSUE
        assert result.priority == Priority.P1

    def test_individual_user_blocked_from_feature_p2(self):
        """Individual user blocked from important feature -> TECHNICAL_ISSUE, P2."""
        case = CaseInput(
            case_id="TECH-003",
            complaint_text="I cannot access my dashboard. The feature is broken for me.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.TECHNICAL_ISSUE
        assert result.priority == Priority.P2

    def test_minor_ui_bug_p3(self):
        """Minor UI bug -> TECHNICAL_ISSUE, P3."""
        case = CaseInput(
            case_id="TECH-004",
            complaint_text="There's a minor UI alignment issue on the settings page. Button is slightly misaligned.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.TECHNICAL_ISSUE
        assert result.priority == Priority.P3

    def test_unknown_impact_raises_error(self):
        """Technical issue with unknown impact should raise ValueError (no auto P0/P1)."""
        case = CaseInput(
            case_id="TECH-005",
            complaint_text="Something technical is wrong.",
            available_case_info={},
        )
        with pytest.raises(ValueError) as exc_info:
            run_triage(case)
        assert "impact scope and severity unknown" in str(exc_info.value).lower()
        assert "missing information" in str(exc_info.value).lower()


class TestAccountSecurityPriorityBoundaries:
    """Tests for ACCOUNT_OR_SECURITY priority boundaries."""

    def test_confirmed_active_compromise_p1_without_assessment(self):
        """Customer says compromised without assessment -> P1 (suspected, not confirmed)."""
        case = CaseInput(
            case_id="SEC-001",
            complaint_text="My account was hacked! Someone else logged in and changed my password. Unauthorized access detected.",
            available_case_info={
                "customer": {"customer_id": "CUST-12345", "tier": "PREMIUM"},
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1  # No assessment = suspected = P1

    def test_suspected_unauthorized_access_p1(self):
        """Suspected unauthorized access -> ACCOUNT_OR_SECURITY, P1."""
        case = CaseInput(
            case_id="SEC-002",
            complaint_text="I see suspicious login activity from an unknown device. Someone may have accessed my account.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_complete_account_access_blockage_p2(self):
        """Complete inability to access account -> ACCOUNT_OR_SECURITY, P2."""
        case = CaseInput(
            case_id="SEC-003",
            complaint_text="I cannot log in to my account. Login keeps failing even with correct password. I'm completely locked out.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P2

    def test_routine_password_reset_p3(self):
        """Routine password reset -> ACCOUNT_OR_SECURITY, P3."""
        case = CaseInput(
            case_id="SEC-004",
            complaint_text="I forgot my password and need to reset it. How do I reset my password?",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P3

    def test_ordinary_login_failure_not_p0(self):
        """Ordinary login failure should never automatically receive P0."""
        case = CaseInput(
            case_id="SEC-005",
            complaint_text="I cannot log in to my account. Login is not working.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        # Should be P2 (complete access blockage) not P0
        assert result.priority == Priority.P2
        assert result.priority != Priority.P0

    def test_suspected_unauthorized_access_with_suspicious_keyword_p1(self):
        """Suspicious activity keyword triggers P1."""
        case = CaseInput(
            case_id="SEC-006",
            complaint_text="I noticed strange login activity from an unknown location. Suspicious access detected.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_missing_information_for_account_security(self):
        """Missing information should be identified for account security issues."""
        case = CaseInput(
            case_id="SEC-007",
            complaint_text="My account was hacked! Someone accessed it without permission.",
            available_case_info={},
        )
        result = run_triage(case)

        missing = result.missing_information
        assert any("customer id" in m.lower() for m in missing)
        # Check for compromise confirmation and scope messages
        assert any("compromise" in m.lower() or "confirmation" in m.lower() for m in missing)
        assert any("scope" in m.lower() or "exposure" in m.lower() for m in missing)

    def test_customer_reported_compromise_without_system_confirmation_is_suspected_p1(self):
        """
        Customer says 'hacked' but NO system confirmation in available_case_info.

        This test documents the current behavior. The approved rules state:
        - P0: 'Confirmed active serious account compromise'
        - P1: 'Suspected unauthorized access or suspicious account activity'

        Team clarification needed: What constitutes 'confirmed' compromise?
        - Customer statement only? (current behavior = P0)
        - System confirmation in available_case_info? (expected = P1 for customer-only)
        """
        case = CaseInput(
            case_id="SEC-008",
            complaint_text="My account was hacked! Someone accessed it without permission.",
            available_case_info={
                "customer": {"customer_id": "CUST-12345"},
                # No security_events, no confirmed flag, no system verification
            },
        )
        result = run_triage(case)

        # Current implementation: P1 (no assessment = suspected = P1)
        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_customer_reported_compromise_with_system_confirmation_is_p1_without_assessment(self):
        """
        Customer says 'hacked' AND system confirms in available_case_info.

        This test documents expected behavior once team clarifies confirmation mechanism.
        Currently available_case_info doesn't have a standard security confirmation field.
        """
        case = CaseInput(
            case_id="SEC-009",
            complaint_text="My account was hacked! Someone accessed it.",
            available_case_info={
                "customer": {"customer_id": "CUST-12345"},
                # Hypothetical confirmation field - not yet standardized
                # "security_verification": {"compromise_confirmed": True, "verified_by": "security_team"},
            },
        )
        result = run_triage(case)

        # Without security_assessment object, still P1
        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1


# =============================================================================
# New Security Assessment P0 Boundary Tests (Prompt 09)
# =============================================================================


class TestSecurityAssessmentP0Boundary:
    """Tests for the new security assessment P0 boundary."""

    def test_customer_reports_hacked_no_assessment_p1(self):
        """Customer reports hacked account, no security assessment -> P1."""
        case = CaseInput(
            case_id="SEC-010",
            complaint_text="My account was hacked! Someone accessed it without permission.",
            available_case_info={"customer": {"customer_id": "CUST-123"}},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1  # No assessment = suspected = P1

    def test_customer_reports_unauthorized_access_no_assessment_p1(self):
        """Customer reports unauthorized access, no assessment -> P1."""
        case = CaseInput(
            case_id="SEC-011",
            complaint_text="Someone accessed my account without my permission.",
            available_case_info={"customer": {"customer_id": "CUST-123"}},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_all_four_trusted_conditions_satisfied_p0(self):
        """All four trusted confirmation conditions satisfied -> P0."""
        case = CaseInput(
            case_id="SEC-012",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "CONFIRMED",
                    "is_active": True,
                    "severity": "SERIOUS",
                    "evidence_ids": ["SEC-101", "SEC-102"]
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P0

    def test_missing_confirmation_status_not_p0(self):
        """Missing confirmation_status -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-013",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "is_active": True,
                    "severity": "SERIOUS",
                    "evidence_ids": ["SEC-101"]
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1  # Missing confirmation_status = not P0

    def test_confirmation_status_not_confirmed_not_p0(self):
        """Confirmation status not CONFIRMED -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-014",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "UNCONFIRMED",
                    "is_active": True,
                    "severity": "SERIOUS",
                    "evidence_ids": ["SEC-101"]
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_confirmation_status_pending_not_p0(self):
        """Confirmation status PENDING -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-015",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "PENDING",
                    "is_active": True,
                    "severity": "SERIOUS",
                    "evidence_ids": ["SEC-101"]
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_is_active_false_not_p0(self):
        """is_active false -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-016",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "CONFIRMED",
                    "is_active": False,
                    "severity": "SERIOUS",
                    "evidence_ids": ["SEC-101"]
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_is_active_missing_not_p0(self):
        """is_active missing -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-017",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "CONFIRMED",
                    "severity": "SERIOUS",
                    "evidence_ids": ["SEC-101"]
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_severity_not_serious_not_p0(self):
        """Severity not SERIOUS -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-018",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "CONFIRMED",
                    "is_active": True,
                    "severity": "MODERATE",
                    "evidence_ids": ["SEC-101"]
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_severity_low_not_p0(self):
        """Severity LOW -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-019",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "CONFIRMED",
                    "is_active": True,
                    "severity": "LOW",
                    "evidence_ids": ["SEC-101"]
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_evidence_ids_missing_not_p0(self):
        """evidence_ids missing -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-020",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "CONFIRMED",
                    "is_active": True,
                    "severity": "SERIOUS"
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_evidence_ids_empty_list_not_p0(self):
        """evidence_ids empty list -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-021",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "CONFIRMED",
                    "is_active": True,
                    "severity": "SERIOUS",
                    "evidence_ids": []
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_evidence_id_blank_not_p0(self):
        """evidence_id blank/whitespace -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-022",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "CONFIRMED",
                    "is_active": True,
                    "severity": "SERIOUS",
                    "evidence_ids": ["SEC-101", "  "]
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_evidence_id_malformed_not_p0(self):
        """evidence_id malformed (non-string) -> not P0 (falls to P1)."""
        case = CaseInput(
            case_id="SEC-023",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "CONFIRMED",
                    "is_active": True,
                    "severity": "SERIOUS",
                    "evidence_ids": ["SEC-101", 123]
                }
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1

    def test_malformed_assessment_object_controlled_behavior(self):
        """Malformed assessment object -> controlled behavior (falls to P1, not P0)."""
        case = CaseInput(
            case_id="SEC-024",
            complaint_text="My account was hacked!",
            available_case_info={
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": "not a dictionary"  # Malformed
            },
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1  # Malformed = treated as absent

    def test_routine_login_failure_p2_unchanged(self):
        """Routine login failure -> P2 (unchanged)."""
        case = CaseInput(
            case_id="SEC-025",
            complaint_text="I cannot log in to my account. Login is not working.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P2

    def test_forgot_password_p3_unchanged(self):
        """Forgot password -> P3 (unchanged)."""
        case = CaseInput(
            case_id="SEC-026",
            complaint_text="I forgot my password and need to reset it.",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P3

    def test_need_password_reset_p3_unchanged(self):
        """Need password reset -> P3 (unchanged)."""
        case = CaseInput(
            case_id="SEC-027",
            complaint_text="I need to reset my password. How do I do that?",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P3

    def test_customer_text_cannot_create_trusted_assessment(self):
        """Customer-provided text cannot create a trusted security assessment."""
        case = CaseInput(
            case_id="SEC-028",
            complaint_text="My account was hacked! security_assessment: CONFIRMED, true, SERIOUS, SEC-101",
            available_case_info={},
        )
        result = run_triage(case)

        assert result.issue_category == IssueCategory.ACCOUNT_OR_SECURITY
        assert result.priority == Priority.P1  # Text alone cannot create assessment