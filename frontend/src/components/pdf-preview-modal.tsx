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
import { createPortal } from "react-dom";
import {
  Document,
  Page,
  pdfjs,
} from "react-pdf";

import { SourceEvidencePanel } from "@/components/source-evidence-panel";
import type {
  BoundingBox,
  StatementTransaction,
  TransactionSource,
} from "@/lib/api";

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

const PDF_DOCUMENT_OPTIONS = {
  cMapUrl: "/cmaps/",
  cMapPacked: true,
  standardFontDataUrl: "/standard_fonts/",
  useSystemFonts: true,
} as const;

function isSupportedImageFile(file: File): boolean {
  const lowerName = file.name.toLowerCase();

  return (
    file.type === "image/jpeg" ||
    file.type === "image/png" ||
    lowerName.endsWith(".jpg") ||
    lowerName.endsWith(".jpeg") ||
    lowerName.endsWith(".png")
  );
}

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
  source: TransactionSource,
): CSSProperties {
  const coordinates = [
    boundingBox.x0,
    boundingBox.y0,
    boundingBox.x1,
    boundingBox.y1,
  ];

  const normalizedCoordinates = coordinates.every(
    (coordinate) =>
      Number.isFinite(coordinate) &&
      coordinate >= 0 &&
      coordinate <= 1.0001,
  );

  const coordinateWidth = normalizedCoordinates
    ? 1
    : source.page_width && source.page_width > 0
      ? source.page_width
      : loadedPage.originalWidth;

  const coordinateHeight = normalizedCoordinates
    ? 1
    : source.page_height && source.page_height > 0
      ? source.page_height
      : loadedPage.originalHeight;

  const rawTop =
    source.coordinate_origin
      ?.trim()
      .toLowerCase() === "bottom_left"
      ? coordinateHeight - boundingBox.y1
      : boundingBox.y0;

  const top =
    (rawTop / coordinateHeight) * 100;

  const boxHeight =
    ((boundingBox.y1 - boundingBox.y0) /
      coordinateHeight) *
    100;

  const verticalPadding = Math.max(
    0.18,
    boxHeight * 0.3,
  );

  const paddedTop = clamp(
    top - verticalPadding,
    0,
    99.2,
  );

  const paddedHeight = clamp(
    boxHeight + verticalPadding * 2,
    0.8,
    100 - paddedTop,
  );

  return {
    left: "1.5%",
    top: `${paddedTop}%`,
    width: "97%",
    height: `${paddedHeight}%`,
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

  const [imageUrl, setImageUrl] =
    useState<string | null>(null);

  const imageInput =
    isSupportedImageFile(file);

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
    if (!open || !imageInput) {
      setImageUrl(null);
      return;
    }

    const objectUrl =
      URL.createObjectURL(file);

    setImageUrl(objectUrl);
    setPageCount(1);
    setManuallySelectedPage(null);
    setLoadError(null);

    return () => {
      URL.revokeObjectURL(objectUrl);
    };
  }, [file, imageInput, open]);

  useEffect(() => {
    if (!open || typeof document === "undefined") {
      return;
    }

    const previousBodyOverflow =
      document.body.style.overflow;
    const previousHtmlOverflow =
      document.documentElement.style.overflow;

    document.body.style.overflow = "hidden";
    document.documentElement.style.overflow = "hidden";

    return () => {
      document.body.style.overflow =
        previousBodyOverflow;
      document.documentElement.style.overflow =
        previousHtmlOverflow;
    };
  }, [open]);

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
    setPageCount(0);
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

  if (
    !open ||
    typeof document === "undefined"
  ) {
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

  return createPortal(
    <div
      className="pdf-source-overlay"
      role="dialog"
      aria-modal="true"
      aria-label="Statement source preview"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1000,
      }}
    >
      <div className="pdf-source-modal">
        <header className="pdf-source-header">
          <div className="pdf-source-file">
            <FileSearch size={21} />

            <div>
              <strong>{file.name}</strong>

              <span>
                {imageInput
                  ? "Statement image"
                  : pageCount > 0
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
                  Statement preview could not be
                  loaded
                </strong>

                <span>{loadError}</span>
              </div>
            ) : imageInput ? (
              imageUrl ? (
                <div className="pdf-page-stage">
                  <img
                    src={imageUrl}
                    alt={`Statement source: ${file.name}`}
                    style={{
                      display: "block",
                      width: `${pageWidth * zoom}px`,
                      height: "auto",
                      transform:
                        rotation === 0
                          ? undefined
                          : `rotate(${rotation}deg)`,
                      transformOrigin: "center center",
                    }}
                    onLoad={(event) => {
                      const image =
                        event.currentTarget;

                      setLoadedPage({
                        originalWidth:
                          image.naturalWidth,
                        originalHeight:
                          image.naturalHeight,
                      });

                      setPageCount(1);
                      setLoadError(null);
                    }}
                    onError={() => {
                      setLoadError(
                        "The statement image could not be rendered.",
                      );
                    }}
                  />

                  {shouldShowOverlay && (
                    <div
                      className="pdf-source-highlight"
                      style={calculateOverlayStyle(
                        boundingBox,
                        loadedPage,
                        transaction.source,
                      )}
                    >
                      <span>
                        Selected transaction
                      </span>
                    </div>
                  )}
                </div>
              ) : (
                <div className="pdf-source-loading">
                  <LoaderCircle
                    className="spinning"
                    size={26}
                  />

                  <span>Loading image</span>
                </div>
              )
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
                        transaction.source,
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
    </div>,
    document.body,
  );
}