# Recon — Bank Statement OCR

Recon is a **local-first, privacy-focused bank-statement extraction, OCR, verification, reconciliation, review, correction, and export platform**.

It processes native PDFs, scanned PDFs, images, unfamiliar layouts, multiple currencies, and multilingual statements while preserving uncertainty and source provenance for human review.

## Current project phase

**Phase 1.0 — Final Validation, Hardening, Documentation, and Release Preparation**

The earlier Phase 0.6 native-PDF/parser status is superseded. OCR execution, metadata extraction, reconciliation, multilingual fallback, backend APIs, persistence, review/correction UI, analytics, exports, and formal evaluation are now implemented or substantially implemented.

## Core workflow

```text
Upload statement
      ↓
Inspect and route
      ↓
Native extraction or local OCR
      ↓
Controlled multilingual fallback when required
      ↓
Parse transactions + metadata
      ↓
Normalize financial fields
      ↓
Validate + reconcile
      ↓
Ground to source evidence
      ↓
Review / correct
      ↓
CSV / JSON export
```

Recon is **deterministic-first**. External AI is an escalation path rather than the financial authority.

## Technology stack

### Backend

- Python
- FastAPI
- Pydantic
- PyMuPDF
- Tesseract / pytesseract
- OpenCV
- Pillow
- SQLite for the current local-development stage
- Google `google-genai` SDK for controlled fallback

### Frontend

- Next.js
- React
- TypeScript
- PDF/image preview and review workspace

## Implemented capabilities

- Native PDF inspection, text extraction, word coordinates, and page geometry
- Native visual-line reconstruction
- Generic transaction parsing
- Scanned PDF and image OCR
- OCR confidence and coordinate normalization
- Metadata extraction and account-number masking
- Transaction/date/amount normalization
- Running-balance validation and statement reconciliation
- Source evidence and bounding boxes when truthful
- Review-required states and warnings
- Persistent edit/add/delete correction workflow
- Statement history and reopening
- Processing analytics
- Authentication UI and backend auth endpoints
- CSV and JSON export
- Controlled multilingual Gemini fallback
- Bounded retries for transient provider failures
- Formal evaluation and benchmark reports

## Multilingual strategy

### Local multilingual work before API fallback

Before the external API fallback was introduced, Recon already had **local language-specific OCR/parser development and tuning** for scanned sets including:

- Greek (`el`)
- Hebrew (`he`)
- Hindi (`hi`)
- Indonesian (`id`)
- Polish (`pl`)
- Thai (`th`)
- Turkish (`tr`)
- Vietnamese (`vi`)

This should be described as local OCR/parser training/tuning, **not** as training a foundation model from scratch.

Broader language/regional data and regression folders also cover Arabic, Simplified Chinese, Traditional Chinese, French, German, Italian, Japanese, Korean, Pakistan-focused samples, Portuguese, Russian, Spanish, and Urdu.

### Controlled Gemini fallback

- Provider: Google Gemini behind a provider-neutral interface
- Current model: `gemini-3.5-flash-lite`
- Credential: `GEMINI_API_KEY` loaded from environment configuration such as a local `.env`
- **Never commit, print, document, or screenshot the actual API key**
- Bounded retries are used for transient rate limits, timeouts, and supported 5xx failures

Gemini performs extraction/document understanding only. Recon remains authoritative for normalization, debit/credit interpretation, financial validation, reconciliation, grounding, review status, and final processing status.

## Current evaluation results

Recon keeps the original frozen benchmark as a historical baseline and reports the current post-improvement rerun separately.

### Original frozen held-out baseline

| Metric | Result |
|---|---:|
| Validation documents | 6 |
| Expected transactions | 42 |
| Predicted transactions | 46 |
| Transaction precision | 89.13% |
| Transaction recall | 97.62% |
| Transaction F1 | 93.18% |
| Transaction field accuracy | 89.20% |
| Metadata accuracy | 31.25% |
| Routing accuracy | 16.67% |
| Reconciliation evaluation score | 30.56% |

### Current post-improvement regression evaluation

Current production code was rerun from scratch on the same six documents:

| Metric | Current result | Change vs. frozen baseline |
|---|---:|---:|
| Transaction precision | **97.62%** | +8.49 pp |
| Transaction recall | **97.62%** | 0.00 pp |
| Transaction F1 | **97.62%** | +4.44 pp |
| Field accuracy | **89.20%** | 0.00 pp |
| Metadata accuracy | **77.08%** | +45.83 pp |
| Routing accuracy | **100.00%** | +83.33 pp |
| Reconciliation | **94.44%** | +63.88 pp |

**Every aggregate current-regression metric is above the 70% project threshold.**

Because these six documents were inspected during remediation, the current rerun is a **post-improvement regression evaluation**, not a new unseen held-out generalization score.

### 50-language multilingual stress benchmark

Model: `gemini-3.5-flash-lite`

| Metric | Result |
|---|---:|
| Statement PDFs | 50 |
| Successful | **46 / 50 (92.00%)** |
| Failed | 4 / 50 (8.00%) |
| Total wall time | 1094.13 s (18.24 min) |
| Average per successful file | 23.18 s |
| Total transactions | 1,379 |
| Grounded transactions | 966 |
| Ungrounded transactions | 354 |
| Script-reported overall grounding | **70.05%** |
| Reconciled successful documents | **43 / 46 (93.48%)** |

The four hard failures — Italian, English, Spanish, and Portuguese — currently share the same multi-amount parsing error family. The multilingual corpus is synthetic stress evidence and is not merged into the original held-out score.

## Test status

Latest targeted regression test after the multilingual provider/grounding changes:

```text
6 passed
```

Run:

```cmd
python -m pytest backend\tests\test_evaluation_regressions.py -q
```

A **full backend-suite rerun is still required before a release tag**.

## Development URLs

Backend:

```text
http://127.0.0.1:8000
```

Swagger:

```text
http://127.0.0.1:8000/docs
```

Frontend:

```text
http://localhost:3000
```

Start backend:

```cmd
cd /d D:\Bank-Statement-OCR
venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Start frontend:

```cmd
cd /d D:\Bank-Statement-OCR\frontend
npm run dev
```

Run current validation regression benchmark:

```cmd
cd /d D:\Bank-Statement-OCR
venv\Scripts\python.exe evaluation\run_benchmark.py --split validation
```

Run multilingual stress benchmark:

```cmd
venv\Scripts\python.exe benchmark_multilingual_flash_lite.py
```

## Documentation

- `docs/Recon_Bank_Statement_OCR_Project_Documentation_v1.1.docx` — full project documentation with table of contents and screenshots
- `docs/Recon_Bank_Statement_OCR_PRD_v1.3.docx` — product requirements document (**no screenshots**)
- `docs/evaluation/final-evaluation.md` — evaluation methodology and results
- `PROJECT_STATUS.md` — current implementation status and next work

## Privacy and repository policy

Recon is designed to process real bank statements, but sensitive customer/personal financial documents should **not** be committed to Git.

Keep out of version control:

```text
.env
*.db
uploads/
temp/
private_statements/
real_test_data/
```

Do not commit the Gemini API key or any other secret.

## Known remaining work

- Fix the shared multi-amount parsing failure affecting four multilingual stress files
- Improve the residual `val_06_sheffield_branch` case without hard-coding the benchmark document
- Improve multilingual grounding coverage on weaker scripts
- Calibrate fallback review policy
- Run the full backend suite after final changes
- Build a fresh unseen final test set for a new unbiased generalization score
- Expand independent real-world multilingual validation
- Production database/object storage, isolation, monitoring, and deployment hardening

## License

A license has not yet been specified. Select an appropriate license and verify redistribution rights for bundled datasets/assets before public or commercial distribution.

---

**Recon — Bank Statement OCR**
