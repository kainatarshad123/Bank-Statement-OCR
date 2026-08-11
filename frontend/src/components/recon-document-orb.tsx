"use client";

import {
  CheckCircle2,
  FileText,
  Search,
  ShieldCheck,
} from "lucide-react";

import styles from "@/components/statementflow-shell.module.css";

export function ReconDocumentOrb() {
  return (
    <section
      className={styles.intelligenceScene}
      aria-label="Recon document intelligence animation"
    >
      <div className={styles.sceneGlow} aria-hidden="true" />

      <div
        className={`${styles.signalRail} ${styles.signalRailLeft}`}
        aria-hidden="true"
      >
        <div className={styles.signalTrack}>
          <span>5 transactions</span>
          <span>Opening balance</span>
          <span>Currency detected</span>
          <span>Running balance</span>
          <span>Source linked</span>
        </div>
        <div className={styles.signalTrack} aria-hidden="true">
          <span>5 transactions</span>
          <span>Opening balance</span>
          <span>Currency detected</span>
          <span>Running balance</span>
          <span>Source linked</span>
        </div>
      </div>

      <div className={styles.orbStage} aria-hidden="true">
        <div className={styles.orbShadow} />

        <div className={`${styles.orbitRing} ${styles.orbitRingOuter}`}>
          <span />
          <span />
          <span />
        </div>

        <div className={`${styles.orbitRing} ${styles.orbitRingMiddle}`}>
          <span />
          <span />
        </div>

        <div className={styles.orbCore}>
          <div className={styles.orbGlass} />
          <div className={styles.orbScan} />

          <div className={styles.orbDocument}>
            <FileText size={28} strokeWidth={1.8} />
          </div>

          <div className={`${styles.orbNode} ${styles.orbNodeOne}`}>
            <Search size={12} />
          </div>

          <div className={`${styles.orbNode} ${styles.orbNodeTwo}`}>
            <CheckCircle2 size={12} />
          </div>

          <div className={`${styles.orbNode} ${styles.orbNodeThree}`}>
            <ShieldCheck size={12} />
          </div>
        </div>

        <div className={styles.orbCaption}>
          <strong>Recon intelligence core</strong>
          <span>Extract · verify · trace</span>
        </div>
      </div>

      <div
        className={`${styles.signalRail} ${styles.signalRailRight}`}
        aria-hidden="true"
      >
        <div className={styles.signalTrack}>
          <span>96.3% confidence</span>
          <span>Balance verified</span>
          <span>Native text</span>
          <span>OCR ready</span>
          <span>Review complete</span>
        </div>
        <div className={styles.signalTrack} aria-hidden="true">
          <span>96.3% confidence</span>
          <span>Balance verified</span>
          <span>Native text</span>
          <span>OCR ready</span>
          <span>Review complete</span>
        </div>
      </div>
    </section>
  );
}