# AuditFlow AI — Backend Service

FastAPI service powering multimodal invoice extraction, Chroma policy RAG, deterministic Python expense guardrails, and n8n webhook forwarding.

---

## Module Architecture

| File | Responsibility |
|---|---|
| `main.py` | FastAPI app, open CORS middleware, upload validation (`png`/`jpg`/`jpeg`/`pdf`, max 10 MB), `/health`, `/policies`, `/audit-invoice`, and non-blocking `N8N_WEBHOOK_URL` dispatch via `httpx`. |
| `pipeline.py` | `run_audit(file_bytes, mime, filename)` orchestrating `extract_invoice` → `retrieve` → `check_policy` → `evaluate_guardrail` and returning `AuditResult`. |
| `agent.py` | `extract_invoice()` (multimodal Gemini call returning `InvoiceExtraction`) and `check_policy()` (text Gemini call returning `PolicyCheck` with `violated_rule_ids` strictly filtered to retrieved rule IDs). |
| `rag.py` | Loads `policies.txt`, builds an in-memory Chroma vector store with `GoogleGenerativeAIEmbeddings`, and exposes `retrieve(query, k=4)` and `load_policies()`. |
| `guardrail.py` | `evaluate_guardrail()` enforcing deterministic checks and maintaining an in-memory duplicate set. |
| `schemas.py` | Pydantic v2 schemas: `InvoiceExtraction`, `PolicyCheck`, and `AuditResult`. |
| `policies.txt` | Expense policy rules (`R1`–`R12`), one rule per line. |
| `test_extract.py` | CLI utility to run and print only multimodal extraction output. |
| `test_pipeline.py` | CLI utility to run the complete `run_audit()` pipeline on a local file. |

---

## Guardrail Rules (`guardrail.py`)

Every invoice passes through deterministic Python validation after LLM analysis (`needs_human_review = True` if any rule triggers):

1. **Currency check:** Only `USD` and `PKR` are eligible for auto-approval; any other or missing currency requires finance review.
2. **Amount check:** Flags missing `total_amount` or totals exceeding `AMOUNT_LIMIT_USD` (`500`) / `AMOUNT_LIMIT_PKR` (`100000`).
3. **Policy violations:** Flags any rule IDs returned in `PolicyCheck.violated_rule_ids`.
4. **Required fields:** Ensures `vendor`, `invoice_number`, and `invoice_date` are present.
5. **Invoice age & date format:** Validates ISO `YYYY-MM-DD` date parsing and flags invoices older than `MAX_INVOICE_AGE_DAYS` (`90`).
6. **Confidence & uncertainty:** Flags extractions where `confidence < CONFIDENCE_THRESHOLD` (`0.7`) or `uncertain_fields` is non-empty.
7. **Duplicate detection:** Tracks an in-memory set keyed by `(invoice_number.strip().lower(), total_amount, invoice_date)` when `invoice_number` is present, falling back to `(vendor.strip().lower(), total_amount, invoice_date)` when `invoice_number` is missing.

---

## Local Setup

Requires **Python 3.12+** and **`uv`**.

```bash
cd backend
uv sync
cp .env.example .env
```

Edit `.env` and set `GOOGLE_API_KEY` (and optionally `N8N_WEBHOOK_URL`).

### Environment Variables

| Variable | Description | Default |
|---|---|---|
| `GOOGLE_API_KEY` | Google Gemini API key | *(required)* |
| `GEMINI_MODEL` | Gemini model ID for extraction & policy check | `gemini-3.6-flash` (env) / `gemini-2.5-flash` (fallback) |
| `GEMINI_EMBED_MODEL` | Gemini embedding model ID | `models/gemini-embedding-001` |
| `N8N_WEBHOOK_URL` | Webhook URL to receive `AuditResult` JSON (skipped if blank) | `""` |
| `AMOUNT_LIMIT_USD` | Max auto-approved amount in USD | `500` |
| `AMOUNT_LIMIT_PKR` | Max auto-approved amount in PKR | `100000` |
| `MAX_INVOICE_AGE_DAYS` | Maximum allowed age of an invoice in days | `90` |
| `CONFIDENCE_THRESHOLD` | Minimum extraction confidence score (`0`–`1`) | `0.7` |

---

## Running the Server

```bash
uv run uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Or using the virtual environment directly on Windows:

```powershell
.\.venv\Scripts\uvicorn.exe main:app --reload --host 127.0.0.1 --port 8000
```

---

## CLI Smoke Tests

Test multimodal extraction only:

```bash
uv run python test_extract.py ../docs/bank_invoice.jpeg
```

Test the full audit pipeline (`extract → retrieve → check_policy → guardrail`):

```bash
uv run python test_pipeline.py ../frontend/samples/invoice_clean.pdf
```

---

## API Endpoints

### `GET /health`
Returns service readiness:
```json
{"status": "ok"}
```

### `GET /policies`
Returns the list of active policy rules loaded from `policies.txt`.

### `POST /audit-invoice`
- **Content-Type:** `multipart/form-data` with field `file` (`png`, `jpg`, `jpeg`, or `pdf`, max `10 MB`)
- **Responses:**
  - `200 OK`: `AuditResult` JSON (`status`: `"auto_approved"` or `"needs_review"`)
  - `400 Bad Request`: Invalid extension/MIME type, empty file, or file > 10 MB
  - `502 Bad Gateway`: Upstream AI service failure with a clear error detail

Example with `curl`:

```bash
curl -X POST http://127.0.0.1:8000/audit-invoice \
  -F "file=@../frontend/samples/invoice_clean.pdf"
```

---

## Deployment (Render)

To generate `requirements.txt` from `uv.lock` for platforms that install via `pip`:

```bash
uv export --no-dev --no-hashes > requirements.txt
```

Recommended Render configuration:
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
