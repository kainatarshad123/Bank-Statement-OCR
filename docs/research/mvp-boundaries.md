# StatementFlow AI — MVP Boundaries

## 1. Purpose

This document defines what should and should not be included in the first usable version of StatementFlow AI.

The MVP must focus on a narrow, testable workflow that provides real value without attempting to support every bank, region, export format, and automation feature immediately.

These boundaries are provisional. They must be validated through:

* User interviews
* Competitor research
* Dataset availability
* Technical experiments
* Security requirements
* Export compatibility testing

---

## 2. MVP Goal

The MVP should allow a user to:

1. Upload a supported bank statement.
2. Extract account and transaction data.
3. Review uncertain fields.
4. Compare extracted rows with the original statement.
5. Validate balances and transaction consistency.
6. Correct errors.
7. Approve the result.
8. Export verified transaction data.

The MVP should prioritize:

* Accuracy
* Traceability
* Reviewability
* Financial validation
* Privacy
* Measurable performance

The MVP should not prioritize broad automation or maximum bank coverage.

---

## 3. Proposed MVP Users

Initial users:

* Small accounting firms
* Independent bookkeepers
* Freelance accountants
* Catch-up bookkeeping specialists
* Small businesses processing historical statements

The primary segment is not yet confirmed.

Current status:

`Research required`

---

## 4. Proposed MVP Inputs

### Included

* Native PDF bank statements
* Scanned PDF bank statements
* PNG statement images
* JPG statement images
* Multi-page statements
* User-supplied passwords for supported protected PDFs

### Conditional

* Mixed native and scanned PDFs
* Rotated pages
* Low-resolution images
* Urdu-English statements
* Arabic-English statements

These may be included only if technical experiments show acceptable results.

### Excluded initially

* ZIP archives
* Email inbox ingestion
* Direct bank portal connections
* Mobile camera capture workflow
* Handwritten statements
* Video or screenshot collections
* Non-bank financial documents

---

## 5. Proposed MVP Bank Coverage

The MVP should support:

* A small number of validated bank-layout families
* A generic fallback parser for unknown layouts
* Clear unsupported-layout warnings

The first bank parsers should be selected using:

* Interview frequency
* Dataset availability
* Regional value
* Layout stability
* Technical feasibility
* Commercial relevance

The MVP should not claim support for all banks.

Initial target:

```text
3 to 5 validated bank-layout families
```

This target may change after research.

---

## 6. Proposed MVP Extraction Features

### Included

* Native PDF text extraction
* Word and coordinate extraction
* Page rendering
* Selective OCR fallback
* Document classification
* Bank detection
* Country detection
* Language detection
* Currency detection
* Layout fingerprinting
* Parser registry
* Versioned bank-specific parsers
* Generic transaction parser
* Canonical schema normalization
* Page-number preservation
* Bounding-box preservation
* Extraction-method preservation
* Parser-version preservation

### Excluded initially

* Fully autonomous agent extraction
* Uncontrolled language-model extraction
* Visual parser builder
* User-created parser marketplace
* Automatic parser code deployment
* General document extraction
* Invoice processing
* Receipt processing
* Tax-document processing

---

## 7. Proposed MVP Transaction Fields

The MVP should support:

* Transaction ID
* Transaction date
* Raw description
* Cleaned description
* Debit
* Credit
* Signed amount
* Running balance
* Currency
* Account ID
* Page number
* Source bounding box
* Extraction method
* Parser version
* Field-level confidence
* Review status

Where available, the MVP should also support:

* Posting date
* Value date
* Reference number
* Opening balance
* Closing balance
* Statement period
* Masked account number
* Account type
* Bank name
* Country

---

## 8. Proposed MVP Validation

### Included

* Date-format validation
* Statement-period validation
* Debit and credit consistency
* Signed-amount consistency
* Running-balance validation
* Opening-to-closing reconciliation
* Missing required-field detection
* Duplicate warnings
* Transaction-order checks
* Page-continuation checks
* Export-readiness status

### Required behavior

* Uncertain values must be flagged.
* Serious errors must not be hidden.
* Failed reconciliation must be visible.
* Export-blocking conditions must be explicit.
* Manual overrides must record user, reason, and time.

### Excluded initially

* Fraud detection
* Money-laundering detection
* Transaction categorization
* Tax classification
* Financial advice
* Credit-risk scoring

---

## 9. Proposed MVP Review Interface

### Included

* PDF viewer on the left
* Transaction table on the right
* Row selection
* PDF source highlighting
* Editable transaction fields
* Confidence indicators
* Low-confidence filtering
* Duplicate warnings
* Reconciliation status
* Correction approval
* Review status
* Export controls

### Table capabilities

* Sorting
* Filtering
* Column visibility
* Inline editing
* Row approval
* Bulk approval
* Error-only view
* Duplicate-only view
* Unreconciled-only view

### Excluded initially

* Real-time collaborative editing
* Comments and mentions
* Mobile-first review interface
* Visual parser designer
* Advanced dashboard analytics
* Custom themes
* Complex workspace permissions

---

## 10. Proposed MVP Exports

### Highest priority

* CSV
* XLSX
* JSON

### Candidate MVP exports

* QuickBooks-compatible CSV
* Xero-compatible CSV

### Post-MVP unless research shows strong demand

* QBO
* OFX
* QFX

These formats require additional compatibility testing and should not be treated as simple text exports.

---

## 11. Proposed MVP Security Features

### Included

* Authentication
* Tenant-bound document access
* Secure file validation
* File-signature verification
* File-size limits
* Page-count limits
* Encrypted transport
* Encrypted object storage
* Masked account information
* Secure structured logging
* Configurable automatic deletion
* Temporary-file cleanup
* Audit events
* Secret management through environment variables
* No external AI by default

### External AI restrictions

External providers may be used only when:

* Local extraction has failed
* The tenant allows external processing
* Sensitive data handling is documented
* The provider is isolated behind an interface
* The result is validated locally
* The fallback reason is recorded
* The user is informed where required

### Excluded initially

* Enterprise single sign-on
* Customer-managed encryption keys
* Full on-premise deployment
* Advanced data residency selection
* Formal regulatory certification
* Enterprise legal compliance packages

---

## 12. Proposed MVP Account and Workspace Features

### Included

* User account
* Tenant or organization
* Basic client workspace
* Document list
* Processing status
* Review status
* Export history
* Deletion controls

### Excluded initially

* Complex organization hierarchy
* Custom roles
* Department structures
* Advanced permission policies
* Client-facing portal
* White labeling
* Multi-entity billing
* Enterprise administration console

---

## 13. Proposed MVP Processing Model

The initial production architecture may use:

* FastAPI
* PostgreSQL
* SQLAlchemy
* Alembic
* Redis
* Background job queue
* S3-compatible object storage

For an early local prototype, development may begin with:

* SQLite
* Local temporary storage
* FastAPI background jobs

The local prototype must preserve interfaces that allow later migration to production components.

---

## 14. MVP Functional Requirements

The MVP must:

1. Accept supported files.
2. Validate uploads securely.
3. Detect protected PDFs.
4. Inspect pages before extraction.
5. Use native text when usable.
6. OCR only pages or regions that require it.
7. Detect document and layout information.
8. Route documents through the parser registry.
9. Normalize results into the canonical schema.
10. Preserve extraction evidence.
11. Run validation and reconciliation.
12. Calculate confidence and review status.
13. Display transactions beside the statement.
14. Support manual corrections.
15. Preserve correction history.
16. Prevent silent approval of uncertain data.
17. Export approved results.
18. Delete source files according to policy.

---

## 15. MVP Non-Functional Requirements

The MVP should be:

* Deterministic where practical
* Testable
* Auditable
* Versioned
* Secure
* Tenant-aware
* Observable
* Recoverable
* Accessible
* Responsive for normal statement sizes
* Compatible with Windows development
* Deployable without mandatory paid AI APIs

The MVP must include:

* Type hints
* Input validation
* Error handling
* Structured logging
* Automated tests
* Parser regression tests
* Frozen-set evaluation
* Safe failure behavior

---

## 16. Explicit MVP Exclusions

The following are excluded unless research materially changes priorities:

* Support for every bank
* Support for every country
* Fully automated unknown-layout extraction
* Autonomous extraction agents
* Transaction categorization
* Fraud detection
* Tax advice
* Bookkeeping ledger
* Invoice OCR
* Receipt OCR
* Payroll processing
* Direct banking integrations
* Automatic accounting synchronization
* Mobile applications
* Real-time collaboration
* Visual parser builder
* Parser marketplace
* Enterprise SSO
* On-premise installer
* Advanced billing
* Public API platform
* White labeling
* Custom AI training portal

---

## 17. MVP Success Metrics

The MVP should be evaluated using:

### Accuracy

* Transaction-row precision
* Transaction-row recall
* Date exact-match accuracy
* Amount exact-match accuracy
* Debit-credit classification accuracy
* Running-balance accuracy
* Opening-to-closing reconciliation rate

### Confidence

* High-confidence error rate
* Low-confidence error capture rate
* Manual-review rate
* Confidence calibration

### Workflow

* Time to process one statement
* Time to review one statement
* Corrections per statement
* Export completion rate
* User approval accuracy

### Security

* Unauthorized access test results
* Tenant-isolation test results
* Temporary-file cleanup success
* Retention-policy compliance
* Sensitive-log leakage tests

---

## 18. MVP Definition of Done

The MVP is complete only when:

* Supported inputs are implemented and tested.
* At least one validated bank-specific parser exists.
* The generic parser exists and exposes uncertainty.
* Canonical transaction output is implemented.
* Bounding-box traceability works.
* The review interface works.
* Manual corrections are preserved.
* Reconciliation and validation work.
* CSV and XLSX exports are tested.
* Security controls are implemented.
* Automated tests pass.
* Frozen-set metrics are documented.
* Known limitations are documented.
* No unsupported feature is presented as complete.

---

## 19. MVP Risks

Key risks include:

* Insufficient representative statement data
* Poor OCR performance on regional scripts
* Too many active layouts per bank
* Generic parser uncertainty
* Incorrect debit-credit interpretation
* Weak confidence calibration
* High manual-review workload
* Export-format incompatibility
* Privacy objections
* Storage and deletion mistakes
* Solo-developer scope overload

Each risk must have mitigation and ownership before development begins.

---

## 20. Open MVP Decisions

* Which user segment is primary?
* Which banks are supported first?
* Which languages are included?
* Are password-protected PDFs required?
* Is batch processing included?
* Are QuickBooks and Xero CSV included?
* Should failed reconciliation block export?
* Is field-level approval required?
* How long are source files retained?
* Is external AI available in the MVP?
* Is client workspace support required?
* What file-size and page-count limits apply?
* Which confidence thresholds trigger review?
* Which statement types are excluded?

---

## 21. Current Status

Current status:

`Initial MVP boundary hypothesis`

This document is not final.

It must be revised after:

* User interviews
* Competitor research
* Dataset analysis
* Security discovery
* Native PDF experiments
* OCR experiments
* Layout experiments
* Export compatibility research
