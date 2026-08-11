"use client";

import {
  AlertTriangle,
  Building2,
  CalendarDays,
  CheckCircle2,
  CircleDollarSign,
  CreditCard,
  FileJson,
  Landmark,
  Route,
  Rows3,
  Scale,
  WalletCards,
} from "lucide-react";

import type { StatementProcessingResponse } from "@/lib/api";

interface ProcessingResultProps {
  response: StatementProcessingResponse;
}

interface DetailItem {
  label: string;
  value: string;
}

function asRecord(value: unknown): Record<string, unknown> | null {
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
  targetKeys: string[],
): unknown {
  const record = asRecord(value);

  if (!record) {
    return undefined;
  }

  for (const key of targetKeys) {
    if (key in record) {
      return record[key];
    }
  }

  for (const nestedValue of Object.values(record)) {
    const foundValue = findValue(
      nestedValue,
      targetKeys,
    );

    if (foundValue !== undefined) {
      return foundValue;
    }
  }

  return undefined;
}

function displayValue(
  value: unknown,
  fallback = "Not available",
): string {
  if (
    value === null ||
    value === undefined ||
    value === ""
  ) {
    return fallback;
  }

  if (
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
  ) {
    return String(value);
  }

  return fallback;
}

function formatLabel(value: string): string {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function formatMoney(
  value: unknown,
  currency: unknown,
): string {
  const normalizedValue = displayValue(value, "");

  if (!normalizedValue) {
    return "Not available";
  }

  const currencyCode = displayValue(currency, "");

  return currencyCode
    ? `${currencyCode} ${normalizedValue}`
    : normalizedValue;
}

function normalizeWarnings(
  response: StatementProcessingResponse,
): string[] {
  if (response.warnings.length > 0) {
    return response.warnings;
  }

  const resultWarnings = findValue(
    response.result,
    [
      "warnings",
      "metadata_warnings",
      "review_warnings",
    ],
  );

  if (!Array.isArray(resultWarnings)) {
    return [];
  }

  return resultWarnings.map(String);
}

export function ProcessingResult({
  response,
}: ProcessingResultProps) {
  const result = response.result ?? {};

  const extractionRoute =
    findValue(response.extraction_routing, [
      "route",
      "selected_route",
      "extraction_route",
    ]) ??
    findValue(result, [
      "extraction_route",
      "selected_route",
      "route",
    ]);

  const transactions = findValue(
    result,
    ["transactions"],
  );

  const transactionCount =
    findValue(result, [
      "transaction_count",
      "final_transaction_count",
    ]) ??
    (Array.isArray(transactions)
      ? transactions.length
      : undefined);

  const reconciliationStatus = findValue(
    result,
    [
      "reconciliation_status",
      "status",
    ],
  );

  const currency = findValue(
    result,
    ["currency", "currency_code"],
  );

  const bankName = findValue(
    result,
    ["bank_name", "institution_name"],
  );

  const country = findValue(
    result,
    ["country_code", "country"],
  );

  const accountHolder = findValue(
    result,
    [
      "account_holder_name",
      "account_name",
      "customer_name",
    ],
  );

  const accountNumber = findValue(
    result,
    [
      "masked_account_number",
      "account_number_masked",
      "account_identifier",
    ],
  );

  const accountType = findValue(
    result,
    ["account_type"],
  );

  const statementStartDate = findValue(
    result,
    [
      "statement_start_date",
      "start_date",
      "period_start",
    ],
  );

  const statementEndDate = findValue(
    result,
    [
      "statement_end_date",
      "end_date",
      "period_end",
    ],
  );

  const openingBalance = findValue(
    result,
    ["opening_balance"],
  );

  const closingBalance = findValue(
    result,
    [
      "closing_balance",
      "reported_closing_balance",
    ],
  );

  const calculatedClosingBalance = findValue(
    result,
    ["calculated_closing_balance"],
  );

  const totalDebits = findValue(
    result,
    [
      "total_debits",
      "debit_total",
    ],
  );

  const totalCredits = findValue(
    result,
    [
      "total_credits",
      "credit_total",
    ],
  );

  const balanceDifference = findValue(
    result,
    [
      "balance_difference",
      "difference",
    ],
  );

  const balancesChecked = findValue(
    result,
    [
      "running_balances_checked",
      "running_balance_checks",
    ],
  );

  const balancesMatched = findValue(
    result,
    [
      "running_balances_matched",
      "running_balance_matches",
    ],
  );

  const balanceMismatches = findValue(
    result,
    [
      "running_balance_mismatches",
      "balance_mismatch_count",
    ],
  );

  const warnings = normalizeWarnings(response);

  const metadataDetails: DetailItem[] = [
    {
      label: "Bank",
      value: displayValue(bankName),
    },
    {
      label: "Country",
      value: displayValue(country),
    },
    {
      label: "Currency",
      value: displayValue(currency),
    },
    {
      label: "Account holder",
      value: displayValue(accountHolder),
    },
    {
      label: "Masked account",
      value: displayValue(accountNumber),
    },
    {
      label: "Account type",
      value: displayValue(accountType),
    },
    {
      label: "Statement start",
      value: displayValue(statementStartDate),
    },
    {
      label: "Statement end",
      value: displayValue(statementEndDate),
    },
  ];

  const reconciliationDetails: DetailItem[] = [
    {
      label: "Opening balance",
      value: formatMoney(openingBalance, currency),
    },
    {
      label: "Total credits",
      value: formatMoney(totalCredits, currency),
    },
    {
      label: "Total debits",
      value: formatMoney(totalDebits, currency),
    },
    {
      label: "Reported closing",
      value: formatMoney(closingBalance, currency),
    },
    {
      label: "Calculated closing",
      value: formatMoney(
        calculatedClosingBalance,
        currency,
      ),
    },
    {
      label: "Difference",
      value: formatMoney(balanceDifference, currency),
    },
    {
      label: "Balances checked",
      value: displayValue(balancesChecked, "0"),
    },
    {
      label: "Balances matched",
      value: displayValue(balancesMatched, "0"),
    },
    {
      label: "Mismatches",
      value: displayValue(balanceMismatches, "0"),
    },
  ];

  const isCompleted =
    response.processing_status === "completed";

  return (
    <section className="result-workspace">
      <div className="result-header">
        <div>
          <span className="section-label">
            Processing result
          </span>

          <h2>Statement analysis complete</h2>
        </div>

        <span
          className={`result-status ${
            isCompleted
              ? "result-status-completed"
              : "result-status-review"
          }`}
        >
          {isCompleted ? (
            <CheckCircle2 size={15} />
          ) : (
            <AlertTriangle size={15} />
          )}

          {formatLabel(response.processing_status)}
        </span>
      </div>

      <div className="result-metrics">
        <article className="result-metric">
          <Route size={20} />

          <div>
            <span>Extraction route</span>
            <strong>
              {formatLabel(
                displayValue(extractionRoute),
              )}
            </strong>
          </div>
        </article>

        <article className="result-metric">
          <Rows3 size={20} />

          <div>
            <span>Transactions</span>
            <strong>
              {displayValue(transactionCount, "0")}
            </strong>
          </div>
        </article>

        <article className="result-metric">
          <Scale size={20} />

          <div>
            <span>Reconciliation</span>
            <strong>
              {formatLabel(
                displayValue(reconciliationStatus),
              )}
            </strong>
          </div>
        </article>

        <article className="result-metric">
          <AlertTriangle size={20} />

          <div>
            <span>Warnings</span>
            <strong>{warnings.length}</strong>
          </div>
        </article>
      </div>

      <div className="result-sections">
        <section className="result-detail-card">
          <div className="result-detail-heading">
            <Landmark size={20} />

            <div>
              <span className="section-label">
                Statement metadata
              </span>

              <h3>Account and period details</h3>
            </div>
          </div>

          <div className="result-detail-grid">
            {metadataDetails.map((item) => (
              <div
                className="result-detail-item"
                key={item.label}
              >
                <span>{item.label}</span>
                <strong>{item.value}</strong>
              </div>
            ))}
          </div>
        </section>

        <section className="result-detail-card">
          <div className="result-detail-heading">
            <CircleDollarSign size={20} />

            <div>
              <span className="section-label">
                Financial reconciliation
              </span>

              <h3>Balance validation summary</h3>
            </div>
          </div>

          <div className="result-detail-grid">
            {reconciliationDetails.map((item) => (
              <div
                className="result-detail-item"
                key={item.label}
              >
                <span>{item.label}</span>
                <strong>{item.value}</strong>
              </div>
            ))}
          </div>
        </section>
      </div>

      <div className="result-summary-strip">
        <div>
          <Building2 size={17} />
          <span>{displayValue(bankName)}</span>
        </div>

        <div>
          <CreditCard size={17} />
          <span>{displayValue(accountNumber)}</span>
        </div>

        <div>
          <CalendarDays size={17} />
          <span>
            {displayValue(statementStartDate)} —{" "}
            {displayValue(statementEndDate)}
          </span>
        </div>

        <div>
          <WalletCards size={17} />
          <span>
            {formatMoney(closingBalance, currency)}
          </span>
        </div>
      </div>

      {warnings.length > 0 && (
        <div className="warning-panel">
          <div className="warning-panel-heading">
            <AlertTriangle size={18} />
            <strong>Review warnings</strong>
          </div>

          <ul>
            {warnings.map((warning, index) => (
              <li key={`${warning}-${index}`}>
                {formatLabel(warning)}
              </li>
            ))}
          </ul>
        </div>
      )}

      <details className="json-panel">
        <summary>
          <FileJson size={18} />
          View structured JSON
        </summary>

        <pre>{JSON.stringify(response, null, 2)}</pre>
      </details>
    </section>
  );
}