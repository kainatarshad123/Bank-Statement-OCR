# Research Hypotheses

These statements are assumptions to test. They are not confirmed product facts.

## User hypotheses

1. Small bookkeeping firms spend significant time manually converting bank
   statements into accounting-ready spreadsheets.

2. Catch-up bookkeeping creates higher demand for statement conversion than
   normal monthly bookkeeping because historical bank feeds may be unavailable.

3. Users prefer uncertain values to be clearly flagged rather than silently
   guessed.

4. Accountants will value an interface that links each transaction back to its
   source location in the statement.

5. Reconciliation results are an important trust signal before export.

## Market hypotheses

1. Existing PDF-to-CSV tools provide inconsistent support for Pakistani,
   South Asian, and Middle Eastern banks.

2. Urdu-English and Arabic-English statement support can differentiate the
   product.

3. Privacy and document deletion policies affect purchasing decisions for
   accounting firms.

4. Some users will prefer accurate support for a limited set of banks over
   weak generic support for many banks.

## Technical hypotheses

1. Native PDF coordinate extraction will outperform OCR for digitally
   generated statements.

2. Page-level selective OCR will be faster and more accurate than OCR on every
   uploaded page.

3. Versioned bank-specific parsers will provide better accuracy than one
   universal parser.

4. A generic parser can provide useful fallback results when its uncertainty is
   clearly exposed.

5. Running-balance reconciliation can identify extraction errors that OCR
   confidence alone cannot detect.

6. PaddleOCR may provide stronger multilingual and layout performance than
   Tesseract, but its deployment cost must be measured.

7. No single OCR or table extraction library will perform best on every
   statement type.

## Commercial hypotheses

1. CSV and XLSX will be more important for the initial MVP than QBO, OFX, and
   QFX.

2. Accounting firms may prefer pricing based on pages, statements, or monthly
   processing allowance.

3. A privacy-first positioning will increase trust but may not be the primary
   purchase reason.

4. Review-time reduction may be a stronger sales metric than raw OCR accuracy.