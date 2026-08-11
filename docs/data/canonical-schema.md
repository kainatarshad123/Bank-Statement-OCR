# StatementFlow AI — Canonical Data Schema

## 1. Purpose

The canonical schema defines the standard internal format used by every StatementFlow AI extraction method.

All native PDF extractors, OCR engines, bank-specific parsers, generic parsers, validation services, correction workflows, database records, frontend components, and export generators must normalize their results into this schema.

The schema must preserve both the normalized value and the evidence showing where that value came from.

---

## 2. Core Design Rules

1. Financial values must use decimal arithmetic.
2. Floating-point values must not be used for stored financial amounts.
3. Original extracted values must be preserved.
4. Normalized values must be stored separately from raw values.
5. Every extracted field should retain its page number and bounding box when available.
6. Every extracted field should include its extraction method.
7. Every field should include a confidence result.
8. Uncertain values must be marked for review.
9. Parser IDs and parser versions must be preserved.
10. Manual corrections must not overwrite the original extracted evidence.
11. Missing values must be represented as `null`.
12. Dates must use ISO 8601 format.
13. Currencies should use ISO 4217 codes.
14. Every transaction must remain traceable to its source document.
15. Financial validation results must be stored separately from extraction results.

---

## 3. Document Schema

A document represents one uploaded bank statement file.

```json
{
  "document_id": "doc_01JXYZ...",
  "tenant_id": "tenant_01JXYZ...",
  "original_filename": "statement-january-2026.pdf",
  "file_type": "application/pdf",
  "file_size_bytes": 485920,
  "file_hash_sha256": "sha256-value",
  "page_count": 5,
  "document_type": "bank_statement",
  "document_status": "processed",
  "is_password_protected": false,
  "processing_started_at": "2026-07-25T10:00:00Z",
  "processing_completed_at": "2026-07-25T10:00:14Z"
}
```

### Required document fields

| Field                   | Type     | Required | Description                              |
| ----------------------- | -------- | -------: | ---------------------------------------- |
| document_id             | string   |      Yes | Unique internal document identifier      |
| tenant_id               | string   |      Yes | Owner tenant identifier                  |
| original_filename       | string   |      Yes | Original uploaded filename               |
| file_type               | string   |      Yes | Verified MIME type                       |
| file_size_bytes         | integer  |      Yes | File size in bytes                       |
| file_hash_sha256        | string   |      Yes | File fingerprint for duplicate detection |
| page_count              | integer  |      Yes | Total document pages                     |
| document_type           | string   |      Yes | Classified document type                 |
| document_status         | string   |      Yes | Current processing state                 |
| is_password_protected   | boolean  |      Yes | Whether the source PDF was encrypted     |
| processing_started_at   | datetime |       No | Processing start time                    |
| processing_completed_at | datetime |       No | Processing completion time               |

---

## 4. Statement Schema

A statement contains account-level and statement-period information extracted from the document.

```json
{
  "statement_id": "stmt_01JXYZ...",
  "document_id": "doc_01JXYZ...",
  "bank_id": "example_bank_pk",
  "bank_name": "Example Bank",
  "country_code": "PK",
  "languages": ["en", "ur"],
  "currency": "PKR",
  "account_id": "acct_01JXYZ...",
  "masked_account_number": "********1234",
  "account_holder_name": null,
  "account_type": "current",
  "statement_start_date": "2026-01-01",
  "statement_end_date": "2026-01-31",
  "opening_balance": "125000.00",
  "closing_balance": "143500.00",
  "layout_id": "example_bank_current_v1",
  "parser_id": "example_bank_current_parser",
  "parser_version": "1.0.0",
  "review_status": "pending"
}
```

### Required statement fields

| Field                 | Type            | Required | Description                        |
| --------------------- | --------------- | -------: | ---------------------------------- |
| statement_id          | string          |      Yes | Unique statement identifier        |
| document_id           | string          |      Yes | Parent document identifier         |
| bank_id               | string or null  |       No | Normalized bank identifier         |
| bank_name             | string or null  |       No | Detected bank name                 |
| country_code          | string or null  |       No | ISO country code                   |
| languages             | array           |      Yes | Detected statement languages       |
| currency              | string or null  |       No | ISO 4217 currency code             |
| account_id            | string          |      Yes | Internal account identifier        |
| masked_account_number | string or null  |       No | Masked account number              |
| account_holder_name   | string or null  |       No | Account holder name when permitted |
| account_type          | string or null  |       No | Current, savings, card, or other   |
| statement_start_date  | date or null    |       No | Statement period start             |
| statement_end_date    | date or null    |       No | Statement period end               |
| opening_balance       | decimal or null |       No | Printed opening balance            |
| closing_balance       | decimal or null |       No | Printed closing balance            |
| layout_id             | string or null  |       No | Detected statement layout          |
| parser_id             | string          |      Yes | Parser used for extraction         |
| parser_version        | string          |      Yes | Version of parser used             |
| review_status         | string          |      Yes | Current review state               |

---

## 5. Canonical Transaction Schema

Every extracted transaction must be normalized into the following structure.

```json
{
  "transaction_id": "txn_01JXYZ...",
  "document_id": "doc_01JXYZ...",
  "statement_id": "stmt_01JXYZ...",
  "account_id": "acct_01JXYZ...",
  "sequence_number": 1,

  "transaction_date": "2026-01-03",
  "posting_date": null,
  "value_date": null,

  "raw_description": "ATM WDL LAHORE PK",
  "cleaned_description": "ATM withdrawal Lahore",

  "raw_debit": "5,000.00",
  "raw_credit": null,
  "raw_amount": null,
  "raw_balance": "120,000.00",

  "debit": "5000.00",
  "credit": null,
  "signed_amount": "-5000.00",
  "running_balance": "120000.00",

  "currency": "PKR",

  "page_number": 1,
  "source_bounding_box": {
    "x0": 72.10,
    "y0": 310.50,
    "x1": 530.80,
    "y1": 329.20,
    "page_width": 595.00,
    "page_height": 842.00,
    "coordinate_origin": "top_left"
  },

  "field_sources": {},
  "extraction_method": "native_text",
  "parser_id": "example_bank_current_parser",
  "parser_version": "1.0.0",

  "field_confidence": {},
  "row_confidence": 0.97,

  "reconciliation_status": "reconciled",
  "duplicate_status": "not_duplicate",
  "review_status": "approved",
  "correction_status": "not_corrected",

  "created_at": "2026-07-25T10:00:10Z",
  "updated_at": "2026-07-25T10:00:10Z"
}
```

---

## 6. Transaction Field Definitions

| Field                 | Type            | Required | Description                                 |
| --------------------- | --------------- | -------: | ------------------------------------------- |
| transaction_id        | string          |      Yes | Unique transaction identifier               |
| document_id           | string          |      Yes | Parent document identifier                  |
| statement_id          | string          |      Yes | Parent statement identifier                 |
| account_id            | string          |      Yes | Related account identifier                  |
| sequence_number       | integer         |      Yes | Transaction order in statement              |
| transaction_date      | date or null    |       No | Main transaction date                       |
| posting_date          | date or null    |       No | Posting date when available                 |
| value_date            | date or null    |       No | Value date when available                   |
| raw_description       | string          |      Yes | Exact extracted description                 |
| cleaned_description   | string          |      Yes | Normalized description                      |
| raw_debit             | string or null  |       No | Original debit text                         |
| raw_credit            | string or null  |       No | Original credit text                        |
| raw_amount            | string or null  |       No | Original signed or combined amount          |
| raw_balance           | string or null  |       No | Original balance text                       |
| debit                 | decimal or null |       No | Normalized positive debit value             |
| credit                | decimal or null |       No | Normalized positive credit value            |
| signed_amount         | decimal or null |       No | Credit positive and debit negative          |
| running_balance       | decimal or null |       No | Balance after transaction                   |
| currency              | string or null  |       No | ISO 4217 currency code                      |
| page_number           | integer         |      Yes | Source page number                          |
| source_bounding_box   | object or null  |       No | Bounding box for the source transaction row |
| field_sources         | object          |      Yes | Evidence for individual fields              |
| extraction_method     | string          |      Yes | Main extraction method                      |
| parser_id             | string          |      Yes | Parser identifier                           |
| parser_version        | string          |      Yes | Parser version                              |
| field_confidence      | object          |      Yes | Confidence for individual fields            |
| row_confidence        | decimal         |      Yes | Overall transaction confidence              |
| reconciliation_status | string          |      Yes | Financial validation result                 |
| duplicate_status      | string          |      Yes | Duplicate detection result                  |
| review_status         | string          |      Yes | Manual review state                         |
| correction_status     | string          |      Yes | Correction state                            |
| created_at            | datetime        |      Yes | Record creation time                        |
| updated_at            | datetime        |      Yes | Last update time                            |

---

## 7. Financial Amount Rules

### Debit

The `debit` field must contain a positive decimal value.

Correct:

```json
{
  "debit": "5000.00"
}
```

Incorrect:

```json
{
  "debit": "-5000.00"
}
```

### Credit

The `credit` field must contain a positive decimal value.

```json
{
  "credit": "15000.00"
}
```

### Signed amount

StatementFlow AI will use the following internal convention:

```text
Credit = positive signed amount
Debit = negative signed amount
```

Debit example:

```json
{
  "debit": "5000.00",
  "credit": null,
  "signed_amount": "-5000.00"
}
```

Credit example:

```json
{
  "debit": null,
  "credit": "15000.00",
  "signed_amount": "15000.00"
}
```

This internal convention may be transformed during export when the target format requires another sign convention.

### Decimal precision

Financial values must be represented as decimal strings in APIs and JSON.

Correct:

```json
{
  "signed_amount": "-5000.00"
}
```

Avoid binary floating-point values such as:

```json
{
  "signed_amount": -5000.0
}
```

Currencies that use three decimal places must preserve their required precision.

---

## 8. Field Source Schema

Each important field may preserve its own source evidence.

```json
{
  "transaction_date": {
    "raw_value": "03 JAN 26",
    "page_number": 1,
    "bounding_box": {
      "x0": 74.1,
      "y0": 310.5,
      "x1": 126.8,
      "y1": 329.2
    },
    "extraction_method": "native_text"
  },
  "debit": {
    "raw_value": "5,000.00",
    "page_number": 1,
    "bounding_box": {
      "x0": 374.1,
      "y0": 310.5,
      "x1": 430.8,
      "y1": 329.2
    },
    "extraction_method": "native_text"
  }
}
```

A row-level bounding box may cover the complete transaction row.

Field-level bounding boxes identify individual cells such as:

* Date
* Description
* Debit
* Credit
* Amount
* Running balance

---

## 9. Extraction Method Values

Recommended values:

* `native_text`
* `native_text_coordinates`
* `ocr_full_page`
* `ocr_region`
* `bank_specific_parser`
* `generic_parser`
* `local_model_fallback`
* `external_provider_fallback`
* `manual_entry`
* `manual_correction`
* `mixed`

The extraction method must describe how the value was produced.

A parser name alone is not enough. The system must also preserve whether the source was native text, OCR, or another method.

---

## 10. Confidence Schema

Each extracted field should contain a structured confidence result.

```json
{
  "transaction_date": {
    "score": 0.99,
    "level": "high",
    "method": "native_text",
    "requires_review": false,
    "evidence": [
      "valid_date_pattern",
      "within_statement_period"
    ]
  },
  "debit": {
    "score": 0.74,
    "level": "medium",
    "method": "generic_column_inference",
    "requires_review": true,
    "evidence": [
      "numeric_column_match",
      "balance_delta_match"
    ]
  }
}
```

### Confidence levels

| Level  | Score range | Meaning                                   |
| ------ | ----------: | ----------------------------------------- |
| High   |   0.90–1.00 | Strong extraction and validation evidence |
| Medium |   0.70–0.89 | Plausible but may require review          |
| Low    |   0.00–0.69 | Manual review required                    |

These thresholds are provisional.

They must later be calibrated using the frozen evaluation dataset.

A confidence score must not be presented as a probability of correctness unless calibration testing supports that interpretation.

---

## 11. Review Status Values

Recommended review values:

* `not_reviewed`
* `review_required`
* `in_review`
* `approved`
* `corrected`
* `rejected`
* `manually_approved`

A transaction must not be considered approved merely because extraction completed successfully.

### Suggested meaning

| Status            | Meaning                                                     |
| ----------------- | ----------------------------------------------------------- |
| not_reviewed      | No user has reviewed the transaction                        |
| review_required   | One or more fields require manual review                    |
| in_review         | A user is actively reviewing the transaction                |
| approved          | Transaction was approved without correction                 |
| corrected         | One or more fields were corrected                           |
| rejected          | Transaction was rejected as invalid or non-transaction data |
| manually_approved | User approved the transaction despite a validation warning  |

---

## 12. Correction Schema

Manual corrections must preserve the original extracted value.

```json
{
  "correction_id": "corr_01JXYZ...",
  "transaction_id": "txn_01JXYZ...",
  "field_name": "debit",
  "original_value": "500.00",
  "corrected_value": "5000.00",
  "correction_reason": "OCR missed final zero",
  "corrected_by": "user_01JXYZ...",
  "parser_id": "example_bank_current_parser",
  "parser_version": "1.0.0",
  "approved_for_regression": true,
  "created_at": "2026-07-25T11:20:00Z"
}
```

Corrections must preserve:

* Original extracted value
* Corrected value
* Corrected field
* User who made the correction
* Correction reason
* Correction time
* Parser ID
* Parser version
* Whether the correction was approved as a regression case

A correction must never silently replace the original extraction evidence.

---

## 13. Reconciliation Status Values

Recommended values:

* `not_available`
* `pending`
* `reconciled`
* `reconciled_with_tolerance`
* `failed`
* `blocked`
* `manually_approved`

### Suggested meaning

| Status                    | Meaning                                              |
| ------------------------- | ---------------------------------------------------- |
| not_available             | Statement does not provide enough balance data       |
| pending                   | Reconciliation has not completed                     |
| reconciled                | Calculated balances match exactly                    |
| reconciled_with_tolerance | Balances match within an approved tolerance          |
| failed                    | Balance validation failed                            |
| blocked                   | Export is blocked because of a serious inconsistency |
| manually_approved         | User approved the result despite the warning         |

A manual approval must preserve:

* User ID
* Approval reason
* Timestamp
* Original failed validation result

---

## 14. Duplicate Status Values

Recommended values:

* `not_checked`
* `not_duplicate`
* `possible_duplicate`
* `confirmed_duplicate`
* `confirmed_not_duplicate`

Possible duplicates must not be deleted automatically.

Duplicate detection may use:

* File hash
* Transaction date
* Amount
* Description
* Account ID
* Running balance
* Source page
* Overlapping statement periods

---

## 15. Bounding Box Standard

StatementFlow AI will use:

* Page numbering beginning at `1`
* Coordinates measured in PDF page points when available
* Top-left coordinate origin for normalized API responses
* Bounding boxes represented using `x0`, `y0`, `x1`, and `y1`
* Original page width and height stored with every box

Example:

```json
{
  "x0": 72.10,
  "y0": 310.50,
  "x1": 530.80,
  "y1": 329.20,
  "page_width": 595.00,
  "page_height": 842.00,
  "coordinate_origin": "top_left"
}
```

The frontend must scale these coordinates according to the displayed PDF page size.

The original source coordinates should not be overwritten by frontend display coordinates.

---

## 16. Missing Values

Missing values must use `null`.

Correct:

```json
{
  "credit": null
}
```

Avoid:

```json
{
  "credit": ""
}
```

Avoid:

```json
{
  "credit": "N/A"
}
```

Avoid:

```json
{
  "credit": 0
}
```

A missing value and a financial value of zero are not the same.

The raw source field may preserve empty text separately when required.

---

## 17. Date Format

Normalized API dates must use ISO 8601 format:

```text
YYYY-MM-DD
```

Example:

```json
{
  "transaction_date": "2026-01-03"
}
```

The original printed date must remain available in the field-source evidence.

Examples of raw dates that may normalize into ISO format:

* `03 JAN 26`
* `03/01/2026`
* `01/03/2026`
* `3-Jan-2026`

Ambiguous dates must be flagged for review instead of silently guessed.

---

## 18. Currency Format

Normalized currencies should use ISO 4217 codes where possible.

Examples:

* `PKR`
* `USD`
* `AED`
* `SAR`
* `GBP`
* `EUR`

Unknown currency must be represented as `null` and flagged for review.

The system must not silently infer a currency when the available evidence is weak.

---

## 19. Parser Identification

Every extraction result must preserve:

```json
{
  "parser_id": "example_bank_current_parser",
  "parser_version": "1.0.0"
}
```

The parser ID identifies the parser family.

The parser version identifies the exact parser rules used to produce the result.

Parser versions should use semantic versioning where practical:

```text
MAJOR.MINOR.PATCH
```

Example:

```text
1.2.3
```

### Versioning guidance

* Increase `PATCH` for bug fixes that do not change the schema.
* Increase `MINOR` for new compatible parsing behavior.
* Increase `MAJOR` for incompatible parser behavior or schema changes.

---

## 20. Transaction Sequence Rules

The `sequence_number` field preserves the printed transaction order.

Rules:

1. Number transactions beginning at `1`.
2. Continue numbering across statement pages.
3. Do not restart numbering on each page.
4. Preserve printed order even if the statement lists newest transactions first.
5. Do not reorder transactions during extraction.
6. Any chronological sorting should occur only in a separate view or export transformation.

---

## 21. Raw and Cleaned Description Rules

### Raw description

`raw_description` must preserve the original extracted description as closely as possible.

Example:

```text
ATM WDL LAHORE PK 03JAN
```

### Cleaned description

`cleaned_description` may normalize:

* Repeated spaces
* Line breaks
* OCR punctuation errors
* Known abbreviations
* Letter casing
* Broken multiline text

Example:

```text
ATM withdrawal Lahore
```

The cleaned description must not invent merchant names, categories, locations, or transaction meanings without evidence.

---

## 22. Account Information Rules

Account information should be masked by default.

Example:

```text
********1234
```

Full account numbers must not appear in logs.

The system must document whether full account numbers are:

* Never stored
* Encrypted and stored
* Temporarily used during processing
* Included only in approved exports

An internal `account_id` should be used as the primary account reference.

---

## 23. Statement Period Rules

Statement period fields:

```json
{
  "statement_start_date": "2026-01-01",
  "statement_end_date": "2026-01-31"
}
```

Rules:

1. Dates must use ISO format.
2. The start date must not be later than the end date.
3. Transaction dates outside the statement period must be flagged.
4. Year rollover must be handled explicitly.
5. Missing statement-period fields must remain `null`.
6. The system must not infer a statement period without preserving the inference method and confidence.

---

## 24. Validation Result Schema

A validation result records a financial or structural check.

```json
{
  "validation_id": "val_01JXYZ...",
  "document_id": "doc_01JXYZ...",
  "transaction_id": "txn_01JXYZ...",
  "validation_type": "running_balance",
  "status": "failed",
  "severity": "high",
  "expected_value": "120000.00",
  "actual_value": "125000.00",
  "difference": "5000.00",
  "message": "Running balance does not match the transaction amount.",
  "blocks_export": true,
  "created_at": "2026-07-25T10:00:12Z"
}
```

Recommended validation types:

* `date_format`
* `statement_period`
* `debit_credit_consistency`
* `signed_amount_consistency`
* `running_balance`
* `opening_closing_balance`
* `currency_consistency`
* `duplicate_transaction`
* `missing_required_field`
* `transaction_order`
* `page_continuation`

---

## 25. Document Status Values

Recommended values:

* `uploaded`
* `validating`
* `awaiting_password`
* `queued`
* `processing`
* `review_required`
* `processed`
* `failed`
* `deletion_scheduled`
* `deleted`

A failed document should preserve a safe error code without logging private statement content.

---

## 26. Export Readiness

A document should include an export-readiness result.

```json
{
  "is_export_ready": false,
  "blocking_issue_count": 2,
  "warning_count": 5,
  "unreviewed_transaction_count": 3,
  "reconciliation_status": "failed"
}
```

A document must not be marked export-ready when:

* Required fields are missing
* Serious reconciliation errors remain unresolved
* High-risk fields remain unreviewed
* A parser failure produced incomplete results
* Duplicate warnings require user confirmation
* The document belongs to an unsupported layout and extraction confidence is too low

---

## 27. Open Decisions

The following decisions require further research:

* Whether transaction date and posting date should always be stored separately
* Whether account-holder names should be retained by default
* Whether full account numbers should ever be stored
* Required precision for currencies with three decimal places
* How card statements should represent payments and purchases
* How overdraft balances should be normalized
* How multi-currency statements should be represented
* Whether row confidence should use the minimum, average, or weighted field score
* Which review states should block exports
* Whether rejected rows should remain visible in exports
* Whether account IDs should persist across multiple uploaded statements
* How overlapping statement periods should be handled
* Whether transaction descriptions should support right-to-left display metadata

---

## 28. Schema Status

This document is an initial schema draft.

It is not considered final until it has been reviewed against:

* User interview findings
* Real and synthetic statement samples
* OCR experiments
* Native PDF extraction experiments
* Generic parser experiments
* Bank-specific parser requirements
* CSV and XLSX export requirements
* QuickBooks and Xero compatibility requirements
* Security and retention requirements

Any schema change must be documented and versioned.
