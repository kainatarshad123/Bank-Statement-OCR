"use client";
import {
  ChevronLeft,
  ChevronRight,
  FileSearch,
  LoaderCircle,
  Minus,
  Plus,
  RotateCcw,
  X,
} from "lucide-react";
import {
  type CSSProperties,
  useEffect,
  useState,
} from "react";
import {
  Document,
  Page,
  pdfjs,
} from "react-pdf";

import { SourceEvidencePanel } from "@/components/source-evidence-panel";
import type {
  BoundingBox,
  StatementTransaction,
} from "@/lib/api";

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

const PDF_DOCUMENT_OPTIONS = {
  cMapUrl: "/cmaps/",
  cMapPacked: true,
  standardFontDataUrl: "/standard_fonts/",
} as const;

interface PdfPreviewModalProps {
  file: File;
  open: boolean;
  transaction: StatementTransaction | null;
  onClose: () => void;
}

interface LoadedPage {
  originalWidth: number;
  originalHeight: number;
}

function calculateInitialWidth(): number {
  if (typeof window === "undefined") {
    return 760;
  }

  if (window.innerWidth <= 600) {
    return Math.max(
      280,
      window.innerWidth - 32,
    );
  }

  if (window.innerWidth <= 1100) {
    return Math.min(
      680,
      window.innerWidth - 80,
    );
  }

  return 760;
}

function clamp(
  value: number,
  minimum: number,
  maximum: number,
): number {
  return Math.min(
    maximum,
    Math.max(minimum, value),
  );
}

function calculateOverlayStyle(
  boundingBox: BoundingBox,
  loadedPage: LoadedPage,
): CSSProperties {
  const left =
    (boundingBox.x0 /
      loadedPage.originalWidth) *
    100;

  const top =
    (boundingBox.y0 /
      loadedPage.originalHeight) *
    100;

  const width =
    ((boundingBox.x1 - boundingBox.x0) /
      loadedPage.originalWidth) *
    100;

  const height =
    ((boundingBox.y1 - boundingBox.y0) /
      loadedPage.originalHeight) *
    100;

  return {
    left: `${clamp(left, 0, 100)}%`,
    top: `${clamp(top, 0, 100)}%`,
    width: `${clamp(width, 0.5, 100)}%`,
    height: `${clamp(height, 0.5, 100)}%`,
  };
}

export function PdfPreviewModal({
  file,
  open,
  transaction,
  onClose,
}: PdfPreviewModalProps) {
  const [pageCount, setPageCount] =
    useState(0);

  const [
    manuallySelectedPage,
    setManuallySelectedPage,
  ] = useState<number | null>(null);

  const [zoom, setZoom] = useState(1);

  const [rotation, setRotation] =
    useState(0);

  const [pageWidth, setPageWidth] =
    useState(calculateInitialWidth);

  const [loadedPage, setLoadedPage] =
    useState<LoadedPage | null>(null);

  const [loadError, setLoadError] =
    useState<string | null>(null);

  const sourcePageNumber =
    transaction?.source.page_number ?? 1;

  const maximumPageNumber = Math.max(
    1,
    pageCount || sourcePageNumber,
  );

  const pageNumber = clamp(
    manuallySelectedPage ??
      sourcePageNumber,
    1,
    maximumPageNumber,
  );

  useEffect(() => {
    function handleResize() {
      setPageWidth(
        calculateInitialWidth(),
      );
    }

    window.addEventListener(
      "resize",
      handleResize,
    );

    return () => {
      window.removeEventListener(
        "resize",
        handleResize,
      );
    };
  }, []);

  useEffect(() => {
    if (!open) {
      return;
    }

    function handleKeyDown(
      event: KeyboardEvent,
    ) {
      if (event.key === "Escape") {
        handleClose();
        return;
      }

      if (event.key === "ArrowLeft") {
        setManuallySelectedPage(
          (current) =>
            Math.max(
              1,
              current ?? pageNumber,
            ) - 1,
        );
      }

      if (event.key === "ArrowRight") {
        setManuallySelectedPage(
          (current) =>
            Math.min(
              maximumPageNumber,
              (current ?? pageNumber) + 1,
            ),
        );
      }
    }

    window.addEventListener(
      "keydown",
      handleKeyDown,
    );

    return () => {
      window.removeEventListener(
        "keydown",
        handleKeyDown,
      );
    };
  });

  function handleClose() {
    setManuallySelectedPage(null);
    setZoom(1);
    setRotation(0);
    setLoadedPage(null);
    setLoadError(null);
    onClose();
  }

  function showPreviousPage() {
    setManuallySelectedPage(
      Math.max(1, pageNumber - 1),
    );
  }

  function showNextPage() {
    setManuallySelectedPage(
      Math.min(
        maximumPageNumber,
        pageNumber + 1,
      ),
    );
  }

  function decreaseZoom() {
    setZoom((current) =>
      clamp(
        Number(
          (current - 0.1).toFixed(1),
        ),
        0.6,
        2,
      ),
    );
  }

  function increaseZoom() {
    setZoom((current) =>
      clamp(
        Number(
          (current + 0.1).toFixed(1),
        ),
        0.6,
        2,
      ),
    );
  }

  function rotatePage() {
    setRotation(
      (current) =>
        (current + 90) % 360,
    );
  }

  if (!open) {
    return null;
  }

  const boundingBox =
    transaction?.source.bounding_box ??
    null;

  const shouldShowOverlay =
    boundingBox !== null &&
    loadedPage !== null &&
    transaction?.source.page_number ===
      pageNumber &&
    rotation === 0;

  return (
    <div
      className="pdf-source-overlay"
      role="dialog"
      aria-modal="true"
      aria-label="Statement PDF source preview"
    >
      <div className="pdf-source-modal">
        <header className="pdf-source-header">
          <div className="pdf-source-file">
            <FileSearch size={21} />

            <div>
              <strong>{file.name}</strong>

              <span>
                {pageCount > 0
                  ? `${pageCount} pages`
                  : "Loading document"}
              </span>
            </div>
          </div>

          <button
            type="button"
            className="pdf-source-close"
            onClick={handleClose}
            aria-label="Close PDF preview"
          >
            <X size={20} />
          </button>
        </header>

        <div className="pdf-source-toolbar">
          <div className="pdf-source-page-controls">
            <button
              type="button"
              aria-label="Previous page"
              disabled={pageNumber <= 1}
              onClick={showPreviousPage}
            >
              <ChevronLeft size={18} />
            </button>

            <span>
              Page {pageNumber}
              {pageCount > 0
                ? ` of ${pageCount}`
                : ""}
            </span>

            <button
              type="button"
              aria-label="Next page"
              disabled={
                pageCount === 0 ||
                pageNumber >= pageCount
              }
              onClick={showNextPage}
            >
              <ChevronRight size={18} />
            </button>
          </div>

          <div className="pdf-source-zoom-controls">
            <button
              type="button"
              aria-label="Zoom out"
              disabled={zoom <= 0.6}
              onClick={decreaseZoom}
            >
              <Minus size={17} />
            </button>

            <span>
              {Math.round(zoom * 100)}%
            </span>

            <button
              type="button"
              aria-label="Zoom in"
              disabled={zoom >= 2}
              onClick={increaseZoom}
            >
              <Plus size={17} />
            </button>

            <button
              type="button"
              aria-label="Rotate page"
              onClick={rotatePage}
            >
              <RotateCcw size={17} />
            </button>
          </div>
        </div>

        <div className="pdf-source-layout">
          <main className="pdf-source-viewer">
            {loadError ? (
              <div className="pdf-source-error">
                <FileSearch size={28} />

                <strong>
                  PDF preview could not be
                  loaded
                </strong>

                <span>{loadError}</span>
              </div>
            ) : (
              <Document
                file={file}
                options={PDF_DOCUMENT_OPTIONS}
                loading={
                  <div className="pdf-source-loading">
                    <LoaderCircle
                      className="spinning"
                      size={26}
                    />

                    <span>Loading PDF</span>
                  </div>
                }
                onLoadSuccess={(
                  document,
                ) => {
                  setPageCount(
                    document.numPages,
                  );

                  setManuallySelectedPage(
                    (current) =>
                      current === null
                        ? null
                        : clamp(
                            current,
                            1,
                            document.numPages,
                          ),
                  );

                  setLoadError(null);
                }}
                onLoadError={(error) => {
                  setLoadError(
                    error instanceof Error
                      ? error.message
                      : "Unknown PDF loading error.",
                  );
                }}
              >
                <div className="pdf-page-stage">
                  <Page
                    pageNumber={pageNumber}
                    width={pageWidth * zoom}
                    rotate={rotation}
                    renderTextLayer={false}
                    renderAnnotationLayer={
                      false
                    }
                    loading={
                      <div className="pdf-source-loading">
                        <LoaderCircle
                          className="spinning"
                          size={24}
                        />

                        <span>
                          Rendering page
                        </span>
                      </div>
                    }
                    onLoadSuccess={(page) => {
                      setLoadedPage({
                        originalWidth:
                          page.originalWidth,
                        originalHeight:
                          page.originalHeight,
                      });
                    }}
                  />

                  {shouldShowOverlay && (
                    <div
                      className="pdf-source-highlight"
                      style={calculateOverlayStyle(
                        boundingBox,
                        loadedPage,
                      )}
                    >
                      <span>
                        Selected transaction
                      </span>
                    </div>
                  )}
                </div>
              </Document>
            )}
          </main>

          <SourceEvidencePanel
            transaction={transaction}
          />
        </div>
      </div>
    </div>
  );
}