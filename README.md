# AI Invoice Audit Agent

Upload invoices (PDF or image), extract their fields, run them through **deterministic audit rules**, score the risk, and route each one to **Passed / Warning / Failed**. Warning and Failed invoices wait in a **review queue** until a human decides (approve anyway with a reason, reject, or ask the vendor to reissue), and every action is written to a tamper-evident audit trail.

> **Core principle: deterministic code decides validity; the LLM only extracts and explains.**
> GST and financial checks, duplicate detection, vendor anomaly rules and risk scoring are plain, tested Python. The language model never decides whether an invoice is valid, and every finding names the exact rule that fired.

**Live demo: https://invoice-audit-agent-klr7.onrender.com**

> The demo runs on a free Render instance, so it sleeps when idle and the first load can take about 50 seconds. OCR is unavailable on the hosted demo: text PDFs and the built-in sample data work, photos and scanned files do not.
> To try it, register your own account on the login page, or ask the owner for demo credentials (they are not published here).

![Dashboard](docs/screenshots/dashboard.png)

## What it does

| Area | What you get |
|---|---|
| **Audit pipeline** | OCR (Tesseract) → field extraction (Groq LLM, with bounded retry on malformed output, falling back to a rule-based parser) → deterministic checks → risk score → route to Passed / Warning / Failed |
| **Document-type gate** | After OCR and before any rule, a deterministic signal count (invoice/bill wording, invoice number, GSTIN, seller, total, tax, date, currency) rejects files that don't look like an invoice: a plain-language 422 at upload, nothing saved, queued or counted; in a batch the file is reported as rejected and the rest still process. Partial invoices pass and the rules explain the gaps. |
| **Dashboard** | The landing page: total invoices, Passed / Warning / Failed counts, total amount audited, an outcome donut and recent activity, so the state of your invoices reads at a glance |
| **Review queue** | Passed / Warning / Failed inbox. A reviewer can **Approve anyway** (a written reason is required), **Reject** (note required) or **Ask the vendor to reissue** (note required). Warning/Failed invoices stay "awaiting review" until someone acts; an invoice waiting for the vendor leaves the queue but stays visible with its status |
| **Audit trail** | Every audit, decision and field correction is stored as an append-only event (who, when, previous status, new status, note), shown as a timeline on the invoice |
| **Fix a reading error** | Correct a value the scan misread. It needs the one allowed reason ("OCR/extraction misread — matches original document"), a note and a tick on "I checked this against the original invoice document". All checks re-run; reason, confirmation, reviewer, old → new values and old/new score are recorded |
| **Vendor intelligence** | Spend-per-vendor chart, anomaly flags in one plain line each, and per-vendor profiles (invoice count, spend, average/median, GSTIN history, past issues) and three anomaly rules |
| **GSTIN validation** | Format **and** the mod-36 checksum digit |
| **Batch audit** | Upload many invoices at once and download one consolidated exception report (CSV) |
| **Sample mode** | One click loads 10 labelled, fictional sample invoices through the real workflow, no upload and no API key needed |
| **Evaluation** | A fixed set of invoices with known seeded defects; results are measured when you run it (see below) |
| **Chat** | Ask about stored invoices, or about a single invoice, in plain language |

## Architecture

```
React (Vite + Tailwind)  ──/api──▶  FastAPI  ──▶  service layer  ──▶  LangGraph workflows  ──▶  MongoDB
                                    (thin routes,      (audit, review,      OCR ▸ extract ▸ checks ▸         (invoices,
                                     no business        batch, chat,         score ▸ route                    audit_events,
                                     logic)             report)              review: approve/reject/          batches)
                                                                             request-correction/correct
                                          Tesseract (OCR)   ·   Groq (extraction + chat phrasing only)
```

**Audit workflow (LangGraph):** `ocr → extract (retry loop) → [fallback] → prepare → checks → score → passed | warning | failed`

- `extract` retries when the LLM returns malformed JSON (default 3 attempts, the error is fed back into the prompt). If it still fails, the deterministic rule parser is used and the invoice records `rule_parser_fallback`.
- `prepare` gathers context: validity gate, duplicate lookup, vendor history, per-field evidence.
- `checks` runs the rules; `score` computes the risk score and status; the three routing nodes set the review state.

**Human approval is a workflow state.** A Warning/Failed invoice is stored with `review_status = awaiting_review`. A second LangGraph graph (guard → approve | reject | request_correction | correct) resumes it. Allowed transitions are a small, tested state machine: terminal states (approved, rejected, superseded, auto-passed) accept no further action. The durable record of the state is the invoice document in MongoDB, not an in-memory graph checkpoint, so it survives restarts.

### Review workflow: how it matches a finance team

| Situation | What the reviewer does | What the system enforces |
|---|---|---|
| The scan misread a value | **Fix a reading error** | The only reason is "OCR/extraction misread — matches original document", plus a note and a confirmation that it was checked against the original. All checks re-run. The trail keeps reason, confirmation, reviewer and old → new values |
| The document itself is wrong (e.g. another vendor GSTIN, wrong total) | **Ask vendor to reissue** (note says what to fix) | The invoice becomes *Correction requested*, leaves the queue, stays in history. It is never edited into shape |
| The vendor sends the corrected invoice | Upload it | Same vendor + same invoice number as a correction-requested one: the old invoice becomes *Superseded*, the new one is audited fresh and shows "Reissue of …"; both trails record it. A legitimate reissue is not flagged as a duplicate, and superseded invoices are not counted in vendor spend or the dashboard total |
| The reviewer accepts the findings | **Approve anyway** | A written reason is required for Warning/Failed and is stored (marked as an override). Passed invoices need no review |

A correction cannot silently clear a **Vendor GSTIN changed** finding: the check re-runs against the vendor's GSTIN history (including the vendor name the invoice was first read with, so renaming the vendor does not dodge it). It clears only when the new GSTIN matches that history.


**Audit trail integrity.** Events are append-only at the application level (the repository exposes no update or delete for events), and each event stores a SHA-256 hash chained to the previous event of that invoice. `verify_event_chain` detects any edited event. This is tamper-*evidence*; it is not database-enforced immutability.

## Audit rules

Each issue returned by the API carries `rule`, `severity`, `field` and `message`.

| Rule id | Severity | Fires when |
|---|---|---|
| `MISSING_REQUIRED_FIELD` | high for invoice no, vendor, date, total; medium for customer, GSTIN, classification, document type, amount | A required field is empty |
| `GSTIN_MISSING` | medium | Extraction found no GSTIN |
| `GSTIN_FORMAT_INVALID` | high | GSTIN is not the 15-character GSTIN structure |
| `GSTIN_CHECKSUM_INVALID` | high | Structure is valid but the 15th (check) character does not match the mod-36 checksum |
| `FUTURE_DATE` | high | Invoice date is after today |
| `DUPLICATE_INVOICE` | high | Same invoice number, **or** same vendor + date + amount + total, **or** same vendor + customer + line-item fingerprint |
| `TOTAL_MISMATCH` | high | Total differs from (line items − discount + tax) by more than ₹1.00 |
| `LINE_ITEMS_SUBTOTAL_MISMATCH` | medium | Sum of line items differs from the stated amount by more than ₹1.00 |
| `AMOUNT_NOT_POSITIVE` / `TOTAL_NOT_POSITIVE` | high | Amount / total is zero or negative |
| `POOR_OCR` | medium | Extraction quality rated poor |
| `HIGH_VALUE` | medium | Amount above ₹1,00,000 (manual approval threshold) |
| `INVALID_DOCUMENT` | high, forces **Failed** | No readable text / not an invoice / no vendor / no total |
| `VENDOR_AMOUNT_ANOMALY` | medium | Total is more than 3× the vendor's own median (needs ≥ 3 prior invoices) |
| `VENDOR_FIRST_TIME_HIGH_VALUE` | medium | First invoice from a vendor and total above ₹50,000 |
| `VENDOR_GSTIN_CHANGED` | high | Known vendor presents a GSTIN different from every GSTIN seen before |
| `FOREIGN_CURRENCY` | info | The invoice is not in rupees, so GSTIN/GST checks are skipped. A note only: no score change, not counted as a finding, never blocks Passed |

**Risk score:** starts at 100; −25 per high, −10 per medium, −5 per low issue; floored at 0.
**Status:** 90+ and no issues → Passed; 70–89 → Warning; below 70 → Failed. Critical findings (future date, duplicate, missing invoice no./vendor/date) can never be Passed.

Vendor history only includes that vendor's earlier, non-rejected invoices; a re-check after a correction sees only the history that existed when the invoice was first audited. Invoices flagged as duplicates are not counted as vendor spend.

## Setup

**Prerequisites:** Python 3.12+ (tested on 3.14.2), Node 20.19+ (tested on 24), and, for real OCR, [Tesseract](https://github.com/tesseract-ocr/tesseract) on `PATH`
(Windows: install to `C:\Program Files\Tesseract-OCR`, which is auto-detected; macOS: `brew install tesseract`; Debian/Ubuntu: `sudo apt install tesseract-ocr`).

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then fill in only what you need
uvicorn audit_agent.main:app_factory --factory --port 8000
```

All settings are environment variables you provide yourself (see `.env.example`; no key is ever hard-coded):

| Variable | Purpose | If empty |
|---|---|---|
| `GROQ_API_KEY` | LLM field extraction and chat phrasing | Rule-based parser is used |
| `GROQ_MODEL` | Groq model name (default `openai/gpt-oss-120b`; Groq retires models, so change it if you see `model_not_found` in the logs) | Default |
| `MONGODB_URI` / `MONGODB_DB` | MongoDB connection | **Demo mode**: in-memory store, data lost on restart |
| `JWT_SECRET` | Signs the login session cookie. Generate your own long random value (command in `.env.example`) | A random secret per API process: **everyone is logged out whenever the API restarts** |
| `SESSION_HOURS` | How long a login lasts | 12 |
| `COOKIE_SECURE` | Set `true` when served over HTTPS so the cookie is never sent over plain HTTP | `false` |

### Frontend

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173, proxies /api to :8000
```

### Try it with no keys and no uploads

Start the backend and frontend as above, open <http://localhost:5173>, and click **Load samples**. The samples are fictional, tagged "Sample" everywhere, and exercise every rule. Extraction (OCR/LLM) is skipped for them; the rules, duplicate detection, vendor history and review workflow run for real. Note that if `MONGODB_URI` is set, the samples are written to that database.

`data/invoice.jpg` is the original project's generic template invoice (placeholder company, PST/GST lines, no GSTIN). It is a handy file to upload once Tesseract is installed; expect missing-GSTIN findings. It was not part of the live verification below.

## Deployment (Render, one free web service)

`render.yaml` + `render-build.sh` deploy the backend and the built frontend as **one** service, so the login cookie is same-origin. Exact steps and the environment names to set are in **[DEPLOY.md](DEPLOY.md)**. In short: set `MONGODB_URI` and `GROQ_API_KEY` in the Render dashboard (Render generates `JWT_SECRET`, `COOKIE_SECURE=true` is in the blueprint); the service refuses to start in production if one of `MONGODB_URI`, `GROQ_API_KEY`, `JWT_SECRET`, `COOKIE_SECURE` is missing, and its message names the variable, never the value. `GET /health` is public and returns `{"status","database","ocr"}` with no secrets. Locally nothing changes: Vite on :5173 and the API on :8000.

- **OCR on free Render:** the free Python environment has no Tesseract and cannot install it without Docker. There, text PDFs and the sample data work; photos and scanned PDFs get the message "OCR is unavailable on this deployment ... Upload a PDF that contains selectable text instead." (`/health` shows `"ocr": "no"`).
- **Demo login for reviewers:** there is no built-in account and no default password. The owner creates one on their own computer with `python -m audit_agent.seed_demo` (needs `DEMO_EMAIL`, `DEMO_PASSWORD`, `MONGODB_URI` in the environment; it also loads the sample invoices once) and shares the credentials privately. Reviewers can also simply register their own account on the login page.

## Tests

```bash
cd backend
pip install pytest httpx          # or: pip install -r requirements-dev.txt
python -m pytest -q
```

**312 tests pass** (Python 3.14.2, Windows 11). They cover the audit rules and risk-score boundaries, GSTIN checksum (including every single-character typo of three valid GSTINs), duplicate detection, vendor anomaly rules, the LangGraph workflow (retry, fallback, routing), the review state machine, audit-trail integrity, corrections, batches and CSV reports, and the API. MongoDB is replaced by `mongomock`, and the LLM/OCR by scripted fakes.

The first 57 tests were written against the original code *before* any refactoring and still pass. One of them (`test_well_formed_gstin_is_accepted`) listed the placeholder `29ABCDE1234F1Z5` as valid; it is well-formed but fails the checksum, so the test was updated when checksum validation was added.

There is also an optional browser walkthrough (`cd frontend && npm run e2e`, needs the backend in demo mode and an installed Edge/Chrome). It is not part of the 312.

## Evaluation

`python -m audit_agent.evaluation` (from `backend/`) runs a fixed set of **synthetic** invoices through the real workflow and writes [`backend/eval_results/RESULTS.md`](backend/eval_results/RESULTS.md). It is also available in the UI (Reports page) and at `GET /api/evaluation`. Last run:

| Group | Result |
|---|---|
| Seeded defects (duplicates, total mismatches, invalid GSTIN format/checksum, future dates, missing fields, high value, poor OCR, vendor anomalies) | **24 / 24** detected |
| Defects entered as synthetic OCR text and run through the real rule parser | **5 / 5** detected |
| Adversarial defects the rules are not designed to catch | **0 / 3** detected |
| **All seeded defects** | **29 / 32** |
| Clean invoices (false-positive check) | **10 / 10** passed with zero issues |

"Detected" means the expected rule fired **and** the invoice was not routed to Passed. The three adversarial misses are kept in the totals on purpose: a duplicate whose vendor name is respelled, a wrong-but-internally-consistent GST rate, and a fabricated GSTIN that happens to have a valid checksum (that needs a live GST-registry lookup).

**What this does not show:** these cases were written for this project and measure the deterministic rules, not accuracy on real-world invoices. The OCR engine (Tesseract) and the LLM are not exercised by the evaluation set.

## Screenshots

Captured from the running app in sample mode (all data is synthetic).

| | |
|---|---|
| ![Upload and sample mode](docs/screenshots/upload-and-sample-mode.png) | ![Invoice detail](docs/screenshots/invoice-detail.png) |
| ![Vendor intelligence](docs/screenshots/vendor-intelligence.png) | ![Reports and evaluation](docs/screenshots/reports-and-evaluation.png) |

The theme is Ink + Magenta on a warm cream background (magenta is the brand accent only; Passed, Warning and Failed keep green, amber and red). Light is the default; the sun/moon button in the top bar switches to dark mode and the choice is remembered in the browser. The sidebar collapses to icons. Rule codes (for example `DUPLICATE_INVOICE`) are shown in plain language ("Duplicate invoice") with the code kept in a tooltip, and rupee amounts use Indian digit grouping.

| | |
|---|---|
| ![Dashboard, dark mode](docs/screenshots/dashboard-dark.png) | ![Review queue, dark mode](docs/screenshots/review-queue-dark.png) |
| ![Invoice detail, dark mode](docs/screenshots/invoice-detail-dark.png) | |

Sign-in and sign-up (light and dark), and the phone navigation with the account menu and the invoice detail at 375px:

| | |
|---|---|
| ![Login](docs/screenshots/login.png) | ![Register, dark mode](docs/screenshots/register-dark.png) |

<img src="docs/screenshots/mobile-login.png" alt="Login on mobile" width="180"> <img src="docs/screenshots/mobile-nav-more-dark.png" alt="Mobile More menu with name and Log out, dark" width="180"> <img src="docs/screenshots/mobile-invoice-detail.png" alt="Invoice detail on mobile" width="180"> <img src="docs/screenshots/mobile-invoice-detail-dark.png" alt="Invoice detail on mobile, dark" width="180">

Review actions on the invoice page (each with a one-line explanation), on desktop and on a phone, light and dark:

| | |
|---|---|
| ![Review actions](docs/screenshots/review-actions.png) | ![Review actions, dark mode](docs/screenshots/review-actions-dark.png) |

<img src="docs/screenshots/mobile-review-actions.png" alt="Review actions on mobile, light" width="180"> <img src="docs/screenshots/mobile-review-actions-dark.png" alt="Review actions on mobile, dark" width="180"> <img src="docs/screenshots/mobile-fix-reading-error.png" alt="Fix a reading error form on mobile, light" width="180"> <img src="docs/screenshots/correction-requested.png" alt="Invoice waiting for the vendor's reissue" width="180">

The layout is responsive; on desktop and tablet the navigation is a sticky top bar (the last three items fold into a More menu below 1024px), and on a phone it becomes a bottom bar with a More sheet (light and dark):

<img src="docs/screenshots/mobile-dashboard.png" alt="Dashboard on mobile, light" width="200"> <img src="docs/screenshots/mobile-dashboard-dark.png" alt="Dashboard on mobile, dark" width="200"> <img src="docs/screenshots/mobile-review-queue.png" alt="Review queue on mobile, light" width="200"> <img src="docs/screenshots/mobile-review-queue-dark.png" alt="Review queue on mobile, dark" width="200">

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/invoices/audit` | Upload and audit one invoice |
| GET | `/api/invoices?status=passed\|warning\|failed&review_status=&q=` | List / filter invoices |
| GET | `/api/invoices/{id}` | Detail: findings, fields, extraction evidence, audit-trail events |
| GET | `/api/review-queue` | Warning/Failed invoices awaiting a reviewer (not those waiting for a vendor reissue) |
| POST | `/api/invoices/{id}/review` | `{action: approve\|reject\|request_correction, note}`; the note is the required reason for approving a Warning/Failed invoice, rejecting, or asking the vendor to reissue |
| POST | `/api/invoices/{id}/corrections` | `{updates: {field: value}, note, reason: "extraction_misread", confirmed: true}`: fixes reading errors and re-runs all checks (422 without the reason, the confirmation and a note) |
| GET | `/api/history` | Audit events across all invoices |
| GET | `/api/vendors`, `/api/vendors/{key}`, `/api/vendors/anomalies` | Vendor profiles and anomaly flags |
| POST | `/api/batches` | Upload many invoices; `GET /api/batches/{id}/report.csv` for the exception report |
| GET | `/api/reports/exceptions.csv[?unresolved_only=true]` | Consolidated exception report |
| GET / POST | `/api/samples`, `/api/samples/load` | Sample mode |
| GET | `/api/evaluation` | Run the evaluation set |
| POST | `/api/chat` | Ask about stored invoices or one invoice |
| GET | `/api/rules`, `/api/health` | Rule catalogue, status |

Interactive docs at <http://localhost:8000/docs> while the backend runs.

## Project layout

```
backend/audit_agent/
  api/            thin FastAPI routers (no business logic)
  services/       audit, review, batch, chat, report services
  workflow/       LangGraph graphs (audit + review), pipeline nodes, review state machine
  rules/          audit.py (core rules + scoring), gstin.py, duplicates.py, vendor.py, validity.py
  extraction/     ocr.py, parser.py (rule parser + Groq prompt), llm.py (retry), evidence.py
  evaluation/     fixed evaluation set and runner
  repository.py   the only module that touches MongoDB (hash-chained events)
  seed_demo.py    manual demo-account + sample-data seed (no default password)
  legacy/         original chat and database helpers, kept for the chat feature
backend/tests/    312 tests
frontend/         React + Vite + Tailwind UI
render.yaml, render-build.sh, DEPLOY.md   Render deployment (one free web service)
docs/screenshots/ screenshots used above (light and dark)
```

## Known limitations and honest notes

- **Currencies are detected, not converted.** The currency (₹/INR, $/USD, €/EUR, £/GBP) is read from the document text by pattern counting and defaults to INR when unclear; amounts are shown with their own symbol. Dashboard and vendor totals add up **rupee invoices only**, and other currencies are listed beside them and never added in; there is no exchange-rate conversion. GSTIN and GST checks, the ₹1,00,000 high-value limit and the ₹50,000 first-time-vendor limit apply to INR invoices only. Other checks (arithmetic, dates, duplicates, vendor history in the same currency) still apply. Invoices stored before this field existed count as INR.
- **Accounts are basic and data is shared.** Sign-in is email + password (Argon2id hashes only; passwords are never stored or logged) with a JWT in an httpOnly, SameSite=Lax cookie, and every route except `/api/health` needs it. **All signed-in users see the same invoices, vendors, reports and chat data: there is no per-user or per-team separation.** There are also no roles, password reset, email verification, rate limiting or account lockout, and anyone can register. The audit trail records the signed-in user's name from the server session (client-sent names are ignored). Logging out ends that account's sessions on every device. Without your own `JWT_SECRET`, sessions end when the API restarts.
- **Per-field extraction confidence is not provided.** Neither Tesseract (via `image_to_string`) nor the Groq chat API returns a trustworthy per-field probability, so none is shown. The UI instead shows a *grounding check*: whether each extracted value can be located in the OCR text (found / not found / not extracted / entered by reviewer).
- **Live verification (19 Dec 2026), and its limits.** Run on the development machine with the real services:
  - **Tesseract 5.4 OCR**: read a PNG invoice and an image-only (scanned-style) PDF correctly. A text-layer PDF was read directly.
  - **Groq** (`openai/gpt-oss-120b`): extracted all fields and line items correctly on those documents, first attempt, and answered "Ask the data" questions. The previous default model (`llama-3.3-70b-versatile`) had been retired and returned 404, which silently routed every upload to the rule-based parser; that is fixed and failed attempts are now logged.
  - **Local MongoDB**: persistence was also verified against a real local MongoDB 8.2 server.
  - **MongoDB Atlas**: a test invoice was uploaded through the real pipeline (Groq extraction + rules) to an Atlas cluster, the backend was fully restarted, and the invoice and its audit event were read back from Atlas. The test record was then deleted by its exact ID.
  - The documents were **generated invoices** (valid GSTIN checksums), not real third-party invoices, so this shows the pipeline works end to end, not how it performs on messy real-world scans.
- **The rule-based fallback parser is weaker than the LLM.** On tabular lines where an HSN code precedes the quantity it can read the HSN as the quantity, which produced a false "total mismatch" in testing. The invoice page labels such invoices "Standard reader (AI failed)", so a reviewer can see when the fallback was used.
- **Rule limits.** There is no GST-registry lookup, no HSN/SAC-to-rate validation, and no state-code check on the GSTIN. Vendors are matched on a normalised name, so a respelled vendor will not be linked to earlier history.
- **Dropped with Streamlit:** the natural-language "generate an invoice from a description" feature and the per-invoice PDF/CSV download of the old UI, plus the old command-line entry point. (`parse_natural_language_invoice` still exists in `extraction/parser.py` but nothing calls it.)
- **Not included:** Docker, docker-compose and CI workflows (deliberately deferred).
