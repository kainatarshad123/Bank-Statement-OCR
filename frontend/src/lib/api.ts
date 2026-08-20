function resolveApiBaseUrl(): string {
  const configured =
    process.env.NEXT_PUBLIC_API_BASE_URL?.trim();

  if (typeof window !== "undefined") {
    const browserHost = window.location.hostname;

    if (
      browserHost === "localhost" ||
      browserHost === "127.0.0.1"
    ) {
      return `http://${browserHost}:8000/api`;
    }
  }

  return (
    configured ||
    "http://127.0.0.1:8000/api"
  );
}

export const API_BASE_URL =
  resolveApiBaseUrl();

export type ProcessingStatus =
  | "completed"
  | "review_required"
  | "failed";

export interface StatementUploadResponse {
  statement_id: string;
  original_filename: string;
  stored_filename: string;
  content_type: string;
  file_size_bytes: number;
  sha256: string;
  status: string;
  uploaded_at: string;
}

export interface PipelineError {
  code?: string;
  message?: string;
  exception_type?: string | null;
  retryable?: boolean;
}

export interface BoundingBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  width?: number;
  height?: number;
}

export interface TransactionSource {
  page_number: number | null;
  bounding_box: BoundingBox | null;
  raw_text: string | null;
  extraction_method: string | null;
  page_width: number | null;
  page_height: number | null;
  coordinate_origin: string | null;
}

export interface StatementTransaction {
  transaction_id: string;
  sequence_number: number | null;
  date: string | null;
  description: string;
  debit: number | null;
  credit: number | null;
  amount: number | null;
  balance: number | null;
  currency: string | null;
  transaction_type: string | null;
  confidence: number | null;
  review_status: string | null;
  source: TransactionSource;
  raw: Record<string, unknown>;
}

export interface StatementDocument {
  document_id: string;
  statement_id: string;
  account_id: string;
  source_path: string;
  page_count: number;
  extraction_method: string;
}

export interface StatementMetadata {
  bank_name: string | null;
  country_code: string | null;
  currency: string | null;
  account_holder_name: string | null;
  account_number: string | null;
  masked_account_number: string | null;
  account_type: string | null;
  statement_start_date: string | null;
  statement_end_date: string | null;
  opening_balance: number | null;
  closing_balance: number | null;
  raw: Record<string, unknown>;
}

export interface StatementConsolidation {
  original_transaction_count: number | null;
  consolidated_transaction_count: number | null;
  duplicate_count: number | null;
  unmatched_detail_count: number | null;
  raw: Record<string, unknown>;
}

export interface StatementReconciliation {
  status: string;
  opening_balance: number | null;
  closing_balance: number | null;
  calculated_closing_balance: number | null;
  total_debits: number | null;
  total_credits: number | null;
  balance_difference: number | null;
  running_balances_checked: number | null;
  running_balances_matched: number | null;
  running_balance_mismatches: number | null;
  raw: Record<string, unknown>;
}

export type TransactionCorrectionOperation =
  | "edit"
  | "add"
  | "delete";

export interface TransactionCorrectionChange {
  original_value: unknown;
  corrected_value: unknown;
}

export interface TransactionCorrectionHistoryEntry {
  correction_id: string;
  operation: TransactionCorrectionOperation;
  transaction_index: number | null;
  deleted_transaction_index: number | null;
  transaction_deleted: boolean;
  corrected_fields: string[];
  changes: Record<string, TransactionCorrectionChange>;
  insert_after_transaction_index: number | null;
  reason: string | null;
  corrected_at: string | null;
  deleted_transaction: Record<string, unknown> | null;
  raw: Record<string, unknown>;
}

export interface CanonicalStatementResult {
  schema_version: string;
  pipeline_version: string;
  document: StatementDocument;
  metadata: StatementMetadata;
  transactions: StatementTransaction[];
  consolidation: StatementConsolidation;
  reconciliation: StatementReconciliation;
  correction_history: TransactionCorrectionHistoryEntry[];
  transaction_count: number;
  processing_status: ProcessingStatus;
  is_reconciled: boolean;
  requires_review: boolean;
  warnings: string[];
}

export interface RawStatementProcessingResponse {
  statement_id: string;
  processing_status: ProcessingStatus;
  succeeded: boolean;
  result: Record<string, unknown> | null;
  extraction_routing: Record<string, unknown> | null;
  error: PipelineError | null;
  warnings: string[];
}

export interface StatementProcessingResponse
  extends Omit<
    RawStatementProcessingResponse,
    "result"
  > {
  result: CanonicalStatementResult | null;
}

export interface ApiErrorResponse {
  detail?: string;
  error?: {
    code?: string;
    message?: string;
  };
}

export interface StatementHistoryItem {
  statement_id: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  status: string;
  processing_status: string | null;
  extraction_route: string | null;
  transaction_count: number | null;
  reconciliation_status: string | null;
  warning_count: number;
  error_code: string | null;
  uploaded_at: string;
  updated_at: string;
  has_result: boolean;
}

export interface StatementHistoryResponse {
  statements: StatementHistoryItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface StoredStatementResultResponse {
  statement_id: string;
  processing_status: string;
  result: Record<string, unknown>;
}

export interface TransactionCorrectionRequest {
  transaction_date?: string | null;
  description?: string | null;
  debit?: string | null;
  credit?: string | null;
  balance?: string | null;
  reason?: string | null;
}

export interface TransactionCorrectionResponse {
  statement_id: string;
  transaction_index: number;
  corrected_fields: string[];
  processing_status: string;
  reconciliation_status: string | null;
  transaction: Record<string, unknown>;
  reconciliation: Record<string, unknown>;
}

export interface TransactionAdditionRequest {
  transaction_date: string;
  description: string;
  debit?: string | null;
  credit?: string | null;
  balance?: string | null;
  insert_after_transaction_index?: number | null;
  reason?: string | null;
}

export interface TransactionAdditionResponse {
  statement_id: string;
  transaction_index: number;
  processing_status: string;
  reconciliation_status: string | null;
  transaction: Record<string, unknown>;
  reconciliation: Record<string, unknown>;
}

export interface TransactionDeletionRequest {
  reason?: string | null;
}

export interface TransactionDeletionResponse {
  statement_id: string;
  deleted_transaction_index: number;
  remaining_transaction_count: number;
  processing_status: string;
  reconciliation_status: string | null;
  deleted_transaction: Record<string, unknown>;
  reconciliation: Record<string, unknown>;
}

function isRecord(
  value: unknown,
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function asRecord(
  value: unknown,
): Record<string, unknown> {
  return isRecord(value) ? value : {};
}

function asString(
  value: unknown,
  fallback = "",
): string {
  if (typeof value === "string") {
    return value;
  }

  if (
    typeof value === "number" ||
    typeof value === "boolean"
  ) {
    return String(value);
  }

  return fallback;
}

function asNullableString(
  value: unknown,
): string | null {
  const normalized = asString(
    unwrapValue(value),
  ).trim();

  return normalized
    ? normalized
    : null;
}

function asNumber(
  value: unknown,
  fallback = 0,
): number {
  const unwrapped = unwrapValue(value);

  if (
    typeof unwrapped === "number" &&
    Number.isFinite(unwrapped)
  ) {
    return unwrapped;
  }

  if (typeof unwrapped === "string") {
    const cleaned = unwrapped
      .replaceAll(",", "")
      .replace(/[^\d.-]/g, "");

    const parsed = Number(cleaned);

    if (Number.isFinite(parsed)) {
      return parsed;
    }
  }

  return fallback;
}

function asNullableNumber(
  value: unknown,
): number | null {
  const unwrapped = unwrapValue(value);

  if (
    unwrapped === null ||
    unwrapped === undefined ||
    unwrapped === ""
  ) {
    return null;
  }

  const parsed = asNumber(
    unwrapped,
    Number.NaN,
  );

  return Number.isFinite(parsed)
    ? parsed
    : null;
}

function unwrapValue(
  value: unknown,
): unknown {
  const record = asRecord(value);

  if (
    Object.keys(record).length > 0 &&
    "value" in record
  ) {
    return record.value;
  }

  return value;
}

function firstDefined(
  record: Record<string, unknown>,
  keys: string[],
): unknown {
  for (const key of keys) {
    if (
      key in record &&
      record[key] !== null &&
      record[key] !== undefined &&
      record[key] !== ""
    ) {
      return record[key];
    }
  }

  return undefined;
}

function normalizeBoundingBox(
  value: unknown,
): BoundingBox | null {
  if (Array.isArray(value) && value.length >= 4) {
    const x0 = asNullableNumber(value[0]);
    const y0 = asNullableNumber(value[1]);
    const x1 = asNullableNumber(value[2]);
    const y1 = asNullableNumber(value[3]);

    if (
      x0 === null ||
      y0 === null ||
      x1 === null ||
      y1 === null
    ) {
      return null;
    }

    return {
      x0,
      y0,
      x1,
      y1,
      width: x1 - x0,
      height: y1 - y0,
    };
  }

  const record = asRecord(value);

  if (Object.keys(record).length === 0) {
    return null;
  }

  const x0 = asNullableNumber(
    firstDefined(record, [
      "x0",
      "left",
      "x",
    ]),
  );

  const y0 = asNullableNumber(
    firstDefined(record, [
      "y0",
      "top",
      "y",
    ]),
  );

  let x1 = asNullableNumber(
    firstDefined(record, [
      "x1",
      "right",
    ]),
  );

  let y1 = asNullableNumber(
    firstDefined(record, [
      "y1",
      "bottom",
    ]),
  );

  const width = asNullableNumber(record.width);
  const height = asNullableNumber(record.height);

  if (
    x1 === null &&
    x0 !== null &&
    width !== null
  ) {
    x1 = x0 + width;
  }

  if (
    y1 === null &&
    y0 !== null &&
    height !== null
  ) {
    y1 = y0 + height;
  }

  if (
    x0 === null ||
    y0 === null ||
    x1 === null ||
    y1 === null
  ) {
    return null;
  }

  return {
    x0,
    y0,
    x1,
    y1,
    width: width ?? x1 - x0,
    height: height ?? y1 - y0,
  };
}

function normalizeTransactionSource(
  transaction: Record<
    string,
    unknown
  >,
): TransactionSource {
  const source = asRecord(
    firstDefined(transaction, [
      "source",
      "source_metadata",
      "evidence",
    ]),
  );

  const pageNumber = asNullableNumber(
    firstDefined(source, [
      "page_number",
      "page",
      "source_page",
    ]) ??
      firstDefined(transaction, [
        "page_number",
        "page",
        "source_page",
      ]),
  );

  const extractionMethod = asNullableString(
    firstDefined(source, [
      "extraction_method",
      "method",
    ]) ??
      firstDefined(transaction, [
        "extraction_method",
      ]),
  );

  const boundingBox =
    normalizeBoundingBox(
      firstDefined(source, [
        "bounding_box",
        "bbox",
        "source_box",
      ]),
    ) ??
    normalizeBoundingBox(
      firstDefined(transaction, [
        "bounding_box",
        "bbox",
        "source_box",
      ]),
    );

  const pageWidth = asNullableNumber(
    firstDefined(source, [
      "page_width",
      "source_page_width",
      "pdf_width",
      "logical_width",
      "coordinate_width",
    ]) ??
      firstDefined(transaction, [
        "page_width",
        "source_page_width",
        "pdf_width",
        "logical_width",
        "coordinate_width",
      ]),
  );

  const pageHeight = asNullableNumber(
    firstDefined(source, [
      "page_height",
      "source_page_height",
      "pdf_height",
      "logical_height",
      "coordinate_height",
    ]) ??
      firstDefined(transaction, [
        "page_height",
        "source_page_height",
        "pdf_height",
        "logical_height",
        "coordinate_height",
      ]),
  );

  const coordinateOrigin = asNullableString(
    firstDefined(source, [
      "coordinate_origin",
      "origin",
      "bbox_origin",
    ]) ??
      firstDefined(transaction, [
        "coordinate_origin",
        "bbox_origin",
      ]),
  );

  return {
    page_number:
      pageNumber !== null
        ? extractionMethod === "manual"
          ? 0
          : Math.max(1, Math.trunc(pageNumber))
        : null,

    bounding_box: boundingBox,

    raw_text: asNullableString(
      firstDefined(source, [
        "raw_text",
        "text",
        "source_text",
      ]) ??
        firstDefined(transaction, [
          "raw_text",
          "source_text",
        ]),
    ),

    extraction_method: extractionMethod,
    page_width: pageWidth,
    page_height: pageHeight,
    coordinate_origin: coordinateOrigin,
  };
}

function normalizeTransaction(
  value: unknown,
  index: number,
): StatementTransaction {
  const transaction =
    asRecord(value);

  const debit =
    asNullableNumber(
      firstDefined(transaction, [
        "debit",
        "debit_amount",
        "money_out",
      ]),
    );

  const credit =
    asNullableNumber(
      firstDefined(transaction, [
        "credit",
        "credit_amount",
        "money_in",
      ]),
    );

  const signedAmount =
    asNullableNumber(
      firstDefined(transaction, [
        "amount",
        "transaction_amount",
      ]),
    );

  let amount = signedAmount;

  if (amount === null) {
    if (credit !== null) {
      amount = credit;
    } else if (debit !== null) {
      amount = -Math.abs(debit);
    }
  }

  return {
    transaction_id:
      asNullableString(
        firstDefined(transaction, [
          "transaction_id",
          "id",
          "transaction_index",
        ]),
      ) ??
      `transaction-${index + 1}`,

    sequence_number:
      asNullableNumber(
        firstDefined(transaction, [
          "sequence_number",
          "sequence",
          "index",
          "transaction_index",
        ]),
      ),

    date:
      asNullableString(
        firstDefined(transaction, [
          "date",
          "transaction_date",
          "posting_date",
          "raw_date",
        ]),
      ),

    description:
      asNullableString(
        firstDefined(transaction, [
          "description",
          "details",
          "narration",
          "memo",
          "raw_description",
        ]),
      ) ??
      "Untitled transaction",

    debit,
    credit,
    amount,

    balance:
      asNullableNumber(
        firstDefined(transaction, [
          "balance",
          "running_balance",
        ]),
      ),

    currency:
      asNullableString(
        firstDefined(transaction, [
          "currency",
          "currency_code",
        ]),
      ),

    transaction_type:
      asNullableString(
        firstDefined(transaction, [
          "transaction_type",
          "type",
        ]),
      ),

    confidence:
      asNullableNumber(
        firstDefined(transaction, [
          "confidence",
          "ocr_confidence",
          "extraction_confidence",
        ]),
      ),

    review_status:
      asNullableString(
        firstDefined(transaction, [
          "review_status",
          "status",
        ]),
      ),

    source:
      normalizeTransactionSource(
        transaction,
      ),

    raw:
      transaction,
  };
}

function normalizeDocument(
  value: unknown,
  statementId: string,
): StatementDocument {
  const document =
    asRecord(value);

  return {
    document_id:
      asString(
        document.document_id,
        statementId,
      ),

    statement_id:
      asString(
        document.statement_id,
        statementId,
      ),

    account_id:
      asString(
        document.account_id,
        "unknown-account",
      ),

    source_path:
      asString(
        document.source_path,
      ),

    page_count:
      Math.max(
        0,
        Math.trunc(
          asNumber(
            document.page_count,
            0,
          ),
        ),
      ),

    extraction_method:
      asString(
        document.extraction_method,
        "unknown",
      ),
  };
}

function normalizeMetadata(
  value: unknown,
): StatementMetadata {
  const metadata =
    asRecord(value);

  return {
    bank_name:
      asNullableString(
        firstDefined(metadata, [
          "bank_name",
          "institution_name",
          "bank",
        ]),
      ),

    country_code:
      asNullableString(
        firstDefined(metadata, [
          "country_code",
          "country",
        ]),
      ),

    currency:
      asNullableString(
        firstDefined(metadata, [
          "currency",
          "currency_code",
        ]),
      ),

    account_holder_name:
      asNullableString(
        firstDefined(metadata, [
          "account_holder_name",
          "account_name",
          "customer_name",
        ]),
      ),

    account_number:
      asNullableString(
        firstDefined(metadata, [
          "account_number",
          "account_identifier",
        ]),
      ),

    masked_account_number:
      asNullableString(
        firstDefined(metadata, [
          "masked_account_number",
          "account_number_masked",
        ]),
      ),

    account_type:
      asNullableString(
        metadata.account_type,
      ),

    statement_start_date:
      asNullableString(
        firstDefined(metadata, [
          "statement_start_date",
          "period_start",
          "start_date",
        ]),
      ),

    statement_end_date:
      asNullableString(
        firstDefined(metadata, [
          "statement_end_date",
          "period_end",
          "end_date",
        ]),
      ),

    opening_balance:
      asNullableNumber(
        metadata.opening_balance,
      ),

    closing_balance:
      asNullableNumber(
        firstDefined(metadata, [
          "closing_balance",
          "reported_closing_balance",
        ]),
      ),

    raw:
      metadata,
  };
}

function normalizeConsolidation(
  value: unknown,
): StatementConsolidation {
  const consolidation =
    asRecord(value);

  return {
    original_transaction_count:
      asNullableNumber(
        firstDefined(
          consolidation,
          [
            "original_transaction_count",
            "input_transaction_count",
          ],
        ),
      ),

    consolidated_transaction_count:
      asNullableNumber(
        firstDefined(
          consolidation,
          [
            "consolidated_transaction_count",
            "output_transaction_count",
          ],
        ),
      ),

    duplicate_count:
      asNullableNumber(
        firstDefined(
          consolidation,
          [
            "duplicate_count",
            "duplicates_removed",
          ],
        ),
      ),

    unmatched_detail_count:
      asNullableNumber(
        firstDefined(
          consolidation,
          [
            "unmatched_detail_count",
            "unmatched_details",
          ],
        ),
      ),

    raw:
      consolidation,
  };
}

function normalizeReconciliation(
  value: unknown,
  metadata: StatementMetadata,
): StatementReconciliation {
  const reconciliation =
    asRecord(value);

  return {
    status:
      asString(
        reconciliation.status,
        "review_required",
      ),

    opening_balance:
      asNullableNumber(
        reconciliation.opening_balance,
      ) ??
      metadata.opening_balance,

    closing_balance:
      asNullableNumber(
        firstDefined(
          reconciliation,
          [
            "closing_balance",
            "reported_closing_balance",
          ],
        ),
      ) ??
      metadata.closing_balance,

    calculated_closing_balance:
      asNullableNumber(
        reconciliation.calculated_closing_balance,
      ),

    total_debits:
      asNullableNumber(
        firstDefined(
          reconciliation,
          [
            "total_debits",
            "debit_total",
          ],
        ),
      ),

    total_credits:
      asNullableNumber(
        firstDefined(
          reconciliation,
          [
            "total_credits",
            "credit_total",
          ],
        ),
      ),

    balance_difference:
      asNullableNumber(
        firstDefined(
          reconciliation,
          [
            "balance_difference",
            "difference",
          ],
        ),
      ),

    running_balances_checked:
      asNullableNumber(
        firstDefined(
          reconciliation,
          [
            "running_balances_checked",
            "running_balance_checks",
          ],
        ),
      ),

    running_balances_matched:
      asNullableNumber(
        firstDefined(
          reconciliation,
          [
            "running_balances_matched",
            "running_balance_matches",
          ],
        ),
      ),

    running_balance_mismatches:
      asNullableNumber(
        firstDefined(
          reconciliation,
          [
            "running_balance_mismatches",
            "balance_mismatch_count",
          ],
        ),
      ),

    raw:
      reconciliation,
  };
}

function normalizeCorrectionChanges(
  value: unknown,
): Record<string, TransactionCorrectionChange> {
  const changes = asRecord(value);

  return Object.fromEntries(
    Object.entries(changes).map(
      ([fieldName, rawChange]) => {
        const change = asRecord(rawChange);

        return [
          fieldName,
          {
            original_value:
              "original_value" in change
                ? change.original_value
                : null,
            corrected_value:
              "corrected_value" in change
                ? change.corrected_value
                : null,
          },
        ];
      },
    ),
  );
}

function normalizeHistoryIndex(
  value: unknown,
  minimum: number,
): number | null {
  const parsed = asNullableNumber(value);

  if (
    parsed === null ||
    !Number.isInteger(parsed) ||
    parsed < minimum
  ) {
    return null;
  }

  return parsed;
}

function normalizeCorrectionHistoryEntry(
  value: unknown,
  index: number,
): TransactionCorrectionHistoryEntry {
  const record = asRecord(value);

  const rawOperation =
    asNullableString(
      record.operation,
    )?.toLowerCase();

  const operation: TransactionCorrectionOperation =
    rawOperation === "add" ||
    rawOperation === "delete"
      ? rawOperation
      : "edit";

  const correctedFields =
    Array.isArray(record.corrected_fields)
      ? record.corrected_fields.map(String)
      : [];

  const deletedTransaction =
    isRecord(record.deleted_transaction)
      ? record.deleted_transaction
      : null;

  return {
    correction_id:
      asNullableString(
        record.correction_id,
      ) ??
      `correction-${index + 1}`,

    operation,

    transaction_index:
      normalizeHistoryIndex(
        record.transaction_index,
        1,
      ),

    deleted_transaction_index:
      normalizeHistoryIndex(
        record.deleted_transaction_index,
        1,
      ),

    transaction_deleted:
      record.transaction_deleted === true,

    corrected_fields:
      correctedFields,

    changes:
      normalizeCorrectionChanges(
        record.changes,
      ),

    insert_after_transaction_index:
      normalizeHistoryIndex(
        record.insert_after_transaction_index,
        0,
      ),

    reason:
      asNullableString(
        record.reason,
      ),

    corrected_at:
      asNullableString(
        record.corrected_at,
      ),

    deleted_transaction:
      deletedTransaction,

    raw:
      record,
  };
}

function findCanonicalPayload(
  value: unknown,
): Record<string, unknown> | null {
  if (!isRecord(value)) {
    return null;
  }

  if (
    Array.isArray(value.transactions) ||
    isRecord(value.metadata) ||
    isRecord(value.document)
  ) {
    return value;
  }

  if (isRecord(value.result)) {
    return findCanonicalPayload(
      value.result,
    );
  }

  return value;
}

export function normalizeStatementResult(
  statementId: string,
  value: unknown,
): CanonicalStatementResult | null {
  const payload =
    findCanonicalPayload(value);

  if (!payload) {
    return null;
  }

  const metadata =
    normalizeMetadata(
      payload.metadata,
    );

  const transactionsValue =
    Array.isArray(payload.transactions)
      ? payload.transactions
      : [];

  const transactions =
    transactionsValue.map(
      normalizeTransaction,
    );

  const reconciliation =
    normalizeReconciliation(
      payload.reconciliation,
      metadata,
    );

  const processingStatusValue =
    asString(
      payload.processing_status,
      "review_required",
    );

  const processingStatus:
    ProcessingStatus =
    processingStatusValue ===
      "completed" ||
    processingStatusValue ===
      "failed"
      ? processingStatusValue
      : "review_required";

  const warnings =
    Array.isArray(payload.warnings)
      ? payload.warnings.map(String)
      : [];

  const correctionHistory =
    Array.isArray(payload.correction_history)
      ? payload.correction_history.map(
          normalizeCorrectionHistoryEntry,
        )
      : [];

  return {
    schema_version:
      asString(
        payload.schema_version,
        "1.0.0",
      ),

    pipeline_version:
      asString(
        payload.pipeline_version,
        "unknown",
      ),

    document:
      normalizeDocument(
        payload.document,
        statementId,
      ),

    metadata,

    transactions,

    consolidation:
      normalizeConsolidation(
        payload.consolidation,
      ),

    reconciliation,

    correction_history:
      correctionHistory,

    transaction_count:
      Math.max(
        0,
        Math.trunc(
          asNumber(
            payload.transaction_count,
            transactions.length,
          ),
        ),
      ),

    processing_status:
      processingStatus,

    is_reconciled:
      typeof payload.is_reconciled ===
      "boolean"
        ? payload.is_reconciled
        : reconciliation.status ===
          "reconciled",

    requires_review:
      typeof payload.requires_review ===
      "boolean"
        ? payload.requires_review
        : processingStatus ===
          "review_required",

    warnings,
  };
}

function normalizeHistoryItem(
  value: unknown,
): StatementHistoryItem {
  const record =
    asRecord(value);

  return {
    statement_id:
      asString(
        record.statement_id,
      ),

    original_filename:
      asString(
        record.original_filename,
        "Untitled statement.pdf",
      ),

    content_type:
      asString(
        record.content_type,
        "application/pdf",
      ),

    file_size_bytes:
      Math.max(
        0,
        Math.trunc(
          asNumber(
            record.file_size_bytes,
            0,
          ),
        ),
      ),

    status:
      asString(
        record.status,
        "uploaded",
      ),

    processing_status:
      asNullableString(
        record.processing_status,
      ),

    extraction_route:
      asNullableString(
        record.extraction_route,
      ),

    transaction_count:
      asNullableNumber(
        record.transaction_count,
      ),

    reconciliation_status:
      asNullableString(
        record.reconciliation_status,
      ),

    warning_count:
      Math.max(
        0,
        Math.trunc(
          asNumber(
            record.warning_count,
            0,
          ),
        ),
      ),

    error_code:
      asNullableString(
        record.error_code,
      ),

    uploaded_at:
      asString(
        record.uploaded_at,
      ),

    updated_at:
      asString(
        record.updated_at,
        asString(
          record.uploaded_at,
        ),
      ),

    has_result:
      record.has_result === true,
  };
}

function getErrorMessage(
  body: ApiErrorResponse,
  fallback: string,
): string {
  return (
    body.error?.message ??
    body.detail ??
    fallback
  );
}

async function parseError(
  response: Response,
  fallback: string,
): Promise<Error> {
  try {
    const body =
      (await response.json()) as ApiErrorResponse;

    return new Error(
      getErrorMessage(
        body,
        fallback,
      ),
    );
  } catch {
    return new Error(
      fallback,
    );
  }
}

function normalizeProcessingResponse(
  raw: RawStatementProcessingResponse,
): StatementProcessingResponse {
  return {
    ...raw,

    result:
      normalizeStatementResult(
        raw.statement_id,
        raw.result,
      ),

    extraction_routing:
      isRecord(
        raw.extraction_routing,
      )
        ? raw.extraction_routing
        : null,

    warnings:
      Array.isArray(raw.warnings)
        ? raw.warnings.map(String)
        : [],
  };
}

export async function uploadStatement(
  file: File,
): Promise<StatementUploadResponse> {
  const formData =
    new FormData();

  formData.append(
    "file",
    file,
  );

  const response =
    await fetch(
      `${API_BASE_URL}/statements/upload`,
      {
        method: "POST",
        body: formData,
      },
    );

  if (!response.ok) {
    throw await parseError(
      response,
      "The statement could not be uploaded.",
    );
  }

  return response.json() as Promise<StatementUploadResponse>;
}

export async function processStatement(
  statementId: string,
): Promise<StatementProcessingResponse> {
  const response =
    await fetch(
      `${API_BASE_URL}/statements/${statementId}/process`,
      {
        method: "POST",

        headers: {
          "Content-Type":
            "application/json",
        },

        body:
          JSON.stringify({
            currency: null,
            statement_year: null,
          }),
      },
    );

  if (!response.ok) {
    throw await parseError(
      response,
      "The statement could not be processed.",
    );
  }

  const raw =
    (await response.json()) as RawStatementProcessingResponse;

  return normalizeProcessingResponse(
    raw,
  );
}

export async function getStatementHistory(
  options?: {
    limit?: number;
    offset?: number;
    status?: string;
  },
): Promise<StatementHistoryResponse> {
  const parameters =
    new URLSearchParams();

  parameters.set(
    "limit",
    String(
      options?.limit ?? 50,
    ),
  );

  parameters.set(
    "offset",
    String(
      options?.offset ?? 0,
    ),
  );

  if (options?.status) {
    parameters.set(
      "status_filter",
      options.status,
    );
  }

  const response =
    await fetch(
      `${API_BASE_URL}/statements?${parameters.toString()}`,
      {
        method: "GET",
        cache: "no-store",
      },
    );

  if (!response.ok) {
    throw await parseError(
      response,
      "Statement history could not be loaded.",
    );
  }

  const raw =
    (await response.json()) as Record<
      string,
      unknown
    >;

  const rawStatements =
    Array.isArray(
      raw.statements,
    )
      ? raw.statements
      : [];

  return {
    statements:
      rawStatements.map(
        normalizeHistoryItem,
      ),

    total:
      Math.max(
        0,
        Math.trunc(
          asNumber(
            raw.total,
            rawStatements.length,
          ),
        ),
      ),

    limit:
      Math.max(
        1,
        Math.trunc(
          asNumber(
            raw.limit,
            options?.limit ?? 50,
          ),
        ),
      ),

    offset:
      Math.max(
        0,
        Math.trunc(
          asNumber(
            raw.offset,
            options?.offset ?? 0,
          ),
        ),
      ),
  };
}

export async function getStoredStatementResult(
  statementId: string,
): Promise<StatementProcessingResponse> {
  const response =
    await fetch(
      `${API_BASE_URL}/statements/${statementId}/result`,
      {
        method: "GET",
        cache: "no-store",
      },
    );

  if (!response.ok) {
    throw await parseError(
      response,
      "The stored statement result could not be loaded.",
    );
  }

  const stored =
    (await response.json()) as StoredStatementResultResponse;

  const storedPayload =
    asRecord(
      stored.result,
    );

  const nestedResult =
    firstDefined(
      storedPayload,
      ["result"],
    );

  const processingStatusValue =
    asString(
      firstDefined(
        storedPayload,
        ["processing_status"],
      ),
      stored.processing_status,
    );

  const processingStatus:
    ProcessingStatus =
    processingStatusValue ===
      "completed" ||
    processingStatusValue ===
      "failed"
      ? processingStatusValue
      : "review_required";

  const errorValue =
    firstDefined(
      storedPayload,
      ["error"],
    );

  const errorRecord =
    asRecord(
      errorValue,
    );

  const error:
    PipelineError | null =
    Object.keys(
      errorRecord,
    ).length > 0
      ? {
          code:
            asNullableString(
              errorRecord.code,
            ) ??
            undefined,

          message:
            asNullableString(
              errorRecord.message,
            ) ??
            undefined,

          exception_type:
            asNullableString(
              errorRecord.exception_type,
            ),

          retryable:
            errorRecord.retryable ===
            true,
        }
      : null;

  const warningValue =
    firstDefined(
      storedPayload,
      ["warnings"],
    );

  const warnings =
    Array.isArray(
      warningValue,
    )
      ? warningValue.map(String)
      : [];

  const routingValue =
    firstDefined(
      storedPayload,
      ["extraction_routing"],
    );

  const canonicalResult =
    normalizeStatementResult(
      statementId,
      nestedResult ??
        storedPayload,
    );

  return {
    statement_id:
      statementId,

    processing_status:
      processingStatus,

    succeeded:
      processingStatus !==
        "failed" &&
      canonicalResult !==
        null,

    result:
      canonicalResult,

    extraction_routing:
      isRecord(
        routingValue,
      )
        ? routingValue
        : null,

    error,

    warnings,
  };
}


function getFilenameFromContentDisposition(
  headerValue: string | null,
): string | null {
  if (!headerValue) {
    return null;
  }

  const encodedMatch = headerValue.match(
    /filename\*=UTF-8''([^;]+)/i,
  );

  if (encodedMatch?.[1]) {
    try {
      return decodeURIComponent(
        encodedMatch[1].trim().replace(/^"|"$/g, ""),
      );
    } catch {
      return encodedMatch[1]
        .trim()
        .replace(/^"|"$/g, "");
    }
  }

  const filenameMatch = headerValue.match(
    /filename="?([^";]+)"?/i,
  );

  return filenameMatch?.[1]?.trim() ?? null;
}

function ensureStatementFilename(
  filename: string,
  contentType: string,
): string {
  const trimmed = filename.trim() || "statement";
  const lower = trimmed.toLowerCase();

  if (
    lower.endsWith(".pdf") ||
    lower.endsWith(".jpg") ||
    lower.endsWith(".jpeg") ||
    lower.endsWith(".png")
  ) {
    return trimmed;
  }

  if (contentType.includes("image/jpeg")) {
    return `${trimmed}.jpg`;
  }

  if (contentType.includes("image/png")) {
    return `${trimmed}.png`;
  }

  return `${trimmed}.pdf`;
}

export async function getStoredStatementFile(
  statementId: string,
  fallbackFilename = "statement",
): Promise<File> {
  const response = await fetch(
    `${API_BASE_URL}/statements/${statementId}/file`,
    {
      method: "GET",
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw await parseError(
      response,
      "The stored statement file could not be loaded.",
    );
  }

  const blob = await response.blob();

  if (blob.size === 0) {
    throw new Error(
      "The stored statement file is empty.",
    );
  }

  const responseFilename =
    getFilenameFromContentDisposition(
      response.headers.get("Content-Disposition"),
    );

  const contentType =
    blob.type ||
    response.headers.get("Content-Type") ||
    "application/pdf";

  const filename = ensureStatementFilename(
    responseFilename ?? fallbackFilename,
    contentType,
  );

  return new File(
    [blob],
    filename,
    {
      type: contentType,
      lastModified: Date.now(),
    },
  );
}

export async function addStatementTransaction(
  statementId: string,
  addition: TransactionAdditionRequest,
): Promise<TransactionAdditionResponse> {
  const response = await fetch(
    `${API_BASE_URL}/statements/${statementId}/transactions`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(addition),
    },
  );

  if (!response.ok) {
    throw await parseError(
      response,
      "The transaction could not be added.",
    );
  }

  return response.json() as Promise<TransactionAdditionResponse>;
}


export async function correctStatementTransaction(
  statementId: string,
  transactionIndex: number,
  correction: TransactionCorrectionRequest,
): Promise<TransactionCorrectionResponse> {
  const response = await fetch(
    `${API_BASE_URL}/statements/${statementId}/transactions/${transactionIndex}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(correction),
    },
  );

  if (!response.ok) {
    throw await parseError(
      response,
      "The transaction correction could not be saved.",
    );
  }

  return response.json() as Promise<TransactionCorrectionResponse>;
}


export async function deleteStatementTransaction(
  statementId: string,
  transactionIndex: number,
  deletion: TransactionDeletionRequest = {},
): Promise<TransactionDeletionResponse> {
  const response = await fetch(
    `${API_BASE_URL}/statements/${statementId}/transactions/${transactionIndex}`,
    {
      method: "DELETE",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(deletion),
    },
  );

  if (!response.ok) {
    throw await parseError(
      response,
      "The transaction could not be deleted.",
    );
  }

  return response.json() as Promise<TransactionDeletionResponse>;
}


export async function retryStoredStatement(
  statementId: string,
): Promise<StatementProcessingResponse> {
  const response =
    await fetch(
      `${API_BASE_URL}/statements/${statementId}/retry`,
      {
        method: "POST",

        headers: {
          "Content-Type":
            "application/json",
        },

        body:
          JSON.stringify({
            currency: null,
            statement_year: null,
          }),
      },
    );

  if (!response.ok) {
    throw await parseError(
      response,
      "The failed statement could not be retried.",
    );
  }

  const raw =
    (await response.json()) as RawStatementProcessingResponse;

  return normalizeProcessingResponse(
    raw,
  );
}

export async function deleteStatement(
  statementId: string,
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/statements/${statementId}`,
    {
      method: "DELETE",
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw await parseError(
      response,
      "The statement could not be deleted.",
    );
  }
}

export async function deleteAllStatements(): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/statements`,
    {
      method: "DELETE",
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw await parseError(
      response,
      "Statement history could not be cleared.",
    );
  }
}

// ============================================================
// Authentication
// ============================================================

export interface AuthenticatedUser {
  user_id: string;
  email: string;
  display_name: string;
}

export interface LoginRequest {
  email: string;
  password: string;
  remember_me: boolean;
}

export interface RegisterRequest {
  display_name: string;
  email: string;
  password: string;
  remember_me: boolean;
}

export interface LoginResponse {
  authenticated: boolean;
  user: AuthenticatedUser;
  expires_at: string;
}

export interface RegisterResponse {
  authenticated: boolean;
  user: AuthenticatedUser;
  expires_at: string;
}

export interface CurrentUserResponse {
  authenticated: boolean;
  user: AuthenticatedUser;
  expires_at: string;
}

export interface LogoutResponse {
  authenticated: boolean;
  message: string;
}

export async function registerUser(
  credentials: RegisterRequest,
): Promise<RegisterResponse> {
  const response = await fetch(
    `${API_BASE_URL}/auth/register`,
    {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(credentials),
    },
  );

  if (!response.ok) {
    throw await parseError(
      response,
      "Unable to create your account.",
    );
  }

  return response.json() as Promise<RegisterResponse>;
}

export async function loginUser(
  credentials: LoginRequest,
): Promise<LoginResponse> {
  const response = await fetch(
    `${API_BASE_URL}/auth/login`,
    {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(credentials),
    },
  );

  if (!response.ok) {
    throw await parseError(
      response,
      "Unable to sign in.",
    );
  }

  return response.json() as Promise<LoginResponse>;
}

export async function getCurrentUser(): Promise<CurrentUserResponse> {
  const response = await fetch(
    `${API_BASE_URL}/auth/me`,
    {
      method: "GET",
      credentials: "include",
      cache: "no-store",
    },
  );

  if (!response.ok) {
    throw await parseError(
      response,
      "Authentication required.",
    );
  }

  return response.json() as Promise<CurrentUserResponse>;
}

export async function logoutUser(): Promise<LogoutResponse> {
  const response = await fetch(
    `${API_BASE_URL}/auth/logout`,
    {
      method: "POST",
      credentials: "include",
    },
  );

  if (!response.ok) {
    throw await parseError(
      response,
      "Unable to sign out.",
    );
  }

  return response.json() as Promise<LogoutResponse>;
}
