"use client";

import {
  AlertCircle,
  CheckCircle2,
  Clock3,
  FileText,
  LoaderCircle,
  RefreshCw,
  Search,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import { useMemo, useState } from "react";

import styles from "@/components/statement-history-panel.module.css";
import type { StatementHistoryItem } from "@/lib/api";

type HistoryFilter =
  | "all"
  | "uploaded"
  | "completed"
  | "review_required"
  | "failed";

interface StatementHistoryPanelProps {
  statements: StatementHistoryItem[];
  loading: boolean;
  error: string | null;
  openingStatementId: string | null;
  onRefresh: () => void | Promise<void>;
  onOpenStatement: (
    statement: StatementHistoryItem,
  ) => void | Promise<void>;
  onDeleteStatement: (
    statement: StatementHistoryItem,
  ) => void | Promise<void>;
  onClearHistory: () => void | Promise<void>;
  deletingStatementId: string | null;
  clearingHistory: boolean;
}

function formatStatus(status: string): string {
  return status.replaceAll("_", " ");
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  const kilobytes = bytes / 1024;

  if (kilobytes < 1024) {
    return `${kilobytes.toFixed(1)} KB`;
  }

  return `${(kilobytes / 1024).toFixed(2)} MB`;
}

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Unknown date";
  }

  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function getStatusClass(status: string): string {
  if (
    status === "completed" ||
    status === "reconciled"
  ) {
    return styles.statusCompleted;
  }

  if (
    status === "review_required" ||
    status === "not_reconciled"
  ) {
    return styles.statusReview;
  }

  if (status === "failed") {
    return styles.statusFailed;
  }

  return styles.statusUploaded;
}

function getStatusIcon(status: string) {
  if (
    status === "completed" ||
    status === "reconciled"
  ) {
    return <CheckCircle2 size={15} />;
  }

  if (
    status === "review_required" ||
    status === "not_reconciled"
  ) {
    return <ShieldAlert size={15} />;
  }

  if (status === "failed") {
    return <AlertCircle size={15} />;
  }

  return <Clock3 size={15} />;
}

export function StatementHistoryPanel({
  statements,
  loading,
  error,
  openingStatementId,
  onRefresh,
  onOpenStatement,
  onDeleteStatement,
  onClearHistory,
  deletingStatementId,
  clearingHistory,
}: StatementHistoryPanelProps) {
  const [searchValue, setSearchValue] = useState("");
  const [filter, setFilter] =
    useState<HistoryFilter>("all");

  const filteredStatements = useMemo(() => {
    const query = searchValue.trim().toLowerCase();

    return statements.filter((statement) => {
      const matchesFilter =
        filter === "all" ||
        statement.status === filter;

      const searchableText = [
        statement.original_filename,
        statement.status,
        statement.processing_status,
        statement.reconciliation_status,
        statement.error_code,
      ]
        .filter(
          (value): value is string =>
            typeof value === "string" &&
            value.length > 0,
        )
        .join(" ")
        .toLowerCase();

      const matchesSearch =
        !query || searchableText.includes(query);

      return matchesFilter && matchesSearch;
    });
  }, [filter, searchValue, statements]);

  function openStatement(
    statement: StatementHistoryItem,
  ): void {
    if (
      !statement.has_result ||
      openingStatementId !== null
    ) {
      return;
    }

    void onOpenStatement(statement);
  }

  function deleteStatement(
    statement: StatementHistoryItem,
  ): void {
    if (
      deletingStatementId !== null ||
      clearingHistory ||
      openingStatementId !== null
    ) {
      return;
    }

    const confirmed = window.confirm(
      `Delete "${statement.original_filename}"?\n\nThis permanently removes the stored PDF, result data, and history record.`,
    );

    if (!confirmed) {
      return;
    }

    void onDeleteStatement(statement);
  }

  function clearHistory(): void {
    if (
      statements.length === 0 ||
      deletingStatementId !== null ||
      clearingHistory ||
      openingStatementId !== null
    ) {
      return;
    }

    const confirmed = window.confirm(
      `Clear all ${statements.length} statement records?\n\nThis permanently deletes every stored PDF, result, and history record. This cannot be undone.`,
    );

    if (!confirmed) {
      return;
    }

    void onClearHistory();
  }

  return (
    <div className={styles.historyPage}>
      <header className={styles.historyHeader}>
        <div>
          <span>Statement history</span>

          <h1>
            Uploaded and processed statements
          </h1>

          <p>
            Review stored uploads, processing states,
            transaction counts, reconciliation results,
            and extraction warnings. Select a processed
            statement to reopen its saved workspace.
          </p>
        </div>

        <div className={styles.headerActions}>
          <button
            type="button"
            className={styles.refreshButton}
            onClick={() => void onRefresh()}
            disabled={
              loading ||
              clearingHistory ||
              deletingStatementId !== null ||
              openingStatementId !== null
            }
          >
            <RefreshCw
              size={17}
              className={
                loading
                  ? styles.spinning
                  : undefined
              }
            />

            Refresh
          </button>

          <button
            type="button"
            className={styles.clearButton}
            onClick={clearHistory}
            disabled={
              statements.length === 0 ||
              clearingHistory ||
              deletingStatementId !== null ||
              openingStatementId !== null
            }
          >
            {clearingHistory ? (
              <LoaderCircle
                className={styles.spinning}
                size={17}
              />
            ) : (
              <Trash2 size={17} />
            )}

            {clearingHistory ? "Clearing…" : "Clear history"}
          </button>
        </div>
      </header>

      <section className={styles.historyToolbar}>
        <label className={styles.searchBox}>
          <Search size={18} />

          <input
            type="search"
            value={searchValue}
            onChange={(event) =>
              setSearchValue(event.target.value)
            }
            placeholder="Search by filename or status"
          />
        </label>

        <div className={styles.filterButtons}>
          {(
            [
              ["all", "All"],
              ["uploaded", "Uploaded"],
              ["completed", "Completed"],
              ["review_required", "Review"],
              ["failed", "Failed"],
            ] as const
          ).map(([value, label]) => (
            <button
              type="button"
              key={value}
              className={
                filter === value
                  ? styles.filterActive
                  : styles.filterButton
              }
              onClick={() => setFilter(value)}
            >
              {label}
            </button>
          ))}
        </div>
      </section>

      {error && (
        <section className={styles.errorState}>
          <AlertCircle size={21} />

          <div>
            <strong>
              History could not be loaded
            </strong>

            <span>{error}</span>
          </div>
        </section>
      )}

      {loading && statements.length === 0 ? (
        <section className={styles.loadingState}>
          <LoaderCircle
            className={styles.spinning}
            size={28}
          />

          <strong>
            Loading statement history
          </strong>
        </section>
      ) : filteredStatements.length === 0 ? (
        <section className={styles.emptyState}>
          <FileText size={31} />

          <strong>No matching statements</strong>

          <p>
            Try another search term or select a
            different status filter.
          </p>
        </section>
      ) : (
        <section className={styles.tableCard}>
          <div className={styles.resultSummary}>
            Showing {filteredStatements.length} of{" "}
            {statements.length} records
          </div>

          <div className={styles.tableWrapper}>
            <table className={styles.historyTable}>
              <thead>
                <tr>
                  <th>Statement</th>
                  <th>Status</th>
                  <th>Transactions</th>
                  <th>Reconciliation</th>
                  <th>Warnings</th>
                  <th>Uploaded</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {filteredStatements.map(
                  (statement) => {
                    const canOpen =
                      statement.has_result;

                    const isOpening =
                      openingStatementId ===
                      statement.statement_id;

                    const isDeleting =
                      deletingStatementId ===
                      statement.statement_id;

                    return (
                      <tr
                        key={statement.statement_id}
                      >
                        <td>
                          <button
                            type="button"
                            className={styles.fileCell}
                            onClick={() =>
                              openStatement(statement)
                            }
                            disabled={
                              !canOpen ||
                              openingStatementId !== null
                            }
                            title={
                              canOpen
                                ? "Open stored statement"
                                : "This statement does not have a stored result"
                            }
                            aria-label={
                              canOpen
                                ? `Open ${statement.original_filename}`
                                : `${statement.original_filename} has no stored result`
                            }
                            style={{
                              width: "100%",
                              border: 0,
                              padding: 0,
                              background: "transparent",
                              textAlign: "left",
                              cursor: canOpen
                                ? "pointer"
                                : "default",
                              opacity: canOpen ? 1 : 0.7,
                            }}
                          >
                            <span
                              className={styles.fileIcon}
                            >
                              {isOpening ? (
                                <LoaderCircle
                                  className={
                                    styles.spinning
                                  }
                                  size={18}
                                />
                              ) : (
                                <FileText size={18} />
                              )}
                            </span>

                            <div>
                              <strong>
                                {
                                  statement.original_filename
                                }
                              </strong>

                              <span>
                                {formatFileSize(
                                  statement.file_size_bytes,
                                )}
                              </span>

                              <small>
                                {isOpening
                                  ? "Opening statement…"
                                  : statement.statement_id}
                              </small>
                            </div>
                          </button>
                        </td>

                        <td>
                          <span
                            className={`${styles.statusBadge} ${getStatusClass(
                              statement.status,
                            )}`}
                          >
                            {getStatusIcon(
                              statement.status,
                            )}

                            {formatStatus(
                              statement.status,
                            )}
                          </span>

                          {statement.error_code && (
                            <small
                              className={
                                styles.errorCode
                              }
                            >
                              {formatStatus(
                                statement.error_code,
                              )}
                            </small>
                          )}
                        </td>

                        <td>
                          <strong
                            className={
                              styles.numericValue
                            }
                          >
                            {statement.transaction_count ??
                              "—"}
                          </strong>
                        </td>

                        <td>
                          <span
                            className={
                              styles.reconciliationValue
                            }
                          >
                            {statement.reconciliation_status
                              ? formatStatus(
                                  statement.reconciliation_status,
                                )
                              : "Not processed"}
                          </span>
                        </td>

                        <td>
                          <span
                            className={
                              statement.warning_count >
                              0
                                ? styles.warningCount
                                : styles.zeroWarnings
                            }
                          >
                            {
                              statement.warning_count
                            }
                          </span>
                        </td>

                        <td>
                          <span
                            className={
                              styles.dateValue
                            }
                          >
                            {formatDate(
                              statement.uploaded_at,
                            )}
                          </span>
                        </td>

                        <td>
                          <button
                            type="button"
                            className={styles.deleteButton}
                            onClick={() =>
                              deleteStatement(statement)
                            }
                            disabled={
                              isDeleting ||
                              clearingHistory ||
                              deletingStatementId !== null ||
                              openingStatementId !== null
                            }
                            aria-label={`Delete ${statement.original_filename}`}
                            title="Delete statement"
                          >
                            {isDeleting ? (
                              <LoaderCircle
                                className={styles.spinning}
                                size={16}
                              />
                            ) : (
                              <Trash2 size={16} />
                            )}
                          </button>
                        </td>
                      </tr>
                    );
                  },
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}