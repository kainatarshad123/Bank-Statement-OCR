"use client";

import {
  AlertCircle,
  ArrowLeft,
  BarChart3,
  CheckCircle2,
  ChevronDown,
  FileCheck2,
  FileClock,
  FileText,
  LayoutDashboard,
  LockKeyhole,
  LoaderCircle,
  LogOut,
  Menu,
  ScanSearch,
  Search,
  ShieldCheck,
  Table2,
  Upload,
  X,
} from "lucide-react";
import { useRouter } from "next/navigation";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { ReconDocumentOrb } from "@/components/recon-document-orb";
import { StatementHistoryPanel } from "@/components/statement-history-panel";
import { UploadZone } from "@/components/upload-zone";
import { StatementWorkspace } from "@/components/statement-workspace";
import styles from "@/components/statementflow-shell.module.css";
import {
  deleteAllStatements,
  deleteStatement,
  getStatementHistory,
  getStoredStatementFile,
  getStoredStatementResult,
  logoutUser,
  type AuthenticatedUser,
  type StatementHistoryItem,
  type StatementProcessingResponse,
} from "@/lib/api";

type DashboardView =
  | "dashboard"
  | "history"
  | "stored"
  | "analytics"

function formatStatus(status: string | null | undefined): string {
  if (!status) {
    return "uploaded";
  }

  return status.replaceAll("_", " ");
}

function getStatusClass(status: string | null | undefined): string {
  switch (status) {
    case "completed":
    case "reconciled":
      return styles.status_completed;

    case "review_required":
    case "not_reconciled":
      return styles.status_review_required;

    case "failed":
      return styles.status_failed;

    default:
      return styles.status_uploaded;
  }
}


const RECON_WORKFLOW_STEPS = [
  {
    number: "01",
    title: "Upload & Inspect",
    description:
      "Add a PDF or image statement. Recon detects the document type, layout, and extraction route.",
  },
  {
    number: "02",
    title: "Extract & Verify",
    description:
      "Native text or OCR is normalized, source-grounded, and checked against balances and totals.",
  },
  {
    number: "03",
    title: "Review & Correct",
    description:
      "Review flagged transactions, inspect source evidence, and save persistent corrections.",
  },
] as const;

const RECON_CAPABILITIES = [
  "Native PDF extraction",
  "Scanned statement OCR",
  "PDF, JPG, JPEG, PNG",
  "Transaction parsing",
  "Debit / credit detection",
  "Running balance checks",
  "Statement metadata",
  "Confidence scoring",
  "Manual transaction review",
  "Persistent corrections",
  "Source-page verification",
  "CSV + JSON export",
] as const;

const RECON_FAQS = [
  {
    question: "Can Recon process scanned bank statements?",
    answer:
      "Yes. Recon accepts PDF, JPG, JPEG, and PNG statements. When native document text is not sufficient, the processing pipeline can use OCR to extract statement content.",
  },
  {
    question: "Does Recon only work with one bank layout?",
    answer:
      "Recon is designed around normalized statement data rather than a single fixed visual template. Extraction results are converted into a consistent transaction and metadata structure for verification.",
  },
  {
    question: "How does Recon verify extracted transactions?",
    answer:
      "Recon checks statement-level balances and transaction totals, preserves extraction warnings, and exposes confidence and source evidence so questionable values can be reviewed.",
  },
  {
    question: "Can I see where a transaction came from?",
    answer:
      "Yes. When source coordinates are available, Recon can open the original statement page and highlight the source region associated with the selected transaction.",
  },
  {
    question: "What happens when an extraction needs review?",
    answer:
      "Transactions can be flagged for review based on the processing result. The review workspace lets you inspect, correct, add, or delete transactions and then reruns the stored reconciliation state.",
  },
  {
    question: "Can extracted data be exported?",
    answer:
      "Yes. The current review workspace supports transaction CSV export and a JSON export containing the processed statement result.",
  },
] as const;

const DEMO_TRANSACTIONS = [
  {
    date: "03 Jul",
    description: "Salary deposit",
    debit: "—",
    credit: "85,000.00",
    status: "Verified",
  },
  {
    date: "04 Jul",
    description: "ATM withdrawal",
    debit: "10,000.00",
    credit: "—",
    status: "Verified",
  },
  {
    date: "05 Jul",
    description: "Utility payment",
    debit: "4,820.00",
    credit: "—",
    status: "Review",
  },
  {
    date: "07 Jul",
    description: "Bank transfer",
    debit: "12,500.00",
    credit: "—",
    status: "Verified",
  },
] as const;

interface DashboardShellProps {
  user: AuthenticatedUser;
}

function getUserInitial(user: AuthenticatedUser): string {
  const source = user.display_name.trim() || user.email.trim();
  return source.charAt(0).toUpperCase() || "R";
}

export function DashboardShell({
  user,
}: DashboardShellProps) {
  const router = useRouter();
  const [activeView, setActiveView] =
    useState<DashboardView>("dashboard");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const [searchValue, setSearchValue] = useState("");
  const [uploadSessionKey, setUploadSessionKey] = useState(0);
  const [statements, setStatements] = useState<StatementHistoryItem[]>(
    [],
  );
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState<string | null>(
    null,
  );

  const [deletingStatementId, setDeletingStatementId] =
    useState<string | null>(null);

  const [clearingHistory, setClearingHistory] =
    useState(false);

  const [openingStatementId, setOpeningStatementId] =
    useState<string | null>(null);

  const [storedStatementFile, setStoredStatementFile] =
    useState<File | null>(null);

  const [storedStatementResponse, setStoredStatementResponse] =
    useState<StatementProcessingResponse | null>(null);

  const [storedStatementError, setStoredStatementError] =
    useState<string | null>(null);

  const mainAreaRef = useRef<HTMLElement | null>(null);

  const scrollMainAreaToTop = useCallback((): void => {
    const mainArea = mainAreaRef.current;

    if (!mainArea) {
      return;
    }

    mainArea.scrollTop = 0;
    mainArea.scrollLeft = 0;
  }, []);

const loadHistory = useCallback(async (): Promise<void> => {
    setHistoryLoading(true);
    setHistoryError(null);

    try {
      const response = await getStatementHistory({
        limit: 200,
        offset: 0,
      });

      setStatements(response.statements);
    } catch (error) {
      setHistoryError(
        error instanceof Error
          ? error.message
          : "Statement history could not be loaded.",
      );
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      void loadHistory();
    }, 0);

    return () => {
      window.clearTimeout(timeoutId);
    };
  }, [loadHistory]);

  useEffect(() => {
    const animationFrameId = window.requestAnimationFrame(() => {
      scrollMainAreaToTop();
    });

    return () => {
      window.cancelAnimationFrame(animationFrameId);
    };
  }, [activeView, uploadSessionKey, scrollMainAreaToTop]);

  useEffect(() => {
    function closeProfileMenu(event: MouseEvent): void {
      const target = event.target as HTMLElement | null;

      if (!target?.closest('[data-profile-menu]')) {
        setProfileMenuOpen(false);
      }
    }

    document.addEventListener("mousedown", closeProfileMenu);

    return () => {
      document.removeEventListener("mousedown", closeProfileMenu);
    };
  }, []);

  const filteredStatements = useMemo(() => {
    const query = searchValue.trim().toLowerCase();

    if (!query) {
      return statements.slice(0, 10);
    }

    return statements
      .filter((statement) => {
        const searchableValue = [
          statement.original_filename,
          statement.status,
          statement.processing_status,
          statement.reconciliation_status,
        ]
          .filter(
            (value): value is string =>
              typeof value === "string" && value.length > 0,
          )
          .join(" ")
          .toLowerCase();

        return searchableValue.includes(query);
      })
      .slice(0, 10);
  }, [searchValue, statements]);


  async function openStoredStatement(
    statement: StatementHistoryItem,
  ): Promise<void> {
    if (
      !statement.has_result ||
      openingStatementId !== null
    ) {
      return;
    }

    setOpeningStatementId(statement.statement_id);
    setStoredStatementError(null);
    setStoredStatementFile(null);
    setStoredStatementResponse(null);

    try {
      const [response, file] = await Promise.all([
        getStoredStatementResult(statement.statement_id),
        getStoredStatementFile(
          statement.statement_id,
          statement.original_filename,
        ),
      ]);

      if (response.result === null) {
        throw new Error(
          "The stored statement does not contain a usable extraction result.",
        );
      }

      setStoredStatementResponse(response);
      setStoredStatementFile(file);
      setActiveView("stored");
      setSidebarOpen(false);
    } catch (error) {
      setStoredStatementError(
        error instanceof Error
          ? error.message
          : "The stored statement could not be opened.",
      );
      setActiveView("history");
    } finally {
      setOpeningStatementId(null);
    }
  }

  function closeStoredStatement(): void {
    setStoredStatementFile(null);
    setStoredStatementResponse(null);
    setStoredStatementError(null);
    setActiveView("history");
  }

  async function handleDeleteStatement(
    statement: StatementHistoryItem,
  ): Promise<void> {
    if (deletingStatementId !== null || clearingHistory) {
      return;
    }

    setDeletingStatementId(statement.statement_id);
    setHistoryError(null);

    try {
      await deleteStatement(statement.statement_id);

      if (
        storedStatementResponse?.statement_id ===
        statement.statement_id
      ) {
        setStoredStatementFile(null);
        setStoredStatementResponse(null);
        setStoredStatementError(null);
        setActiveView("history");
      }

      await loadHistory();
    } catch (error) {
      setHistoryError(
        error instanceof Error
          ? error.message
          : "The statement could not be deleted.",
      );
    } finally {
      setDeletingStatementId(null);
    }
  }

  async function handleClearHistory(): Promise<void> {
    if (clearingHistory || deletingStatementId !== null) {
      return;
    }

    setClearingHistory(true);
    setHistoryError(null);

    try {
      await deleteAllStatements();

      setStoredStatementFile(null);
      setStoredStatementResponse(null);
      setStoredStatementError(null);
      setStatements([]);
      setActiveView("history");

      await loadHistory();
    } catch (error) {
      setHistoryError(
        error instanceof Error
          ? error.message
          : "Statement history could not be cleared.",
      );
    } finally {
      setClearingHistory(false);
    }
  }

  function toggleSidebar(): void {
    if (window.innerWidth <= 900) {
      setSidebarOpen((current) => !current);
      return;
    }

    setSidebarCollapsed((current) => !current);
  }

  function selectView(view: DashboardView): void {
    setActiveView(view);
    setSidebarOpen(false);

    if (view !== "stored") {
      setStoredStatementError(null);
    }
  }

  function startNewUpload(): void {
    setSidebarOpen(false);
    setStoredStatementFile(null);
    setStoredStatementResponse(null);
    setStoredStatementError(null);
    setActiveView("dashboard");
    setUploadSessionKey((current) => current + 1);
  }

  async function signOut(): Promise<void> {
    setProfileMenuOpen(false);

    try {
      await logoutUser();
    } finally {
      router.replace("/login");
      router.refresh();
    }
  }

  return (
    <main
      className={`${styles.appShell} ${
        sidebarCollapsed ? styles.sidebarCollapsed : ""
      }`}
    >
      <header className={styles.topHeader}>
        <div className={styles.headerBrand}>
          <button
            type="button"
            className={styles.menuButton}
            onClick={toggleSidebar}
            aria-label={
              sidebarCollapsed
                ? "Open sidebar"
                : "Close sidebar"
            }
          >
            <Menu size={21} />
          </button>

          <div
            className={styles.logoMark}
            aria-hidden="true"
          >
            <span />
            <span />
            <span />
            <span />
            <span />
            <span />
          </div>

          <div className={styles.brandText}>
            <strong>Recon</strong>
            <small>Statement verification</small>
          </div>
        </div>

        <div className={styles.headerPageTitle}>
          <span>
            {activeView === "history" && "Statement history"}
            {activeView === "stored" && "Statement workspace"}
            {activeView === "analytics" && "Processing analytics"}
          </span>
        </div>

        <div className={styles.headerActions}>
          <div className={styles.profileMenuWrap} data-profile-menu>
            <button
              type="button"
              className={styles.profileButton}
              aria-label="Open profile menu"
              aria-expanded={profileMenuOpen}
              onClick={() => setProfileMenuOpen((current) => !current)}
            >
              <span className={styles.avatar}>{getUserInitial(user)}</span>
              <span className={styles.profileName}>{user.display_name}</span>
              <ChevronDown
                className={profileMenuOpen ? styles.chevronOpen : ""}
                size={15}
              />
            </button>

            {profileMenuOpen ? (
              <div className={styles.profileMenu} role="menu">
                <div className={styles.profileSummary}>
                  <span className={styles.profileMenuAvatar}>{getUserInitial(user)}</span>
                  <div>
                    <strong>{user.display_name}</strong>
                    <small>Recon workspace</small>
                  </div>
                </div>

                <button
                  type="button"
                  role="menuitem"
                  className={styles.signOutButton}
                  onClick={() => void signOut()}
                >
                  <LogOut size={16} />
                  Sign out
                </button>
              </div>
            ) : null}
          </div>
        </div>
      </header>

      {sidebarOpen && (
        <button
          type="button"
          className={styles.mobileBackdrop}
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation"
        />
      )}

      <aside
        className={`${styles.sidebar} ${
          sidebarOpen ? styles.sidebarOpen : ""
        }`}
        aria-label="Workspace navigation"
      >
        <div className={styles.mobileSidebarHeader}>
          <strong>Recon</strong>

          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X size={20} />
          </button>
        </div>

        <button
          type="button"
          className={styles.newStatementButton}
          onClick={startNewUpload}
        >
          <Upload size={19} />
          New statement
        </button>

        <label className={styles.sidebarSearch}>
          <Search size={17} />

          <input
            type="search"
            value={searchValue}
            onChange={(event) => setSearchValue(event.target.value)}
            placeholder="Search statements"
            aria-label="Search recent statements"
          />
        </label>

        <section className={styles.sidebarSection}>
          <div className={styles.sidebarSectionHeader}>
            <span>Workspace</span>
          </div>

          <button
            type="button"
            className={
              activeView === "dashboard"
                ? styles.sidebarLinkActive
                : styles.sidebarLink
            }
            onClick={() => selectView("dashboard")}
          >
            <LayoutDashboard size={18} />
            Dashboard
          </button>

          <button
            type="button"
            className={
              activeView === "history" ||
              activeView === "stored"
                ? styles.sidebarLinkActive
                : styles.sidebarLink
            }
            onClick={() => selectView("history")}
          >
            <FileClock size={18} />
            Statement history
          </button>

          <button
            type="button"
            className={
              activeView === "analytics"
                ? styles.sidebarLinkActive
                : styles.sidebarLink
            }
            onClick={() => selectView("analytics")}
          >
            <BarChart3 size={18} />
            Processing analytics
          </button>
        </section>

        <section className={styles.sidebarSection}>
          <div className={styles.sidebarSectionHeader}>
            <span>Recent statements</span>
            <strong>{statements.length}</strong>
          </div>

          <div className={styles.recentList}>
            {historyLoading && statements.length === 0 ? (
              <div className={styles.emptyRecentStatements}>
                <LoaderCircle className="spinning" size={24} />
                <strong>Loading history</strong>
              </div>
            ) : filteredStatements.length === 0 ? (
              <div className={styles.emptyRecentStatements}>
                <FileText size={24} />
                <strong>No statements found</strong>
                <p>Uploaded statements will appear here.</p>
              </div>
            ) : (
              filteredStatements.map((statement) => (
                <button
                  type="button"
                  key={statement.statement_id}
                  className={styles.recentStatement}
                  disabled={openingStatementId !== null}
                  onClick={() => {
                    if (statement.has_result) {
                      void openStoredStatement(statement);
                    } else {
                      selectView("history");
                    }
                  }}
                >
                  <div className={styles.recentFileIcon}>
                    <FileText size={18} />
                  </div>

                  <div className={styles.recentStatementDetails}>
                    <strong>{statement.original_filename}</strong>

                    <span>
                      {statement.transaction_count ?? 0} rows ·{" "}
                      {statement.warning_count ?? 0} warnings
                    </span>

                    <small
                      className={getStatusClass(statement.status)}
                    >
                      {formatStatus(statement.status)}
                    </small>
                  </div>
                </button>
              ))
            )}
          </div>
        </section>

      </aside>

      <section ref={mainAreaRef} className={styles.mainArea}>
        {activeView === "dashboard" && (
          <DashboardContent
            key={uploadSessionKey}
            onHistoryChanged={loadHistory}
            onResultModeChanged={scrollMainAreaToTop}
          />
        )}

        {activeView === "history" && (
          <StatementHistoryPanel
            statements={statements}
            loading={historyLoading}
            error={storedStatementError ?? historyError}
            openingStatementId={openingStatementId}
            deletingStatementId={deletingStatementId}
            clearingHistory={clearingHistory}
            onRefresh={loadHistory}
            onOpenStatement={openStoredStatement}
            onDeleteStatement={handleDeleteStatement}
            onClearHistory={handleClearHistory}
          />
        )}

        {activeView === "stored" &&
          storedStatementFile &&
          storedStatementResponse && (
            <StoredStatementView
              file={storedStatementFile}
              response={storedStatementResponse}
              onBack={closeStoredStatement}
            />
          )}

        {activeView === "stored" &&
          (!storedStatementFile ||
            !storedStatementResponse) && (
            <StoredStatementUnavailable
              onBack={closeStoredStatement}
            />
          )}

        {activeView === "analytics" && (
          <ProcessingAnalytics statements={statements} />
        )}
      </section>
    </main>
  );
}

interface DashboardContentProps {
  onHistoryChanged: () => void | Promise<void>;
  onResultModeChanged: () => void;
}

function DashboardContent({
  onHistoryChanged,
  onResultModeChanged,
}: DashboardContentProps) {
  const [resultMode, setResultMode] = useState(false);

  useEffect(() => {
    const animationFrameId = window.requestAnimationFrame(() => {
      onResultModeChanged();
    });

    return () => {
      window.cancelAnimationFrame(animationFrameId);
    };
  }, [resultMode, onResultModeChanged]);

  return (
    <div
      className={`${styles.dashboardPage} ${
        resultMode ? styles.dashboardResultPage : ""
      }`}
    >
      {!resultMode ? (
        <>
          <header className={styles.dashboardUploadHeading}>
            <span>Bank statement OCR</span>
            <h1>Turn a bank statement into verified data.</h1>
            <p>
              Select a PDF, JPG, or PNG statement and Recon will upload it,
              extract its transactions, verify the balances, and open the
              review workspace automatically.
            </p>
          </header>

          <ReconDocumentOrb />
        </>
      ) : null}

      <section
        className={`${styles.dashboardUploadPanel} ${
          resultMode ? styles.dashboardUploadPanelResult : ""
        }`}
      >
        <UploadZone
          onHistoryChanged={onHistoryChanged}
          onResultModeChange={setResultMode}
        />
      </section>

      {!resultMode ? (
        <section
          className={styles.dashboardTrustStrip}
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
              <strong>Source evidence</strong>
              <span>
                Extracted values can be traced back to the original statement.
              </span>
            </div>
          </article>
        </section>
      ) : null}

      {!resultMode ? (
        <section
          className={styles.aboutRecon}
          aria-labelledby="about-recon-title"
        >
          <header className={styles.aboutReconHeading}>
            <div>
              <span>How Recon works</span>
              <h2 id="about-recon-title">
                From statement to verified data.
              </h2>
              <p>
                Three simple stages keep the workflow clear while Recon handles
                the detailed extraction and verification work underneath.
              </p>
            </div>
          </header>

          <div
            className={styles.reconWorkflow}
            role="list"
            aria-label="How Recon processes a bank statement"
          >
            {RECON_WORKFLOW_STEPS.map((step) => (
              <article
                className={styles.reconWorkflowStep}
                role="listitem"
                key={step.number}
              >
                <div className={styles.reconWorkflowCircle}>
                  <span>{step.number}</span>
                </div>

                <div className={styles.reconWorkflowCopy}>
                  <strong>{step.title}</strong>
                  <p>{step.description}</p>
                </div>
              </article>
            ))}
          </div>
        </section>
      ) : null}

      {!resultMode ? (
        <section className={styles.reconExtractionFeature}>
          <div className={styles.reconExtractionCopy}>
            <span className={styles.sectionEyebrow}>
              Statement intelligence
            </span>

            <h2>
              From a bank statement to structured, reviewable data.
            </h2>

            <p className={styles.sectionIntroduction}>
              Recon combines document extraction, transaction normalization,
              reconciliation, and source evidence in one review workflow.
            </p>

            <div className={styles.extractionFeatureList}>
              <article>
                <div className={styles.featureIcon}>
                  <ScanSearch size={19} />
                </div>

                <div>
                  <strong>Native text + OCR routing</strong>
                  <p>
                    Digital statements can use embedded document text, while
                    scanned pages can move through the OCR extraction path.
                  </p>
                </div>
              </article>

              <article>
                <div className={styles.featureIcon}>
                  <Table2 size={19} />
                </div>

                <div>
                  <strong>Structured transaction data</strong>
                  <p>
                    Dates, descriptions, debit, credit, and balance values are
                    normalized into a consistent review table.
                  </p>
                </div>
              </article>

              <article>
                <div className={styles.featureIcon}>
                  <ShieldCheck size={19} />
                </div>

                <div>
                  <strong>Verify against the source</strong>
                  <p>
                    Confidence, raw source text, page information, and
                    available bounding boxes support transaction-level
                    verification.
                  </p>
                </div>
              </article>
            </div>
          </div>

          <div
            className={styles.reconDemoCard}
            aria-label="Example Recon extraction result"
          >
            <header className={styles.demoDocumentHeader}>
              <div>
                <span className={styles.demoStatusDot} />

                <div>
                  <strong>Statement extraction</strong>
                  <small>Demo processing result</small>
                </div>
              </div>

              <span className={styles.demoFileType}>PDF</span>
            </header>

            <div className={styles.demoFileRow}>
              <FileText size={18} />

              <div>
                <strong>Sample_Bank_Statement.pdf</strong>
                <span>Native PDF · 4 pages</span>
              </div>

              <span className={styles.demoVerifiedBadge}>
                <CheckCircle2 size={13} />
                Processed
              </span>
            </div>

            <section className={styles.demoTransactionCard}>
              <header>
                <div>
                  <span>Extracted transactions</span>
                  <strong>4 example rows</strong>
                </div>

                <span>PKR</span>
              </header>

              <div className={styles.demoTable}>
                <div className={styles.demoTableHeader}>
                  <span>Date</span>
                  <span>Description</span>
                  <span>Debit</span>
                  <span>Credit</span>
                  <span>Status</span>
                </div>

                {DEMO_TRANSACTIONS.map((transaction) => (
                  <div
                    className={styles.demoTableRow}
                    key={`${transaction.date}-${transaction.description}`}
                  >
                    <span>{transaction.date}</span>
                    <strong>{transaction.description}</strong>
                    <span>{transaction.debit}</span>
                    <span>{transaction.credit}</span>

                    <small
                      className={
                        transaction.status === "Review"
                          ? styles.demoReviewStatus
                          : styles.demoVerifiedStatus
                      }
                    >
                      {transaction.status}
                    </small>
                  </div>
                ))}
              </div>
            </section>

            <div className={styles.demoResultFooter}>
              <span>
                <CheckCircle2 size={14} />
                Balance check passed
              </span>

              <span>
                <FileCheck2 size={14} />
                Source evidence available
              </span>
            </div>
          </div>
        </section>
      ) : null}

      {!resultMode ? (
        <section className={styles.reconCapabilities}>
          <header>
            <span className={styles.sectionEyebrow}>
              Recon capabilities
            </span>

            <h2>One workflow for the complete statement review.</h2>

            <p>
              The interface brings together the extraction, reconciliation,
              correction, and export features already available in Recon.
            </p>
          </header>

          <div className={styles.capabilityCloud}>
            {RECON_CAPABILITIES.map((capability) => (
              <span key={capability}>{capability}</span>
            ))}
          </div>
        </section>
      ) : null}

      {!resultMode ? (
        <section
          className={styles.reconFaq}
          aria-labelledby="recon-faq-title"
        >
          <header>
            <span className={styles.sectionEyebrow}>
              Frequently asked questions
            </span>

            <h2 id="recon-faq-title">
              Everything you need to know about Recon.
            </h2>

            <p>
              A quick overview of the statement-processing and review workflow.
            </p>
          </header>

          <div className={styles.faqList}>
            {RECON_FAQS.map((faq) => (
              <details className={styles.faqItem} key={faq.question}>
                <summary>
                  <span>{faq.question}</span>
                  <ChevronDown size={18} />
                </summary>

                <div className={styles.faqAnswer}>
                  <p>{faq.answer}</p>
                </div>
              </details>
            ))}
          </div>
        </section>
      ) : null}

      {!resultMode ? (
        <footer className={styles.reconFooter}>
          <div className={styles.footerMain}>
            <div className={styles.footerBrand}>
              <div className={styles.footerLogo}>
                <span />
                <span />
                <span />
                <span />
                <span />
                <span />
              </div>

              <div>
                <strong>Recon</strong>
                <p>
                  Bank statement extraction, reconciliation, and
                  source-grounded review.
                </p>
              </div>
            </div>

            <div className={styles.footerColumns}>
              <div>
                <strong>Processing</strong>
                <span>Native PDF extraction</span>
                <span>OCR fallback</span>
                <span>Transaction parsing</span>
              </div>

              <div>
                <strong>Verification</strong>
                <span>Balance checks</span>
                <span>Confidence review</span>
                <span>Source evidence</span>
              </div>

              <div>
                <strong>Output</strong>
                <span>CSV export</span>
                <span>JSON export</span>
                <span>Correction history</span>
              </div>
            </div>
          </div>

          <div className={styles.footerBottom}>
            <span>© 2026 Recon</span>
            <span>Intelligent bank statement processing</span>
          </div>
        </footer>
      ) : null}
    </div>
  );
}

interface StoredStatementViewProps {
  file: File;
  response: StatementProcessingResponse;
  onBack: () => void;
}

function StoredStatementView({
  file,
  response,
  onBack,
}: StoredStatementViewProps) {
  return (
    <div style={{ display: "grid", gap: "16px" }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "16px",
          padding: "16px 20px",
          border: "1px solid #dbe3ee",
          borderRadius: "14px",
          background: "#ffffff",
        }}
      >
        <div>
          <strong style={{ display: "block", marginBottom: "4px" }}>
            Reopened stored statement
          </strong>
          <span style={{ color: "#64748b", fontSize: "13px" }}>
            {file.name}
          </span>
        </div>

        <button
          type="button"
          onClick={onBack}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            minHeight: "40px",
            padding: "0 14px",
            border: "1px solid #dbe3ee",
            borderRadius: "10px",
            background: "#ffffff",
            cursor: "pointer",
            fontWeight: 700,
          }}
        >
          <ArrowLeft size={17} />
          Back to history
        </button>
      </div>

      <StatementWorkspace file={file} response={response} />
    </div>
  );
}


interface ProcessingAnalyticsProps {
  statements: StatementHistoryItem[];
}

function ProcessingAnalytics({
  statements,
}: ProcessingAnalyticsProps) {
  const analytics = useMemo(() => {
    const totalTransactions = statements.reduce(
      (total, statement) =>
        total + (statement.transaction_count ?? 0),
      0,
    );

    const totalWarnings = statements.reduce(
      (total, statement) =>
        total + statement.warning_count,
      0,
    );

    const reviewCount = statements.filter(
      (statement) =>
        statement.status === "review_required" ||
        statement.reconciliation_status === "not_reconciled",
    ).length;

    const failedCount = statements.filter(
      (statement) => statement.status === "failed",
    ).length;

    const reconciliationEligible = statements.filter(
      (statement) =>
        statement.reconciliation_status === "reconciled" ||
        statement.reconciliation_status === "not_reconciled",
    );

    const reconciledCount = reconciliationEligible.filter(
      (statement) =>
        statement.reconciliation_status === "reconciled",
    ).length;

    const reconciliationRate =
      reconciliationEligible.length > 0
        ? Math.round(
            (reconciledCount /
              reconciliationEligible.length) *
              100,
          )
        : null;

    const routeCounts = new Map<string, number>();
    const statusCounts = new Map<string, number>();

    statements.forEach((statement) => {
      const route =
        statement.extraction_route?.trim() || "unknown";

      routeCounts.set(
        route,
        (routeCounts.get(route) ?? 0) + 1,
      );

      const status = statement.status || "uploaded";

      statusCounts.set(
        status,
        (statusCounts.get(status) ?? 0) + 1,
      );
    });

    const extractionRoutes = Array.from(
      routeCounts.entries(),
    )
      .map(([label, value]) => ({ label, value }))
      .sort((a, b) => b.value - a.value);

    const statuses = Array.from(
      statusCounts.entries(),
    )
      .map(([label, value]) => ({ label, value }))
      .sort((a, b) => b.value - a.value);

    const maxRoute = Math.max(
      1,
      ...extractionRoutes.map((item) => item.value),
    );

    const maxStatus = Math.max(
      1,
      ...statuses.map((item) => item.value),
    );

    const highestWarnings = [...statements]
      .filter((statement) => statement.warning_count > 0)
      .sort(
        (a, b) =>
          b.warning_count - a.warning_count,
      )
      .slice(0, 5);

    const recent = [...statements]
      .sort(
        (a, b) =>
          new Date(b.updated_at).getTime() -
          new Date(a.updated_at).getTime(),
      )
      .slice(0, 6);

    return {
      totalTransactions,
      totalWarnings,
      reviewCount,
      failedCount,
      reconciliationRate,
      extractionRoutes,
      statuses,
      maxRoute,
      maxStatus,
      highestWarnings,
      recent,
    };
  }, [statements]);

  return (
    <div className={styles.analyticsPage}>
      <header className={styles.analyticsHeader}>
        <div>
          <span>Processing analytics</span>
          <h1>OCR performance dashboard</h1>
          <p>
            Live analytics calculated from your stored statement
            history. Processing-duration metrics are not shown
            because the backend does not persist timing data yet.
          </p>
        </div>
      </header>

      <section className={styles.analyticsStats}>
        <article>
          <span>Statements</span>
          <strong>{statements.length}</strong>
          <small>Total stored records</small>
        </article>

        <article>
          <span>Transactions</span>
          <strong>{analytics.totalTransactions}</strong>
          <small>Extracted across all statements</small>
        </article>

        <article>
          <span>Reconciliation</span>
          <strong>
            {analytics.reconciliationRate === null
              ? "—"
              : `${analytics.reconciliationRate}%`}
          </strong>
          <small>Successful eligible statements</small>
        </article>

        <article>
          <span>Needs review</span>
          <strong>{analytics.reviewCount}</strong>
          <small>{analytics.failedCount} failed records</small>
        </article>
      </section>

      <section className={styles.analyticsGrid}>
        <article className={styles.analyticsCard}>
          <div className={styles.analyticsCardHeading}>
            <div>
              <span>Extraction</span>
              <h2>Extraction routes</h2>
            </div>
          </div>

          <div className={styles.metricBars}>
            {analytics.extractionRoutes.length === 0 ? (
              <p className={styles.analyticsEmpty}>
                No extraction data yet.
              </p>
            ) : (
              analytics.extractionRoutes.map((item) => (
                <div
                  className={styles.metricBarRow}
                  key={item.label}
                >
                  <div>
                    <span>{formatStatus(item.label)}</span>
                    <strong>{item.value}</strong>
                  </div>

                  <div className={styles.metricTrack}>
                    <span
                      style={{
                        width: `${Math.max(
                          5,
                          (item.value /
                            analytics.maxRoute) *
                            100,
                        )}%`,
                      }}
                    />
                  </div>
                </div>
              ))
            )}
          </div>
        </article>

        <article className={styles.analyticsCard}>
          <div className={styles.analyticsCardHeading}>
            <div>
              <span>Workflow</span>
              <h2>Statement status</h2>
            </div>
          </div>

          <div className={styles.metricBars}>
            {analytics.statuses.length === 0 ? (
              <p className={styles.analyticsEmpty}>
                No status data yet.
              </p>
            ) : (
              analytics.statuses.map((item) => (
                <div
                  className={styles.metricBarRow}
                  key={item.label}
                >
                  <div>
                    <span>{formatStatus(item.label)}</span>
                    <strong>{item.value}</strong>
                  </div>

                  <div className={styles.metricTrack}>
                    <span
                      style={{
                        width: `${Math.max(
                          5,
                          (item.value /
                            analytics.maxStatus) *
                            100,
                        )}%`,
                      }}
                    />
                  </div>
                </div>
              ))
            )}
          </div>
        </article>

        <article className={styles.analyticsCard}>
          <div className={styles.analyticsCardHeading}>
            <div>
              <span>Quality</span>
              <h2>Warning overview</h2>
            </div>

            <strong className={styles.warningMetric}>
              {analytics.totalWarnings}
            </strong>
          </div>

          <p className={styles.analyticsSupportingText}>
            {statements.length === 0
              ? "No statements available."
              : `${(
                  analytics.totalWarnings /
                  statements.length
                ).toFixed(1)} warnings per statement on average.`}
          </p>

          <div className={styles.warningList}>
            {analytics.highestWarnings.length === 0 ? (
              <p className={styles.analyticsEmpty}>
                No warnings recorded.
              </p>
            ) : (
              analytics.highestWarnings.map((statement) => (
                <div key={statement.statement_id}>
                  <span title={statement.original_filename}>
                    {statement.original_filename}
                  </span>
                  <strong>{statement.warning_count}</strong>
                </div>
              ))
            )}
          </div>
        </article>

        <article className={styles.analyticsCard}>
          <div className={styles.analyticsCardHeading}>
            <div>
              <span>Recent</span>
              <h2>Processing activity</h2>
            </div>
          </div>

          <div className={styles.analyticsActivity}>
            {analytics.recent.length === 0 ? (
              <p className={styles.analyticsEmpty}>
                No processing activity yet.
              </p>
            ) : (
              analytics.recent.map((statement) => (
                <div key={statement.statement_id}>
                  <div>
                    <strong title={statement.original_filename}>
                      {statement.original_filename}
                    </strong>
                    <span>
                      {formatStatus(
                        statement.extraction_route ?? "unknown",
                      )}{" "}
                      · {statement.transaction_count ?? 0} transactions
                    </span>
                  </div>

                  <small
                    className={getStatusClass(
                      statement.status,
                    )}
                  >
                    {formatStatus(statement.status)}
                  </small>
                </div>
              ))
            )}
          </div>
        </article>
      </section>
    </div>
  );
}

interface StoredStatementUnavailableProps {
  onBack: () => void;
}

function StoredStatementUnavailable({
  onBack,
}: StoredStatementUnavailableProps) {
  return (
    <div
      style={{
        display: "grid",
        placeItems: "center",
        minHeight: "380px",
        padding: "32px",
        textAlign: "center",
      }}
    >
      <AlertCircle size={34} />
      <strong style={{ marginTop: "12px", fontSize: "18px" }}>
        Stored statement unavailable
      </strong>
      <p style={{ maxWidth: "460px", color: "#64748b" }}>
        Return to statement history and try opening the record again.
      </p>
      <button
        type="button"
        onClick={onBack}
        style={{
          marginTop: "10px",
          padding: "10px 16px",
          border: "1px solid #dbe3ee",
          borderRadius: "10px",
          background: "#ffffff",
          cursor: "pointer",
          fontWeight: 700,
        }}
      >
        Back to history
      </button>
    </div>
  );
}