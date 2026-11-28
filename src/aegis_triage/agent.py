"""Triage Agent core logic for AEGIS.

This module implements deterministic complaint classification, summarization,
entity extraction, priority assignment, and missing information identification.
"""

import re
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from .contracts import (
    CaseInput,
    TriageResult,
    Entity,
    IssueCategory,
    Priority,
    EntityType,
    EntitySource,
)


# =============================================================================
# Classification Rules (deterministic, keyword-based for MVP)
# =============================================================================

# Each rule: (category, list of keyword patterns, optional context check function)
CLASSIFICATION_RULES: List[Tuple[IssueCategory, List[str], Optional[Callable]]] = [
    (
        IssueCategory.ACCOUNT_OR_SECURITY,
        [
            # Confirmed compromise patterns
            r"account\s+(hacked|compromised|breached|taken\s+over)",
            r"unauthorized\s+(access|login|activity)",
            r"someone\s+(else|accessed|logged\s+in)",
            r"security\s+(breach|issue|concern)",
            r"password\s+(stolen|compromised|hacked)",
            r"2fa\s+(bypassed|not\s+working|hacked)",
            r"identity\s+(theft|stolen)",
            r"\bhacked\b",
            r"\bcompromised\b",
            # Login and account access patterns
            r"cannot\s+log\s+in",
            r"can't\s+log\s+in",
            r"unable\s+to\s+log\s+in",
            r"login\s+(is\s+|was\s+)?(not\s+working|failed|error)",
            r"can't\s+access\s+my\s+account",
            r"cannot\s+access\s+my\s+account",
            r"forgot\s+my\s+password",
            r"forgotten\s+password",
            r"reset\s+my\s+password",
            r"password\s+reset",
            r"need\s+to\s+reset\s+password",
            # Suspected unauthorized access patterns
            r"suspicious\s+(activity|login|access)",
            r"strange\s+(activity|login)",
            r"unknown\s+(device|login|location)",
            r"login\s+from\s+(unknown|different)",
            r"someone\s+(may\s+have|might\s+have)\s+accessed",
            r"strange\s+login\s+activity",
        ],
        None,
    ),
    (
        IssueCategory.DUPLICATE_PAYMENT,
        [
            r"duplicate\s+(payment|charge|transaction)",
            r"charged\s+twice",
            r"double\s+(charged|billed)",
            r"multiple\s+(charges|payments)\s+for\s+same",
            r"paid\s+twice",
            r"two\s+payments\s+for\s+one",
            r"charged\s+two\s+times",
        ],
        None,
    ),
    (
        IssueCategory.PAYMENT_ISSUE,
        [
            r"payment\s+(deducted|debited|charged|taken)\s+but",
            r"money\s+(deducted|debited|taken)\s+but",
            r"amount\s+(deducted|debited|charged)\s+but",
            r"paid\s+but\s+order\s+(not\s+)?(placed|confirmed|pending)",
            r"deducted\s+but\s+order\s+(not\s+)?(placed|confirmed|pending)",
            r"payment\s+(failed|declined|pending)\s+but\s+(charged|deducted)",
            r"deducted\s+but.*order.*pending",
            r"charged.*but.*order.*pending",
            r"money\s+deducted.*order.*not",
            r"was\s+deducted.*but.*order",
            r"\d+.*deducted.*but.*order",
            r"debited.*but.*order",
            r"failed\s+but.*deducted",
            r"failed\s+but.*charged",
            r"charged.*but.*order.*not",
            r"charged.*order.*not\s+confirmed",
            # Payment status issues with explicit financial impact
            r"payment\s+(?:is\s+)?pending\s+but\s+(?:deducted|charged|debited)",
            r"payment\s+(?:status\s+)?(?:shows|is)\s+(?:success|completed)\s+but\s+order",
            # Customer describing payment as pending (potential issue)
            r"my\s+payment\s+is\s+pending\b",
        ],
        None,
    ),
    (
        IssueCategory.REFUND_DELAY,
        [
            r"refund\s+(not\s+)?(received|processed|issued|delayed)",
            r"waiting\s+for\s+refund",
            r"refund\s+(pending|stuck|delayed)",
            r"have\s+not\s+received\s+(my\s+)?refund",
            r"haven't\s+received\s+(my\s+)?refund",
            r"refund\s+status",
            r"refund.*not.*received",
            r"still.*waiting.*refund",
        ],
        None,
    ),
    (
        IssueCategory.ORDER_STATUS_OR_DELIVERY,
        [
            r"order\s+(status|tracking|where\s+is|not\s+delivered|not\s+arrived)",
            r"delivery\s+(delayed|late|not\s+delivered|missing)",
            r"package\s+(not\s+)?(delivered|arrived|received)",
            r"when\s+will\s+(my\s+)?order\s+(arrive|be\s+delivered)",
            r"tracking\s+(not\s+)?(working|updating|available)",
            r"shipped\s+but\s+not\s+delivered",
            r"order.*not.*delivered",
            r"where.*my.*order",
            r"hasn't\s+arrived",
            r"not\s+arrived",
            # Explicit order status query
            r"\border\s+status\b",
            r"what\s+is\s+my\s+order\s+status",
            # Customer describing their order as pending (status inquiry)
            r"my\s+order\s+is\s+pending\b",
            # Order ID with pending status
            r"\bORD[-\s]?\d{3,}\b.*\bpending\b",
            r"\border\s+(?:id\s+)?(?:ORD[-\s]?\d{3,})\b.*\bpending\b",
        ],
        None,
    ),
    (
        IssueCategory.WRONG_OR_DAMAGED_ITEM,
        [
            r"wrong\s+(item|product|order)",
            r"damaged\s+(item|product|package)",
            r"broken\s+(item|product)",
            r"defective\s+(item|product)",
            r"not\s+what\s+i\s+ordered",
            r"received\s+wrong",
            r"item\s+not\s+as\s+described",
            r"missing\s+(item|product|parts)",
            r"received.*wrong",
            r"different.*item",
        ],
        None,
    ),
    (
        IssueCategory.INVOICE_OR_BILLING,
        [
            r"invoice\s+(issue|wrong|incorrect|missing)",
            r"billing\s+(issue|wrong|incorrect|dispute)",
            r"bill\s+(wrong|incorrect|too\s+high)",
            r"incorrect\s+(charge|amount|billing)",
            r"statement\s+(wrong|incorrect)",
            r"need\s+(invoice|bill|receipt)",
            r"invoice.*wrong",
            r"billing.*discrepancy",
            r"incorrect.*amount",
        ],
        None,
    ),
    (
        IssueCategory.TECHNICAL_ISSUE,
        [
            r"app\s+(not\s+working|crashing|error|bug)",
            r"website\s+(not\s+working|down|error)",
            r"login\s+(not\s+working|failed|error)",
            r"technical\s+(issue|problem|error|bug)",
            r"error\s+(code|message)",
            r"system\s+(down|error|not\s+working)",
            r"crash",
            r"\bnot\s+working\b",
            r"error.*code",
            # System-wide outage patterns
            r"system[-\s]?wide\s+outage",
            r"platform\s+(wide\s+)?(outage|down)",
            r"entire\s+(system|platform)\s+(down|unavailable|offline)",
            r"all\s+users\s+(affected|down|unable)",
            r"complete\s+(system|service)\s+(failure|outage)",
            # Major functionality unavailable
            r"many\s+(customers|users)\s+(affected|reporting|experiencing)",
            r"widespread\s+(issue|problem|outage)",
            r"checkout\s+(unavailable|down|broken)",
            r"payment\s+(gateway|processing)\s+(down|unavailable)",
            # Individual user blocked
            r"cannot\s+access\s+(my\s+)?(dashboard|account|profile|settings)",
            r"unable\s+to\s+access\s+(my\s+)?(dashboard|account|profile|settings)",
            r"feature\s+(broken|not\s+working|unavailable)\s+for\s+me",
            r"blocked\s+from\s+(accessing|using)",
            # Minor UI bugs
            r"minor\s+ui\s+(issue|bug|alignment)",
            r"ui\s+(alignment|misaligned)",
            r"button\s+misaligned",
            r"visual\s+(bug|issue|glitch)",
            # Generic technical issue
            r"something\s+technical\s+(is\s+)?(wrong|broken|not\s+working)",
            r"technical\s+(problem|difficulty|trouble)",
        ],
        None,
    ),
    (
        IssueCategory.GENERAL_QUERY,
        [
            r"how\s+(to|do\s+i|can\s+i)",
            r"what\s+(is|are|does)",
            r"where\s+(can\s+i|do\s+i|is)",
            r"information\s+(about|on)",
            r"help\s+with",
            r"question\s+(about|regarding)",
            r"inquiry",
            r"tell\s+me\s+about",
            r"policy",
            r"how.*return",
            r"return.*policy",
            r"refund\s+policy",
        ],
        None,
    ),
]


# =============================================================================
# Priority Assessment Functions (evidence-based)
# =============================================================================

# Allowed values for security assessment validation
ALLOWED_CONFIRMATION_STATUS = {"CONFIRMED", "UNCONFIRMED", "PENDING"}
ALLOWED_SEVERITY = {"SERIOUS", "MODERATE", "LOW"}


def validate_security_assessment(assessment: Any) -> Dict[str, Any]:
    """
    Validate the security assessment object from available_case_info.
    
    Returns a dict with:
        - 'valid': bool indicating if assessment is structurally valid
        - 'p0_eligible': bool indicating if all P0 conditions are met
        - 'errors': list of validation errors (empty if valid)
        - 'assessment': the validated assessment dict (if valid)
        - 'malformed': bool indicating if assessment was present but invalid (malformed)
    
    Does NOT independently verify evidence authenticity - that requires
    a trusted evidence registry which is outside this module's scope.
    """
    result = {
        'valid': False,
        'p0_eligible': False,
        'errors': [],
        'assessment': None,
        'malformed': False
    }
    
    # Check if assessment exists and is a dict
    if not isinstance(assessment, dict):
        result['errors'].append("security_assessment must be a dictionary if present")
        result['malformed'] = True  # Present but not a dict = malformed
        return result
    
    # Validate confirmation_status
    confirmation_status = assessment.get("confirmation_status")
    if confirmation_status is None:
        result['errors'].append("confirmation_status is required")
    elif not isinstance(confirmation_status, str):
        result['errors'].append("confirmation_status must be a string")
    elif confirmation_status not in ALLOWED_CONFIRMATION_STATUS:
        result['errors'].append(f"confirmation_status must be one of {ALLOWED_CONFIRMATION_STATUS}")
    
    # Validate is_active
    is_active = assessment.get("is_active")
    if is_active is None:
        result['errors'].append("is_active is required")
    elif not isinstance(is_active, bool):
        result['errors'].append("is_active must be a boolean")
    
    # Validate severity
    severity = assessment.get("severity")
    if severity is None:
        result['errors'].append("severity is required")
    elif not isinstance(severity, str):
        result['errors'].append("severity must be a string")
    elif severity not in ALLOWED_SEVERITY:
        result['errors'].append(f"severity must be one of {ALLOWED_SEVERITY}")
    
    # Validate evidence_ids
    evidence_ids = assessment.get("evidence_ids")
    if evidence_ids is None:
        result['errors'].append("evidence_ids is required")
    elif not isinstance(evidence_ids, list):
        result['errors'].append("evidence_ids must be a list")
    elif len(evidence_ids) == 0:
        result['errors'].append("evidence_ids must contain at least one evidence identifier")
    else:
        # Check each evidence ID is a non-empty string
        for i, eid in enumerate(evidence_ids):
            if not isinstance(eid, str):
                result['errors'].append(f"evidence_ids[{i}] must be a string")
            elif not eid.strip():
                result['errors'].append(f"evidence_ids[{i}] must not be empty or whitespace-only")
    
    # If no structural errors, assessment is valid
    if not result['errors']:
        result['valid'] = True
        result['assessment'] = {
            'confirmation_status': confirmation_status,
            'is_active': is_active,
            'severity': severity,
            'evidence_ids': evidence_ids
        }
        
        # Check P0 eligibility - all conditions must be satisfied
        if (confirmation_status == "CONFIRMED" 
            and is_active is True 
            and severity == "SERIOUS" 
            and len(evidence_ids) > 0 
            and all(isinstance(eid, str) and eid.strip() for eid in evidence_ids)):
            result['p0_eligible'] = True
    
    return result


def assess_account_security_priority(
    complaint_text: str,
    available_case_info: Dict[str, Any],
    entities: List[Entity],
) -> Priority:
    """Assess priority for ACCOUNT_OR_SECURITY based on evidence.

    Priority rules:
    - P0: Confirmed active serious account compromise (requires trusted security_assessment in available_case_info)
    - P1: Suspected unauthorized access or suspicious account activity requiring urgent investigation
    - P2: Customer completely unable to access their account, blocking important account usage
    - P3: Routine password reset, forgotten password, or basic login assistance

    Customer complaint text alone CANNOT establish P0.
    P0 requires a trusted security_assessment in available_case_info with all conditions met:
    - confirmation_status == "CONFIRMED"
    - is_active == true
    - severity == "SERIOUS"
    - evidence_ids contains at least one non-empty identifier

    Args:
        complaint_text: Raw customer complaint text.
        available_case_info: System-provided context (may contain security_assessment).
        entities: Extracted entities.

    Returns:
        Assessed Priority level.
    """
    text_lower = complaint_text.lower()

    # FIRST: Check for trusted security assessment in available_case_info (P0 check)
    security_assessment = available_case_info.get("security_assessment")
    if security_assessment is not None:
        validation = validate_security_assessment(security_assessment)
        if validation['valid'] and validation['p0_eligible']:
            # All P0 conditions satisfied from trusted system context
            return Priority.P0
        # If assessment exists but is invalid or not P0-eligible, 
        # we do NOT silently assign P0. We fall through to text-based assessment.
        # Note: We do not raise an error here - malformed assessment is treated as absent.

    # SECOND: Text-based assessment (customer complaint only)
    # Check for suspected unauthorized access (P1) - this includes customer-reported compromise
    suspected_patterns = [
        r"account\s+(hacked|compromised|breached|taken\s+over)",
        r"unauthorized\s+(access|login|activity)",
        r"someone\s+(else|accessed|logged\s+in)",
        r"security\s+breach",
        r"password\s+(stolen|compromised|hacked)",
        r"2fa\s+(bypassed|hacked)",
        r"identity\s+(theft|stolen)",
        r"\bhacked\b",
        r"\bcompromised\b",
        r"someone\s+accessed\s+my\s+account",
        # Suspected unauthorized access patterns
        r"suspicious\s+(activity|login|access)",
        r"strange\s+(activity|login|access)",
        r"unknown\s+(device|login|location)",
        r"login\s+from\s+(unknown|different)",
        r"someone\s+else\s+(may\s+have|might\s+have)\s+accessed",
        r"strange\s+login\s+activity",
        r"someone\s+may\s+have\s+accessed",
        r"someone\s+accessed\s+my\s+account",
    ]

    for pattern in suspected_patterns:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return Priority.P1

    # Check for complete account access blockage (P2)
    # Customer unable to access account at all, not just password reset
    blockage_patterns = [
        r"cannot\s+log\s+in",
        r"can't\s+log\s+in",
        r"unable\s+to\s+log\s+in",
        r"login\s+(not\s+working|failed|error)",
        r"can't\s+access\s+my\s+account",
        r"cannot\s+access\s+my\s+account",
        r"locked\s+out\s+of\s+my\s+account",
        r"account\s+locked",
    ]

    for pattern in blockage_patterns:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return Priority.P2

    # Routine password reset / login assistance (P3)
    routine_patterns = [
        r"forgot\s+my\s+password",
        r"forgotten\s+password",
        r"reset\s+my\s+password",
        r"password\s+reset",
        r"need\s+to\s+reset\s+password",
        r"how\s+to\s+reset\s+password",
        r"change\s+my\s+password",
    ]

    for pattern in routine_patterns:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return Priority.P3

    # Default to P2 for account access issues that don't match above
    # (customer reports account issue but specifics unclear)
    return Priority.P2


def assess_technical_issue_priority(
    complaint_text: str,
    available_case_info: Dict[str, Any],
    entities: List[Entity],
) -> Priority:
    """Assess priority for TECHNICAL_ISSUE based on impact evidence.

    Priority rules:
    - P0: Critical system-wide outage or severe disruption of essential operations
    - P1: Major functionality unavailable for many users or important business workflow blocked
    - P2: Individual user blocked from important feature or significant feature degradation
    - P3: Minor UI bugs, cosmetic issues, or non-blocking inconvenience

    Unknown impact must not automatically receive P0/P1.
    Missing information should be recorded.

    Args:
        complaint_text: Raw customer complaint text.
        available_case_info: System-provided context.
        entities: Extracted entities.

    Returns:
        Assessed Priority level.
    """
    text_lower = complaint_text.lower()

    # P0: Critical system-wide outage
    p0_patterns = [
        r"system[\s-]?(wide\s+)?(outage|down|offline)",
        r"platform[\s-]?(wide\s+)?(outage|down|offline)",
        r"entire\s+(system|platform)\s+(is\s+)?(down|unavailable|offline)",
        r"all\s+users\s+(affected|unable|down)",
        r"critical\s+(outage|failure|disruption)",
        r"complete\s+(system|service)\s+(failure|outage)",
    ]

    for pattern in p0_patterns:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return Priority.P0

    # P1: Major functionality unavailable for many users / important workflow blocked
    p1_patterns = [
        r"(many|multiple|all)\s+users\s+(affected|unable|experiencing)",
        r"widespread\s+(issue|problem|outage)",
        r"checkout\s+(unavailable|down|broken|not\s+working)",
        r"payment\s+(gateway|processing)\s+(down|unavailable|broken)",
        r"login\s+(page|system)\s+(down|unavailable|broken)",
        r"cannot\s+(checkout|complete\s+purchase|make\s+payment)",
        r"major\s+(feature|functionality)\s+(down|broken|unavailable)",
        r"business\s+(critical|essential)\s+(workflow|feature)\s+(blocked|down|broken)",
        r"many\s+customers\s+(affected|complaining|reporting)",
    ]

    for pattern in p1_patterns:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return Priority.P1

    # P2: Individual user blocked from important feature
    p2_patterns = [
        r"cannot\s+(access|use|open)\s+(my\s+)?(account|dashboard|profile|settings)",
        r"unable\s+to\s+(access|use|open)\s+(my\s+)?(account|dashboard|profile|settings)",
        r"(feature|function)\s+(not\s+working|broken|unavailable)\s+for\s+me",
        r"i\s+can't\s+(access|use|do)\s+(my\s+)?",
        r"blocked\s+from\s+(accessing|using)",
        r"important\s+(feature|function)\s+(not\s+working|broken)",
        r"critical\s+(for\s+me|to\s+my\s+work)\s+(feature|function)",
        # Crashes/errors that block important workflows for individual user
        r"crash(?:es|ing)?\s+when\s+i\s+try\s+to\s+(checkout|pay|purchase|login|access)",
        r"app\s+crash(?:es|ing)?\s+when\s+(?:i\s+)?(?:try\s+to\s+)?(?:checkout|pay|purchase|login)",
        r"error\s+(?:code\s+)?\w+\s+when\s+(?:i\s+)?(?:try\s+to\s+)?(?:checkout|pay|purchase|login)",
        r"keeps\s+crashing\s+when\s+(?:i\s+)?(?:try\s+to\s+)?(?:checkout|pay|purchase|login)",
    ]

    for pattern in p2_patterns:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return Priority.P2

    # P3: Minor UI bugs, cosmetic issues, non-blocking inconvenience
    p3_patterns = [
        r"(ui|interface|display|layout)\s+(issue|bug|problem|wrong|broken)",
        r"(visual|cosmetic|appearance|alignment|formatting)\s+(issue|bug|problem)",
        r"minor\s+(bug|issue|problem|glitch)",
        r"typo",
        r"spelling",
        r"color\s+(wrong|off|issue)",
        r"font\s+(issue|problem|wrong)",
        r"button\s+(misaligned|wrong\s+position)",
        r"image\s+(not\s+loading|broken|missing)",
        r"page\s+(slow|laggy|loading\s+slowly)",
        # Non-blocking crashes/errors (e.g., in non-critical sections)
        r"crash(?:es|ing)?\s+(?:in|on|at)\s+(?:settings|profile|help|about|history)",
    ]

    for pattern in p3_patterns:
        if re.search(pattern, text_lower, re.IGNORECASE):
            return Priority.P3

    # Unknown impact - do NOT auto-assign P0/P1
    # Return a special indicator or raise to indicate unresolved policy
    # For now, we'll raise an error to enforce the unresolved-policy boundary
    # The caller should handle this by recording missing information
    raise ValueError(
        "Cannot determine technical issue priority from available evidence. "
        "Impact scope and severity unknown. Missing information required."
    )


def assign_priority(
    category: IssueCategory,
    complaint_text: str,
    available_case_info: Dict[str, Any],
    entities: List[Entity],
) -> Priority:
    """Assign priority based on approved rules with evidence-based assessment.

    Args:
        category: The classified issue category.
        complaint_text: Raw customer complaint text.
        available_case_info: System-provided context.
        entities: Extracted entities.

    Returns:
        The assigned Priority.

    Raises:
        ValueError: If category is UNCLEAR or impact cannot be determined
                    without approved fallback rule.
    """
    if category == IssueCategory.UNCLEAR:
        raise ValueError(
            "Cannot assign priority for UNCLEAR category; "
            "no approved fallback rule exists. Team decision required."
        )

    # Categories with fixed priority mapping (no evidence-based variation)
    fixed_priority: Dict[IssueCategory, Priority] = {
        IssueCategory.DUPLICATE_PAYMENT: Priority.P1,
        IssueCategory.PAYMENT_ISSUE: Priority.P1,
        IssueCategory.REFUND_DELAY: Priority.P2,
        IssueCategory.ORDER_STATUS_OR_DELIVERY: Priority.P2,
        IssueCategory.WRONG_OR_DAMAGED_ITEM: Priority.P2,
        IssueCategory.INVOICE_OR_BILLING: Priority.P2,
        IssueCategory.GENERAL_QUERY: Priority.P3,
    }

    if category in fixed_priority:
        return fixed_priority[category]

    # Evidence-based priority assessment
    if category == IssueCategory.ACCOUNT_OR_SECURITY:
        return assess_account_security_priority(complaint_text, available_case_info, entities)

    if category == IssueCategory.TECHNICAL_ISSUE:
        return assess_technical_issue_priority(complaint_text, available_case_info, entities)

    raise ValueError(f"No priority assessment logic for category: {category.value}")

# Regex patterns for extracting entities from text
# Status patterns (PAYMENT_STATUS, ORDER_STATUS) require explicit context to avoid
# false positives from customer descriptions like "my order is pending"
ENTITY_PATTERNS: Dict[EntityType, List[str]] = {
    EntityType.ORDER_ID: [
        r"\bORD[-\s]?(?:[A-Z]+[-\s])?\d{3,}\b",
        r"\border\s+(?:id|number|#)\s*:?\s*([A-Z0-9-]+)",
    ],
    EntityType.PAYMENT_ID: [
        r"\bPAY[-\s]?(?:[A-Z]+[-\s])?\d{3,}\b",
        r"\bpayment\s+(?:id|reference|#)\s*:?\s*([A-Z0-9-]+)",
    ],
    EntityType.CUSTOMER_ID: [
        r"\bCUST[-\s]?\d{3,}\b",
        r"\bcustomer\s+(?:id|number|#)\s*:?\s*([A-Z0-9-]+)",
    ],
    EntityType.TRANSACTION_ID: [
        r"\bTXN[-\s]?(?:[A-Z]+[-\s])?\d{4,}\b",
        r"\btransaction\s+(?:id|reference|#)\s*:?\s*([A-Z0-9-]+)",
    ],
    EntityType.INVOICE_ID: [
        r"\bINV[-\s]?(?:[A-Z]+[-\s])?\d{4,}(?:[-\s]\d+)*\b",
        r"\binvoice\s+(?:id|number|#)\s*:?\s*([A-Z0-9-]+)",
    ],
    EntityType.PRODUCT_ID: [
        r"\bSKU[-\s]?\d{3,}\b",
        r"\bproduct\s+(?:id|sku|#)\s*:?\s*([A-Z0-9-]+)",
    ],
    EntityType.AMOUNT: [
        r"(?:rs|inr|₹)\s*[\d,]+\.?\d*",
        r"[\d,]+\.?\d*\s*(?:rs|inr|₹)",
        r"\b\d{1,3}(?:,\d{3})*(?:\.\d{2})?\b(?=\s*(?:was\s+)?(?:deducted|debited|charged|paid|refund))",
    ],
    EntityType.CURRENCY: [
        r"\b(?:INR|RS|₹)\b",
        r"rupees?",
    ],
    # PAYMENT_STATUS and ORDER_STATUS require explicit status context
    # to avoid extracting from customer descriptions like "my order is pending"
    EntityType.PAYMENT_STATUS: [
        r"payment\s+status\s+(?:is\s+)?(?:was\s+)?(SUCCESS|FAILED|PENDING|DECLINED|COMPLETED|REFUNDED)",
        r"payment\s+(?:was|is)\s+(SUCCESS|FAILED|PENDING|DECLINED|COMPLETED|REFUNDED)",
        r"status\s+(?:of\s+)?payment\s+(?:is\s+)?(?:was\s+)?(SUCCESS|FAILED|PENDING|DECLINED|COMPLETED|REFUNDED)",
    ],
    EntityType.ORDER_STATUS: [
        r"order\s+status\s+(?:is\s+)?(?:was\s+)?(PENDING|CONFIRMED|SHIPPED|DELIVERED|CANCELLED|PROCESSING)",
        r"status\s+(?:of\s+)?order\s+(?:is\s+)?(?:was\s+)?(PENDING|CONFIRMED|SHIPPED|DELIVERED|CANCELLED|PROCESSING)",
    ],
    EntityType.DATE: [
        r"\b\d{4}-\d{2}-\d{2}\b",
        r"\b\d{2}/\d{2}/\d{4}\b",
        r"\b\d{2}-\d{2}-\d{4}\b",
    ],
    EntityType.TIME: [
        r"\b\d{2}:\d{2}(?::\d{2})?\b",
    ],
    EntityType.QUANTITY: [
        r"\b\d+\s*(?:items?|units?|pcs?|quantity|qty)\b",
        r"quantity\s*:?\s*\d+",
    ],
}


# =============================================================================
# Helper Functions
# =============================================================================


def classify_complaint(complaint_text: str, available_case_info: Dict[str, Any]) -> IssueCategory:
    """Classify complaint into one approved IssueCategory using deterministic rules.

    Args:
        complaint_text: Raw customer complaint text.
        available_case_info: System-provided context.

    Returns:
        The classified IssueCategory, or UNCLEAR if no rule matches reliably.
    """
    text_lower = complaint_text.lower()

    # Check each classification rule in priority order
    for category, patterns, context_check in CLASSIFICATION_RULES:
        for pattern in patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                # If there's a context check, verify it
                if context_check is not None:
                    if not context_check(available_case_info):
                        continue
                return category

    return IssueCategory.UNCLEAR


def extract_entities_from_text(
    text: str, source: EntitySource, existing_entities: Optional[Set[Tuple[EntityType, str]]] = None
) -> List[Entity]:
    """Extract entities from text using regex patterns.

    Args:
        text: Text to extract entities from.
        source: Provenance source (complaint_text or available_case_info).
        existing_entities: Set of (type, value) tuples to avoid duplicates.

    Returns:
        List of extracted Entity objects.
    """
    if existing_entities is None:
        existing_entities = set()

    entities = []

    for entity_type, patterns in ENTITY_PATTERNS.items():
        for pattern in patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                # Get the matched value (group 1 if capturing group exists, else full match)
                value = match.group(1) if match.groups() else match.group(0)
                value = value.strip().upper()

                # Skip if already extracted
                if (entity_type, value) in existing_entities:
                    continue

                # Validate non-empty
                if not value:
                    continue

                entities.append(
                    Entity(type=entity_type, value=value, source=source)
                )
                existing_entities.add((entity_type, value))

    return entities


def extract_entities_from_case_info(case_info: Dict[str, Any]) -> List[Entity]:
    """Extract entities from structured available_case_info.

    Args:
        case_info: The available_case_info dictionary.

    Returns:
        List of extracted Entity objects from system context.
    """
    entities = []
    existing: Set[Tuple[EntityType, str]] = set()

    # Process payments
    payments = case_info.get("payments", [])
    if isinstance(payments, list):
        for payment in payments:
            if isinstance(payment, dict):
                # Payment ID
                pid = payment.get("payment_id")
                if pid:
                    val = str(pid).strip().upper()
                    if val and (EntityType.PAYMENT_ID, val) not in existing:
                        entities.append(Entity(type=EntityType.PAYMENT_ID, value=val, source=EntitySource.AVAILABLE_CASE_INFO))
                        existing.add((EntityType.PAYMENT_ID, val))

                # Amount
                amount = payment.get("amount")
                if amount is not None:
                    val = str(amount).strip()
                    if val and (EntityType.AMOUNT, val) not in existing:
                        entities.append(Entity(type=EntityType.AMOUNT, value=val, source=EntitySource.AVAILABLE_CASE_INFO))
                        existing.add((EntityType.AMOUNT, val))

                # Currency
                currency = payment.get("currency")
                if currency:
                    val = str(currency).strip().upper()
                    if val and (EntityType.CURRENCY, val) not in existing:
                        entities.append(Entity(type=EntityType.CURRENCY, value=val, source=EntitySource.AVAILABLE_CASE_INFO))
                        existing.add((EntityType.CURRENCY, val))

                # Payment Status
                status = payment.get("status")
                if status:
                    val = str(status).strip().upper()
                    if val and (EntityType.PAYMENT_STATUS, val) not in existing:
                        entities.append(Entity(type=EntityType.PAYMENT_STATUS, value=val, source=EntitySource.AVAILABLE_CASE_INFO))
                        existing.add((EntityType.PAYMENT_STATUS, val))

                # Date/Timestamp
                timestamp = payment.get("timestamp") or payment.get("date")
                if timestamp:
                    val = str(timestamp).strip()
                    if val and (EntityType.DATE, val) not in existing:
                        entities.append(Entity(type=EntityType.DATE, value=val, source=EntitySource.AVAILABLE_CASE_INFO))
                        existing.add((EntityType.DATE, val))

    # Process orders
    orders = case_info.get("orders", [])
    if isinstance(orders, list):
        for order in orders:
            if isinstance(order, dict):
                # Order ID
                oid = order.get("order_id")
                if oid:
                    val = str(oid).strip().upper()
                    if val and (EntityType.ORDER_ID, val) not in existing:
                        entities.append(Entity(type=EntityType.ORDER_ID, value=val, source=EntitySource.AVAILABLE_CASE_INFO))
                        existing.add((EntityType.ORDER_ID, val))

                # Order Status
                status = order.get("status")
                if status:
                    val = str(status).strip().upper()
                    if val and (EntityType.ORDER_STATUS, val) not in existing:
                        entities.append(Entity(type=EntityType.ORDER_STATUS, value=val, source=EntitySource.AVAILABLE_CASE_INFO))
                        existing.add((EntityType.ORDER_STATUS, val))

                # Items (quantity, product IDs)
                items = order.get("items", [])
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict):
                            # Product ID / SKU
                            sku = item.get("sku") or item.get("product_id")
                            if sku:
                                val = str(sku).strip().upper()
                                if val and (EntityType.PRODUCT_ID, val) not in existing:
                                    entities.append(Entity(type=EntityType.PRODUCT_ID, value=val, source=EntitySource.AVAILABLE_CASE_INFO))
                                    existing.add((EntityType.PRODUCT_ID, val))

                            # Quantity
                            qty = item.get("qty") or item.get("quantity")
                            if qty is not None:
                                val = str(qty).strip()
                                if val and (EntityType.QUANTITY, val) not in existing:
                                    entities.append(Entity(type=EntityType.QUANTITY, value=val, source=EntitySource.AVAILABLE_CASE_INFO))
                                    existing.add((EntityType.QUANTITY, val))

    # Process customer info
    customer = case_info.get("customer", {})
    if isinstance(customer, dict):
        cid = customer.get("customer_id")
        if cid:
            val = str(cid).strip().upper()
            if val and (EntityType.CUSTOMER_ID, val) not in existing:
                entities.append(Entity(type=EntityType.CUSTOMER_ID, value=val, source=EntitySource.AVAILABLE_CASE_INFO))
                existing.add((EntityType.CUSTOMER_ID, val))

    return entities


def extract_all_entities(
    complaint_text: str, available_case_info: Dict[str, Any]
) -> List[Entity]:
    """Extract all entities from both complaint text and available case info.

    Args:
        complaint_text: Raw customer complaint.
        available_case_info: System-provided context.

    Returns:
        Combined list of Entity objects with correct source attribution.
        When the same (type, value) appears in both sources, BOTH are preserved
        with their respective provenance.
    """
    entities = []
    # Track per-source to allow same (type, value) from different sources
    existing_complaint: Set[Tuple[EntityType, str]] = set()
    existing_case_info: Set[Tuple[EntityType, str]] = set()

    # Extract from complaint text
    text_entities = extract_entities_from_text(
        complaint_text, EntitySource.COMPLAINT_TEXT, existing_complaint
    )
    entities.extend(text_entities)
    for e in text_entities:
        existing_complaint.add((e.type, e.value))

    # Extract from available_case_info
    info_entities = extract_entities_from_case_info(available_case_info)
    # Filter out duplicates within case_info source
    filtered_info_entities = []
    for e in info_entities:
        if (e.type, e.value) not in existing_case_info:
            filtered_info_entities.append(e)
            existing_case_info.add((e.type, e.value))
    entities.extend(filtered_info_entities)

    return entities


def generate_summary(
    complaint_text: str,
    category: IssueCategory,
    entities: List[Entity],
    available_case_info: Dict[str, Any],
) -> str:
    """Generate a concise, factual summary preserving customer meaning.

    Args:
        complaint_text: Original complaint.
        category: Classified issue category.
        entities: Extracted entities.
        available_case_info: System context.

    Returns:
        A non-empty summary string.
    """
    # Build summary based on category and available facts
    parts = []

    # Start with category-appropriate lead
    if category == IssueCategory.PAYMENT_ISSUE:
        parts.append("Customer reports a payment issue")
    elif category == IssueCategory.DUPLICATE_PAYMENT:
        parts.append("Customer reports a duplicate payment")
    elif category == IssueCategory.REFUND_DELAY:
        parts.append("Customer reports a refund delay")
    elif category == IssueCategory.ORDER_STATUS_OR_DELIVERY:
        parts.append("Customer reports an order status or delivery issue")
    elif category == IssueCategory.WRONG_OR_DAMAGED_ITEM:
        parts.append("Customer reports a wrong or damaged item")
    elif category == IssueCategory.ACCOUNT_OR_SECURITY:
        parts.append("Customer reports an account or security concern")
    elif category == IssueCategory.TECHNICAL_ISSUE:
        parts.append("Customer reports a technical issue")
    elif category == IssueCategory.INVOICE_OR_BILLING:
        parts.append("Customer reports an invoice or billing issue")
    elif category == IssueCategory.GENERAL_QUERY:
        parts.append("Customer has a general inquiry")
    else:  # UNCLEAR
        parts.append("Customer complaint could not be clearly classified")

    # Add key entities from complaint text
    complaint_entities = [e for e in entities if e.source == EntitySource.COMPLAINT_TEXT]
    if complaint_entities:
        entity_descriptions = []
        for e in complaint_entities[:3]:  # Limit to top 3 for brevity
            if e.type in (EntityType.ORDER_ID, EntityType.PAYMENT_ID, EntityType.AMOUNT, EntityType.CURRENCY):
                entity_descriptions.append(f"{e.type.value.lower().replace('_', ' ')} {e.value}")
        if entity_descriptions:
            parts.append("mentioning " + ", ".join(entity_descriptions))

    # Add system-confirmed facts (clearly attributed)
    system_entities = [e for e in entities if e.source == EntitySource.AVAILABLE_CASE_INFO]
    if system_entities:
        system_facts = []
        for e in system_entities[:5]:  # Allow more system facts for clarity
            if e.type in (EntityType.PAYMENT_ID, EntityType.PAYMENT_STATUS, EntityType.ORDER_ID, EntityType.ORDER_STATUS):
                system_facts.append(f"{e.type.value.lower().replace('_', ' ')} {e.value}")
        if system_facts:
            parts.append("; system context shows " + ", ".join(system_facts))

    # Note conflicts between customer and system info
    # Check for status conflicts
    complaint_order_statuses = {e.value for e in entities if e.type == EntityType.ORDER_STATUS and e.source == EntitySource.COMPLAINT_TEXT}
    system_order_statuses = {e.value for e in entities if e.type == EntityType.ORDER_STATUS and e.source == EntitySource.AVAILABLE_CASE_INFO}
    if complaint_order_statuses and system_order_statuses and complaint_order_statuses != system_order_statuses:
        parts.append(f" (customer reports order status: {', '.join(complaint_order_statuses)}; system shows: {', '.join(system_order_statuses)})")

    complaint_payment_statuses = {e.value for e in entities if e.type == EntityType.PAYMENT_STATUS and e.source == EntitySource.COMPLAINT_TEXT}
    system_payment_statuses = {e.value for e in entities if e.type == EntityType.PAYMENT_STATUS and e.source == EntitySource.AVAILABLE_CASE_INFO}
    if complaint_payment_statuses and system_payment_statuses and complaint_payment_statuses != system_payment_statuses:
        parts.append(f" (customer reports payment status: {', '.join(complaint_payment_statuses)}; system shows: {', '.join(system_payment_statuses)})")

    summary = " ".join(parts).strip()

    # Ensure non-empty
    if not summary:
        summary = "Customer submitted a complaint requiring review."

    return summary


def identify_missing_information(
    category: IssueCategory,
    entities: List[Entity],
    available_case_info: Dict[str, Any],
    complaint_text: str = "",
) -> List[str]:
    """Identify actionable information gaps.

    Args:
        category: Classified issue category.
        entities: Extracted entities.
        available_case_info: System context.
        complaint_text: Raw customer complaint text (for context-aware missing info).

    Returns:
        List of missing information descriptions (non-empty strings).
    """
    missing = []
    # Track which entity types exist and from which sources
    entity_types_by_source: Dict[EntityType, Set[EntitySource]] = {}
    for e in entities:
        if e.type not in entity_types_by_source:
            entity_types_by_source[e.type] = set()
        entity_types_by_source[e.type].add(e.source)

    def has_entity(entity_type: EntityType) -> bool:
        """Check if entity exists in any source."""
        return entity_type in entity_types_by_source

    def has_entity_from_source(entity_type: EntityType, source: EntitySource) -> bool:
        """Check if entity exists from a specific source."""
        return entity_type in entity_types_by_source and source in entity_types_by_source[entity_type]

    text_lower = complaint_text.lower()

    # Category-specific missing information checks
    if category in (IssueCategory.PAYMENT_ISSUE, IssueCategory.DUPLICATE_PAYMENT):
        if not has_entity(EntityType.PAYMENT_ID):
            missing.append("Payment ID/reference for the transaction in question")
        if not has_entity(EntityType.ORDER_ID):
            missing.append("Order ID associated with the payment")
        # Check if payment-order linkage is confirmable
        has_payment = has_entity(EntityType.PAYMENT_ID)
        has_order = has_entity(EntityType.ORDER_ID)
        if has_payment and has_order:
            # Check if both come from same source or if linkage is in case_info
            payments = available_case_info.get("payments", [])
            orders = available_case_info.get("orders", [])
            linkage_found = False
            for p in payments:
                if isinstance(p, dict) and p.get("order_id"):
                    linkage_found = True
                    break
            if not linkage_found:
                missing.append("Confirmation whether the payment is linked to the order in the payment gateway")

    elif category == IssueCategory.REFUND_DELAY:
        if not has_entity(EntityType.PAYMENT_ID) and not has_entity(EntityType.ORDER_ID):
            missing.append("Payment ID or Order ID for the refund in question")
        if not has_entity(EntityType.DATE):
            missing.append("Date when refund was requested or initiated")

    elif category == IssueCategory.ORDER_STATUS_OR_DELIVERY:
        if not has_entity(EntityType.ORDER_ID):
            missing.append("Order ID for the delivery in question")
        # Only ask for system order status if not available from available_case_info
        if not has_entity_from_source(EntityType.ORDER_STATUS, EntitySource.AVAILABLE_CASE_INFO):
            missing.append("Current order status from the order management system")

    elif category == IssueCategory.WRONG_OR_DAMAGED_ITEM:
        if not has_entity(EntityType.ORDER_ID):
            missing.append("Order ID for the item in question")
        if not has_entity(EntityType.PRODUCT_ID):
            missing.append("Product ID/SKU of the received item")

    elif category == IssueCategory.ACCOUNT_OR_SECURITY:
        if not has_entity(EntityType.CUSTOMER_ID):
            missing.append("Customer ID for account verification")
        # Additional missing info based on priority indicators
        if any(p in text_lower for p in ["cannot log in", "can't log in", "unable to log in", "login not working", "login failed"]):
            missing.append("Whether the customer can access any account functions (password reset, recovery options)")
        if any(p in text_lower for p in ["suspicious", "unknown device", "unknown login", "strange activity"]):
            missing.append("Whether unauthorized access is confirmed or suspected")
            missing.append("Recent login history and device information from security logs")
        if any(p in text_lower for p in ["hacked", "compromised", "breached", "unauthorized access", "someone else"]):
            # Check if security assessment is present and valid
            security_assessment = available_case_info.get("security_assessment")
            if security_assessment is None:
                missing.append("Security assessment from trusted system (confirmation_status, is_active, severity, evidence_ids)")
            else:
                validation = validate_security_assessment(security_assessment)
                if not validation['valid']:
                    if validation.get('malformed'):
                        missing.append("Security assessment provided but malformed - treated as absent (must be a dictionary with confirmation_status, is_active, severity, evidence_ids)")
                    else:
                        missing.append("Valid security assessment with required fields (confirmation_status, is_active, severity, evidence_ids)")
                elif not validation['p0_eligible']:
                    if security_assessment.get("confirmation_status") != "CONFIRMED":
                        missing.append("Security assessment confirmation_status must be CONFIRMED for P0")
                    if security_assessment.get("is_active") is not True:
                        missing.append("Security assessment is_active must be true for P0")
                    if security_assessment.get("severity") != "SERIOUS":
                        missing.append("Security assessment severity must be SERIOUS for P0")
                    evidence_ids = security_assessment.get("evidence_ids", [])
                    if not evidence_ids or not all(isinstance(eid, str) and eid.strip() for eid in evidence_ids):
                        missing.append("Security assessment evidence_ids must contain at least one non-empty identifier")
            missing.append("Confirmation of active compromise from security systems")
            missing.append("Scope of potential data exposure")

    elif category == IssueCategory.INVOICE_OR_BILLING:
        if not has_entity(EntityType.INVOICE_ID):
            missing.append("Invoice ID for the billing issue")

    elif category == IssueCategory.TECHNICAL_ISSUE:
        # Missing info for technical issue impact assessment
        if not any(p in text_lower for p in ["system-wide", "platform-wide", "all users", "entire system", "complete outage"]):
            missing.append("Whether the issue is system-wide or affecting a subset of users")
        if not any(p in text_lower for p in ["many users", "multiple users", "widespread", "many customers"]):
            missing.append("Number or proportion of affected users")
        if not any(p in text_lower for p in ["checkout", "payment gateway", "login system", "business critical", "essential workflow"]):
            missing.append("Which specific feature or workflow is blocked")
        if not any(p in text_lower for p in ["system outage", "platform down", "complete failure"]):
            missing.append("Whether this is a complete system outage or partial degradation")
        if not any(p in text_lower for p in ["cannot access", "unable to access", "blocked from", "important feature", "critical for me"]):
            missing.append("Whether the customer is completely blocked from an important feature")

    # General: if no entities at all, flag that
    if not entities:
        missing.append("No structured identifiers found in complaint or case context")

    return missing


# =============================================================================
# Main Entry Point
# =============================================================================


def run_triage(case_input: CaseInput) -> TriageResult:
    """Run the triage process on a CaseInput to produce a TriageResult.

    Args:
        case_input: Validated CaseInput containing case_id, complaint_text, and available_case_info.

    Returns:
        Validated TriageResult with category, summary, entities, priority, and missing_information.

    Raises:
        ValueError: If complaint cannot be classified with an approved priority (UNCLEAR)
                    or if impact cannot be determined without approved fallback rule.
        ValidationError: If input validation fails (handled by Pydantic).
    """
    # Step 1: Classification
    category = classify_complaint(case_input.complaint_text, case_input.available_case_info)

    # Step 2: Entity Extraction
    entities = extract_all_entities(case_input.complaint_text, case_input.available_case_info)

    # Step 3: Summary Generation
    summary = generate_summary(case_input.complaint_text, category, entities, case_input.available_case_info)

    # Step 4: Priority Assignment (evidence-based)
    priority = assign_priority(
        category,
        case_input.complaint_text,
        case_input.available_case_info,
        entities,
    )

    # Step 5: Missing Information Identification
    missing_information = identify_missing_information(
        category,
        entities,
        case_input.available_case_info,
        case_input.complaint_text,
    )

    # Step 6: Build and return TriageResult
    return TriageResult(
        issue_category=category,
        summary=summary,
        entities=entities,
        priority=priority,
        missing_information=missing_information,
    )