"use client";

import {
  AlertCircle,
  FileText,
  LoaderCircle,
  RotateCcw,
  Upload,
  X,
} from "lucide-react";
import {
  useCallback,
  useEffect,
  useState,
} from "react";
import { useDropzone } from "react-dropzone";

import { ProcessingProgress } from "@/components/processing-progress";
import { StatementWorkspace } from "@/components/statement-workspace";
import {
  processStatement,
  type StatementProcessingResponse,
  type StatementUploadResponse,
  uploadStatement,
} from "@/lib/api";

const MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024;

interface UploadZoneProps {
  onHistoryChanged?: () => void | Promise<void>;
  onResultModeChange?: (active: boolean) => void;
}

function getProcessingError(
  response: StatementProcessingResponse,
): string {
  if (response.error?.message) {
    return response.error.message;
  }

  if (response.error?.code) {
    return response.error.code.replaceAll("_", " ");
  }

  if (response.warnings.length > 0) {
    return response.warnings.join(", ");
  }

  return "The backend did not return a usable statement result.";
}

export function UploadZone({
  onHistoryChanged,
  onResultModeChange,
}: UploadZoneProps) {
  const [selectedFile, setSelectedFile] =
    useState<File | null>(null);

  const [uploadResult, setUploadResult] =
    useState<StatementUploadResponse | null>(null);

  const [processingResult, setProcessingResult] =
    useState<StatementProcessingResponse | null>(null);

  const [error, setError] =
    useState<string | null>(null);

  const [isUploading, setIsUploading] =
    useState(false);

  const [isProcessing, setIsProcessing] =
    useState(false);

  const [processingStartedAt, setProcessingStartedAt] =
    useState<number | null>(null);

  const resultMode = Boolean(
    processingResult?.result && selectedFile,
  );

  useEffect(() => {
    onResultModeChange?.(resultMode);

    return () => {
      onResultModeChange?.(false);
    };
  }, [onResultModeChange, resultMode]);

  const refreshHistory =
    useCallback(async (): Promise<void> => {
      if (!onHistoryChanged) {
        return;
      }

      try {
        await onHistoryChanged();
      } catch (historyError) {
        console.error(
          "Statement history refresh failed:",
          historyError,
        );
      }
    }, [onHistoryChanged]);

  const processUploadedStatement = useCallback(
    async (
      statementId: string,
    ): Promise<void> => {
      setIsProcessing(true);
      setProcessingResult(null);
      setProcessingStartedAt(Date.now());
      setError(null);

      try {
        const result =
          await processStatement(statementId);

        if (
          !result.succeeded ||
          result.result === null ||
          result.processing_status === "failed"
        ) {
          setError(getProcessingError(result));
          await refreshHistory();
          return;
        }

        setProcessingResult(result);
        await refreshHistory();
      } catch (processingError) {
        setError(
          processingError instanceof Error
            ? processingError.message
            : "The statement could not be processed.",
        );

        await refreshHistory();
      } finally {
        setIsProcessing(false);
        setProcessingStartedAt(null);
      }
    },
    [refreshHistory],
  );

  const uploadAndProcess = useCallback(
    async (file: File): Promise<void> => {
      setSelectedFile(file);

      setUploadResult(null);
      setProcessingResult(null);
      setProcessingStartedAt(null);
      setError(null);

      setIsUploading(true);

      try {
        /*
         * Step 1:
         * Upload immediately after the user selects/drops a statement.
         */
        const upload =
          await uploadStatement(file);

        setUploadResult(upload);

        await refreshHistory();

        /*
         * Step 2:
         * Immediately begin processing.
         *
         * There is NO second button/click.
         */
        await processUploadedStatement(
          upload.statement_id,
        );
      } catch (uploadError) {
        setError(
          uploadError instanceof Error
            ? uploadError.message
            : "The statement could not be uploaded.",
        );
      } finally {
        setIsUploading(false);
      }
    },
    [
      processUploadedStatement,
      refreshHistory,
    ],
  );

  const onDrop = useCallback(
    (acceptedFiles: File[]) => {
      const file = acceptedFiles[0];

      if (!file) {
        return;
      }

      void uploadAndProcess(file);
    },
    [uploadAndProcess],
  );

  const {
    getRootProps,
    getInputProps,
    isDragActive,
    fileRejections,
  } = useDropzone({
    onDrop,
    multiple: false,
    maxFiles: 1,
    maxSize: MAX_FILE_SIZE_BYTES,
    disabled: isUploading || isProcessing,
    accept: {
      "application/pdf": [".pdf"],
      "image/jpeg": [".jpg", ".jpeg"],
      "image/png": [".png"],
    },
  });

  function clearSelection(): void {
    if (isUploading || isProcessing) {
      return;
    }

    setSelectedFile(null);
    setUploadResult(null);
    setProcessingResult(null);
    setProcessingStartedAt(null);
    setError(null);
  }

  function retryProcessing(): void {
    if (!uploadResult) {
      return;
    }

    setError(null);

    void processUploadedStatement(
      uploadResult.statement_id,
    );
  }

  /*
   * Once backend processing starts,
   * replace the upload interface with progress.
   */
  if (
    isProcessing &&
    selectedFile &&
    processingStartedAt !== null
  ) {
    return (
      <ProcessingProgress
        filename={selectedFile.name}
        startedAt={processingStartedAt}
      />
    );
  }

  /*
   * Once processing finishes,
   * replace everything with the workspace.
   */
  if (
    processingResult &&
    processingResult.result &&
    selectedFile
  ) {
    return (
      <StatementWorkspace
        file={selectedFile}
        response={processingResult}
      />
    );
  }

  const rejectionMessage =
    fileRejections.length > 0
      ? fileRejections[0]?.errors[0]?.message ??
        null
      : null;

  return (
    <section className="upload-card">
      <div className="upload-heading">
        <div>
          <span className="section-label">
            Statement upload
          </span>

          <h2>Upload a bank statement</h2>
        </div>

        <span className="local-badge">
          Local processing
        </span>
      </div>

      <div
        {...getRootProps()}
        className={`drop-zone ${
          isDragActive
            ? "drop-zone-active"
            : ""
        }`}
      >
        <input {...getInputProps()} />

        <div className="upload-icon">
          {isUploading ? (
            <LoaderCircle
              className="spinning"
              size={28}
            />
          ) : (
            <Upload size={28} />
          )}
        </div>

        <strong>
          {isUploading
            ? "Uploading your statement..."
            : isDragActive
              ? "Drop your statement here"
              : "Drop your statement here"}
        </strong>

        {!isUploading && (
          <>
            <span>
              or click to select a file
            </span>

            <div className="upload-meta">
              <span>PDF · JPG · JPEG · PNG</span>
              <small>15 MB max</small>
            </div>
          </>
        )}
      </div>

      {rejectionMessage && (
        <div className="message-box error-box">
          <AlertCircle size={18} />

          <span>
            Use a PDF, JPG, JPEG, or PNG statement smaller than 15 MB.
          </span>
        </div>
      )}

      {selectedFile &&
        !isProcessing &&
        !processingResult && (
          <div className="selected-file">
            <div className="selected-file-icon">
              <FileText size={22} />
            </div>

            <div className="selected-file-details">
              <strong>
                {selectedFile.name}
              </strong>

              <span>
                {(
                  selectedFile.size /
                  1024 /
                  1024
                ).toFixed(2)}{" "}
                MB
              </span>
            </div>

            <button
              type="button"
              className="icon-button"
              onClick={clearSelection}
              disabled={
                isUploading ||
                isProcessing
              }
              aria-label="Remove selected file"
            >
              <X size={18} />
            </button>
          </div>
        )}

      {isUploading && (
        <div className="message-box success-box">
          <LoaderCircle
            className="spinning"
            size={19}
          />

          <div>
            <strong>
              Uploading statement
            </strong>

            <span>
              Processing will start automatically.
            </span>
          </div>
        </div>
      )}

      {error && (
        <div className="message-box error-box">
          <AlertCircle size={19} />

          <div>
            <strong>
              {uploadResult
                ? "Statement processing failed"
                : "Statement upload failed"}
            </strong>

            <span>{error}</span>
          </div>
        </div>
      )}

      {error && uploadResult && (
        <button
          type="button"
          className="upload-submit"
          onClick={retryProcessing}
          disabled={isProcessing}
        >
          <RotateCcw size={19} />
          Retry processing
        </button>
      )}
    </section>
  );
}