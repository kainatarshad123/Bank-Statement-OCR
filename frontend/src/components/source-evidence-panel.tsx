"use client";

import {
  AlertTriangle,
  CheckCircle2,
  FileSearch,
  ScanSearch,
} from "lucide-react";

import type { StatementTransaction } from "@/lib/api";

interface SourceEvidencePanelProps {
  transaction: StatementTransaction | null;
}

function formatConfidence(
  confidence: number | null,
): string {
  if (confidence === null) {
    return "Not available";
  }

  const percentage =
    confidence <= 1
      ? confidence * 100
      : confidence;

  return `${percentage.toFixed(1)}%`;
}

function getConfidenceLevel(
  confidence: number | null,
): "high" | "medium" | "low" | "unknown" {
  if (confidence === null) {
    return "unknown";
  }

  const normalized =
    confidence > 1
      ? confidence / 100
      : confidence;

  if (normalized >= 0.85) {
    return "high";
  }

  if (normalized >= 0.65) {
    return "medium";
  }

  return "low";
}

export function SourceEvidencePanel({
  transaction,
}: SourceEvidencePanelProps) {
  if (!transaction) {
    return (
      <aside className="source-evidence-panel">
        <div className="source-evidence-empty">
          <FileSearch size={25} />

          <strong>No transaction selected</strong>

          <span>
            Select a transaction to inspect its OCR source
            evidence.
          </span>
        </div>
      </aside>
    );
  }

  const confidenceLevel = getConfidenceLevel(
    transaction.confidence,
  );

  const boundingBox =
    transaction.source.bounding_box;

  return (
    <aside className="source-evidence-panel">
      <div className="source-evidence-heading">
        <div>
          <span>Source evidence</span>
          <strong>Transaction verification</strong>
        </div>

        <ScanSearch size={20} />
      </div>

      <div className="source-evidence-summary">
        <div>
          <span>Page</span>

          <strong>
            {transaction.source.page_number ??
              "Not available"}
          </strong>
        </div>

        <div>
          <span>Confidence</span>

          <strong>
            {formatConfidence(
              transaction.confidence,
            )}
          </strong>
        </div>

        <div>
          <span>Extraction</span>

          <strong>
            {transaction.source.extraction_method ??
              "Unknown"}
          </strong>
        </div>
      </div>

      <div
        className={`source-confidence-banner source-confidence-${confidenceLevel}`}
      >
        {confidenceLevel === "high" ? (
          <CheckCircle2 size={18} />
        ) : (
          <AlertTriangle size={18} />
        )}

        <span>
          {confidenceLevel === "high" &&
            "High-confidence OCR evidence"}

          {confidenceLevel === "medium" &&
            "Review recommended before approval"}

          {confidenceLevel === "low" &&
            "Low-confidence extraction requires review"}

          {confidenceLevel === "unknown" &&
            "OCR confidence was not supplied"}
        </span>
      </div>

      <section className="source-evidence-section">
        <span className="source-evidence-label">
          Extracted transaction
        </span>

        <div className="source-transaction-copy">
          <strong>{transaction.description}</strong>

          <span>
            {transaction.date ?? "Date unavailable"}
          </span>
        </div>
      </section>

      <section className="source-evidence-section">
        <span className="source-evidence-label">
          Original source text
        </span>

        <div className="source-raw-text">
          {transaction.source.raw_text ??
            "Original OCR source text is not available for this transaction."}
        </div>
      </section>

      <section className="source-evidence-section">
        <span className="source-evidence-label">
          Bounding box
        </span>

        {boundingBox ? (
          <dl className="source-coordinate-grid">
            <div>
              <dt>X0</dt>
              <dd>{boundingBox.x0.toFixed(2)}</dd>
            </div>

            <div>
              <dt>Y0</dt>
              <dd>{boundingBox.y0.toFixed(2)}</dd>
            </div>

            <div>
              <dt>X1</dt>
              <dd>{boundingBox.x1.toFixed(2)}</dd>
            </div>

            <div>
              <dt>Y1</dt>
              <dd>{boundingBox.y1.toFixed(2)}</dd>
            </div>
          </dl>
        ) : (
          <div className="source-evidence-unavailable">
            No bounding-box coordinates were supplied.
          </div>
        )}
      </section>
    </aside>
  );
}