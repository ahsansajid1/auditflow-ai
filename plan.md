# AuditFlow AI — Dev Plan (2-Hour Vibe-Coded MVP)

> This file is the single source of truth. Every agent prompt starts with: **"Read plan.md first."**
> Rule for the agent: build ONLY what is in this file. No auth, no database, no extra features.

---

## 1. One-line pitch
AuditFlow AI turns raw invoice/receipt images and PDFs into policy-checked, guardrail-protected records in seconds. Clean bills are logged automatically; a human is alerted only when a rule or limit needs sign-off.

## 2. Problem (real-world pain)
- Finance/ops staff open each invoice or receipt, retype vendor, number, date and total, then check company expense rules from memory.
- Typing errors, late approvals, duplicate payments and policy-violating bills slip through.
- In Pakistan/SME context bills arrive as WhatsApp photos, paper slips and PDFs, and the books live in Google Sheets/Excel.
- Who pays: SMEs, agencies, clinics, distributors, remote teams (per-invoice or monthly plan).
- Pitch math (ILLUSTRATIVE ASSUMPTION, say so): 200 invoices/month x 10 min each = ~33 hours/month of manual handling. Do not quote industry statistics unless you can cite a source.

## 3. How Gemini is used (best use of Gemini)
| Role | What Gemini does |
|---|---|
| Eyes | Reads the invoice image/PDF directly (no separate OCR) and returns structured JSON |
| Brain | Compares the invoice with retrieved policy rules and lists violated rule IDs |
| Voice | Writes a 2-line plain-English `reviewer_summary` for the manager |
| Honesty | Returns `confidence` + `uncertain_fields`; low confidence goes to a human |
| Embeddings | Gemini embeddings power the policy retrieval (RAG) |

**Python is the judge.** Limits, dates, duplicates and missing fields are checked in deterministic code. The LLM never makes the final approve/reject decision.

## 4. Tech stack
- **Python 3.11 + uv** (package manager), **FastAPI** (backend)
- **Pydantic** (schemas + validation)
- **LangChain** + `langchain-google-genai` (`ChatGoogleGenerativeAI`, Gemini embeddings)
- **Chroma** (in-memory vector store for policy RAG; it stores policy embeddings, NOT audit records)
- **n8n** (webhook -> Google Sheets ledger -> email alert; optional SMS via Twilio node)
- **Frontend:** one static `frontend/index.html` (Tailwind CDN + vanilla JS), deployed on **Vercel**
- **Backend deploy:** **Render** (free tier sleeps: open the URL a few minutes before the demo)
- **Build tool:** Antigravity (vibe coding), GitHub

Where data lives: policies = `policies.txt` -> Chroma (memory). Audit records = Google Sheets via n8n (durable ledger). Duplicate check = in-memory set (resets on restart; fine for MVP, mention Supabase as the upgrade).

## 5. Scope
**IN:** upload image/PDF -> extract -> policy RAG -> guardrail -> n8n log + alert -> result card in UI.
**OUT (say "future roadmap" in the pitch):** login/auth, multi-level approvals, database, WhatsApp intake, accounting software sync, dashboard.

## 6. Architecture
```
[frontend/index.html  (upload image/PDF)]
            │  POST /audit-invoice (multipart)
            ▼
[FastAPI backend]
   1. Gemini multimodal extraction  ──► InvoiceExtraction (Pydantic)
   2. Chroma retrieval (policies.txt, Gemini embeddings) ──► top 4 rules
   3. Gemini policy check (text)    ──► violated_rule_ids + reviewer_summary
   4. Python guardrail              ──► needs_human_review + review_reasons
   5. POST result to n8n webhook (try/except, never breaks the response)
            │
            ▼
[n8n] ─► Google Sheets (append row)
      └─► IF needs_human_review ─► Email alert (optional SMS)
            │
            ▼
   JSON result returned to UI (green "Auto-approved" / red "Needs review")
```

## 7. Repo structure
```
auditflow-ai/
├── plan.md
├── README.md
├── backend/
│   ├── main.py          # FastAPI app, routes, CORS, orchestration
│   ├── schemas.py       # Pydantic models
│   ├── agent.py         # Gemini extraction + policy-check calls
│   ├── rag.py           # Chroma store built from policies.txt at startup
│   ├── guardrail.py     # deterministic rules
│   ├── policies.txt
│   ├── .env.example
│   └── requirements.txt # exported from uv for Render
└── frontend/
    └── index.html
```

## 8. Environment variables (`backend/.env.example`)
```
GOOGLE_API_KEY=
GEMINI_MODEL=gemini-3.6-flash      # verify latest stable Flash at ai.google.dev; keep in env
GEMINI_EMBED_MODEL=models/gemini-embedding-001   # verify name in docs
N8N_WEBHOOK_URL=
AMOUNT_LIMIT=500
POLICY_CURRENCY=USD
MAX_INVOICE_AGE_DAYS=90
CONFIDENCE_THRESHOLD=0.7
```
Never commit `.env`. Only `.env.example`.

## 9. Schemas (`schemas.py`)
```python
class InvoiceExtraction(BaseModel):          # Gemini call 1 (multimodal)
    vendor: str | None
    invoice_number: str | None
    invoice_date: str | None                 # ISO YYYY-MM-DD
    category: str                            # Software, Travel, Meals, Office, Other
    currency: str | None
    tax_amount: float | None
    tax_id: str | None
    total_amount: float | None
    confidence: float                        # 0..1
    uncertain_fields: list[str] = []

class PolicyCheck(BaseModel):                # Gemini call 2 (text, uses retrieved rules)
    violated_rule_ids: list[str] = []
    reviewer_summary: str

class AuditResult(BaseModel):                # returned to UI and sent to n8n
    filename: str
    timestamp: str
    extraction: InvoiceExtraction
    retrieved_rules: list[str]
    violated_rule_ids: list[str]
    reviewer_summary: str
    status: Literal["auto_approved", "needs_review"]
    needs_human_review: bool
    review_reasons: list[str]
```

## 10. Guardrail rules (`guardrail.py`, plain Python, no LLM)
`needs_human_review = True` if ANY of these:
1. `total_amount` missing, or `total_amount > AMOUNT_LIMIT` (when currency == POLICY_CURRENCY)
2. currency differs from `POLICY_CURRENCY` (finance must check conversion)
3. `violated_rule_ids` is not empty
4. `invoice_number`, `vendor` or `invoice_date` missing
5. invoice older than `MAX_INVOICE_AGE_DAYS` (or date unparseable)
6. `confidence < CONFIDENCE_THRESHOLD` or `uncertain_fields` not empty
7. duplicate: same (vendor, invoice_number, total_amount) already seen
Otherwise `status = auto_approved`.
Every triggered rule adds a human-readable string to `review_reasons`.

## 11. Sample `policies.txt` (one rule per line)
```
R1: Any single invoice above 500 USD requires manager approval.
R2: Meals and entertainment are limited to 50 USD per invoice.
R3: Alcohol and tobacco are never reimbursable.
R4: Software subscriptions above 200 USD require manager approval.
R5: Every invoice must show vendor name, invoice number and date.
R6: Invoices older than 90 days are not accepted.
R7: Travel must be economy class; hotels are limited to 150 USD per night.
R8: Office supplies up to 100 USD need no approval.
R9: Invoices must be in USD or PKR; other currencies need finance review.
R10: Duplicate invoices must be rejected.
R11: Personal expenses are not reimbursable.
R12: Invoices above 200 USD must show a tax ID.
```

## 12. API contract
- `GET /health` -> `{"status":"ok"}`
- `POST /audit-invoice` (multipart field `file`: png/jpg/pdf, max 10 MB) -> `AuditResult` JSON
- `GET /policies` -> list of loaded rules (handy for the demo)
- Errors: 400 for bad file type/size, 502 if Gemini fails (clear message, never a stack trace).
- CORS: allow all origins (MVP).

## 13. n8n workflow (build by hand in the n8n UI, no code)
1. **Webhook** (POST) -> copy the production URL into `N8N_WEBHOOK_URL`. Respond immediately.
2. **Google Sheets: Append Row** -> columns: timestamp, filename, vendor, invoice_number, invoice_date, category, currency, total_amount, status, violated_rule_ids, review_reasons, reviewer_summary.
3. **IF** `needs_human_review == true`.
4. **Gmail / Send Email** (true branch) -> subject "Invoice needs review: {vendor} {total_amount}", body = reviewer_summary + review_reasons.
5. *(Optional, only if time remains)* **Twilio: Send SMS**. Trial accounts can only text verified numbers. Email is the primary alert; SMS is a bonus.
n8n must be reachable from the internet (n8n Cloud / hosted instance / ngrok). A localhost n8n will not work from the deployed backend.

## 14. Timeline (120 minutes)
| Time | Milestone | Done when |
|---|---|---|
| 0:00–0:15 | **Setup + early deploy** | Repo pushed; `/health` live on Render; empty page live on Vercel; Gemini key works |
| 0:15–0:55 | **Backend** | Upload a real invoice via `/docs` and get a full `AuditResult` |
| 0:55–1:15 | **Frontend** | Page uploads a file and shows the result card |
| 1:15–1:35 | **n8n** | A flagged invoice adds a Sheets row and sends an email |
| 1:35–1:50 | **Live end-to-end** | 3 test invoices pass on the deployed URLs |
| 1:50–2:00 | **README + demo prep** | Architecture diagram, setup steps, screenshot, demo rehearsed |

Commit to git after every milestone that works.

## 15. Antigravity prompts (paste one task at a time; review the plan before approving)

**Setup**
```
Read plan.md first. Create the repo structure from section 7. In /backend run:
uv init, then uv add fastapi "uvicorn[standard]" python-multipart pydantic python-dotenv httpx
langchain langchain-google-genai langchain-chroma. Create a minimal main.py with GET /health and CORS.
Add .gitignore (.env, __pycache__, .venv) and .env.example from section 8.
```

**Backend (Plan mode)**
```
Read plan.md first. Implement backend/schemas.py (section 9), rag.py, agent.py, guardrail.py and main.py.
- rag.py: read policies.txt line by line, embed with GoogleGenerativeAIEmbeddings (model from env),
  build an in-memory Chroma store at startup, expose retrieve(query, k=4).
- agent.py: extract_invoice(file_bytes, mime) uses ChatGoogleGenerativeAI (model from env, temperature 0)
  with with_structured_output(InvoiceExtraction); send the image/PDF as a multimodal message.
  check_policy(extraction, rules) is a text call returning PolicyCheck. Quote rule IDs exactly.
- guardrail.py: implement every rule in section 10 with an in-memory duplicate set.
- main.py: POST /audit-invoice orchestrates extract -> retrieve (query from category+vendor+total)
  -> check_policy -> guardrail -> POST to N8N_WEBHOOK_URL inside try/except -> return AuditResult.
  Validate file type/size. Add GET /policies. Do not add any feature not in plan.md.
```
If PDF input is rejected by your langchain-google-genai version, ask the agent to check that package's current docs for the file/media content-block format; fallback: convert page 1 of the PDF to an image.

**Frontend (Plan mode)**
```
Read plan.md first. Build frontend/index.html: single file, Tailwind via CDN, vanilla JS.
File input + "Audit invoice" button + loading spinner. API base URL in one constant at the top.
POST FormData to /audit-invoice. Render a result card: green "Auto-approved" or red "Needs review" badge,
extracted fields table, confidence, retrieved rules, violated rules, reviewer_summary, review_reasons.
Show friendly error messages. Mobile friendly. No frameworks.
```

**Deploy + README (Fast mode)**
```
Read plan.md first. Export requirements.txt with `uv export --no-dev --no-hashes > requirements.txt`.
Render settings: root=backend, build=`pip install -r requirements.txt`, start=`uvicorn main:app --host 0.0.0.0 --port $PORT`.
Frontend is static; deploy /frontend on Vercel. Write README.md with the architecture diagram,
setup steps, env vars, demo script and future roadmap from plan.md.
```

## 16. Test invoices (prepare during setup, any generator or phone photo)
1. **Clean:** software subscription, ~120 USD, all fields present -> `auto_approved`
2. **Over limit:** hotel or equipment, ~780 USD -> `needs_review` (R1/R7)
3. **Duplicate:** upload #1 again -> `needs_review` (duplicate)
4. **Messy:** blurry phone photo of a paper slip -> shows multimodal strength
5. **Policy:** meal with alcohol over 50 USD -> `needs_review` (R2/R3)

## 17. Demo script (60–90 seconds)
1. Problem in one sentence (manual typing, missed rules, duplicate payments).
2. Upload #1: auto-approved, row appears in Google Sheets.
3. Upload #2: red badge, cited rule, reviewer summary, alert email arrives.
4. Upload #3: duplicate caught.
5. Upload #4: blurry photo still extracted.
6. Close: "Gemini reads and explains, Python decides, n8n acts. Next: Supabase pgvector, approval dashboard, WhatsApp intake, QuickBooks/Xero."

## 18. Future roadmap (pitch)
- Subscription payment-slip verification (JazzCash/Easypaisa/bank screenshots): same pipeline with a different schema and `policies.txt` (plan prices, accepted methods).
- Supabase (`pgvector` + Postgres) for persistent policies, audit records and duplicate history; per-company policies; auth.
- Multi-level manager approval dashboard.
- WhatsApp intake, accounting sync (QuickBooks/Xero) via n8n.

## 19. Definition of done
- [ ] Live Vercel URL uploads an invoice and shows a correct result
- [ ] Live backend URL, `/health` OK
- [ ] n8n logs to Google Sheets and sends an email on flagged invoices
- [ ] README with diagram and `.env.example`, no secrets in the repo
- [ ] 3-minute demo rehearsed with a backup screen recording

## 20. If you fall behind (cut in this order)
SMS -> Google Sheets styling -> `/policies` endpoint -> duplicate check.
**Never cut:** extraction, policy check, guardrail, deployment.

## 21. Risks and fallbacks
- Chroma install fails on Render -> replace with Gemini embeddings + cosine similarity in numpy (about 20 lines).
- Gemini rate limit/quota -> retry once, show a friendly error, keep a recorded demo.
- Render cold start -> hit `/health` before presenting.
- n8n down -> backend still returns the result (webhook call is wrapped in try/except).
- This is a decision-support tool: a human reviews every flagged invoice.
