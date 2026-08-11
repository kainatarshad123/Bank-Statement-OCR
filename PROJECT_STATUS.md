# StatementFlow AI — Project Status

## Current phase

Phase 0.6 — Native PDF line reconstruction and generic transaction parsing.

## Completed

- Native PDF inspection with PyMuPDF.
- Page text, word coordinates, text-density measurements, and OCR routing.
- Password-protection detection and timezone-aware metadata.
- Canonical transaction construction with Decimal normalization.
- Visual line reconstruction using word-coordinate proximity.
- Generic transaction-header detection for date, description, debit, credit, amount, and balance columns.
- Coordinate-based column assignment.
- Native transaction-row parsing.
- Debit/credit signed-amount normalization.
- Multiline transaction-description merging.
- Row source bounding boxes and basic confidence/review status.
- Synthetic native-statement fixtures and automated regression tests.

## Verification

Run:

```cmd
python -m pytest -q
```

Expected baseline:

```text
8 passed
```

## Current limitations

- The generic parser currently targets simple coordinate-aligned tables.
- Multiword headers and repeated headers across pages need stronger handling.
- Bank-specific layouts are not implemented.
- OCR processing is routed but not yet executed.
- Opening/closing balance extraction and reconciliation are not implemented.
- Dates are preserved as extracted text rather than normalized to ISO for every supported format.
- Parser confidence is still heuristic.

## Next phase

Phase 0.7 — Reconciliation and stronger table parsing:

1. Normalize supported date formats.
2. Detect repeated headers on continuation pages.
3. Extract opening and closing balances.
4. Reconcile consecutive running balances.
5. Flag missing, duplicated, or sign-inconsistent rows.
6. Add fixtures for alternate table layouts.
