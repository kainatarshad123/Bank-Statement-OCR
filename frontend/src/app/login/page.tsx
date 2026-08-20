"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  useEffect,
  useMemo,
  useState,
} from "react";
import type { FormEvent } from "react";

import {
  ArrowRight,
  CheckCircle2,
  Circle,
  Eye,
  EyeOff,
  FileCheck2,
  LockKeyhole,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import {
  getCurrentUser,
  loginUser,
  registerUser,
} from "@/lib/api";

import styles from "./login.module.css";

type AuthMode = "login" | "signup";

function ReconStar() {
  return (
    <span
      className={styles.reconStar}
      aria-hidden="true"
    >
      <i />
      <i />
      <i />
      <i />
      <i />
      <i />
    </span>
  );
}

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
          <ReconStar />
        </div>
      </div>

      <div className={styles.orbStatus}>
        <i />
        Source verification active
      </div>
    </div>
  );
}

function isValidEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(
    value.trim(),
  );
}

export default function LoginPage() {
  const router = useRouter();

  const [mode, setMode] =
    useState<AuthMode>("login");

  const [displayName, setDisplayName] =
    useState("");

  const [email, setEmail] =
    useState("");

  const [password, setPassword] =
    useState("");

  const [confirmPassword, setConfirmPassword] =
    useState("");

  const [rememberMe, setRememberMe] =
    useState(false);

  const [showPassword, setShowPassword] =
    useState(false);

  const [showConfirmPassword, setShowConfirmPassword] =
    useState(false);

  const [submitting, setSubmitting] =
    useState(false);

  const [error, setError] =
    useState("");

  const passwordChecks = useMemo(
    () => [
      {
        label: "At least 8 characters",
        valid: password.length >= 8,
      },
      {
        label: "One uppercase letter",
        valid: /[A-Z]/.test(password),
      },
      {
        label: "One lowercase letter",
        valid: /[a-z]/.test(password),
      },
      {
        label: "One number",
        valid: /\d/.test(password),
      },
      {
        label: "One special character",
        valid: /[^A-Za-z0-9\s]/.test(password),
      },
    ],
    [password],
  );

  const passwordIsStrong =
    passwordChecks.every((check) => check.valid);

  useEffect(() => {
    let cancelled = false;

    async function redirectAuthenticatedUser(): Promise<void> {
      try {
        await getCurrentUser();

        if (!cancelled) {
          router.replace("/");
        }
      } catch {
        // No active session. Remain on the auth screen.
      }
    }

    void redirectAuthenticatedUser();

    return () => {
      cancelled = true;
    };
  }, [router]);

  function switchMode(nextMode: AuthMode): void {
    setMode(nextMode);
    setError("");
    setPassword("");
    setConfirmPassword("");
    setShowPassword(false);
    setShowConfirmPassword(false);
  }

  async function handleSubmit(
    event: FormEvent<HTMLFormElement>,
  ): Promise<void> {
    event.preventDefault();

    if (submitting) {
      return;
    }

    const normalizedEmail =
      email.trim();

    if (!normalizedEmail || !password) {
      setError(
        "Enter your email and password to continue.",
      );
      return;
    }

    if (!isValidEmail(normalizedEmail)) {
      setError(
        "Enter a valid email address.",
      );
      return;
    }

    if (mode === "signup") {
      if (displayName.trim().length < 2) {
        setError(
          "Enter your name to create an account.",
        );
        return;
      }

      if (!passwordIsStrong) {
        setError(
          "Choose a stronger password that meets every requirement below.",
        );
        return;
      }

      if (password !== confirmPassword) {
        setError(
          "The passwords do not match.",
        );
        return;
      }
    }

    setSubmitting(true);
    setError("");

    try {
      if (mode === "signup") {
        await registerUser({
          display_name: displayName.trim(),
          email: normalizedEmail,
          password,
          remember_me: rememberMe,
        });
      } else {
        await loginUser({
          email: normalizedEmail,
          password,
          remember_me: rememberMe,
        });
      }

      router.replace("/");
      router.refresh();
    } catch (submitError) {
      setError(
        submitError instanceof Error
          ? submitError.message
          : mode === "signup"
            ? "Unable to create your account."
            : "Unable to sign in.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className={styles.page}>
      <section
        className={`${styles.shell} ${
          mode === "signup"
            ? styles.shellSignup
            : ""
        }`}
        aria-label={
          mode === "signup"
            ? "Create a Recon account"
            : "Recon sign in"
        }
      >
        <aside className={styles.brandPanel}>
          <div
            className={styles.brandGlow}
            aria-hidden="true"
          />

          <Link
            className={styles.brand}
            href="/login"
          >
            <span
              className={styles.logoMark}
              aria-hidden="true"
            >
              <ReconStar />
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
              <ReconStar />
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
                {mode === "signup"
                  ? "Create secure workspace access"
                  : "Secure workspace access"}
              </p>

              <h2>
                {mode === "signup"
                  ? "Create your account"
                  : "Welcome back"}
              </h2>

              <p>
                {mode === "signup"
                  ? "Create an account to access your Recon statement workspace."
                  : "Sign in to continue to your statement workspace."}
              </p>
            </div>

            <form
              className={styles.form}
              onSubmit={(event) => {
                void handleSubmit(event);
              }}
              noValidate
            >
              {mode === "signup" ? (
                <label className={styles.field}>
                  <span>Name</span>

                  <input
                    autoComplete="name"
                    onChange={(event) =>
                      setDisplayName(event.target.value)
                    }
                    placeholder="Your name"
                    type="text"
                    value={displayName}
                  />
                </label>
              ) : null}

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
                    autoComplete={
                      mode === "signup"
                        ? "new-password"
                        : "current-password"
                    }
                    onChange={(event) =>
                      setPassword(event.target.value)
                    }
                    placeholder={
                      mode === "signup"
                        ? "Create a strong password"
                        : "Enter your password"
                    }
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

              {mode === "signup" ? (
                <>
                  <div
                    className={styles.passwordRequirements}
                    aria-label="Password requirements"
                  >
                    {passwordChecks.map((check) => (
                      <span
                        key={check.label}
                        className={
                          check.valid
                            ? styles.passwordRequirementMet
                            : styles.passwordRequirement
                        }
                      >
                        {check.valid ? (
                          <CheckCircle2 size={13} />
                        ) : (
                          <Circle size={13} />
                        )}
                        {check.label}
                      </span>
                    ))}
                  </div>

                  <label className={styles.field}>
                    <span>Confirm password</span>

                    <span
                      className={styles.passwordControl}
                    >
                      <input
                        autoComplete="new-password"
                        onChange={(event) =>
                          setConfirmPassword(
                            event.target.value,
                          )
                        }
                        placeholder="Re-enter your password"
                        type={
                          showConfirmPassword
                            ? "text"
                            : "password"
                        }
                        value={confirmPassword}
                      />

                      <button
                        aria-label={
                          showConfirmPassword
                            ? "Hide confirmed password"
                            : "Show confirmed password"
                        }
                        onClick={() =>
                          setShowConfirmPassword(
                            (current) => !current,
                          )
                        }
                        type="button"
                      >
                        {showConfirmPassword ? (
                          <EyeOff size={18} />
                        ) : (
                          <Eye size={18} />
                        )}
                      </button>
                    </span>
                  </label>
                </>
              ) : null}

              <div className={styles.formOptions}>
                <label className={styles.remember}>
                  <input
                    checked={rememberMe}
                    onChange={(event) =>
                      setRememberMe(
                        event.target.checked,
                      )
                    }
                    type="checkbox"
                  />
                  <span>Remember me</span>
                </label>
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
                disabled={submitting}
                type="submit"
              >
                {submitting
                  ? mode === "signup"
                    ? "Creating account…"
                    : "Signing in…"
                  : mode === "signup"
                    ? "Create account"
                    : "Sign in"}

                {!submitting ? (
                  <ArrowRight size={18} />
                ) : null}
              </button>
            </form>

            <div className={styles.signupPrompt}>
              <span>
                {mode === "signup"
                  ? "Already have an account?"
                  : "New to Recon?"}
              </span>

              <button
                type="button"
                onClick={() =>
                  switchMode(
                    mode === "signup"
                      ? "login"
                      : "signup",
                  )
                }
              >
                {mode === "signup"
                  ? "Sign in"
                  : "Create an account"}
              </button>
            </div>

            <p className={styles.demoNote}>
              {mode === "signup"
                ? "Your password is stored only as a secure hash."
                : "Sign in to access your upload and review workspace."}
            </p>
          </div>
        </section>
      </section>
    </main>
  );
}
