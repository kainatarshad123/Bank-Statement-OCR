"use client";

import { CheckCircle2, FileText } from "lucide-react";

import styles from "@/components/statementflow-shell.module.css";

const ORB_SIGNALS = [
  {
    label: "Native PDF + OCR",
    position: styles.orbSignalTopLeft,
  },
  {
    label: "Metadata detected",
    position: styles.orbSignalTopRight,
  },
  {
    label: "Transactions normalized",
    position: styles.orbSignalMiddleLeft,
  },
  {
    label: "Balances verified",
    position: styles.orbSignalMiddleRight,
  },
  {
    label: "Source evidence",
    position: styles.orbSignalBottomLeft,
  },
  {
    label: "CSV + JSON ready",
    position: styles.orbSignalBottomRight,
  },
] as const;

export function ReconDocumentOrb() {
  return (
    <section
      className={styles.intelligenceScene}
      aria-label="Recon document intelligence"
    >
      <div
        className={styles.intelligenceGlow}
        aria-hidden="true"
      />

      <div className={styles.intelligenceCluster}>
        {ORB_SIGNALS.map((signal) => (
          <span
            key={signal.label}
            className={`${styles.orbSignal} ${signal.position}`}
          >
            <CheckCircle2 size={13} strokeWidth={2.2} />
            {signal.label}
          </span>
        ))}

        <div className={styles.reconOrb} aria-hidden="true">
          <div className={styles.reconOrbGlass} />

          <div className={styles.reconOrbInnerRing} />

          <div className={styles.reconOrbScan} />

          <div className={styles.reconOrbDocument}>
            <FileText size={27} strokeWidth={1.8} />
          </div>
        </div>

        <div
          className={styles.reconOrbShadow}
          aria-hidden="true"
        />
      </div>
    </section>
  );
}