# Ledgerline Design Migration

This version keeps the original Next.js/TypeScript frontend logic and applies the Ledgerline visual identity.

## Preserved

- FastAPI integration and response adapters
- Real PDF upload and processing
- Statement history and stored-file retrieval
- React PDF source viewer and bounding-box conversion
- Reconciliation and review logic
- TypeScript component structure

## Updated

- Product branding renamed to Ledgerline
- Deep teal header and primary actions
- Off-white paper workspace
- Teal, success, warning, and danger design tokens
- IBM Plex Sans and IBM Plex Mono typography
- Upload, processing, dashboard, review, history, and status styling
- Card borders, shadows, focus states, and financial-data typography

## Verification

`tsc --noEmit` passes successfully.

The Next.js production build could not be completed in the artifact environment because its internal npm registry returned 404 while Next.js attempted to download the Linux SWC package. This is an environment registry issue rather than a TypeScript error.
