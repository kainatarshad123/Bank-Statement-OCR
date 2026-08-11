# StatementFlow AI

StatementFlow AI is a privacy-first bank statement OCR, conversion,
verification, review, and export platform.

The system is designed to convert native PDFs, protected PDFs, scanned PDFs,
PNG files, and JPG files into structured and validated financial transactions.

## Current status

Phase 0 — Research and Technical Discovery

No production extraction feature is considered complete.

## Initial target users

- Small accounting firms
- Bookkeepers
- Auditors
- Freelancers
- Businesses performing catch-up bookkeeping

## Initial regional focus

- Pakistan
- South Asia
- Middle East
- Urdu-English statements
- Arabic-English statements

## Core architectural principles

- Prefer native PDF text extraction when usable text exists.
- Apply OCR only when required.
- Use deterministic and versioned bank-specific parsers.
- Route unknown layouts to a generic parser.
- Preserve page numbers, coordinates, methods, and confidence.
- Validate financial values using balance reconciliation.
- Never silently present uncertain financial data as correct.
- Use external AI only as an optional controlled fallback.
- Protect financial documents through encryption, deletion, masking,
  tenant isolation, and secure logging.

## Planned phases

- Phase 0 — Research and technical discovery
- Phase 1 — Extraction foundation
- Phase 2 — Accuracy and parser routing
- Phase 3 — Review application
- Phase 4 — Accounting integrations
- Phase 5 — Learning and regression system
- Phase 6 — Commercial product

## Important repository rule

Private or real bank statements must never be committed to this repository.