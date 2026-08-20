# Recon — Project Status

## Current phase

**Phase 1.0 — Final Validation, Hardening, Documentation, and Release Preparation**

The previous status note describing **Phase 0.6 — Native PDF line reconstruction and generic transaction parsing** is now superseded.

## Completed

- Native PDF inspection with PyMuPDF.
- Page text, word coordinates, text-density measurements, and extraction routing.
- Password-protection detection and timezone-aware metadata handling.
- Native visual line reconstruction using word coordinates.
- Generic transaction-header and row parsing.
- Debit/credit and signed-amount normalization using Decimal financial values.
- Multiline transaction-description merging.
- Scanned PDF and image OCR execution with Tesseract/pytesseract.
- OCR preprocessing with OpenCV/Pillow and coordinate normalization.
- Statement metadata extraction including currency, dates, balances, and masked account numbers.
- Date normalization with statement-period evidence.
- Running-balance validation and statement-level reconciliation.
- Source page/bounding-box provenance, confidence, warnings, and review states.
- Controlled multilingual fallback through Google Gemini.
- Production fallback model aligned to `gemini-3.5-flash-lite`.
- Bounded retry handling for transient fallback-provider failures.
- Provider-neutral fallback architecture.
- Local fallback-to-OCR/source grounding without fabricating geometry.
- Local multilingual OCR/parser tuning before API fallback for Greek, Hebrew, Hindi, Indonesian, Polish, Thai, Turkish, and Vietnamese.
- Broader regional/language datasets and regression work for Arabic, Chinese, French, German, Italian, Japanese, Korean, Pakistan-focused statements, Portuguese, Russian, Spanish, Urdu, and others.
- FastAPI backend with authentication, upload, processing, retry/status, retrieval, history, deletion, and transaction correction endpoints.
- SQLite persistence for the current local-development stage.
- Next.js/React frontend with authentication, upload workflow, statement workspace, statement history, processing analytics, review/correction, and CSV/JSON export.
- Formal benchmark/evaluation framework with frozen historical reports.
- Current post-improvement regression benchmark with every aggregate metric above 70%.
- 50-language multilingual synthetic stress benchmark completed.

## Latest verification

### Targeted regression suite

```cmd
python -m pytest backend\tests\test_evaluation_regressions.py -q
```

Latest confirmed result:

```text
6 passed
```

A full backend-suite rerun is still required after the latest provider/grounding changes.

### Current validation regression benchmark

```cmd
venv\Scripts\python.exe evaluation\run_benchmark.py --split validation
```

Current aggregate micro results:

| Metric | Result |
|---|---:|
| Transaction precision | 97.62% |
| Transaction recall | 97.62% |
| Transaction F1 | **97.62%** |
| Field accuracy | **89.20%** |
| Metadata accuracy | **77.08%** |
| Routing accuracy | **100.00%** |
| Reconciliation | **94.44%** |

All current aggregate metrics exceed the 70% project threshold.

### Multilingual stress benchmark

| Metric | Result |
|---|---:|
| PDFs | 50 |
| Successful | 46 / 50 (92.00%) |
| Total transactions | 1,379 |
| Overall grounding | 70.05% |
| Reconciled successful documents | 43 / 46 (93.48%) |
| Average per successful file | 23.18 s |

## Current limitations

- Four multilingual stress files (Italian, English, Spanish, Portuguese) fail with the same multi-amount parsing error family.
- `val_06_sheffield_branch` remains below 70% on transaction F1, metadata, and reconciliation at document level.
- Grounding quality varies by language/script.
- The fallback review policy is still conservative on some multilingual results (for example rows can remain review-required despite strong extraction/reconciliation evidence).
- Independent real-world multilingual held-out validation remains limited compared with synthetic stress coverage.
- A fresh unseen final test set is still needed for a new unbiased generalization claim.
- Production database/object storage, tenant isolation, monitoring, retention, deployment, and operational hardening remain future work.

## Next phase / release checklist

1. Fix the shared multi-amount parsing failure and rerun only the four affected files first.
2. Improve the Sheffield Branch residual case using generalized logic, not document-specific hard-coding.
3. Run the complete backend test suite.
4. Create and freeze a fresh unseen final test set if a new generalization score is required.
5. Verify no `.env`, database, private statements, or API keys are staged.
6. Finalize PRD, project documentation, README, evaluation report, and project status.
7. Review `git status`, commit the release documentation/code changes, and push to GitHub.
