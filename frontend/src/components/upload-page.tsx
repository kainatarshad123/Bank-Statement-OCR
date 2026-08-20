"use client";

import {
  ArrowLeft,
  Bell,
  ChevronDown,
  FileCheck2,
  LockKeyhole,
  LogOut,
  ShieldCheck,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import styles from "@/components/upload-page.module.css";
import { UploadZone } from "@/components/upload-zone";

export function UploadPage() {
  const router = useRouter();
  const [profileOpen, setProfileOpen] = useState(false);
  const [resultMode, setResultMode] = useState(false);
  const profileMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handlePointerDown(event: MouseEvent): void {
      if (
        profileMenuRef.current &&
        !profileMenuRef.current.contains(event.target as Node)
      ) {
        setProfileOpen(false);
      }
    }

    document.addEventListener("mousedown", handlePointerDown);

    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
    };
  }, []);

  function handleSignOut(): void {
    window.localStorage.removeItem("ledgerline.authenticated");
    setProfileOpen(false);
    router.replace("/login");
  }

  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <button
          type="button"
          className={styles.brandButton}
          onClick={() => router.push("/")}
          aria-label="Return to Recon dashboard"
        >
          <span className={styles.logo} aria-hidden="true">
            <span />
            <span />
            <span />
            <span />
            <span />
            <span />
          </span>

          <span className={styles.brandBlock}>
            <span className={styles.brandText}>Recon</span>
            <small>Statement verification</small>
          </span>
        </button>

        <div className={styles.headerActions}>
          <span className={styles.systemStatus}>
            <span />
            System ready
          </span>

          <button
            type="button"
            className={styles.iconButton}
            aria-label="Notifications"
          >
            <Bell size={18} />
          </button>

          <div className={styles.profileMenu} ref={profileMenuRef}>
            <button
              type="button"
              className={styles.profileButton}
              aria-label="Open profile menu"
              aria-expanded={profileOpen}
              onClick={() => setProfileOpen((current) => !current)}
            >
              <span>K</span>
              <strong>Kainat</strong>
              <ChevronDown size={15} />
            </button>

            {profileOpen ? (
              <div className={styles.profileDropdown} role="menu">
                <div className={styles.profileSummary}>
                  <span>K</span>
                  <div>
                    <strong>Kainat</strong>
                    <small>Recon workspace</small>
                  </div>
                </div>

                <button
                  type="button"
                  role="menuitem"
                  onClick={handleSignOut}
                >
                  <LogOut size={16} />
                  Sign out
                </button>
              </div>
            ) : null}
          </div>
        </div>
      </header>

      <section
        className={`${styles.content} ${
          resultMode ? styles.contentResult : ""
        }`}
      >
        <div className={styles.topRow}>
          <button
            type="button"
            className={styles.backButton}
            onClick={() => router.push("/")}
          >
            <ArrowLeft size={17} />
            Dashboard
          </button>

          {resultMode ? (
            <button
              type="button"
              className={styles.newStatementButton}
              onClick={() => window.location.reload()}
            >
              New statement
            </button>
          ) : null}
        </div>

        {!resultMode ? (
          <header className={styles.uploadIntro}>
            <span className={styles.eyebrow}>New statement</span>
            <h1>Upload a bank statement</h1>
            <p>
              Add one PDF to extract transactions, verify balances,
              and trace values back to the source page.
            </p>
          </header>
        ) : null}

        <section
          className={`${styles.workspace} ${
            resultMode ? styles.workspaceResult : ""
          }`}
        >
          <UploadZone onResultModeChange={setResultMode} />
        </section>

        {!resultMode ? (
          <section
            className={styles.trustStrip}
            aria-label="Statement processing information"
          >
            <article>
              <LockKeyhole size={17} />
              <div>
                <strong>Private processing</strong>
                <span>
                  Your statement stays within your configured system.
                </span>
              </div>
            </article>

            <article>
              <ShieldCheck size={17} />
              <div>
                <strong>Balance verification</strong>
                <span>
                  Opening, closing, debit, and credit totals are checked.
                </span>
              </div>
            </article>

            <article>
              <FileCheck2 size={17} />
              <div>
                <strong>Source-grounded review</strong>
                <span>
                  Extracted values can be checked against the original PDF.
                </span>
              </div>
            </article>
          </section>
        ) : null}
      </section>
    </main>
  );
}