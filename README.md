# AuditFlow AI

> **Multimodal Invoice & Expense Compliance Copilot** — turning raw receipt images and PDFs into policy-checked, guardrail-protected audit records in seconds.

[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-Multimodal%20%26%20Embeddings-4285F4?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![LangChain](https://img.shields.io/badge/LangChain-Chroma%20RAG-1C3C3C)](https://www.langchain.com/)
[![Tailwind CSS](https://img.shields.io/badge/Frontend-Tailwind%20CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![n8n](https://img.shields.io/badge/Automation-n8n-EA4B71?logo=n8n&logoColor=white)](https://n8n.io/)

---

## Overview

Finance and operations teams at SMEs, agencies, clinics, and distributors spend hours manually opening invoice PDFs, WhatsApp receipt photos, and paper slips—retyping vendor names, invoice numbers, dates, and totals while checking company expense policies from memory.

*Illustrative assumption: 200 invoices/month × 10 minutes each = ~33 hours/month of manual handling.*

**AuditFlow AI** automates intake, extraction, policy retrieval, and compliance checks while keeping a human in the loop for edge cases:

- **Gemini reads and explains:** Extracts structured fields directly from images and PDFs (no separate OCR step), retrieves relevant rules via embeddings, and writes a 2-line plain-English summary for reviewers.
- **Python decides:** Deterministic Python guardrails enforce spend limits, currency checks, required fields, invoice age limits, confidence thresholds, and duplicate detection. The LLM never makes the final approval decision.
- **n8n acts:** Cleanly logs every audit to Google Sheets and sends instant alerts when human sign-off is required.

---

## Architecture

```mermaid
flowchart LR
    UI["Frontend UI\n(frontend/index.html)"] -->|"POST /audit-invoice\n(PNG / JPG / PDF)"| API["FastAPI Backend\n(backend/main.py)"]

    subgraph Pipeline ["Audit Pipeline (backend/pipeline.py)"]
        E["1. Gemini Multimodal\nInvoiceExtraction"] --> R["2. Chroma Policy RAG\n(Gemini Embeddings, top 4)"]
        R --> P["3. Gemini Policy Check\nPolicyCheck + Summary"]
        P --> G["4. Python Guardrails\nLimits, Dates, Confidence, Duplicates"]
    end

    API --> Pipeline
    Pipeline -->|"AuditResult JSON"| API
    API -->|"POST (non-blocking)"| N8N["n8n Webhook"]
    N8N --> GS["Google Sheets Ledger"]
    N8N -->|"If needs_human_review"| Alert["Email Alert"]
    API -->|"auto_approved / needs_review"| UI
```

---

## Key Features

- **Direct Multimodal Extraction:** Reads `PNG`, `JPG`, `JPEG`, and `PDF` invoices using `ChatGoogleGenerativeAI` with Pydantic `with_structured_output`, including per-invoice `confidence` scores and `uncertain_fields`.
- **Policy RAG with Grounded Citations:** Indexes `backend/policies.txt` into an in-memory Chroma vector store using Gemini embeddings and filters LLM citations in Python so only retrieved rule IDs can be returned.
- **Deterministic Guardrail Engine:**
  - Per-currency spend limits (`AMOUNT_LIMIT_USD=500`, `AMOUNT_LIMIT_PKR=100000`)
  - Flags unsupported or missing currencies for finance review
  - Checks required fields (`vendor`, `invoice_number`, `invoice_date`)
  - Enforces maximum invoice age (`MAX_INVOICE_AGE_DAYS=90`) and valid ISO date parsing
  - Flags low extraction confidence (`CONFIDENCE_THRESHOLD=0.7`) or uncertain fields
  - Catches duplicate submissions in-memory by `(invoice_number, total_amount, invoice_date)` with fallback to `(vendor, total_amount, invoice_date)`
- **Non-blocking n8n Integration:** Logs every audit result to Google Sheets and triggers alerts on flagged bills without ever failing the API response if the webhook is offline.
- **Zero-Framework Responsive UI:** Single-file `frontend/index.html` with drag-and-drop upload, a 3-step `Upload → Audit → Result` stepper, one-click sample invoice testing, extracted fields table, and highlighted policy rules.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Backend API** | Python 3.12+, FastAPI, Uvicorn, Pydantic v2, httpx |
| **AI & Orchestration** | Google Gemini API (`langchain-google-genai`), LangChain |
| **Policy RAG** | Chroma (`langchain-chroma`, in-memory), Gemini Embeddings |
| **Workflow Automation** | n8n (Webhook → Google Sheets → Conditional Email Alert) |
| **Frontend** | Single-file HTML5, Tailwind CSS (CDN), Vanilla JavaScript |
| **Package Management** | `uv` (`pyproject.toml` + `uv.lock`) |

---

## Repository Structure

```text
auditflow-ai/
├── backend/
│   ├── main.py            # FastAPI routes, CORS, upload validation, n8n webhook
│   ├── pipeline.py        # End-to-end run_audit() orchestration
│   ├── schemas.py         # InvoiceExtraction, PolicyCheck, AuditResult models
│   ├── agent.py           # Gemini multimodal extraction & grounded policy check
│   ├── rag.py             # In-memory Chroma policy store & retrieval
│   ├── guardrail.py       # Deterministic compliance & duplicate checks
│   ├── policies.txt       # Company expense policy rules (R1–R12)
│   ├── test_extract.py    # CLI helper to test extraction only
│   ├── test_pipeline.py   # CLI helper to test full pipeline
│   ├── .env.example       # Environment variable template
│   ├── pyproject.toml     # Python dependencies & uv project config
│   ├── uv.lock            # Locked dependency graph
│   └── README.md          # Backend-specific setup & API guide
├── frontend/
│   ├── index.html         # Single-page responsive UI
│   └── samples/
│       └── invoice_clean.pdf
├── docs/                  # Sample invoices for testing
├── plan.md                # Architecture & build specification
└── README.md
```

---

## Quick Start

### Prerequisites

- Python **3.12+**
- [`uv`](https://docs.astral.sh/uv/) package manager
- A **Google Gemini API key** from [Google AI Studio](https://aistudio.google.com/)

### 1. Clone the repository

```bash
git clone https://github.com/ahsansajid1/auditflow-ai.git
cd auditflow-ai
```

### 2. Start the backend

```bash
cd backend
uv sync
```

Create `backend/.env` from `backend/.env.example` and add your `GOOGLE_API_KEY`:

```bash
cp .env.example .env
```

Run the FastAPI server:

```bash
uv run uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Interactive API docs will be available at `http://127.0.0.1:8000/docs`.

### 3. Start the frontend

In a new terminal from the repository root:

```bash
cd frontend
python -m http.server 3000
```

Open **`http://127.0.0.1:3000`** in your browser. Click **"Use a sample invoice"** or drag and drop any PNG/JPG/PDF invoice.

> Note: Serving `frontend/` over HTTP (rather than `file://`) allows the browser to fetch `samples/invoice_clean.pdf` cleanly.

---

## Environment Variables

Configure these in `backend/.env` (see [backend/.env.example](backend/.env.example)):

| Variable | Description | Default / Example |
|---|---|---|
| `GOOGLE_API_KEY` | Google Gemini API key (required) | — |
| `GEMINI_MODEL` | Gemini chat/multimodal model name | `gemini-3.6-flash` |
| `GEMINI_EMBED_MODEL` | Gemini embedding model name | `models/gemini-embedding-001` |
| `N8N_WEBHOOK_URL` | Optional n8n POST webhook URL (skipped if empty) | — |
| `AMOUNT_LIMIT_USD` | Auto-approval spend ceiling in USD | `500` |
| `AMOUNT_LIMIT_PKR` | Auto-approval spend ceiling in PKR | `100000` |
| `MAX_INVOICE_AGE_DAYS` | Maximum allowed invoice age in days | `90` |
| `CONFIDENCE_THRESHOLD` | Minimum extraction confidence (`0`–`1`) | `0.7` |

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check returning `{"status": "ok"}` |
| `GET` | `/policies` | Returns the loaded list of policy rules from `policies.txt` |
| `POST` | `/audit-invoice` | Accepts multipart field `file` (`png`/`jpg`/`jpeg`/`pdf`, max 10 MB) and returns `AuditResult` JSON |

- **`400 Bad Request`:** Unsupported file type, empty upload, or file exceeding 10 MB.
- **`502 Bad Gateway`:** Upstream Gemini API failure with a clean error message (no stack traces).

See [backend/README.md](backend/README.md) for detailed schemas, CLI test commands, and module documentation.

---

## n8n Automation Setup (Optional)

1. Create a workflow in n8n starting with a **Webhook** node (`POST`, respond immediately) and paste its production URL into `N8N_WEBHOOK_URL`.
2. Add a **Google Sheets → Append Row** node mapping: `timestamp`, `filename`, `vendor`, `invoice_number`, `invoice_date`, `category`, `currency`, `total_amount`, `status`, `violated_rule_ids`, `review_reasons`, `reviewer_summary`.
3. Add an **IF** node checking `needs_human_review == true`.
4. Connect the true branch to **Gmail / Send Email** (and optionally **Twilio SMS**) to notify finance reviewers.

---

## Deployment

- **Backend (Render):**
  - Export `requirements.txt` if needed: `uv export --no-dev --no-hashes > requirements.txt`
  - Root Directory: `backend`
  - Build Command: `pip install -r requirements.txt`
  - Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Frontend (Vercel):**
  - Root Directory: `frontend` (static site)
  - Update `API_URL` at the top of `frontend/index.html` to your deployed backend URL.

---

## Roadmap

- **Persistent Storage (`Supabase` + `pgvector`):** Multi-tenant policy rules, durable audit logs, and persistent duplicate history across restarts.
- **Approval Dashboard & Auth:** Multi-level finance/manager sign-off workflows and role-based access control.
- **Regional Payment Slip Verification:** Support for JazzCash, Easypaisa, and local bank transfer screenshots.
- **Omnichannel Intake & Accounting Sync:** WhatsApp receipt ingestion and QuickBooks / Xero export via n8n.

---

## Author

**Ahsan Sajid** — [GitHub](https://github.com/ahsansajid1) · `sardarahsanofficial302@gmail.com`
