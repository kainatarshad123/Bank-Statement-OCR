# Recon — Evaluation Report

## 1. Evaluation policy

Recon separates **development**, **historical frozen held-out**, **post-improvement regression**, and **synthetic multilingual stress** results.

The original held-out benchmark is retained as the historical unseen baseline. After the team inspected those validation documents and made remediation changes, rerunning the same six documents became a **regression evaluation** rather than a new unseen held-out measurement.

This distinction prevents misleading claims while still documenting genuine engineering improvement.

## 2. Historical frozen held-out baseline

Source: `evaluation/reports/validation_benchmark_FINAL_FROZEN.json`

| Metric | Frozen result |
|---|---:|
| Validation documents | 6 |
| Documents scored | 6 |
| Failed / missing | 0 |
| Expected transactions | 42 |
| Predicted transactions | 46 |
| True positives | 41 |
| False positives | 5 |
| False negatives | 1 |
| Transaction precision | 89.13% |
| Transaction recall | 97.62% |
| Transaction F1 | **93.18%** |
| Transaction field accuracy | **89.20%** |
| Metadata accuracy | **31.25%** |
| Routing accuracy | **16.67%** |
| Reconciliation evaluation score | **30.56%** |

This remains the preserved historical generalization snapshot.

## 3. Current post-improvement regression evaluation

Command:

```cmd
venv\Scripts\python.exe evaluation\run_benchmark.py --split validation
```

Current production code was executed from scratch on the same six documents.

### Aggregate micro metrics

| Metric | Current | Frozen baseline | Change |
|---|---:|---:|---:|
| Transaction precision | **97.62%** | 89.13% | +8.49 pp |
| Transaction recall | **97.62%** | 97.62% | 0.00 pp |
| Transaction F1 | **97.62%** | 93.18% | +4.44 pp |
| Field accuracy | **89.20%** | 89.20% | 0.00 pp |
| Metadata accuracy | **77.08%** | 31.25% | +45.83 pp |
| Routing accuracy | **100.00%** | 16.67% | +83.33 pp |
| Reconciliation | **94.44%** | 30.56% | +63.88 pp |

### Aggregate macro metrics

| Metric | Result |
|---|---:|
| Transaction F1 | 94.44% |
| Field accuracy | 85.53% |
| Metadata accuracy | 77.08% |
| Routing accuracy | 100.00% |
| Reconciliation | 94.44% |

**All aggregate current-regression metrics exceed the 70% project threshold.**

### Per-document result

| Document | Transaction F1 | Field accuracy | Metadata | Routing | Reconciliation |
|---|---:|---:|---:|---:|---:|
| val_01_greenwich | 100.00% | 100.00% | 75.00% | 100.00% | 100.00% |
| val_02_sussex | 100.00% | 98.90% | 100.00% | 100.00% | 100.00% |
| val_03_goldsmiths | 100.00% | 85.71% | 75.00% | 100.00% | 100.00% |
| val_04_exeter | 100.00% | 71.43% | 75.00% | 100.00% | 100.00% |
| val_05_sheffield_post | 100.00% | 85.71% | 75.00% | 100.00% | 100.00% |
| val_06_sheffield_branch | 66.67% | 71.43% | 62.50% | 100.00% | 66.67% |

`val_06_sheffield_branch` is the main residual case and should remain visible in the error analysis.

## 4. 50-language multilingual stress benchmark

Model: `gemini-3.5-flash-lite`

Command:

```cmd
venv\Scripts\python.exe benchmark_multilingual_flash_lite.py
```

### Final summary

| Metric | Result |
|---|---:|
| Statement PDFs found | 50 |
| Successful | **46 / 50 (92.00%)** |
| Failed | 4 / 50 (8.00%) |
| Total wall time | 1094.13 s (18.24 min) |
| Average per successful file | 23.18 s |
| Total transactions | 1,379 |
| Total grounded | 966 |
| Total ungrounded | 354 |
| Script-reported overall grounding | **70.05%** |
| Reconciled successful documents | **43 / 46 (93.48%)** |

### Important failure families

Four files failed with the same financial-amount parsing failure:

- `08_Italian_statement.pdf`
- `31_English_statement.pdf`
- `34_Spanish_statement.pdf`
- `38_Portuguese_statement.pdf`

Representative error:

```text
ValueError: Invalid financial amount: '10,000.00 3,328.35 8,760.00 15,431.65'
```

This suggests one shared parser bug rather than four unrelated language failures.

Other notable robustness cases:

- Malagasy: 30 transactions, 0 grounded, not reconciled.
- French: 29 transactions, not reconciled.
- German: 30 transactions, not reconciled.

The multilingual corpus is a **synthetic stress test** and is intentionally separate from the historical held-out generalization score.

## 5. Local multilingual work before external fallback

Before the Gemini fallback was introduced, Recon already had local OCR/parser development and tuning for scanned sets including Greek, Hebrew, Hindi, Indonesian, Polish, Thai, Turkish, and Vietnamese.

This should be described as **local OCR/parser training/tuning**, not as training a foundation model from scratch.

## 6. Controlled external fallback

- Provider: Google Gemini through a provider-neutral interface.
- Current model: `gemini-3.5-flash-lite`.
- Credential: `GEMINI_API_KEY` from environment configuration.
- The actual API key must never be committed, logged, included in screenshots, or written into documentation.
- Transient rate-limit, timeout, and supported 5xx provider failures are retryable with bounded application-level retries.
- Recon remains authoritative for normalization, financial validation, reconciliation, grounding, review, and final status.

## 7. Next evaluation work

1. Fix the shared multi-amount parsing bug and rerun the four failed stress files.
2. Address the Sheffield Branch residual case with generalized rules.
3. Rerun the full backend suite.
4. Build a fresh unseen final set for a new unbiased generalization claim.
5. Preserve all historical/frozen artifacts rather than overwriting them.
