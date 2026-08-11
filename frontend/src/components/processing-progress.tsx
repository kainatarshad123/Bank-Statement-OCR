"use client";

import {
  Check,
  Circle,
  FileText,
  LoaderCircle,
  ScanSearch,
  Sparkles,
} from "lucide-react";
import { useEffect, useState } from "react";

import styles from "@/components/processing-progress.module.css";

interface ProcessingProgressProps {
  filename: string;
  startedAt: number;
}

interface ProcessingStep {
  title: string;
  description: string;
}

const PROCESSING_STEPS: ProcessingStep[] = [
  {
    title: "Reading file",
    description: "Loading and validating your PDF",
  },
  {
    title: "Detecting extraction route",
    description: "Checking native text and OCR requirements",
  },
  {
    title: "Extracting transactions",
    description:
      "Reading dates, descriptions, amounts, and balances",
  },
  {
    title: "Verifying and reconciling",
    description:
      "Checking running balances and transaction totals",
  },
  {
    title: "Finalizing",
    description: "Preparing your review workspace",
  },
];

function calculateActiveStep(elapsedSeconds: number): number {
  if (elapsedSeconds < 2) {
    return 0;
  }

  if (elapsedSeconds < 5) {
    return 1;
  }

  if (elapsedSeconds < 9) {
    return 2;
  }

  if (elapsedSeconds < 13) {
    return 3;
  }

  return 4;
}

function calculateProgress(elapsedSeconds: number): number {
  if (elapsedSeconds <= 1) {
    return 8;
  }

  if (elapsedSeconds <= 3) {
    return 22;
  }

  if (elapsedSeconds <= 6) {
    return 43;
  }

  if (elapsedSeconds <= 10) {
    return 66;
  }

  if (elapsedSeconds <= 14) {
    return 82;
  }

  return Math.min(
    94,
    84 + Math.floor((elapsedSeconds - 14) / 2),
  );
}

function formatElapsedTime(elapsedSeconds: number): string {
  if (elapsedSeconds < 60) {
    return `${elapsedSeconds}s`;
  }

  const minutes = Math.floor(elapsedSeconds / 60);
  const seconds = elapsedSeconds % 60;

  return `${minutes}m ${seconds
    .toString()
    .padStart(2, "0")}s`;
}

export function ProcessingProgress({
  filename,
  startedAt,
}: ProcessingProgressProps) {
  const [now, setNow] = useState(startedAt);

  useEffect(() => {
    const intervalId = window.setInterval(() => {
      setNow(Date.now());
    }, 500);

    return () => {
      window.clearInterval(intervalId);
    };
  }, []);

  const elapsedSeconds = Math.max(
    0,
    Math.floor((now - startedAt) / 1000),
  );

  const activeStep = calculateActiveStep(elapsedSeconds);
  const progress = calculateProgress(elapsedSeconds);
  const elapsedLabel = formatElapsedTime(elapsedSeconds);

  const currentStep =
    PROCESSING_STEPS[activeStep] ?? PROCESSING_STEPS[0];

  return (
    <section
      className={styles.processingWorkspace}
      aria-live="polite"
    >
      <header className={styles.processingHeader}>
        <div>
          <span className={styles.eyebrow}>
            Statement processing
          </span>

          <h2>Processing your statement</h2>

          <p>
            Hang tight while Ledgerline reads, extracts,
            and checks every transaction.
          </p>
        </div>

        <span className={styles.elapsedTime}>
          {elapsedLabel}
        </span>
      </header>

      <section className={styles.progressOverview}>
        <div className={styles.engineIcon}>
          <Sparkles size={23} />
        </div>

        <div className={styles.progressCopy}>
          <strong>
            Ledgerline is extracting your document…
          </strong>

          <span>{currentStep.description}</span>
        </div>

        <span className={styles.progressPercent}>
          {progress}%
        </span>
      </section>

      <div
        className={styles.progressTrack}
        role="progressbar"
        aria-label="Statement processing progress"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress}
      >
        <div
          className={styles.progressFill}
          style={{
            width: `${progress}%`,
          }}
        />
      </div>

      <section className={styles.fileProgressCard}>
        <div className={styles.fileStatusIcon}>
          <LoaderCircle
            className={styles.spinning}
            size={21}
          />
        </div>

        <div className={styles.fileDetails}>
          <strong>{filename}</strong>

          <div className={styles.fileStages}>
            <span className={styles.fileStageActive}>
              <FileText size={13} />
              Uploaded
            </span>

            <i />

            <span
              className={
                activeStep >= 1
                  ? styles.fileStageActive
                  : styles.fileStage
              }
            >
              <ScanSearch size={13} />
              Extracting
            </span>

            <i />

            <span className={styles.fileStage}>
              <Check size={13} />
              Done
            </span>
          </div>
        </div>
      </section>

      <ol className={styles.processingSteps}>
        {PROCESSING_STEPS.map((step, index) => {
          const isComplete = index < activeStep;
          const isActive = index === activeStep;

          return (
            <li
              key={step.title}
              className={`${styles.processingStep} ${
                isActive
                  ? styles.processingStepActive
                  : ""
              } ${
                isComplete
                  ? styles.processingStepComplete
                  : ""
              }`}
            >
              <div className={styles.stepIndicator}>
                {isComplete ? (
                  <Check size={18} />
                ) : isActive ? (
                  <LoaderCircle
                    className={styles.spinning}
                    size={18}
                  />
                ) : (
                  <Circle size={13} />
                )}
              </div>

              <div className={styles.stepContent}>
                <strong>{step.title}</strong>
                <span>{step.description}</span>
              </div>
            </li>
          );
        })}
      </ol>

      <footer className={styles.processingFooter}>
        <ScanSearch size={17} />

        <p>
          Scanned statements may take longer because every
          page must be rendered and processed through OCR.
        </p>
      </footer>
    </section>
  );
}