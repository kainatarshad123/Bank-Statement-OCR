"use client";

import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  FileSearch,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import type {
  StatementProcessingResponse,
  StatementTransaction,
} from "@/lib/api";

interface ReviewWorkspaceProps {
  file: File;
  processingResponse: StatementProcessingResponse;
}

function displayText(
  value: string | number | null | undefined,
  fallback = "—",
): string {
  if (
    value === null ||
    value === undefined ||
    value === ""
  ) {
    return fallback;
  }

  return String(value);
}

function formatMoney(
  value: number | null,
  currency: string | null,
): string {
  if (value === null) {
    return "—";
  }

  const currencyCode = currency ?? "";

  try {
    return new Intl.NumberFormat("en-US", {
      style: currencyCode ? "currency" : "decimal",
      currency: currencyCode || undefined,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value);
  } catch {
    return `${currencyCode} ${value.toFixed(2)}`.trim();
  }
}

function formatConfidence(
  value: number | null,
): string {
  if (value === null) {
    return "—";
  }

  const percentage =
    value <= 1 ? value * 100 : value;

  return `${percentage.toFixed(1)}%`;
}

export function ReviewWorkspace({
  file,
  processingResponse,
}: ReviewWorkspaceProps) {
  const pdfUrl = useMemo(
    () => URL.createObjectURL(file),
    [file],
  );

  const result = processingResponse.result;

  const transactions = useMemo(
    () => result?.transactions ?? [],
    [result],
  );

  const pageCount = Math.max(
    1,
    result?.document.page_count ?? 1,
  );

  const currency =
    result?.metadata.currency ?? null;

  const [selectedTransactionId, setSelectedTransactionId] =
    useState<string | null>(null);

  const [zoom, setZoom] = useState(100);
  const [pageNumber, setPageNumber] = useState(1);

  const selectedTransaction =
    transactions.find(
      (transaction) =>
        transaction.transaction_id ===
        selectedTransactionId,
    ) ?? null;

  useEffect(() => {
    return () => {
      URL.revokeObjectURL(pdfUrl);
    };
  }, [pdfUrl]);

  function selectTransaction(
    transaction: StatementTransaction,
  ) {
    setSelectedTransactionId(
      transaction.transaction_id,
    );

    const sourcePage =
      transaction.source.page_number;

    if (sourcePage !== null) {
      setPageNumber(
        Math.min(
          pageCount,
          Math.max(1, sourcePage),
        ),
      );
    }
  }

  function showPreviousPage() {
    setPageNumber((current) =>
      Math.max(1, current - 1),
    );
  }

  function showNextPage() {
    setPageNumber((current) =>
      Math.min(pageCount, current + 1),
    );
  }

  function decreaseZoom() {
    setZoom((current) =>
      Math.max(60, current - 10),
    );
  }

  function increaseZoom() {
    setZoom((current) =>
      Math.min(180, current + 10),
    );
  }

  return (
    <section className="review-workspace">
      <div className="workspace-header">
        <div>
          <span className="section-label">
            OCR review workspace
          </span>

          <h2>{file.name}</h2>
        </div>

        <div className="workspace-summary">
          <span>
            {transactions.length} transactions
          </span>

          <span>
            {processingResponse.processing_status.replaceAll(
              "_",
              " ",
            )}
          </span>
        </div>
      </div>

      <div className="workspace-grid">
        <section className="pdf-panel">
          <div className="pdf-toolbar">
            <div className="pdf-page-controls">
              <button
                type="button"
                aria-label="Previous PDF page"
                onClick={showPreviousPage}
                disabled={pageNumber <= 1}
              >
                <ChevronLeft size={17} />
              </button>

              <span>
                Page {pageNumber} of {pageCount}
              </span>

              <button
                type="button"
                aria-label="Next PDF page"
                onClick={showNextPage}
                disabled={pageNumber >= pageCount}
              >
                <ChevronRight size={17} />
              </button>
            </div>

            <div className="pdf-zoom-controls">
              <button
                type="button"
                aria-label="Zoom out"
                onClick={decreaseZoom}
                disabled={zoom <= 60}
              >
                <ZoomOut size={17} />
              </button>

              <span>{zoom}%</span>

              <button
                type="button"
                aria-label="Zoom in"
                onClick={increaseZoom}
                disabled={zoom >= 180}
              >
                <ZoomIn size={17} />
              </button>
            </div>
          </div>

          <div className="pdf-viewer">
            <iframe
              key={`${pageNumber}-${zoom}`}
              src={`${pdfUrl}#page=${pageNumber}&zoom=${zoom}`}
              title="Uploaded bank statement preview"
            />

            {selectedTransaction && (
              <div className="source-selection-banner">
                <FileSearch size={16} />

                <div>
                  <strong>
                    Selected transaction source
                  </strong>

                  <span>
                    Page{" "}
                    {displayText(
                      selectedTransaction.source
                        .page_number,
                    )}
                    {" · "}
                    Confidence{" "}
                    {formatConfidence(
                      selectedTransaction.confidence,
                    )}
                  </span>
                </div>
              </div>
            )}
          </div>
        </section>

        <section className="transaction-panel">
          <div className="transaction-panel-header">
            <div>
              <span className="section-label">
                Extracted transactions
              </span>

              <h3>Review financial rows</h3>
            </div>

            <span className="transaction-count">
              {transactions.length}
            </span>
          </div>

          {!result ? (
            <div className="empty-transactions">
              <AlertTriangle size={25} />

              <strong>
                Processing result unavailable
              </strong>

              <span>
                Upload and process the statement again.
              </span>
            </div>
          ) : transactions.length === 0 ? (
            <div className="empty-transactions">
              <AlertTriangle size={25} />

              <strong>
                No transactions returned
              </strong>

              <span>
                The backend result contains zero transaction
                records. Reprocess the PDF and inspect the
                structured JSON if this continues.
              </span>
            </div>
          ) : (
            <div className="transaction-table-wrapper">
              <table className="transaction-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Description</th>
                    <th>Debit</th>
                    <th>Credit</th>
                    <th>Balance</th>
                    <th>Confidence</th>
                    <th>Source</th>
                  </tr>
                </thead>

                <tbody>
                  {transactions.map(
                    (transaction) => (
                      <tr
                        key={
                          transaction.transaction_id
                        }
                        className={
                          selectedTransactionId ===
                          transaction.transaction_id
                            ? "transaction-selected"
                            : ""
                        }
                        onClick={() =>
                          selectTransaction(
                            transaction,
                          )
                        }
                      >
                        <td>
                          {displayText(
                            transaction.date,
                          )}
                        </td>

                        <td>
                          <strong>
                            {transaction.description}
                          </strong>

                          <span>
                            {transaction.review_status ??
                              "Unreviewed"}
                          </span>
                        </td>

                        <td>
                          {formatMoney(
                            transaction.debit,
                            transaction.currency ??
                              currency,
                          )}
                        </td>

                        <td>
                          {formatMoney(
                            transaction.credit,
                            transaction.currency ??
                              currency,
                          )}
                        </td>

                        <td>
                          {formatMoney(
                            transaction.balance,
                            transaction.currency ??
                              currency,
                          )}
                        </td>

                        <td>
                          {formatConfidence(
                            transaction.confidence,
                          )}
                        </td>

                        <td>
                          <button
                            type="button"
                            className="transaction-source-button"
                            onClick={(event) => {
                              event.stopPropagation();
                              selectTransaction(
                                transaction,
                              );
                            }}
                          >
                            <FileSearch size={15} />

                            Page{" "}
                            {displayText(
                              transaction.source
                                .page_number,
                            )}
                          </button>
                        </td>
                      </tr>
                    ),
                  )}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </section>
  );
}