# AEGIS Triage Agent Synthetic Dataset

## Overview

This dataset contains 52 fully synthetic complaint records designed to test and validate the AEGIS Triage Agent. All data is completely synthetic - no real personal data, financial records, or security incidents are included.

## Files

| File | Description |
|------|-------------|
| `complaints.json` | 52 synthetic complaint records with case_id, complaint_text, and available_case_info |
| `expected_triage_results.json` | Expected outputs from `run_triage()` for each record (47 successful results + 5 expected errors) |
| `dataset_metadata.json` | Detailed metadata about category distribution, priority distribution, entity coverage, etc. |

## Dataset Statistics

| Metric | Value |
|--------|-------|
| Total Records | 52 |
| Categories Covered | 10/10 approved categories |
| Priority Levels | P0, P1, P2, P3 + UNCLEAR errors |
| Security P0 Scenarios | 3 (with full security_assessment) |
| Technical Unknown Impact | 2 (expected errors) |
| UNCLEAR Cases | 2 (expected errors) |

### Category Distribution

| Category | Count | Min Required |
|----------|-------|--------------|
| PAYMENT_ISSUE | 6 | 6 |
| DUPLICATE_PAYMENT | 4 | 4 |
| REFUND_DELAY | 5 | 5 |
| ORDER_STATUS_OR_DELIVERY | 6 | 6 |
| WRONG_OR_DAMAGED_ITEM | 4 | 4 |
| ACCOUNT_OR_SECURITY | 10 | 10 |
| TECHNICAL_ISSUE | 7 | 7 |
| INVOICE_OR_BILLING | 4 | 4 |
| GENERAL_QUERY | 4 | 4 |
| UNCLEAR | 2 | 2 |

### Priority Distribution

| Priority | Count |
|----------|-------|
| P0 | 4 (3 security confirmed + 1 tech outage) |
| P1 | 13 |
| P2 | 23 |
| P3 | 7 |
| UNCLEAR (errors) | 2 |
| Technical unknown impact (errors) | 2 |

## Security Assessment P0 Boundary

The dataset includes comprehensive coverage of the security assessment P0 boundary:

### P0 Cases (3) - All Four Conditions Met
- `SYN-SEC-001`: CONFIRMED, active, SERIOUS, 2 evidence IDs
- `SYN-SEC-002`: CONFIRMED, active, SERIOUS, 1 evidence ID
- `SYN-SEC-003`: CONFIRMED, active, SERIOUS, 3 evidence IDs

### P1 Cases (Suspected, No/Incomplete Assessment)
- Customer reports hacked without assessment → P1
- Suspicious login activity → P1
- UNCONFIRMED assessment → P1
- PENDING assessment → P1

### P2 Cases (Access Blockage)
- Cannot log in / locked out → P2

### P3 Cases (Routine)
- Forgot password / need reset → P3

### Tested Boundary Conditions
- Missing `confirmation_status` → P1
- `confirmation_status` = UNCONFIRMED/PENDING → P1
- `is_active` = false/missing → P1
- `severity` = MODERATE/LOW → P1
- Missing/empty `evidence_ids` → P1
- Blank/malformed evidence IDs → P1
- Malformed assessment object → P1 (controlled fallback to P1)

## Technical Issue Priority Coverage

| Priority | Scenario | Case IDs |
|----------|----------|----------|
| P0 | System-wide outage | SYN-TECH-001 |
| P1 | Major functionality many users | SYN-TECH-002 |
| P2 | Individual feature blockage | SYN-TECH-003, SYN-TECH-005 |
| P3 | Minor UI bug | SYN-TECH-004 |
| P2 | Checkout crash | SYN-TECH-005 |
| P2 | Login crash | SYN-TECH-007 |
| ERROR (unknown impact) | Vague technical issue | SYN-TECH-006, SYN-TECH-007 |

## Entity Provenance Coverage

The dataset exercises entity extraction from both sources:

| EntityType | Complaint Text | Available Case Info | Both Sources |
|------------|----------------|---------------------|--------------|
| ORDER_ID | 8 | 32 | 6 |
| PAYMENT_ID | 12 | 20 | 8 |
| CUSTOMER_ID | 0 | 35 | 0 |
| TRANSACTION_ID | 2 | 0 | 0 |
| INVOICE_ID | 4 | 0 | 0 |
| PRODUCT_ID | 0 | 25 | 0 |
| AMOUNT | 12 | 18 | 4 |
| CURRENCY | 10 | 15 | 4 |
| PAYMENT_STATUS | 2 | 20 | 1 |
| ORDER_STATUS | 3 | 25 | 2 |
| DATE | 15 | 0 | 0 |
| TIME | 0 | 0 | 0 |
| QUANTITY | 0 | 12 | 0 |

## Customer vs System Conflicts

The dataset includes cases where customer-reported facts differ from system context:

- Payment status conflicts (customer says pending, system shows SUCCESS)
- Order status conflicts (customer says pending, system shows DELIVERED)
- Amount discrepancies (customer says one amount, invoice shows another)

## Missing Information Coverage

The dataset tests various missing information scenarios:
- Payment-order linkage confirmation
- Missing payment/order/invoice IDs
- Missing security assessment fields
- Technical impact scope unknown
- Missing customer IDs for security cases

## How to Run Dataset Validation

```bash
# Run all dataset validation tests
.venv\Scripts\python.exe -m pytest tests/test_dataset_validation.py -v

# Run all tests (including contract and agent tests)
.venv\Scripts\python.exe -m pytest tests/ -v
```

## Adding New Cases

To add new synthetic cases:

1. Add a new entry to `data/complaints.json` following the existing structure
2. Run `python generate_expected_results.py` to regenerate expected outputs
3. Run `pytest tests/test_dataset_validation.py -v` to validate
4. Update `dataset_metadata.json` with new counts

## Limitations

1. **No real data**: All identifiers, amounts, timestamps are synthetic
2. **No evidence verification**: The module validates structure only; evidence authenticity requires external registry
3. **No confirmation workflow**: The module doesn't define how `security_assessment` gets populated
4. **UNCLEAR priority**: No approved fallback rule exists; raises ValueError
4. **Technical unknown impact**: No approved fallback; raises ValueError
5. **Language**: English only; no multilingual support
5. **Static data**: No temporal evolution or conversation history

## Synthetic Data Disclaimer

**All data in this dataset is completely synthetic.** All identifiers (customer IDs, order IDs, payment IDs, transaction IDs, invoice IDs, SKUs, tracking numbers, security evidence IDs) follow a consistent `SYN-` prefix pattern. No real personal data, financial data, phone numbers, email addresses, credit card numbers, or security records are included. All timestamps, amounts, and identifiers are fabricated for testing purposes only.