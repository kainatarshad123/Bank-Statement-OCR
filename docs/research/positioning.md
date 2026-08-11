# StatementFlow AI — Product Positioning

## 1. Purpose

This document defines the initial positioning hypotheses for StatementFlow AI.

These statements are not final marketing claims. They must be validated through:

* User interviews
* Competitor research
* Dataset findings
* Technical experiments
* Security requirements
* MVP boundary decisions

The purpose of positioning is to clearly define:

* Who the product is for
* What problem it solves
* Why the problem matters
* How StatementFlow AI differs from existing alternatives
* Which claims are supported by evidence
* Which claims must not be made yet

---

## 2. Product Category

Initial product category:

**Bank statement conversion, verification, and review platform**

StatementFlow AI is not intended to be only an OCR tool or a basic PDF-to-CSV converter.

The product is designed to combine:

* Document extraction
* OCR
* Layout detection
* Transaction parsing
* Financial validation
* Confidence scoring
* Human review
* Accounting-compatible export

Current status:

`Positioning hypothesis — not validated`

---

## 3. Primary Target Market Hypothesis

The initial target market is:

* Small accounting firms
* Independent bookkeepers
* Catch-up bookkeeping specialists
* Freelance accountants
* Audit support teams
* Businesses processing historical bank statements

The strongest initial segment may be small accounting and bookkeeping firms performing catch-up bookkeeping.

This segment is attractive because it may have:

* Repeated statement-processing work
* Historical documents without active bank feeds
* Multiple client accounts
* High manual-entry costs
* Strong reconciliation requirements
* A need for reviewable and auditable results

This hypothesis must be confirmed through interviews.

---

## 4. Primary User Hypothesis

The primary user may be:

**A bookkeeper or accounting assistant responsible for converting historical bank statements into accounting-ready transaction data.**

Typical responsibilities may include:

* Receiving statements from clients
* Unlocking password-protected PDFs
* Converting statements into spreadsheets
* Correcting OCR and formatting errors
* Separating debits and credits
* Checking opening and closing balances
* Removing duplicates
* Preparing accounting imports
* Providing evidence for review or audit

Current status:

`Not validated`

---

## 5. Economic Buyer Hypothesis

The person using the product may not be the person purchasing it.

Potential economic buyers include:

* Accounting firm owner
* Bookkeeping firm owner
* Finance manager
* Operations manager
* Audit manager
* Small-business owner
* Practice administrator

Research must determine:

* Who feels the pain
* Who controls the budget
* Who evaluates security
* Who approves software adoption
* Who is responsible when extracted data is wrong

---

## 6. Core Job to Be Done

Initial job-to-be-done statement:

> When I receive bank statements that cannot be imported directly into accounting software, I need to convert them into accurate and reviewable transaction data so I can complete bookkeeping and reconciliation without manually re-entering every transaction.

Supporting jobs may include:

* Processing historical statements
* Handling scanned or protected PDFs
* Converting regional statement layouts
* Identifying uncertain transactions
* Verifying financial consistency
* Producing accounting-compatible exports
* Preserving evidence for audit and review

This job statement must be tested during interviews.

---

## 7. Primary Problem Hypothesis

Accounting professionals may spend excessive time manually converting and verifying bank statements because:

* Historical bank feeds may be unavailable
* Statements may be scanned or image-based
* Existing converters may misread debit and credit columns
* Multiline descriptions may be broken
* Regional statement layouts may not be supported
* OCR may lose decimal points or negative signs
* Extracted transactions may not reconcile
* Users may not be able to trace values back to the source PDF
* Existing tools may not clearly expose uncertainty
* Privacy requirements may limit the use of external AI services

Current status:

`Unvalidated problem hypothesis`

---

## 8. Initial Value Proposition

Initial value proposition:

> StatementFlow AI converts bank statements into structured transaction data while preserving source evidence, identifying uncertain values, validating financial consistency, and supporting human review before export.

This statement emphasizes four areas:

1. Conversion
2. Verification
3. Traceability
4. Review

The product should not promise perfect automation.

The product should promise a controlled workflow that reduces manual effort without hiding uncertainty.

---

## 9. Initial Differentiation Hypotheses

StatementFlow AI may differentiate through the following capabilities.

### Source traceability

Every transaction and field may retain:

* Page number
* Bounding box
* Raw extracted value
* Extraction method
* Parser version
* Confidence evidence

This allows users to trace structured data back to the original document.

### Financial verification

The system may validate:

* Opening balance
* Closing balance
* Running balances
* Debit and credit consistency
* Signed amounts
* Date rules
* Duplicate transactions

### Explicit uncertainty

The system should:

* Show low-confidence fields
* Require manual review where necessary
* Avoid silently guessing
* Block export when serious unresolved issues remain

### Regional support

The product may specialize in:

* Pakistani bank statements
* South Asian layouts
* Middle Eastern layouts
* Urdu-English documents
* Arabic-English documents
* Regional currencies and date formats

### Privacy-first extraction

The product should primarily use:

* Local deterministic code
* Open-source OCR
* Local layout tools
* Versioned parsers
* Controlled local models

External AI providers should remain optional and isolated behind provider interfaces.

### Correction-driven improvement

Approved user corrections may become:

* Regression tests
* Parser bug reports
* Parser-rule improvements
* Layout version updates
* Evaluation cases

These differentiators remain hypotheses until competitor and user research confirms their importance.

---

## 10. Initial Positioning Statement

Initial positioning statement:

> For small accounting and bookkeeping teams that need to convert difficult or historical bank statements, StatementFlow AI is a privacy-first statement conversion and verification platform that produces structured, reviewable, and reconciliation-checked transaction data. Unlike basic PDF-to-CSV tools, it preserves source evidence, exposes uncertainty, and supports regional and multilingual statement layouts.

Status:

`Draft — not approved for marketing`

---

## 11. Short Product Description

> StatementFlow AI converts native PDFs, scanned PDFs, protected PDFs, and statement images into structured financial transactions. It combines native extraction, OCR, layout detection, versioned parsers, confidence scoring, reconciliation, and human review before exporting accounting-ready data.

Status:

`Draft`

---

## 12. Trust Proposition

Initial trust proposition:

> StatementFlow AI should help users understand not only what was extracted, but how it was extracted, where it came from, how confident the system is, and whether the financial data reconciles.

The trust proposition should be supported by:

* Source bounding boxes
* Raw values
* Parser versions
* Confidence indicators
* Validation results
* Correction history
* Audit events
* Secure deletion controls

---

## 13. Privacy Positioning

Initial privacy position:

> StatementFlow AI uses local and open-source extraction components as the default. External AI services are optional fallbacks rather than the primary extraction engine.

This positioning must not be used to claim:

* Complete local processing before it exists
* Zero data retention before deletion controls are implemented
* Full compliance with any regulation before legal review
* Complete tenant isolation before it is tested
* End-to-end encryption unless technically accurate

Privacy claims must be precise and testable.

---

## 14. Regional Positioning

Initial regional positioning:

> StatementFlow AI aims to provide stronger support for Pakistani, South Asian, and Middle Eastern bank statements, including mixed Urdu-English and Arabic-English layouts.

Research must determine:

* Which regional banks have the highest demand
* Whether multilingual support affects purchasing
* Whether regional differentiation is commercially valuable
* Which layouts can be supported accurately
* Whether right-to-left text creates review-interface requirements
* Whether existing competitors already support these regions effectively

The product must not claim broad regional coverage until individual banks and layouts have been evaluated.

---

## 15. Competitive Alternatives

StatementFlow AI competes with more than software products.

Potential alternatives include:

* Manual spreadsheet entry
* Bank-provided CSV downloads
* Bank feeds
* PDF-to-Excel converters
* OCR tools
* Outsourced data entry
* Accounting assistants
* Custom scripts
* General document-AI platforms
* Existing statement converters

The strongest competitor may be the user’s existing manual workflow rather than another software product.

---

## 16. Reasons to Choose StatementFlow AI

Potential reasons include:

* Faster statement conversion
* Less manual correction
* Clear low-confidence warnings
* Financial reconciliation
* Source-level traceability
* Support for difficult statement layouts
* Privacy-focused processing
* Accounting-compatible exports
* Correction history
* Duplicate warnings

These reasons must be ranked using interview evidence.

---

## 17. Reasons Users May Reject the Product

Potential objections include:

* Insufficient accuracy
* Unsupported bank layouts
* Too much manual review
* Cloud-processing restrictions
* External AI usage
* Unclear deletion policy
* High pricing
* Slow processing
* Missing accounting integrations
* Complicated review workflow
* Lack of trust in OCR
* No local deployment
* Poor multilingual handling

Research must determine which objections are most important.

---

## 18. Positioning Decision Matrix

Complete this after interviews and competitor research.

| Positioning factor         | Evidence level | Current decision        |
| -------------------------- | -------------- | ----------------------- |
| Privacy-first              | Not researched | Hypothesis              |
| Regional specialization    | Not researched | Hypothesis              |
| Reconciliation-led trust   | Not researched | Hypothesis              |
| Source traceability        | Not researched | Hypothesis              |
| Human-in-the-loop review   | Not researched | Hypothesis              |
| Catch-up bookkeeping focus | Not researched | Hypothesis              |
| Local extraction           | Not researched | Architectural principle |
| Multilingual support       | Not researched | Hypothesis              |

Evidence levels:

* `No evidence`
* `Weak evidence`
* `Moderate evidence`
* `Strong evidence`
* `Contradictory evidence`

---

## 19. Marketing Claims That May Eventually Be Supported

Possible future claims include:

* Converts native and scanned bank statements
* Preserves source evidence
* Flags uncertain values
* Validates running balances
* Supports versioned bank-specific parsers
* Offers configurable document deletion
* Uses local extraction by default
* Supports selected regional bank layouts

Each claim must be supported by implementation and testing before publication.

---

## 20. Prohibited or Premature Claims

Do not currently claim:

* 100% accuracy
* Error-free extraction
* Support for every bank
* Support for every statement format
* Complete multilingual support
* Fully automated bookkeeping
* Guaranteed QuickBooks or Xero compatibility
* Bank-grade security
* Regulatory compliance
* Zero data retention
* Complete local processing
* No manual review required
* Fraud detection
* Legal or financial advice

These claims are unsupported at the current stage.

---

## 21. Positioning Research Questions

User and competitor research must answer:

1. Which user segment has the greatest recurring need?
2. Is catch-up bookkeeping the strongest initial use case?
3. Is privacy a buying reason or only a baseline requirement?
4. Is reconciliation a meaningful differentiator?
5. Does source highlighting reduce review time?
6. Is regional bank support commercially important?
7. Are users willing to accept manual review for difficult documents?
8. Which export format drives purchase decisions?
9. Do users prefer broad coverage or high accuracy for fewer banks?
10. What is the strongest reason users would reject the product?
11. What wording best describes the product category?
12. Which claims are already common among competitors?

---

## 22. Positioning Approval Criteria

Positioning should not be considered approved until:

* At least 10 user interviews are complete
* The primary segment is selected
* The economic buyer is identified
* The main job to be done is validated
* Competitor gaps are documented
* Regional demand has supporting evidence
* Privacy expectations are documented
* MVP features support the positioning
* Technical experiments support the core claims
* Unsupported claims have been removed

---

## 23. Current Status

Current status:

`Initial positioning hypothesis`

This document must be revised after:

* User interview analysis
* Competitor research
* Dataset collection
* Security discovery
* Technical extraction experiments
* MVP boundary decisions
