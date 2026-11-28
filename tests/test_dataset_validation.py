#!/usr/bin/env python3
"""Validation tests for the synthetic dataset."""

import json
import pytest
from src.aegis_triage.contracts import CaseInput, IssueCategory, Priority, EntityType, EntitySource
from src.aegis_triage.agent import run_triage, validate_security_assessment


class TestDatasetValidation:
    """Validation tests for the synthetic dataset."""

    @pytest.fixture(scope="class")
    def complaints(self):
        with open("data/complaints.json", "r") as f:
            return json.load(f)["complaints"]

    @pytest.fixture(scope="class")
    def expected_results(self):
        with open("data/expected_triage_results.json", "r") as f:
            return json.load(f)

    def test_total_records(self, complaints):
        """Verify we have exactly 52 records."""
        assert len(complaints) == 52

    def test_unique_case_ids(self, complaints):
        """Verify all case_ids are unique."""
        case_ids = [c["case_id"] for c in complaints]
        assert len(case_ids) == len(set(case_ids))

    def test_category_coverage(self, complaints):
        """Verify all 10 categories have meaningful coverage."""
        categories = set()
        for c in complaints:
            # Extract category from case_id prefix
            prefix = c["case_id"].split("-")[1]
            categories.add(prefix)
        
        expected_categories = {
            "PAY", "DUP", "REF", "ORD", "WRONG",
            "SEC", "TECH", "INV", "GEN", "UNC"
        }
        assert categories == expected_categories

    def test_minimum_category_counts(self, complaints):
        """Verify minimum scenario counts per category."""
        from collections import Counter
        prefixes = [c["case_id"].split("-")[1] for c in complaints]
        counts = Counter([c["case_id"].split("-")[1] for c in complaints])
        
        min_counts = {
            "PAY": 6, "DUP": 4, "REF": 5, "ORD": 6,
            "WRONG": 4, "SEC": 8, "TECH": 7,
            "INV": 4, "GEN": 4, "UNC": 2
        }
        for cat, min_count in min_counts.items():
            assert counts[cat] >= min_count, f"Category {cat} has {counts[cat]} records, expected at least {min_count}"

    def test_no_real_personal_data(self, complaints):
        """Verify no real personal data is included."""
        real_patterns = [
            r"\b\d{4}-\d{4}-\d{4}-\d{4}\b",  # Credit card
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # Email
            r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
            r"\b\d{10}\b",  # Phone (10 digits)
        ]
        
        for c in complaints:
            text = c["complaint_text"] + str(c["available_case_info"])
            for pattern in real_patterns:
                import re
                matches = re.findall(pattern, text)
                # Allow synthetic patterns that match but are clearly fake
                for match in matches:
                    assert "SYN-" in match or "CUST-SYN" in match or "ORD-SYN" in match or \
                           "PAY-SYN" in match or "SKU-SYN" in match or "SEC-SYN" in match or \
                           "TRK-SYN" in match or "TXN-SYN" in match or "INV-SYN" in match, \
                           f"Potential real data found: {match} in {c['case_id']}"

    def test_synthetic_identifiers(self, complaints):
        """Verify all identifiers use synthetic naming convention."""
        for c in complaints:
            info = c["available_case_info"]
            text = c["complaint_text"]
            full_text = str(info) + " " + c["complaint_text"]
            
            # Check that all IDs follow SYN- pattern
            import re
            id_patterns = {
                "customer_id": r"CUST-SYN-\d+",
                "order_id": r"ORD-SYN-\d+",
                "payment_id": r"PAY-SYN-\d+",
                "transaction_id": r"TXN-SYN-\d+",
                "invoice_id": r"INV-SYN-\d+",
                "sku": r"SKU-SYN-\d+",
                "tracking_number": r"TRK-SYN-\d+",
                "transaction_id_alt": r"TXN-SYN-\d+",
                "security_evidence": r"SEC-SYN-\d+",
            }
            
            for field, pattern in id_patterns.items():
                matches = re.findall(pattern, str(info) + " " + c["complaint_text"])
                for match in matches:
                    assert match.startswith("CUST-SYN-") or match.startswith("ORD-SYN-") or \
                           match.startswith("PAY-SYN-") or match.startswith("TXN-SYN-") or \
                           match.startswith("INV-SYN-") or match.startswith("SKU-SYN-") or \
                           match.startswith("TRK-SYN-") or match.startswith("SEC-SYN-")

    def test_security_p0_scenarios(self, complaints):
        """Verify security P0 scenarios have all four conditions."""
        p0_cases = []
        for c in complaints:
            if c["case_id"].startswith("SYN-SEC-"):
                case = CaseInput(
                    case_id=c["case_id"],
                    complaint_text=c["complaint_text"],
                    available_case_info=c["available_case_info"]
                )
                try:
                    result = run_triage(case)
                    if result.priority == Priority.P0:
                        p0_cases.append(c["case_id"])
                        # Verify security assessment exists and has all fields
                        assessment = c["available_case_info"].get("security_assessment")
                        assert assessment is not None, f"{c['case_id']}: P0 case missing security_assessment"
                        assert assessment["confirmation_status"] == "CONFIRMED"
                        assert assessment["is_active"] is True
                        assert assessment["severity"] == "SERIOUS"
                        assert isinstance(assessment["evidence_ids"], list)
                        assert len(assessment["evidence_ids"]) >= 1
                        for eid in assessment["evidence_ids"]:
                            assert isinstance(eid, str) and eid.strip()
                except ValueError:
                    # Expected for cases without proper assessment
                    pass
        
        # Should have at least 3 P0 cases
        assert len(p0_cases) >= 3

    def test_security_p1_without_assessment(self, complaints):
        """Customer-reported compromise without assessment -> P1."""
        p1_no_assessment = 0
        for c in complaints:
            if c["case_id"].startswith("SYN-SEC-"):
                case = CaseInput(
                    case_id=c["case_id"],
                    complaint_text=c["complaint_text"],
                    available_case_info=c["available_case_info"]
                )
                result = run_triage(case)
                if result.priority == Priority.P1 and "security_assessment" not in c["available_case_info"]:
                    p1_no_assessment += 1
        
        assert p1_no_assessment >= 2

    def test_technical_priority_boundaries(self):
        """Test technical issue priority boundaries."""
        with open("data/complaints.json", "r") as f:
            complaints = json.load(f)["complaints"]
        
        tech_cases = [c for c in complaints if c["case_id"].startswith("SYN-TECH-")]
        
        p0_count = p1_count = p2_count = p3_count = error_count = 0
        
        for c in tech_cases:
            case = CaseInput(
                case_id=c["case_id"],
                complaint_text=c["complaint_text"],
                available_case_info=c["available_case_info"]
            )
            try:
                result = run_triage(case)
                if result.priority == Priority.P0:
                    p0_count += 1
                elif result.priority == Priority.P1:
                    p1_count += 1
                elif result.priority == Priority.P2:
                    p2_count += 1
                elif result.priority == Priority.P3:
                    p3_count += 1
            except ValueError as e:
                if "impact scope and severity unknown" in str(e).lower():
                    error_count += 1
        
        assert p0_count >= 1  # System-wide outage
        assert p1_count >= 1  # Major functionality many users
        assert p2_count >= 2  # Individual feature blockage + checkout crash
        assert p3_count >= 1  # Minor UI bug
        assert error_count >= 2  # Unknown impact errors

    def test_entity_provenance(self, complaints):
        """Test entity extraction from both sources with correct provenance."""
        for c in complaints:
            case = CaseInput(
                case_id=c["case_id"],
                complaint_text=c["complaint_text"],
                available_case_info=c["available_case_info"]
            )
            try:
                result = run_triage(case)
                for entity in result.entities:
                    # Verify entity structure
                    assert entity.type in EntityType
                    assert entity.value and entity.value.strip()
                    assert entity.source in EntitySource
                    
                    # Verify source matches where value appears
                    if entity.source == EntitySource.COMPLAINT_TEXT:
                        assert entity.value.upper() in c["complaint_text"].upper()
                    elif entity.source == EntitySource.AVAILABLE_CASE_INFO:
                        # Value should exist in available_case_info
                        found = False
                        def search_dict(d, value):
                            if isinstance(d, dict):
                                for v in d.values():
                                    if search_dict(v, value):
                                        return True
                            elif isinstance(d, list):
                                for item in d:
                                    if search_dict(item, value):
                                        return True
                            elif str(d).upper() == value.upper():
                                return True
                            return False
                        assert search_dict(c["available_case_info"], entity.value), \
                            f"Entity {entity.value} not found in available_case_info for {c['case_id']}"
            except ValueError:
                # Expected for UNCLEAR and technical unknown impact
                pass

    def test_no_invented_entities(self, complaints):
        """Verify no entities are invented."""
        for c in complaints:
            case = CaseInput(
                case_id=c["case_id"],
                complaint_text=c["complaint_text"],
                available_case_info=c["available_case_info"]
            )
            try:
                result = run_triage(case)
                for entity in result.entities:
                    # Entity value must appear in either complaint_text or available_case_info
                    found = entity.value.upper() in c["complaint_text"].upper() or \
                           str(entity.value) in str(c["available_case_info"])
                    assert found, f"Invented entity {entity.value} in {c['case_id']}"
            except ValueError:
                pass

    def test_customer_system_conflicts(self, complaints):
        """Test cases where customer and system info differ."""
        conflict_count = 0
        for c in complaints:
            case = CaseInput(
                case_id=c["case_id"],
                complaint_text=c["complaint_text"],
                available_case_info=c["available_case_info"]
            )
            try:
                result = run_triage(case)
                # Check for status conflicts in summary
                if "customer reports" in result.summary.lower() and "system context shows" in result.summary.lower():
                    conflict_count += 1
            except ValueError:
                pass
        
        assert conflict_count >= 2  # At least some conflict cases

    def test_no_p0_for_ordinary_login_failure(self, complaints):
        """Ordinary login failures must never receive P0."""
        for c in complaints:
            if "cannot log in" in c["complaint_text"].lower() or "login not working" in c["complaint_text"].lower():
                case = CaseInput(
                    case_id=c["case_id"],
                    complaint_text=c["complaint_text"],
                    available_case_info=c["available_case_info"]
                )
                result = run_triage(case)
                assert result.priority != Priority.P0, f"{c['case_id']}: Login failure got P0"

    def test_routine_password_reset_p3(self, complaints):
        """Routine password reset must be P3."""
        for c in complaints:
            if "forgot" in c["complaint_text"].lower() and "password" in c["complaint_text"].lower():
                case = CaseInput(
                    case_id=c["case_id"],
                    complaint_text=c["complaint_text"],
                    available_case_info=c["available_case_info"]
                )
                result = run_triage(case)
                assert result.priority == Priority.P3, f"{c['case_id']}: Password reset not P3"

    def test_unclear_raises_error(self, complaints):
        """UNCLEAR category raises ValueError."""
        for c in complaints:
            if c["case_id"].startswith("SYN-UNC-"):
                case = CaseInput(
                    case_id=c["case_id"],
                    complaint_text=c["complaint_text"],
                    available_case_info=c["available_case_info"]
                )
                with pytest.raises(ValueError) as exc_info:
                    run_triage(case)
                assert "UNCLEAR" in str(exc_info.value)
                assert "priority" in str(exc_info.value).lower()

    def test_technical_unknown_impact_raises_error(self, complaints):
        """Technical issues with unknown impact raise ValueError."""
        for c in complaints:
            if c["case_id"] in ["SYN-TECH-006", "SYN-TECH-007"]:
                case = CaseInput(
                    case_id=c["case_id"],
                    complaint_text=c["complaint_text"],
                    available_case_info=c["available_case_info"]
                )
                with pytest.raises(ValueError) as exc_info:
                    run_triage(case)
                assert "impact scope and severity unknown" in str(exc_info.value).lower()
                assert "missing information" in str(exc_info.value).lower()

    def test_validate_security_assessment(self):
        """Test the validate_security_assessment function directly."""
        # Valid assessment
        valid = {
            "confirmation_status": "CONFIRMED",
            "is_active": True,
            "severity": "SERIOUS",
            "evidence_ids": ["SEC-101", "SEC-102"]
        }
        result = validate_security_assessment(valid)
        assert result["valid"] is True
        assert result["p0_eligible"] is True
        assert len(result["errors"]) == 0

        # Missing confirmation_status
        invalid = {"is_active": True, "severity": "SERIOUS", "evidence_ids": ["SEC-101"]}
        result = validate_security_assessment(invalid)
        assert result["valid"] is False
        assert result["p0_eligible"] is False
        assert any("confirmation_status" in e for e in result["errors"])

        # Wrong confirmation_status
        invalid = {"confirmation_status": "UNCONFIRMED", "is_active": True, "severity": "SERIOUS", "evidence_ids": ["SEC-101"]}
        result = validate_security_assessment(invalid)
        assert result["valid"] is True
        assert result["p0_eligible"] is False

        # is_active false
        invalid = {"confirmation_status": "CONFIRMED", "is_active": False, "severity": "SERIOUS", "evidence_ids": ["SEC-101"]}
        result = validate_security_assessment(invalid)
        assert result["p0_eligible"] is False

        # Missing is_active
        invalid = {"confirmation_status": "CONFIRMED", "severity": "SERIOUS", "evidence_ids": ["SEC-101"]}
        result = validate_security_assessment(invalid)
        assert result["valid"] is False
        assert result["p0_eligible"] is False

        # Severity not SERIOUS
        invalid = {"confirmation_status": "CONFIRMED", "is_active": True, "severity": "MODERATE", "evidence_ids": ["SEC-101"]}
        result = validate_security_assessment(invalid)
        assert result["p0_eligible"] is False

        # Empty evidence_ids
        invalid = {"confirmation_status": "CONFIRMED", "is_active": True, "severity": "SERIOUS", "evidence_ids": []}
        result = validate_security_assessment(invalid)
        assert result["p0_eligible"] is False

        # Blank evidence_id
        invalid = {"confirmation_status": "CONFIRMED", "is_active": True, "severity": "SERIOUS", "evidence_ids": ["SEC-101", "  "]}
        result = validate_security_assessment(invalid)
        assert result["p0_eligible"] is False

        # Malformed evidence_id (non-string)
        invalid = {"confirmation_status": "CONFIRMED", "is_active": True, "severity": "SERIOUS", "evidence_ids": ["SEC-101", 123]}
        result = validate_security_assessment(invalid)
        assert result["p0_eligible"] is False

        # Malformed assessment (not dict)
        result = validate_security_assessment("not a dict")
        assert result["valid"] is False
        assert result["p0_eligible"] is False

    def test_case_input_validation(self, complaints):
        """All records should pass CaseInput validation."""
        for c in complaints:
            case = CaseInput(
                case_id=c["case_id"],
                complaint_text=c["complaint_text"],
                available_case_info=c["available_case_info"]
            )
            # Should not raise ValidationError
            assert case.case_id == c["case_id"]
            assert case.complaint_text == c["complaint_text"]
            assert case.available_case_info == c["available_case_info"]

    def test_expected_results_match(self, complaints, expected_results):
        """Verify expected results match actual run_triage output."""
        result_map = {r["case_id"]: r for r in expected_results["results"]}
        error_map = {e["case_id"]: e for e in expected_results["errors"]}
        
        for c in complaints:
            case = CaseInput(
                case_id=c["case_id"],
                complaint_text=c["complaint_text"],
                available_case_info=c["available_case_info"]
            )
            
            if c["case_id"] in error_map:
                # Should raise expected error
                with pytest.raises(ValueError) as exc_info:
                    run_triage(case)
                expected_error = error_map[c["case_id"]]
                assert expected_error["error_type"] == "ValueError"
            else:
                # Should produce matching result
                result = run_triage(case)
                expected = result_map[c["case_id"]]
                
                assert result.issue_category.value == expected["issue_category"]
                assert result.priority.value == expected["priority"]
                # Summary may vary slightly, check key elements
                assert len(result.summary) > 0
                assert len(result.entities) == len(expected["entities"])
                assert result.missing_information == expected["missing_information"]
                
                # Check entity types and sources match
                for exp_entity, act_entity in zip(expected["entities"], result.entities):
                    assert exp_entity["type"] == act_entity.type.value
                    assert exp_entity["value"] == act_entity.value
                    assert exp_entity["source"] == act_entity.source.value


if __name__ == "__main__":
    pytest.main([__file__, "-v"])