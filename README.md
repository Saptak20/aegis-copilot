# AEGIS Triage Agent

Individual complaint classification and priority assignment service.

This is the **individual Triage Agent** module. It does **not** include the Orchestrator, Investigation, Router, or Action Agents from the full AEGIS multi-agent system.

---

## Architecture

```
AEGIS-Triage-Agent/
├── src/aegis_triage/           # Backend (FastAPI + Python)
│   ├── main.py                 # FastAPI app, CORS, exception handlers
│   ├── agent.py                # Core triage logic (run_triage)
│   ├── contracts/              # Pydantic v2 models (CaseInput, TriageResult, Entity, enums)
│   ├── api/
│   │   ├── routes.py           # POST /api/triage, GET /api/health
│   │   ├── schemas.py          # API request/response models
│   │   └── __init__.py
│   └── validation/
│       └── validators.py       # Shared validators
├── frontend/                   # Frontend (React + TypeScript + Vite)
│   ├── src/
│   │   ├── components/         # UI components
│   │   ├── services/           # API client (triageApi.ts)
│   │   ├── types/              # TypeScript interfaces matching backend contracts
│   │   ├── pages/              # Dashboard page
│   │   └── test/               # Vitest setup
│   ├── public/data/            # 52 synthetic complaint dataset
│   └── dist/                   # Production build output
├── data/                       # Backend dataset
│   ├── complaints.json         # 52 synthetic complaints
│   └── expected_triage_results.json # Expected outputs (47 success + 5 errors)
├── tests/                      # Backend tests (177 tests)
└── pyproject.toml              # Python packaging
```

---

## Prerequisites

- **Python 3.11+** with `venv`
- **Node.js 18+** with `npm`
- **Git** (optional)

---

## Backend Installation & Startup

```bash
# From project root
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/macOS

pip install -e .                # Installs package in editable mode
# Or: pip install -r requirements.txt

# Start backend (with auto-reload)
uvicorn aegis_triage.main:app --reload --port 8000
```

**Backend URLs:**
- Health: `GET http://localhost:8000/api/health`
- Triage: `POST http://localhost:8000/api/triage`
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI: `http://localhost:8000/openapi.json`

---

## Frontend Installation & Startup

```bash
cd frontend
npm install

# Development (with Vite proxy to backend)
npm run dev
```

**Frontend URL:**
- App: `http://localhost:5173`
- Proxied API: `http://localhost:5173/api/*` → `http://localhost:8000/api/*`

**Production Build:**
```bash
npm run build      # Outputs to dist/
npm run preview    # Preview production build
```

---

## Environment Variables

**Backend:** None required (uses defaults)

**Frontend** (`frontend/.env`):
```env
VITE_API_BASE_URL=http://localhost:8000
```

---

## API Endpoints

### `GET /api/health`
```json
{
  "status": "healthy",
  "service": "aegis-triage-agent"
}
```

### `POST /api/triage`
**Request:**
```json
{
  "case_id": "SYN-PAY-001",
  "complaint_text": "Payment deducted but order pending",
  "available_case_info": {
    "orders": [{"order_id": "ORD-101", "status": "PENDING"}],
    "payments": [{"payment_id": "PAY-101", "amount": 2499, "status": "SUCCESS"}]
  }
}
```

**Success Response (200):**
```json
{
  "issue_category": "PAYMENT_ISSUE",
  "summary": "Customer reports a payment issue...",
  "entities": [
    {"type": "ORDER_ID", "value": "ORD-101", "source": "available_case_info"},
    {"type": "PAYMENT_ID", "value": "PAY-101", "source": "available_case_info"}
  ],
  "priority": "P1",
  "missing_information": []
}
```

**Error Responses (422):**
```json
{
  "error": "UNCLEAR_CATEGORY",
  "message": "Cannot classify complaint with approved priority",
  "details": [{"message": "Cannot assign priority for UNCLEAR category...", "code": "UNCLEAR_CATEGORY"}]
}
```

**Error Codes:**
- `VALIDATION_ERROR` - Invalid request body
- `UNCLEAR_CATEGORY` - Cannot assign priority (no fallback)
- `TECHNICAL_UNKNOWN_IMPACT` - Missing info for technical priority
- `INTERNAL_ERROR` - Unexpected server error

---

## Synthetic Dataset

**52 complaints** covering all 10 categories + UNCLEAR:
- `PAYMENT_ISSUE` (6) - deducted, failed, pending
- `DUPLICATE_PAYMENT` (4) - charged twice
- `REFUND_DELAY` (5) - refund not received
- `ORDER_STATUS_OR_DELIVERY` (6) - not delivered, tracking issues
- `WRONG_OR_DAMAGED_ITEM` (4) - wrong/damaged product
- `ACCOUNT_OR_SECURITY` (10) - hacked, suspicious login, lockout, password reset
- `TECHNICAL_ISSUE` (7) - outage, crash, unknown impact
- `INVOICE_OR_BILLING` (4) - billing discrepancy
- `GENERAL_QUERY` (4) - policy questions
- `UNCLEAR` (2) - vague complaints

**Expected Results:** 47 successful triage results + 5 expected errors (UNCLEAR x2, TECHNICAL_UNKNOWN_IMPACT x2, UNCLEAR payment x1)

---

## Testing

### Backend
```bash
.venv\Scripts\python.exe -m pytest tests/ -v
# 177 tests: contracts, agent logic, API endpoints, dataset validation
```

### Frontend
```bash
cd frontend
npm test
# 30 tests: form validation, API integration, component rendering
```

### Dataset Integration
```bash
.venv\Scripts\python.exe -m pytest tests/test_api.py::TestDatasetIntegration -v
# Verifies all 52 cases through API
```

---

## Security Boundaries

| Scenario | Priority | Rule |
|----------|----------|------|
| Customer reports hacked, **no** security_assessment | P1 | Not P0 |
| Customer reports hacked, **malformed** security_assessment | P1 | Treated as absent |
| Customer reports hacked, **UNCONFIRMED** assessment | P1 | Not CONFIRMED |
| Customer reports hacked, **CONFIRMED + ACTIVE + SERIOUS + evidence** | P0 | All 4 required |
| Technical issue, **unknown impact** | 422 error | No invented priority |
| UNCLEAR complaint | 422 error | No fallback priority |

---

## CORS Configuration

Development: `allow_origins=["*"]` (allows frontend on port 5173)

**Production:** Restrict to specific origins:
```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://your-frontend.domain"],
    allow_credentials=True,
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
)
```

---

## Known Limitations

1. **No authentication** - Add JWT/OAuth for production
2. **No rate limiting** - Add `slowapi` for production
3. **No persistent storage** - Results not saved (add DB for history)
4. **No structured logging** - Add logging middleware
5. **No metrics/monitoring** - Add Prometheus/OpenTelemetry
6. **CORS permissive** - Restrict origins in production
7. **No request correlation IDs** - Add for distributed tracing
8. **Synchronous processing** - Consider async for high throughput
9. **No authentication/authorization** - Open API
10. **Demo cases fetch on mount** - Could add caching

---

## Exact Commands to Run Complete Application

```bash
# Terminal 1 - Backend
cd AEGIS-Triage-Agent
.venv\Scripts\activate
uvicorn aegis_triage.main:app --reload --port 8000

# Terminal 2 - Frontend
cd AEGIS-Triage-Agent/frontend
npm run dev

# Open browser: http://localhost:5173
```

---

## License

Internal AEGIS project. Not for external distribution.