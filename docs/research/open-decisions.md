# StatementFlow AI — Open Decisions Register

## 1. Purpose

This document tracks important product, technical, security, dataset, and MVP decisions that have not yet been finalized.

The purpose is to prevent assumptions from silently becoming requirements.

Every important unresolved question should be recorded here until it has:

* Supporting evidence
* A documented decision
* A reason
* A decision date
* An identified impact

---

## 2. Decision Status Values

Use one of these values:

* `Open`
* `Researching`
* `Blocked`
* `Provisional`
* `Approved`
* `Rejected`
* `Deferred`

### Meanings

| Status      | Meaning                                          |
| ----------- | ------------------------------------------------ |
| Open        | No decision has been made                        |
| Researching | Evidence is currently being collected            |
| Blocked     | A dependency prevents the decision               |
| Provisional | A temporary decision exists                      |
| Approved    | The final decision has been accepted             |
| Rejected    | The proposed option will not be used             |
| Deferred    | The decision has been postponed to a later phase |

---

## 3. Decision Priority Values

Use one of these priorities:

* `Critical`
* `High`
* `Medium`
* `Low`

### Meanings

| Priority | Meaning                                             |
| -------- | --------------------------------------------------- |
| Critical | Blocks architecture, security, dataset, or MVP work |
| High     | Strongly affects product value or implementation    |
| Medium   | Important but does not block immediate work         |
| Low      | Can be decided later with limited impact            |

---

## 4. Decision Register

| ID      | Decision                                                    | Category           | Priority | Status | Evidence required                                      | Target phase |
| ------- | ----------------------------------------------------------- | ------------------ | -------- | ------ | ------------------------------------------------------ | ------------ |
| DEC-001 | Select the primary user segment                             | Product            | Critical | Open   | User interviews                                        | Phase 0      |
| DEC-002 | Select the first supported banks                            | Product/Data       | Critical | Open   | Interviews and dataset inventory                       | Phase 0      |
| DEC-003 | Define the first supported statement layouts                | Technical          | Critical | Open   | Statement samples and parser experiments               | Phase 0      |
| DEC-004 | Decide whether password-protected PDFs belong in the MVP    | Product/Technical  | High     | Open   | User demand and library tests                          | Phase 0      |
| DEC-005 | Select the primary OCR engine                               | Technical          | Critical | Open   | OCR benchmark results                                  | Phase 0      |
| DEC-006 | Define native-text usability rules                          | Technical          | Critical | Open   | PyMuPDF and pdfplumber experiments                     | Phase 0      |
| DEC-007 | Define generic parser confidence limits                     | Technical          | Critical | Open   | Evaluation results                                     | Phase 1–2    |
| DEC-008 | Decide which exports belong in the MVP                      | Product            | High     | Open   | Interviews and compatibility research                  | Phase 0      |
| DEC-009 | Decide whether failed reconciliation blocks export          | Product/Validation | Critical | Open   | User interviews and risk analysis                      | Phase 0      |
| DEC-010 | Define document retention defaults                          | Security           | Critical | Open   | User requirements and security analysis                | Phase 0      |
| DEC-011 | Decide whether external AI is available in the MVP          | Product/Security   | High     | Open   | Local benchmark failures and user consent requirements | Phase 0      |
| DEC-012 | Define account-number storage rules                         | Security           | Critical | Open   | Threat model and export requirements                   | Phase 0      |
| DEC-013 | Decide whether batch processing belongs in the MVP          | Product            | Medium   | Open   | User volume and workflow evidence                      | Phase 0      |
| DEC-014 | Define confidence thresholds                                | Evaluation         | Critical | Open   | Frozen-set calibration                                 | Phase 2      |
| DEC-015 | Define transaction-date field behavior                      | Data               | High     | Open   | Statement layout review                                | Phase 0      |
| DEC-016 | Define multi-currency statement handling                    | Data               | Medium   | Open   | Dataset evidence                                       | Phase 1–2    |
| DEC-017 | Decide whether field-level approval is required             | UX                 | Medium   | Open   | User testing                                           | Phase 3      |
| DEC-018 | Define duplicate-detection behavior                         | Validation         | High     | Open   | Dataset and user workflow evidence                     | Phase 2      |
| DEC-019 | Define review override permissions                          | Security/UX        | High     | Open   | User roles and audit requirements                      | Phase 3      |
| DEC-020 | Select the production job queue                             | Architecture       | Medium   | Open   | Load and deployment needs                              | Phase 1      |
| DEC-021 | Select production object storage                            | Architecture       | Medium   | Open   | Deployment requirements                                | Phase 1      |
| DEC-022 | Define parser configuration format                          | Architecture       | High     | Open   | Parser prototype results                               | Phase 2      |
| DEC-023 | Define Arabic and Urdu review behavior                      | UX                 | High     | Open   | Dataset and usability testing                          | Phase 3      |
| DEC-024 | Decide whether right-to-left metadata belongs in the schema | Data/UX            | Medium   | Open   | Multilingual sample review                             | Phase 0      |
| DEC-025 | Define deletion confirmation behavior                       | Security/UX        | Medium   | Open   | User interviews and audit requirements                 | Phase 0      |

---

## 5. Product Decisions

### DEC-001 — Primary user segment

**Question:** Which user group should the MVP serve first?

Candidate options:

* Small accounting firms
* Independent bookkeepers
* Catch-up bookkeeping specialists
* Freelance accountants
* Audit teams
* Small-business finance teams

Evidence required:

* Statement volume
* Manual processing time
* Frequency of the problem
* Willingness to pay
* Required exports
* Security constraints
* Adoption barriers

Current status:

`Open`

---

### DEC-002 — Initial bank support

**Question:** Which banks should receive the first bank-specific parsers?

Decision factors:

* Frequency in user interviews
* Availability of legal statement samples
* Layout stability
* Commercial relevance
* Regional differentiation
* Parser feasibility
* Number of active layouts

Current status:

`Open`

No bank should be selected only because a sample is easy to obtain.

---

### DEC-004 — Password-protected PDFs

**Question:** Should the MVP accept user-supplied passwords for encrypted PDFs?

Questions to resolve:

* How frequently do users receive protected statements?
* Which encryption types do target banks use?
* Should passwords remain only in process memory?
* Should passwords ever be stored?
* How should incorrect-password attempts be limited?
* How should workers receive the password securely?
* Should unlocked temporary files ever be written to disk?

Current status:

`Open`

Provisional security rule:

`Passwords must never be logged or committed to source code.`

---

### DEC-008 — MVP exports

Candidate exports:

* CSV
* XLSX
* JSON
* QuickBooks-compatible CSV
* Xero-compatible CSV
* QBO
* OFX
* QFX

Questions:

* Which formats are required most often?
* Which formats are easiest to validate?
* Which formats require account metadata?
* Which formats have software-specific compatibility risks?
* Which exports create the highest commercial value?

Current status:

`Open`

Provisional assumption:

`CSV and XLSX are likely initial priorities, but this is not yet validated.`

---

### DEC-013 — Batch processing

**Question:** Should users upload multiple statements in one batch during the MVP?

Potential value:

* Faster catch-up bookkeeping
* Better client workflow
* Reduced repetitive uploading
* Cross-statement duplicate detection

Potential cost:

* More complex job management
* More complex review navigation
* Higher resource usage
* More difficult failure recovery
* More complex export grouping

Current status:

`Open`

---

## 6. Technical Decisions

### DEC-005 — Primary OCR engine

Candidates:

* PaddleOCR
* Tesseract
* docTR

Evaluation criteria:

* Numeric exact-match accuracy
* Date accuracy
* Bounding-box accuracy
* Urdu-English performance
* Arabic-English performance
* CPU speed
* GPU dependency
* Installation difficulty
* Model size
* License
* Windows development support

Current status:

`Open`

No OCR engine should be selected before benchmarking the same document pages.

---

### DEC-006 — Native-text usability rules

**Question:** When should a page use native PDF text, and when should it use OCR?

Possible indicators:

* Extracted character count
* Printable-character ratio
* Date-pattern recognition
* Financial-number recognition
* Coordinate availability
* Reading-order quality
* Glyph corruption
* Text coverage
* Repeated-text anomalies

The rule must operate at page level and may later operate at region level.

Current status:

`Open`

---

### DEC-007 — Generic parser confidence limits

**Question:** When should the generic parser return usable results, partial results, or reject the document?

Possible outcomes:

* Parsed and exportable
* Parsed but requires review
* Partial extraction
* Unsupported layout
* Parser failure

The generic parser must not silently assign debit and credit columns when evidence is weak.

Current status:

`Open`

---

### DEC-020 — Background job system

Candidates:

* Celery
* Dramatiq
* RQ

Decision factors:

* Reliability
* Retry support
* Redis integration
* Windows development experience
* Task cancellation
* Job progress reporting
* Operational complexity
* Monitoring support

Current status:

`Deferred until Phase 1 architecture work`

---

### DEC-021 — Object storage

Candidates:

* MinIO for local development
* Amazon S3
* Another S3-compatible provider

Decision factors:

* Encryption
* Signed URLs
* Lifecycle deletion
* Tenant separation
* Local development
* Cost
* Deployment region
* Backup behavior

Current status:

`Deferred until Phase 1 architecture work`

---

### DEC-022 — Parser configuration format

Possible approaches:

* Python parser classes
* YAML parser configuration
* JSON parser configuration
* Hybrid configuration and Python rules

The format may need to represent:

* Layout fingerprints
* Header anchors
* Column boundaries
* Date formats
* Amount formats
* Continuation rules
* Page-header rules
* Footer rules
* Balance rules
* Parser version

Current status:

`Open`

---

## 7. Data Decisions

### DEC-015 — Transaction date fields

Possible fields:

* Transaction date
* Posting date
* Value date

Questions:

* Should all three always exist in the canonical model?
* Which date should exports use by default?
* How should statements with two date columns be handled?
* How should missing years be inferred?
* How should ambiguous regional formats be handled?

Current provisional decision:

`Keep all three optional fields in the canonical schema.`

Status:

`Provisional`

---

### DEC-016 — Multi-currency statements

Questions:

* Can one statement contain transactions in several currencies?
* Is the running balance maintained in one base currency?
* Should transaction-level currency override statement currency?
* Are exchange rates printed?
* Should foreign-amount fields be added?
* Should multi-currency statements be excluded from the MVP?

Current status:

`Open`

---

### DEC-024 — Right-to-left metadata

Potential schema fields:

```json
{
  "description_direction": "rtl",
  "description_languages": ["ar", "en"]
}
```

Questions:

* Is automatic direction detection reliable?
* Should direction be stored per document, row, or field?
* How should mixed-language descriptions be displayed?
* Does the browser handle mixed direction without metadata?
* Will exports preserve the correct text order?

Current status:

`Open`

---

## 8. Validation Decisions

### DEC-009 — Reconciliation blocking

**Question:** Should failed reconciliation prevent export?

Possible policies:

1. Always block export.
2. Allow export after manual override.
3. Allow export with a warning.
4. Block only when required balance fields exist.
5. Apply different policies by tenant.

Evidence required:

* User risk tolerance
* Accounting workflow
* Statement type
* False failure rate
* Override audit requirements

Current status:

`Open`

---

### DEC-014 — Confidence thresholds

Potential provisional levels:

* High: `0.90–1.00`
* Medium: `0.70–0.89`
* Low: `0.00–0.69`

These are labels, not proven probabilities.

Thresholds must be calibrated against:

* Field correctness
* Row correctness
* Reconciliation outcomes
* Parser type
* Extraction method
* Bank-layout family

Current status:

`Open`

---

### DEC-018 — Duplicate detection

Potential duplicate signals:

* Same file hash
* Same account
* Same date
* Same amount
* Same normalized description
* Same running balance
* Overlapping statement period
* Same source coordinates
* Similar transaction reference

Questions:

* Should duplicate detection operate within one statement or across statements?
* How should recurring legitimate transactions be protected?
* Should confirmed duplicates be excluded from exports automatically?
* Should duplicate decisions be reversible?

Current status:

`Open`

---

## 9. Security Decisions

### DEC-010 — Retention policy

Questions:

* What is the default retention period?
* Can users select immediate deletion?
* Can tenants configure retention?
* Are extracted transactions retained after source deletion?
* How long do backups retain deleted files?
* Should deletion receipts be generated?
* How should failed deletion jobs be retried?

Current status:

`Open`

---

### DEC-011 — External AI fallback

Questions:

* Is external AI available during the MVP?
* Must each tenant explicitly enable it?
* Must each document require consent?
* What information must be masked?
* Which providers meet data-handling requirements?
* How are costs limited?
* How are fallback outputs validated?
* How is provider usage recorded in the audit trail?

Current provisional principle:

`External AI is disabled by default and cannot be the primary extraction engine.`

Status:

`Provisional`

---

### DEC-012 — Account-number handling

Possible policies:

1. Never store full account numbers.
2. Store encrypted full account numbers.
3. Store only the last four digits.
4. Store a tokenized account identifier.
5. Allow full values only in approved exports.

Questions:

* Are full account numbers needed for QBO, OFX, or QFX?
* Are they required for duplicate detection?
* Should users be able to reveal them?
* Who has permission?
* How are they removed from logs and analytics?

Current status:

`Open`

---

### DEC-019 — Validation override permissions

Questions:

* Who may override failed reconciliation?
* Is a reason required?
* Should an override expire after edits?
* Should exports show that an override occurred?
* Should administrators receive alerts?
* Should an override be immutable in the audit trail?

Current status:

`Open`

---

### DEC-025 — Deletion confirmation

Possible options:

* On-screen confirmation
* Downloadable deletion receipt
* Email notification
* Audit-log entry only
* API-verifiable deletion status

Current status:

`Open`

---

## 10. UX Decisions

### DEC-017 — Field-level approval

Possible review models:

* Approve complete transaction rows
* Approve only flagged fields
* Approve complete documents
* Hybrid field and row approval

Decision factors:

* Review speed
* Audit requirements
* User complexity
* Number of low-confidence fields
* Keyboard navigation
* Bulk approval needs

Current status:

`Open`

---

### DEC-023 — Urdu and Arabic review behavior

Questions:

* Should the description column support automatic text direction?
* Should users toggle left-to-right and right-to-left?
* How should mixed English and Arabic text be highlighted?
* Can PDF bounding boxes remain correctly aligned?
* How should cleaned descriptions preserve original order?
* Should fonts be selected for script coverage?

Current status:

`Open`

---

## 11. Decision Record Template

Copy this template when documenting a finalized decision.

### Decision ID and title

* Decision ID:
* Decision:
* Category:
* Priority:
* Status:
* Decision date:
* Decision owner:

### Context

Describe why the decision is required.

### Options considered

1. Option one
2. Option two
3. Option three

### Evidence

List:

* Interview evidence
* Dataset evidence
* Experiment results
* Security findings
* Competitor findings
* Cost or implementation evidence

### Final decision

Write the selected option.

### Reason

Explain why this option was selected.

### Consequences

Document:

* Benefits
* Risks
* Technical impact
* Product impact
* Security impact
* Deferred work

### Review trigger

Describe what new evidence would require the decision to be reviewed.

---

## 12. Decision Review Rules

A decision should be reviewed when:

* User research contradicts it
* New bank layouts expose a limitation
* Security requirements change
* An implementation proves impractical
* Evaluation metrics fail
* A dependency changes
* A target export requires a different schema
* A major product assumption is disproved

Approved decisions should not be changed silently.

Any change should include:

* Previous decision
* New decision
* Reason for change
* Impacted files
* Impacted tests
* Migration requirements

---

## 13. Current Status

Current open-decision count:

`25`

Approved decisions:

`0`

Provisional decisions:

* Keep transaction, posting, and value dates as optional canonical fields
* External AI remains disabled by default
* External AI cannot serve as the primary extraction engine

This register should be updated throughout every project phase.
