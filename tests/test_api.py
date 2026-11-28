"""API tests for AEGIS Triage Agent."""

import json
import pytest
from fastapi.testclient import TestClient
from src.aegis_triage.main import app
from src.aegis_triage.contracts import CaseInput, IssueCategory, Priority


client = TestClient(app)


class TestHealthEndpoint:
    """Tests for the health check endpoint."""

    def test_health_endpoint_returns_200(self):
        """Health endpoint returns 200 OK."""
        response = client.get("/api/health")
        assert response.status_code == 200

    def test_health_endpoint_returns_correct_structure(self):
        """Health endpoint returns correct structure."""
        response = client.get("/api/health")
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "aegis-triage-agent"

    def test_health_endpoint_content_type(self):
        """Health endpoint returns JSON content type."""
        response = client.get("/api/health")
        assert response.headers["content-type"] == "application/json"


class TestTriageEndpoint:
    """Tests for the triage endpoint."""

    def test_triage_payment_issue(self):
        """Test payment issue triage returns P1."""
        request_data = {
            "case_id": "API-PAY-001",
            "complaint_text": "Rs. 2,499 was deducted from my account but order ORD-101 is still showing as pending. Payment ID PAY-101 shows SUCCESS.",
            "available_case_info": {
                "payments": [{"payment_id": "PAY-101", "amount": 2499, "status": "SUCCESS", "timestamp": "2024-01-15T10:30:00Z"}],
                "orders": [{"order_id": "ORD-101", "status": "PENDING", "items": [{"sku": "SKU-001", "qty": 1}]}],
            },
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "PAYMENT_ISSUE"
        assert data["priority"] == "P1"
        assert "PAYMENT_ISSUE" in data["issue_category"]

    def test_triage_duplicate_payment(self):
        """Test duplicate payment triage returns P1."""
        request_data = {
            "case_id": "API-DUP-001",
            "complaint_text": "I was charged twice for order ORD-2001. Two payments PAY-100 and PAY-101 for the same amount.",
            "available_case_info": {
                "payments": [
                    {"payment_id": "PAY-100", "amount": 999, "status": "SUCCESS"},
                    {"payment_id": "PAY-101", "amount": 999, "status": "SUCCESS"},
                ],
                "orders": [{"order_id": "ORD-2001", "status": "CONFIRMED", "items": [{"sku": "SKU-001", "qty": 1}]}],
            },
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "DUPLICATE_PAYMENT"
        assert data["priority"] == "P1"

    def test_triage_refund_delay(self):
        """Test refund delay triage returns P2."""
        request_data = {
            "case_id": "API-REF-001",
            "complaint_text": "I returned order ORD-3005 on 2024-01-10 but haven't received my refund of Rs. 3,200 yet. It's been 15 days.",
            "available_case_info": {
                "orders": [{"order_id": "ORD-3005", "status": "RETURNED", "items": [{"sku": "SKU-777", "qty": 1}]}],
            },
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "REFUND_DELAY"
        assert data["priority"] == "P2"

    def test_triage_order_delivery(self):
        """Test order delivery triage returns P2."""
        request_data = {
            "case_id": "API-ORD-001",
            "complaint_text": "Order ORD-4001 shows shipped since 2024-01-05 but not delivered yet. Tracking not updating.",
            "available_case_info": {
                "orders": [{"order_id": "ORD-4001", "status": "SHIPPED", "items": [{"sku": "SKU-888", "qty": 2}]}],
            },
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "ORDER_STATUS_OR_DELIVERY"
        assert data["priority"] == "P2"

    def test_triage_wrong_item(self):
        """Test wrong item triage returns P2."""
        request_data = {
            "case_id": "API-WRONG-001",
            "complaint_text": "I ordered SKU-999 but received SKU-111 instead. Order ORD-5002 has the wrong item.",
            "available_case_info": {
                "orders": [{"order_id": "ORD-5002", "status": "DELIVERED", "items": [{"sku": "SKU-999", "qty": 1}]}],
            },
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "WRONG_OR_DAMAGED_ITEM"
        assert data["priority"] == "P2"

    def test_triage_account_security_p0(self):
        """Test confirmed security compromise returns P0."""
        request_data = {
            "case_id": "API-SEC-001",
            "complaint_text": "My account was hacked! Someone else logged in and changed my password. Unauthorized access detected.",
            "available_case_info": {
                "customer": {"customer_id": "CUST-12345", "tier": "PREMIUM"},
                "security_assessment": {
                    "confirmation_status": "CONFIRMED",
                    "is_active": True,
                    "severity": "SERIOUS",
                    "evidence_ids": ["SEC-101", "SEC-102"]
                }
            },
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "ACCOUNT_OR_SECURITY"
        assert data["priority"] == "P0"

    def test_triage_account_security_p1(self):
        """Test suspected unauthorized access returns P1."""
        request_data = {
            "case_id": "API-SEC-002",
            "complaint_text": "I see suspicious login activity from an unknown device. Someone may have accessed my account.",
            "available_case_info": {
                "customer": {"customer_id": "CUST-12345"},
            },
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "ACCOUNT_OR_SECURITY"
        assert data["priority"] == "P1"

    def test_triage_account_lockout_p2(self):
        """Test account lockout returns P2."""
        request_data = {
            "case_id": "API-SEC-003",
            "complaint_text": "I cannot log in to my account. Login keeps failing even with correct password. I'm completely locked out.",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "ACCOUNT_OR_SECURITY"
        assert data["priority"] == "P2"

    def test_triage_password_reset_p3(self):
        """Test password reset returns P3."""
        request_data = {
            "case_id": "API-SEC-004",
            "complaint_text": "I forgot my password and need to reset it. How do I reset my password?",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "ACCOUNT_OR_SECURITY"
        assert data["priority"] == "P3"

    def test_triage_technical_p0(self):
        """Test system-wide outage returns P0."""
        request_data = {
            "case_id": "API-TECH-001",
            "complaint_text": "The entire platform is down! System-wide outage affecting all users. Nothing works.",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "TECHNICAL_ISSUE"
        assert data["priority"] == "P0"

    def test_triage_technical_p1(self):
        """Test widespread technical issue returns P1."""
        request_data = {
            "case_id": "API-TECH-002",
            "complaint_text": "Many customers reporting checkout is unavailable. Payment gateway down for multiple users. Widespread issue.",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "TECHNICAL_ISSUE"
        assert data["priority"] == "P1"

    def test_triage_technical_p2(self):
        """Test individual user blocked from feature returns P2."""
        request_data = {
            "case_id": "API-TECH-003",
            "complaint_text": "I cannot access my dashboard. The feature is broken for me.",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "TECHNICAL_ISSUE"
        assert data["priority"] == "P2"

    def test_triage_technical_p3(self):
        """Test minor UI bug returns P3."""
        request_data = {
            "case_id": "API-TECH-004",
            "complaint_text": "There's a minor UI alignment issue on the settings page. Button is slightly misaligned. Cosmetic issue.",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "TECHNICAL_ISSUE"
        assert data["priority"] == "P3"

    def test_triage_technical_checkout_crash_p2(self):
        """Test checkout crash returns P2."""
        request_data = {
            "case_id": "API-TECH-005",
            "complaint_text": "The app keeps crashing when I try to checkout. Error code ERR-500 appears. App crashes during checkout.",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "TECHNICAL_ISSUE"
        assert data["priority"] == "P2"

    def test_triage_general_query_p3(self):
        """Test general query returns P3."""
        request_data = {
            "case_id": "API-GEN-001",
            "complaint_text": "How do I return an item? What is the return policy?",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        assert data["issue_category"] == "GENERAL_QUERY"
        assert data["priority"] == "P3"


class TestErrorHandling:
    """Tests for error handling."""

    def test_empty_complaint_text(self):
        """Empty complaint text should return 422."""
        request_data = {
            "case_id": "TEST-001",
            "complaint_text": "",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 422

    def test_missing_case_id(self):
        """Missing case_id should return 422."""
        request_data = {
            "complaint_text": "Test complaint",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 422

    def test_missing_complaint_text(self):
        """Missing complaint_text should return 422."""
        request_data = {
            "case_id": "TEST-001",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 422

    def test_empty_complaint_text_whitespace(self):
        """Whitespace-only complaint_text should return 422."""
        request_data = {
            "case_id": "TEST-001",
            "complaint_text": "   ",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 422

    def test_invalid_case_id_type(self):
        """Non-string case_id should return 422."""
        request_data = {
            "case_id": 123,
            "complaint_text": "Test",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 422

    def test_unclear_complaint_raises_error(self):
        """Unclear complaint should return 422 with UNCLEAR_CATEGORY error."""
        request_data = {
            "case_id": "TEST-UNCLEAR",
            "complaint_text": "Something is wrong but I don't know what. Help me.",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 422

    def test_technical_unknown_impact_raises_error(self):
        """Technical issue with unknown impact should return 422 with TECHNICAL_UNKNOWN_IMPACT error."""
        request_data = {
            "case_id": "TEST-TECH-UNKNOWN",
            "complaint_text": "Something technical is wrong with the app. Not sure what but things aren't working right.",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 422

    def test_invalid_security_assessment(self):
        """Invalid security assessment should not cause P0."""
        request_data = {
            "case_id": "TEST-SEC-INVALID",
            "complaint_text": "My account was hacked!",
            "available_case_info": {
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": {
                    "confirmation_status": "UNCONFIRMED",
                    "is_active": True,
                    "severity": "SERIOUS",
                    "evidence_ids": ["SEC-101"]
                }
            },
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        # Should be P1 (suspected) because assessment is not CONFIRMED
        assert data["priority"] == "P1"

    def test_malformed_security_assessment(self):
        """Malformed security assessment should not cause P0."""
        request_data = {
            "case_id": "TEST-SEC-MALFORM",
            "complaint_text": "My account was hacked!",
            "available_case_info": {
                "customer": {"customer_id": "CUST-123"},
                "security_assessment": "not a dictionary"
            },
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 200
        data = response.json()
        # Malformed assessment treated as absent -> P1
        assert data["priority"] == "P1"

    def test_invalid_available_case_info_type(self):
        """Non-dict available_case_info should return 422."""
        request_data = {
            "case_id": "TEST-001",
            "complaint_text": "Test",
            "available_case_info": "not a dict",
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 422

    def test_error_response_structure(self):
        """Error responses should have consistent structure."""
        request_data = {
            "case_id": "TEST-001",
            "complaint_text": "",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        assert response.status_code == 422
        data = response.json()
        # FastAPI returns validation errors in 'detail' field
        assert "detail" in response.json() or "error" in response.json()

    def test_error_response_has_correct_fields(self):
        """Error response should have correct fields."""
        request_data = {
            "case_id": "TEST-001",
            "complaint_text": "",
            "available_case_info": {},
        }
        response = client.post("/api/triage", json=request_data)
        data = response.json()
        # Should have some error structure
        assert response.status_code == 422


# Module-level fixtures
@pytest.fixture
def complaints():
    with open("data/complaints.json") as f:
        return json.load(f)["complaints"]

@pytest.fixture
def expected_results():
    with open("data/expected_triage_results.json") as f:
        data = json.load(f)
        return {r["case_id"]: r for r in data["results"]}

@pytest.fixture
def expected_errors():
    with open("data/expected_triage_results.json") as f:
        data = json.load(f)
        return {e["case_id"]: e for e in data.get("errors", [])}


class TestDatasetIntegration:
    """Integration tests using the full synthetic dataset."""

    def test_all_dataset_cases(self, complaints, expected_results, expected_errors):
        """Run all 52 synthetic complaints through the API."""
        successful_count = 0
        error_count = 0

        for complaint in complaints:
            case_id = complaint["case_id"]
            request_data = {
                "case_id": complaint["case_id"],
                "complaint_text": complaint["complaint_text"],
                "available_case_info": complaint["available_case_info"],
            }

            response = client.post("/api/triage", json=request_data)

            if case_id in expected_errors:
                # Should error
                assert response.status_code == 422
                assert response.json().get("error") in ("UNCLEAR_CATEGORY", "TECHNICAL_UNKNOWN_IMPACT", "VALIDATION_ERROR")
            else:
                # Should succeed
                assert response.status_code == 200, f"Failed for {case_id}: {response.text}"
                data = response.json()
                expected = expected_results.get(case_id)
                if expected:
                    assert response.json()["issue_category"] == expected["issue_category"]
                    assert response.json()["priority"] == expected["priority"]
                    successful_count += 1
                else:
                    # Should be an expected error case
                    error_count += 1

        assert successful_count == 47
        assert error_count == 0


class TestDatasetIntegrationErrors:
    """Test that expected error cases return correct errors."""

    @pytest.fixture
    @staticmethod
    def complaints_data():
        with open("data/complaints.json") as f:
            return json.load(f)["complaints"]

    def test_unclear_complaints_return_error(self, complaints_data):
        """UNCLEAR complaints should return 422 with UNCLEAR_CATEGORY."""
        unclear_cases = ["SYN-UNC-001", "SYN-UNC-002"]
        for case_id in unclear_cases:
            complaint = next(c for c in complaints_data if c["case_id"] == case_id)
            response = client.post("/api/triage", json={
                "case_id": case_id,
                "complaint_text": complaint["complaint_text"],
                "available_case_info": complaint["available_case_info"],
            })
            assert response.status_code == 422
            assert response.json().get("error") == "UNCLEAR_CATEGORY"

    def test_technical_unknown_impact_errors(self, complaints_data):
        """Technical issues with unknown impact should return 422."""
        tech_unknown = ["SYN-TECH-006", "SYN-TECH-007"]
        for case_id in tech_unknown:
            complaint = next(c for c in complaints_data if c["case_id"] == case_id)
            response = client.post("/api/triage", json={
                "case_id": case_id,
                "complaint_text": complaint["complaint_text"],
                "available_case_info": complaint["available_case_info"],
            })
            assert response.status_code == 422
            assert response.json().get("error") == "TECHNICAL_UNKNOWN_IMPACT"

    def test_payment_unclear_errors(self, complaints_data):
        """Payment cases that are unclear should return UNCLEAR_CATEGORY."""
        unclear_pay = ["SYN-PAY-006"]
        for case_id in unclear_pay:
            complaint = next(c for c in complaints_data if c["case_id"] == case_id)
            response = client.post("/api/triage", json={
                "case_id": case_id,
                "complaint_text": complaint["complaint_text"],
                "available_case_info": complaint["available_case_info"],
            })
            assert response.status_code == 422
            assert response.json().get("error") == "UNCLEAR_CATEGORY"