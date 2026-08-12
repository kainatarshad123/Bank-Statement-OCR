"use client";

import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Edit3,
  Eye,
  FileJson,
  FileSpreadsheet,
  FileText,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import styles from "@/components/statement-workspace.module.css";
import {
  addStatementTransaction,
  correctStatementTransaction,
  deleteStatementTransaction,
  getStoredStatementResult,
} from "@/lib/api";
import type {
  StatementProcessingResponse,
  StatementTransaction,
  TransactionAdditionRequest,
  TransactionCorrectionRequest,
} from "@/lib/api";

const PdfPreviewModal = dynamic(
  () =>
    import("@/components/pdf-preview-modal").then(
      (module) => module.PdfPreviewModal,
    ),
  {
    ssr: false,
  },
);

interface StatementWorkspaceProps {
  file: File;
  response: StatementProcessingResponse;
}

interface TransactionSource {
  page_number: number | null;
  extraction_method: string | null;
  raw_text: string | null;
  bounding_box: {
    x0: number;
    y0: number;
    x1: number;
    y1: number;
  } | null;
}

interface EditableTransaction {
  id: string;
  transactionIndex: number | null;
  date: string;
  description: string;
  debit: string;
  credit: string;
  balance: string;
  type: "debit" | "credit";
  confidence: number | null;
  source: TransactionSource;
}

function asRecord(
  value: unknown,
): Record<string, unknown> | null {
  if (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  ) {
    return value as Record<string, unknown>;
  }

  return null;
}

function findValue(
  value: unknown,
  targetKey: string,
): unknown {
  if (Array.isArray(value)) {
    for (const item of value) {
      const result = findValue(
        item,
        targetKey,
      );

      if (result !== undefined) {
        return result;
      }
    }

    return undefined;
  }

  const record = asRecord(value);

  if (!record) {
    return undefined;
  }

  if (targetKey in record) {
    return record[targetKey];
  }

  for (const nestedValue of Object.values(record)) {
    const result = findValue(
      nestedValue,
      targetKey,
    );

    if (result !== undefined) {
      return result;
    }
  }

  return undefined;
}

function findFirstValue(
  value: unknown,
  keys: string[],
): unknown {
  for (const key of keys) {
    const result = findValue(
      value,
      key,
    );

    if (
      result !== undefined &&
      result !== null &&
      result !== ""
    ) {
      return result;
    }
  }

  return undefined;
}

function unwrapValue(
  value: unknown,
): unknown {
  const record = asRecord(value);

  if (
    record &&
    "value" in record
  ) {
    return record.value;
  }

  return value;
}

function displayText(
  value: unknown,
  fallback = "Not available",
): string {
  const unwrapped = unwrapValue(value);

  if (
    unwrapped === undefined ||
    unwrapped === null ||
    unwrapped === ""
  ) {
    return fallback;
  }

  if (
    typeof unwrapped === "string" ||
    typeof unwrapped === "number" ||
    typeof unwrapped === "boolean"
  ) {
    return String(unwrapped);
  }

  return fallback;
}

function normalizeMoney(
  value: unknown,
): string {
  const unwrapped = unwrapValue(value);

  if (
    unwrapped === undefined ||
    unwrapped === null ||
    unwrapped === ""
  ) {
    return "";
  }

  return String(unwrapped)
    .replaceAll(",", "")
    .replace(/[^\d.-]/g, "");
}

function formatMoney(
  value: string,
  currency: string,
): string {
  if (!value) {
    return "—";
  }

  const amount = Number(value);

  if (!Number.isFinite(amount)) {
    return value;
  }

  try {
    return new Intl.NumberFormat(
      "en-US",
      {
        style: "currency",
        currency:
          currency.length === 3
            ? currency
            : "USD",
        minimumFractionDigits: 2,
      },
    ).format(amount);
  } catch {
    return amount.toFixed(2);
  }
}

function normalizeSource(
  value: unknown,
): TransactionSource {
  const source =
    asRecord(value) ?? {};

  const boundingBox =
    asRecord(
      source.bounding_box,
    );

  const pageNumber =
    typeof source.page_number === "number"
      ? source.page_number
      : null;

  const extractionMethod =
    typeof source.extraction_method === "string"
      ? source.extraction_method
      : null;

  const rawText =
    typeof source.raw_text === "string"
      ? source.raw_text
      : typeof source.source_text === "string"
        ? source.source_text
        : null;

  const normalizedBoundingBox =
    boundingBox &&
    typeof boundingBox.x0 === "number" &&
    typeof boundingBox.y0 === "number" &&
    typeof boundingBox.x1 === "number" &&
    typeof boundingBox.y1 === "number"
      ? {
          x0: boundingBox.x0,
          y0: boundingBox.y0,
          x1: boundingBox.x1,
          y1: boundingBox.y1,
        }
      : null;

  return {
    page_number: pageNumber,
    extraction_method: extractionMethod,
    raw_text: rawText,
    bounding_box: normalizedBoundingBox,
  };
}

function normalizeTransactions(
  result: unknown,
): EditableTransaction[] {
  const rawTransactions =
    findFirstValue(
      result,
      ["transactions"],
    );

  if (!Array.isArray(rawTransactions)) {
    return [];
  }

  return rawTransactions.map(
    (item, index) => {
      const record =
        asRecord(item) ?? {};

      const debit =
        normalizeMoney(record.debit);

      const credit =
        normalizeMoney(record.credit);

      const rawType = displayText(
        findFirstValue(
          record,
          [
            "type",
            "transaction_type",
          ],
        ),
        "",
      ).toLowerCase();

      const type:
        | "debit"
        | "credit" =
        rawType === "credit" ||
        (!debit && Boolean(credit))
          ? "credit"
          : "debit";

      const confidenceValue =
        findFirstValue(
          record,
          ["confidence"],
        );

      return {
        id: String(
          findFirstValue(
            record,
            [
              "id",
              "transaction_id",
              "transaction_index",
            ],
          ) ??
            `transaction-${index + 1}`,
        ),

        transactionIndex: (() => {
          const value = findFirstValue(
            record,
            [
              "transaction_index",
              "sequence_number",
            ],
          );

          const parsed =
            typeof value === "number"
              ? value
              : Number(value);

          return Number.isInteger(parsed) &&
            parsed > 0
            ? parsed
            : null;
        })(),

        date: displayText(
          findFirstValue(
            record,
            [
              "date",
              "transaction_date",
              "raw_date",
            ],
          ),
          "",
        ),

        description: displayText(
          findFirstValue(
            record,
            [
              "description",
              "raw_description",
            ],
          ),
          "Transaction",
        ),

        debit,
        credit,

        balance: normalizeMoney(
          record.balance,
        ),

        type,

        confidence:
          typeof confidenceValue === "number"
            ? confidenceValue
            : null,

        source: normalizeSource(
          record.source,
        ),
      };
    },
  );
}

function toPreviewTransaction(
  transaction: EditableTransaction,
): StatementTransaction {
  const previewPayload = {
    id: transaction.id,
    transaction_index:
      transaction.transactionIndex ?? transaction.id,
    date: transaction.date,
    transaction_date: transaction.date,
    description:
      transaction.description,
    raw_description:
      transaction.description,
    debit:
      transaction.debit || null,
    credit:
      transaction.credit || null,
    balance:
      transaction.balance || null,
    amount:
      transaction.type === "credit"
        ? transaction.credit
        : transaction.debit,
    type: transaction.type,
    transaction_type:
      transaction.type,
    confidence:
      transaction.confidence,
    source:
      transaction.source,
  };

  return previewPayload as unknown as StatementTransaction;
}

function escapeCsv(
  value: string,
): string {
  return `"${value.replaceAll(
    '"',
    '""',
  )}"`;
}

function downloadTextFile(
  content: string,
  filename: string,
  contentType: string,
): void {
  const blob = new Blob(
    [content],
    {
      type: contentType,
    },
  );

  const url =
    URL.createObjectURL(blob);

  const anchor =
    document.createElement("a");

  anchor.href = url;
  anchor.download = filename;
  anchor.style.display = "none";

  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();

  window.setTimeout(
    () => URL.revokeObjectURL(url),
    0,
  );
}

export function StatementWorkspace({
  file,
  response,
}: StatementWorkspaceProps) {
  const [
    currentResponse,
    setCurrentResponse,
  ] = useState(response);

  useEffect(() => {
    setCurrentResponse(response);
  }, [response]);

  const result = useMemo(
    () => currentResponse.result ?? {},
    [currentResponse.result],
  );

  const initialTransactions = useMemo(
    () => normalizeTransactions(result),
    [result],
  );

  const [
    transactions,
    setTransactions,
  ] =
    useState<EditableTransaction[]>(
      initialTransactions,
    );

  useEffect(() => {
    setTransactions(initialTransactions);
  }, [initialTransactions]);

  const [
    searchValue,
    setSearchValue,
  ] = useState("");

  const [
    selectedTransaction,
    setSelectedTransaction,
  ] =
    useState<EditableTransaction | null>(
      null,
    );

  const [
    editingTransaction,
    setEditingTransaction,
  ] =
    useState<EditableTransaction | null>(
      null,
    );

  const [
    isSavingTransaction,
    setIsSavingTransaction,
  ] = useState(false);

  const [
    deletingTransactionId,
    setDeletingTransactionId,
  ] = useState<string | null>(null);

  const [
    pdfPreviewOpen,
    setPdfPreviewOpen,
  ] = useState(false);

  const metadata =
    findFirstValue(
      result,
      ["metadata"],
    ) ?? result;

  const reconciliation =
    findFirstValue(
      result,
      ["reconciliation"],
    ) ?? result;

  const bankName = displayText(
    findFirstValue(
      metadata,
      [
        "bank_name",
        "bank",
        "institution_name",
      ],
    ),
  );

  const accountNumber =
    displayText(
      findFirstValue(
        metadata,
        [
          "masked_account_number",
          "account_number",
          "account",
        ],
      ),
    );

  const accountType =
    displayText(
      findFirstValue(
        metadata,
        ["account_type"],
      ),
      "Bank statement",
    );

  const statementStart =
    displayText(
      findFirstValue(
        metadata,
        [
          "statement_start_date",
          "start_date",
        ],
      ),
      "",
    );

  const statementEnd =
    displayText(
      findFirstValue(
        metadata,
        [
          "statement_end_date",
          "end_date",
        ],
      ),
      "",
    );

  const period =
    statementStart || statementEnd
      ? `${statementStart || "—"} – ${
          statementEnd || "—"
        }`
      : "—";

  const currency = displayText(
    findFirstValue(
      metadata,
      ["currency"],
    ),
    "USD",
  );

  const openingBalance =
    normalizeMoney(
      findFirstValue(
        reconciliation,
        ["opening_balance"],
      ) ??
        findFirstValue(
          metadata,
          ["opening_balance"],
        ),
    );

  const closingBalance =
    normalizeMoney(
      findFirstValue(
        reconciliation,
        ["closing_balance"],
      ) ??
        findFirstValue(
          metadata,
          ["closing_balance"],
        ),
    );

  const calculatedClosing =
    normalizeMoney(
      findFirstValue(
        reconciliation,
        [
          "calculated_closing_balance",
        ],
      ),
    );

  const balanceDifference =
    normalizeMoney(
      findFirstValue(
        reconciliation,
        [
          "balance_difference",
          "difference",
        ],
      ),
    );

  const reconciliationStatus =
    displayText(
      findFirstValue(
        reconciliation,
        [
          "status",
          "reconciliation_status",
        ],
      ),
      currentResponse.processing_status,
    ).toLowerCase();

  const isReconciled =
    reconciliationStatus ===
      "reconciled" ||
    findFirstValue(
      reconciliation,
      ["is_reconciled"],
    ) === true;

  const warnings =
    currentResponse.warnings.length > 0
      ? currentResponse.warnings
      : (() => {
          const value =
            findFirstValue(
              result,
              ["warnings"],
            );

          return Array.isArray(value)
            ? value.map(String)
            : [];
        })();

  const filteredTransactions =
    useMemo(() => {
      const query = searchValue
        .trim()
        .toLowerCase();

      if (!query) {
        return transactions;
      }

      return transactions.filter(
        (transaction) =>
          [
            transaction.date,
            transaction.description,
            transaction.debit,
            transaction.credit,
            transaction.balance,
            transaction.type,
          ]
            .join(" ")
            .toLowerCase()
            .includes(query),
      );
    }, [
      searchValue,
      transactions,
    ]);

  function handleCsvDownload(): void {
    const rows = [
      [
        "Date",
        "Description",
        "Debit",
        "Credit",
        "Balance",
        "Type",
      ],

      ...transactions.map(
        (transaction) => [
          transaction.date,
          transaction.description,
          transaction.debit,
          transaction.credit,
          transaction.balance,
          transaction.type,
        ],
      ),
    ];

    const csv = rows
      .map((row) =>
        row
          .map(escapeCsv)
          .join(","),
      )
      .join("\r\n");

    downloadTextFile(
      csv,
      `${file.name.replace(
        /\.pdf$/i,
        "",
      )}-transactions.csv`,
      "text/csv;charset=utf-8",
    );
  }

  function handleJsonDownload(): void {
    downloadTextFile(
      JSON.stringify(
        {
          ...currentResponse,
          edited_transactions:
            transactions,
        },
        null,
        2,
      ),
      `${file.name.replace(
        /\.pdf$/i,
        "",
      )}-result.json`,
      "application/json;charset=utf-8",
    );
  }

  async function removeTransaction(
    transaction: EditableTransaction,
  ): Promise<void> {
    const transactionIndex =
      transaction.transactionIndex;

    if (transactionIndex === null) {
      setTransactions((current) =>
        current.filter(
          (candidate) =>
            candidate.id !== transaction.id,
        ),
      );

      return;
    }

    const confirmed = window.confirm(
      `Delete "${transaction.description}"?\n\n` +
        "This will permanently remove the transaction " +
        "from the processed statement and rerun reconciliation.",
    );

    if (!confirmed) {
      return;
    }

    setDeletingTransactionId(
      transaction.id,
    );

    try {
      await deleteStatementTransaction(
        currentResponse.statement_id,
        transactionIndex,
        {
          reason:
            "Deleted in Recon review workspace.",
        },
      );

      const refreshed =
        await getStoredStatementResult(
          currentResponse.statement_id,
        );

      setCurrentResponse(refreshed);

      setTransactions(
        normalizeTransactions(
          refreshed.result ?? {},
        ),
      );

      if (
        selectedTransaction?.id ===
        transaction.id
      ) {
        setSelectedTransaction(null);
        setPdfPreviewOpen(false);
      }

      if (
        editingTransaction?.id ===
        transaction.id
      ) {
        setEditingTransaction(null);
      }
    } catch (error) {
      window.alert(
        error instanceof Error
          ? error.message
          : "The transaction could not be deleted.",
      );
    } finally {
      setDeletingTransactionId(null);
    }
  }

  function createTransaction(): void {
    setEditingTransaction({
      id: `manual-${Date.now()}`,
      transactionIndex: null,
      date: "",
      description: "",
      debit: "",
      credit: "",
      balance: "",
      type: "debit",
      confidence: null,
      source: {
        page_number: null,
        extraction_method:
          "manual",
        raw_text: null,
        bounding_box: null,
      },
    });
  }

  async function saveTransaction(
    updated: EditableTransaction,
  ): Promise<void> {
    const original = editingTransaction;

    if (!original) {
      return;
    }

    const isNewTransaction =
      updated.transactionIndex === null;

    if (isNewTransaction) {
      const transactionDate =
        updated.date.trim();

      const description =
        updated.description.trim();

      const debit =
        updated.debit.trim();

      const credit =
        updated.credit.trim();

      const balance =
        updated.balance.trim();

      if (!transactionDate) {
        window.alert(
          "Enter a transaction date before saving.",
        );
        return;
      }

      if (!description) {
        window.alert(
          "Enter a transaction description before saving.",
        );
        return;
      }

      if (!debit && !credit) {
        window.alert(
          "Enter either a debit or credit amount before saving.",
        );
        return;
      }

      if (debit && credit) {
        window.alert(
          "A transaction cannot contain both debit and credit.",
        );
        return;
      }

      const addition:
        TransactionAdditionRequest = {
          transaction_date:
            transactionDate,
          description,
          debit:
            debit || null,
          credit:
            credit || null,
          balance:
            balance || null,
          reason:
            "Added in Recon review workspace.",
        };

      setIsSavingTransaction(true);

      try {
        await addStatementTransaction(
          currentResponse.statement_id,
          addition,
        );

        const refreshed =
          await getStoredStatementResult(
            currentResponse.statement_id,
          );

        setCurrentResponse(refreshed);
        setTransactions(
          normalizeTransactions(
            refreshed.result ?? {},
          ),
        );
        setEditingTransaction(null);
      } catch (error) {
        window.alert(
          error instanceof Error
            ? error.message
            : "The transaction could not be added.",
        );
      } finally {
        setIsSavingTransaction(false);
      }

      return;
    }

    const correction:
      TransactionCorrectionRequest = {};

    if (updated.date !== original.date) {
      correction.transaction_date =
        updated.date.trim() || null;
    }

    if (
      updated.description !==
      original.description
    ) {
      correction.description =
        updated.description.trim();
    }

    if (updated.debit !== original.debit) {
      correction.debit =
        updated.debit.trim() || null;
    }

    if (updated.credit !== original.credit) {
      correction.credit =
        updated.credit.trim() || null;
    }

    if (
      updated.balance !== original.balance
    ) {
      correction.balance =
        updated.balance.trim() || null;
    }

    if (
      Object.keys(correction).length === 0
    ) {
      window.alert(
        "Change at least one transaction field before saving.",
      );
      return;
    }

    correction.reason =
      "Corrected in Recon review workspace.";

    setIsSavingTransaction(true);

    try {
      await correctStatementTransaction(
        currentResponse.statement_id,
        updated.transactionIndex as number,
        correction,
      );

      const refreshed =
        await getStoredStatementResult(
          currentResponse.statement_id,
        );

      setCurrentResponse(refreshed);
      setTransactions(
        normalizeTransactions(
          refreshed.result ?? {},
        ),
      );
      setEditingTransaction(null);
    } catch (error) {
      window.alert(
        error instanceof Error
          ? error.message
          : "The transaction correction could not be saved.",
      );
    } finally {
      setIsSavingTransaction(false);
    }
  }

  function openPdfPreview(
    transaction?: EditableTransaction,
  ): void {
    if (
      transaction?.source.extraction_method ===
      "manual"
    ) {
      window.alert(
        "This transaction was added manually and has no PDF source evidence.",
      );
      return;
    }

    setSelectedTransaction(
      transaction ?? null,
    );

    setPdfPreviewOpen(true);
  }

  return (
    <section className={styles.workspace}>
      <header className={styles.statementHeader}>
        <div className={styles.fileIdentity}>
          <div className={styles.fileIcon}>
            <FileText size={22} />
          </div>

          <div>
            <strong>{file.name}</strong>
            <span>{bankName}</span>
          </div>
        </div>

        <div className={styles.headerActions}>
          <span
            className={
              currentResponse.processing_status ===
              "completed"
                ? styles.statusCompleted
                : styles.statusReview
            }
          >
            {currentResponse.processing_status.replaceAll(
              "_",
              " ",
            )}
          </span>

          <button
            type="button"
            onClick={() =>
              openPdfPreview()
            }
          >
            <Eye size={17} />
            Preview PDF
          </button>

          <button
            type="button"
            onClick={
              handleCsvDownload
            }
          >
            <FileSpreadsheet
              size={17}
            />
            CSV
          </button>

          <button
            type="button"
            onClick={
              handleJsonDownload
            }
          >
            <FileJson size={17} />
            JSON
          </button>
        </div>
      </header>

      <section className={styles.summaryCard}>
        <div>
          <span>Bank</span>
          <strong>{bankName}</strong>
        </div>

        <div>
          <span>Account</span>
          <strong>
            {accountNumber}
          </strong>
        </div>

        <div>
          <span>Account type</span>
          <strong>
            {accountType}
          </strong>
        </div>

        <div>
          <span>Period</span>
          <strong>{period}</strong>
        </div>

        <div>
          <span>
            Opening balance → Closing
          </span>

          <strong>
            {formatMoney(
              openingBalance,
              currency,
            )}{" "}
            →{" "}
            {formatMoney(
              closingBalance,
              currency,
            )}
          </strong>
        </div>
      </section>

      <section className={styles.successBanner}>
        <CheckCircle2 size={20} />

        <span>
          Found{" "}
          <strong>
            {transactions.length}
          </strong>{" "}
          transactions. Review and edit
          them before exporting.
        </span>
      </section>

      <section
        className={
          isReconciled
            ? styles.reconciledBanner
            : styles.mismatchBanner
        }
      >
        {isReconciled ? (
          <Check size={20} />
        ) : (
          <AlertTriangle size={20} />
        )}

        <span>
          {isReconciled ? (
            <>
              Reconciled — closing
              balance{" "}
              <strong>
                {formatMoney(
                  calculatedClosing ||
                    closingBalance,
                  currency,
                )}
              </strong>{" "}
              matches.
            </>
          ) : (
            <>
              Balance mismatch —
              difference{" "}
              <strong>
                {formatMoney(
                  balanceDifference,
                  currency,
                )}
              </strong>
              . Review transaction sides
              and amounts.
            </>
          )}
        </span>
      </section>

      {warnings.length > 0 && (
        <details className={styles.warningPanel}>
          <summary>
            <AlertTriangle size={19} />

            <span>
              {warnings.length} extraction
              warning
              {warnings.length === 1
                ? ""
                : "s"}
            </span>
          </summary>

          <ul>
            {warnings.map(
              (warning, index) => (
                <li
                  key={`${warning}-${index}`}
                >
                  {warning.replaceAll(
                    "_",
                    " ",
                  )}
                </li>
              ),
            )}
          </ul>
        </details>
      )}

      <section className={styles.transactionSection}>
        <div className={styles.transactionHeading}>
          <div>
            <h2>
              Transactions (
              {transactions.length})
            </h2>

            <p>
              Search, review, edit, add,
              or remove financial rows.
            </p>
          </div>

          <button
            type="button"
            className={styles.addButton}
            onClick={createTransaction}
          >
            <Plus size={17} />
            Add transaction
          </button>
        </div>

        <label className={styles.transactionSearch}>
          <Search size={18} />

          <input
            type="search"
            value={searchValue}
            onChange={(event) =>
              setSearchValue(
                event.target.value,
              )
            }
            placeholder="Search transactions"
          />
        </label>

        <div className={styles.tableWrapper}>
          <table className={styles.transactionTable}>
            <thead>
              <tr>
                <th>Date</th>
                <th>Description</th>
                <th>Debit</th>
                <th>Credit</th>
                <th>Balance</th>
                <th>Type</th>
                <th>Actions</th>
              </tr>
            </thead>

            <tbody>
              {filteredTransactions.length === 0 ? (
                <tr>
                  <td
                    colSpan={7}
                    className={styles.emptyTransactions}
                  >
                    No transactions match your search.
                  </td>
                </tr>
              ) : (
                filteredTransactions.map(
                  (transaction) => (
                    <tr key={transaction.id}>
                      <td>
                        {transaction.date ||
                          "—"}
                      </td>

                      <td>
                        <button
                          type="button"
                          className={styles.descriptionButton}
                          onClick={() =>
                            openPdfPreview(
                              transaction,
                            )
                          }
                        >
                          {transaction.description}
                        </button>
                      </td>

                      <td className={styles.debitAmount}>
                        {transaction.debit
                          ? formatMoney(
                              transaction.debit,
                              currency,
                            )
                          : "—"}
                      </td>

                      <td className={styles.creditAmount}>
                        {transaction.credit
                          ? formatMoney(
                              transaction.credit,
                              currency,
                            )
                          : "—"}
                      </td>

                      <td>
                        {formatMoney(
                          transaction.balance,
                          currency,
                        )}
                      </td>

                      <td>
                        <span
                          className={
                            transaction.type ===
                            "credit"
                              ? styles.creditBadge
                              : styles.debitBadge
                          }
                        >
                          {transaction.type}
                        </span>
                      </td>

                      <td>
                        <div className={styles.rowActions}>
                          <button
                            type="button"
                            onClick={() =>
                              setEditingTransaction(
                                transaction,
                              )
                            }
                            aria-label="Edit transaction"
                          >
                            <Edit3 size={17} />
                          </button>

                          <button
                            type="button"
                            className={styles.deleteButton}
                            disabled={
                              deletingTransactionId !==
                              null
                            }
                            onClick={() => {
                              void removeTransaction(
                                transaction,
                              );
                            }}
                            aria-label={
                              deletingTransactionId ===
                              transaction.id
                                ? "Deleting transaction"
                                : "Delete transaction"
                            }
                          >
                            <Trash2 size={17} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ),
                )
              )}
            </tbody>
          </table>
        </div>
      </section>

      <PdfPreviewModal
        file={file}
        open={pdfPreviewOpen}
        transaction={
          selectedTransaction
            ? toPreviewTransaction(
                selectedTransaction,
              )
            : null
        }
        onClose={() => {
          setPdfPreviewOpen(false);
          setSelectedTransaction(null);
        }}
      />

      {editingTransaction && (
        <TransactionEditor
          transaction={editingTransaction}
          saving={isSavingTransaction}
          onCancel={() =>
            setEditingTransaction(null)
          }
          onSave={saveTransaction}
        />
      )}
    </section>
  );
}

interface TransactionEditorProps {
  transaction: EditableTransaction;
  saving: boolean;
  onCancel: () => void;
  onSave: (
    transaction: EditableTransaction,
  ) => void | Promise<void>;
}

function TransactionEditor({
  transaction,
  saving,
  onCancel,
  onSave,
}: TransactionEditorProps) {
  const isNewTransaction =
    transaction.transactionIndex === null;

  const [
    draft,
    setDraft,
  ] = useState(transaction);

  function updateDraft(
    values: Partial<EditableTransaction>,
  ): void {
    setDraft((current) => ({
      ...current,
      ...values,
    }));
  }

  function changeType(
    nextType: "debit" | "credit",
  ): void {
    if (nextType === draft.type) {
      return;
    }

    if (nextType === "credit") {
      updateDraft({
        type: "credit",
        credit:
          draft.credit || draft.debit,
        debit: "",
      });

      return;
    }

    updateDraft({
      type: "debit",
      debit:
        draft.debit || draft.credit,
      credit: "",
    });
  }

  return (
    <div className={styles.editorBackdrop}>
      <section
        className={styles.editorModal}
        role="dialog"
        aria-modal="true"
        aria-label="Edit transaction"
      >
        <header>
          <div>
            <span>
              Transaction editor
            </span>

            <h2>
              {isNewTransaction
                ? "Add financial row"
                : "Edit financial row"}
            </h2>
          </div>

          <button
            type="button"
            onClick={onCancel}
            disabled={saving}
            aria-label="Close editor"
          >
            <X size={20} />
          </button>
        </header>

        <div className={styles.editorGrid}>
          <label>
            <span>Date</span>

            <input
              value={draft.date}
              disabled={saving}
              onChange={(event) =>
                updateDraft({
                  date:
                    event.target.value,
                })
              }
            />
          </label>

          <label>
            <span>Type</span>

            <select
              value={draft.type}
              onChange={(event) =>
                changeType(
                  event.target.value ===
                    "credit"
                    ? "credit"
                    : "debit",
                )
              }
              disabled={saving}
            >
              <option value="debit">
                Debit
              </option>

              <option value="credit">
                Credit
              </option>
            </select>
          </label>

          <label className={styles.fullField}>
            <span>Description</span>

            <textarea
              value={draft.description}
              disabled={saving}
              onChange={(event) =>
                updateDraft({
                  description:
                    event.target.value,
                })
              }
            />
          </label>

          <label>
            <span>Debit</span>

            <input
              inputMode="decimal"
              value={draft.debit}
              disabled={saving}
              onChange={(event) =>
                updateDraft({
                  debit:
                    event.target.value,
                })
              }
            />
          </label>

          <label>
            <span>Credit</span>

            <input
              inputMode="decimal"
              value={draft.credit}
              disabled={saving}
              onChange={(event) =>
                updateDraft({
                  credit:
                    event.target.value,
                })
              }
            />
          </label>

          <label>
            <span>Balance</span>

            <input
              inputMode="decimal"
              value={draft.balance}
              disabled={saving}
              onChange={(event) =>
                updateDraft({
                  balance:
                    event.target.value,
                })
              }
            />
          </label>
        </div>

        <footer>
          <button
            type="button"
            onClick={onCancel}
            disabled={saving}
          >
            Cancel
          </button>

          <button
            type="button"
            className={styles.saveButton}
            disabled={saving}
            onClick={() => {
              void onSave(draft);
            }}
          >
            {saving
              ? "Saving..."
              : isNewTransaction
                ? "Add transaction"
                : "Save transaction"}
          </button>
        </footer>
      </section>
    </div>
  );
}