"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import type { FormEvent } from "react";

import {
  ArrowRight,
  Eye,
  EyeOff,
  FileCheck2,
  LockKeyhole,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import styles from "./login.module.css";

/* =========================================================
   RECON LOGO
   Custom OCR / source-verification mark.
   Replaces only the old Landmark icon.
   ========================================================= */

function ReconMark() {
  return (
    <svg
      aria-hidden="true"
      className={styles.reconMark}
      viewBox="0 0 44 44"
      fill="none"
    >
      <path
        d="M13 16V13.8C13 12.81 13.81 12 14.8 12H17"
        stroke="currentColor"
        strokeWidth="2.3"
        strokeLinecap="round"
      />

      <path
        d="M27 12H29.2C30.19 12 31 12.81 31 13.8V16"
        stroke="currentColor"
        strokeWidth="2.3"
        strokeLinecap="round"
      />

      <path
        d="M31 28V30.2C31 31.19 30.19 32 29.2 32H27"
        stroke="currentColor"
        strokeWidth="2.3"
        strokeLinecap="round"
      />

      <path
        d="M17 32H14.8C13.81 32 13 31.19 13 30.2V28"
        stroke="currentColor"
        strokeWidth="2.3"
        strokeLinecap="round"
      />

      <path
        d="M17 19H27"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />

      <path
        d="M17 23H25"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />

      <path
        d="M17 27H22"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />

      <circle
        cx="28.5"
        cy="27.5"
        r="3.1"
        fill="currentColor"
      />

      <path
        d="M30.7 29.7L33.4 32.4"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />
    </svg>
  );
}

/* =========================================================
   OCR ORB
   Decorative only.
   Represents:
   - source PDF
   - OCR scanning
   - extracted transaction
   - reconciliation
   ========================================================= */

function OcrOrb() {
  return (
    <div
      className={styles.orbStage}
      aria-hidden="true"
    >
      <div className={styles.orbAmbientGlow} />

      <div className={styles.orbitRingOne} />
      <div className={styles.orbitRingTwo} />

      <div className={styles.orbChipTop}>
        <span>OCR confidence</span>
        <strong>98.7%</strong>
      </div>

      <div className={styles.orbChipRight}>
        <span>Balance</span>
        <strong>Matched</strong>
      </div>

      <div className={styles.orbChipBottom}>
        <span>Transactions</span>
        <strong>128</strong>
      </div>

      <div className={styles.ocrOrb}>
        <div className={styles.orbHighlight} />
        <div className={styles.orbGrid} />

        <div className={styles.statementPlane}>
          <div className={styles.statementSheet}>
            <div className={styles.statementHeader}>
              <span />
              <span />
            </div>

            <div className={styles.statementLine} />
            <div className={styles.statementLineShort} />

            <div className={styles.statementRows}>
              <i />
              <i />
              <i />
            </div>

            <div className={styles.detectedTransaction}>
              <span>12/08</span>
              <strong>€450.70</strong>
            </div>

            <div className={styles.statementRows}>
              <i />
              <i />
            </div>
          </div>

          <div className={styles.scanBeam} />
        </div>

        <div className={styles.orbCenterMark}>
          <ReconMark />
        </div>
      </div>

      <div className={styles.orbStatus}>
        <i />
        Source verification active
      </div>
    </div>
  );
}

export default function LoginPage() {
  const router = useRouter();

  const [showPassword, setShowPassword] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  function handleSubmit(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    if (!email.trim() || !password.trim()) {
      setError(
        "Enter your email and password to continue.",
      );
      return;
    }

    setError("");

    window.localStorage.setItem(
      "ledgerline.authenticated",
      "true",
    );

    router.replace("/");
  }

  return (
    <main className={styles.page}>
      <section
        className={styles.shell}
        aria-label="Recon sign in"
      >
        <aside className={styles.brandPanel}>
          <div
            className={styles.brandGlow}
            aria-hidden="true"
          />

          <Link
            className={styles.brand}
            href="/"
          >
            <span
              className={styles.logoMark}
              aria-hidden="true"
            >
              <ReconMark />
            </span>

            <span>Recon</span>
          </Link>

          <div className={styles.brandCopy}>
            <span className={styles.kicker}>
              <Sparkles size={13} />
              Financial document intelligence
            </span>

            <h1>
              Bank statements, verified at the source.
            </h1>

            <p>
              Extract transactions, trace every value to
              its page, and verify balances in one secure
              workspace.
            </p>
          </div>

          <OcrOrb />

          <div className={styles.trustList}>
            <span>
              <ShieldCheck size={15} />
              Local-first processing
            </span>

            <span>
              <FileCheck2 size={15} />
              Source-grounded review
            </span>
          </div>
        </aside>

        <section className={styles.formPanel}>
          <div className={styles.mobileBrand}>
            <span
              className={styles.logoMark}
              aria-hidden="true"
            >
              <ReconMark />
            </span>

            Recon
          </div>

          <div className={styles.formWrap}>
            <div className={styles.formHeading}>
              <span
                className={styles.securityIcon}
                aria-hidden="true"
              >
                <LockKeyhole size={18} />
              </span>

              <p className={styles.eyebrow}>
                Secure workspace access
              </p>

              <h2>Welcome back</h2>

              <p>
                Sign in to continue to your statement
                workspace.
              </p>
            </div>

            <form
              className={styles.form}
              onSubmit={handleSubmit}
              noValidate
            >
              <label className={styles.field}>
                <span>Email address</span>

                <input
                  autoComplete="email"
                  inputMode="email"
                  onChange={(event) =>
                    setEmail(event.target.value)
                  }
                  placeholder="you@example.com"
                  type="email"
                  value={email}
                />
              </label>

              <label className={styles.field}>
                <span>Password</span>

                <span
                  className={styles.passwordControl}
                >
                  <input
                    autoComplete="current-password"
                    onChange={(event) =>
                      setPassword(event.target.value)
                    }
                    placeholder="Enter your password"
                    type={
                      showPassword
                        ? "text"
                        : "password"
                    }
                    value={password}
                  />

                  <button
                    aria-label={
                      showPassword
                        ? "Hide password"
                        : "Show password"
                    }
                    onClick={() =>
                      setShowPassword(
                        (current) => !current,
                      )
                    }
                    type="button"
                  >
                    {showPassword ? (
                      <EyeOff size={18} />
                    ) : (
                      <Eye size={18} />
                    )}
                  </button>
                </span>
              </label>

              <div className={styles.formOptions}>
                <label className={styles.remember}>
                  <input type="checkbox" />
                  <span>Remember me</span>
                </label>

                <button
                  className={styles.textButton}
                  type="button"
                >
                  Forgot password?
                </button>
              </div>

              {error ? (
                <p
                  className={styles.error}
                  role="alert"
                >
                  {error}
                </p>
              ) : null}

              <button
                className={styles.submit}
                type="submit"
              >
                Sign in
                <ArrowRight size={18} />
              </button>
            </form>

            <div className={styles.divider}>
              <span>or continue with</span>
            </div>

            <div className={styles.socialRow}>
              <button
                type="button"
                aria-label="Continue with Google"
              >
                <svg
                  aria-hidden="true"
                  className={styles.googleMark}
                  viewBox="0 0 24 24"
                >
                  <path
                    fill="#4285F4"
                    d="M21.6 12.23c0-.71-.06-1.39-.18-2.05H12v3.88h5.39a4.61 4.61 0 0 1-2 3.03v2.52h3.24c1.9-1.75 2.97-4.33 2.97-7.38Z"
                  />

                  <path
                    fill="#34A853"
                    d="M12 22c2.7 0 4.97-.9 6.63-2.39l-3.24-2.52c-.9.6-2.05.96-3.39.96-2.61 0-4.82-1.76-5.61-4.13H3.04v2.59A10 10 0 0 0 12 22Z"
                  />

                  <path
                    fill="#FBBC05"
                    d="M6.39 13.92A6.02 6.02 0 0 1 6.08 12c0-.67.12-1.32.31-1.92V7.49H3.04A10 10 0 0 0 2 12c0 1.61.38 3.14 1.04 4.51l3.35-2.59Z"
                  />

                  <path
                    fill="#EA4335"
                    d="M12 5.95c1.47 0 2.79.5 3.83 1.5l2.87-2.87A9.62 9.62 0 0 0 12 2a10 10 0 0 0-8.96 5.49l3.35 2.59C7.18 7.71 9.39 5.95 12 5.95Z"
                  />
                </svg>

                Google
              </button>

              <button
                type="button"
                aria-label="Continue with Microsoft"
              >
                <span
                  className={styles.microsoftMark}
                  aria-hidden="true"
                >
                  <i />
                  <i />
                  <i />
                  <i />
                </span>

                Microsoft
              </button>
            </div>

            <div className={styles.signupPrompt}>
              <span>New to Recon?</span>

              <button type="button">
                Create an account
              </button>
            </div>

            <p className={styles.demoNote}>
              Sign in to access your upload and review
              workspace.
            </p>
          </div>
        </section>
      </section>
    </main>
  );
}