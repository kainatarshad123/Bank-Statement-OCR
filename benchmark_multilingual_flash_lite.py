from __future__ import annotations

import csv
import time
from pathlib import Path

from dotenv import load_dotenv

from experiments.fallback.gemini_provider import GeminiFallbackProvider
import experiments.pipeline.process_statement_with_fallback as pipeline


MODEL = "gemini-3.5-flash-lite"
FOLDER = Path(
    r"C:\Users\Ayyan LapTop\Downloads"
    r"\Recon_Multilingual_50_Language_Bank_Statements"
)
OUTPUT = Path(
    r"evaluation\reports\multilingual_flash_lite_benchmark.csv"
)


def save_rows(rows: list[dict[str, object]]) -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "file",
                "seconds",
                "transactions",
                "grounded",
                "ungrounded",
                "grounding_percent",
                "reconciled",
                "status",
                "error",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    load_dotenv(".env")

    if not FOLDER.exists():
        raise SystemExit(
            f"Multilingual folder was not found:\n{FOLDER}"
        )

    files = sorted(
        path
        for path in FOLDER.glob("*.pdf")
        if not path.name.startswith("00_")
    )

    if not files:
        raise SystemExit(
            f"No statement PDFs were found in:\n{FOLDER}"
        )

    rows: list[dict[str, object]] = []
    suite_start = time.perf_counter()

    print()
    print("MULTILINGUAL FLASH-LITE BENCHMARK")
    print(f"Model: {MODEL}")
    print(f"Folder: {FOLDER}")
    print(f"Statement PDFs found: {len(files)}")
    print("=" * 110)

    for index, path in enumerate(files, 1):
        print(f"[{index}/{len(files)}] {path.name}", flush=True)
        start = time.perf_counter()

        try:
            provider = GeminiFallbackProvider(model=MODEL)

            result, _routing = (
                pipeline.process_statement_with_fallback(
                    path,
                    fallback_provider=provider,
                )
            )

            seconds = time.perf_counter() - start
            transactions = len(result.transactions)

            grounded_raw = result.metadata.get(
                "fallback_grounded_transaction_count"
            )
            ungrounded_raw = result.metadata.get(
                "fallback_ungrounded_transaction_count"
            )

            grounded = int(grounded_raw or 0)
            ungrounded = int(ungrounded_raw or 0)

            grounding_percent = (
                round((grounded / transactions) * 100, 2)
                if transactions
                else 0.0
            )

            reconciled = result.reconciliation.get(
                "is_reconciled"
            )

            row = {
                "file": path.name,
                "seconds": round(seconds, 2),
                "transactions": transactions,
                "grounded": grounded,
                "ungrounded": ungrounded,
                "grounding_percent": grounding_percent,
                "reconciled": reconciled,
                "status": "PASS",
                "error": "",
            }

            rows.append(row)
            save_rows(rows)

            print(
                "    "
                f"TIME={seconds:.2f}s | "
                f"TX={transactions} | "
                f"GROUNDED={grounded}/{transactions} "
                f"({grounding_percent:.2f}%) | "
                f"UNGROUNDED={ungrounded} | "
                f"RECONCILED={reconciled}",
                flush=True,
            )

        except Exception as exc:
            seconds = time.perf_counter() - start

            row = {
                "file": path.name,
                "seconds": round(seconds, 2),
                "transactions": "",
                "grounded": "",
                "ungrounded": "",
                "grounding_percent": "",
                "reconciled": "",
                "status": "FAILED",
                "error": f"{type(exc).__name__}: {exc}",
            }

            rows.append(row)
            save_rows(rows)

            print(
                "    "
                f"FAILED after {seconds:.2f}s | "
                f"{type(exc).__name__}: {exc}",
                flush=True,
            )

    total_wall = time.perf_counter() - suite_start

    successful = [
        row for row in rows
        if row["status"] == "PASS"
    ]
    failed = [
        row for row in rows
        if row["status"] == "FAILED"
    ]

    total_success_seconds = sum(
        float(row["seconds"])
        for row in successful
    )

    average_seconds = (
        total_success_seconds / len(successful)
        if successful
        else 0.0
    )

    total_transactions = sum(
        int(row["transactions"])
        for row in successful
    )

    total_grounded = sum(
        int(row["grounded"])
        for row in successful
    )

    total_ungrounded = sum(
        int(row["ungrounded"])
        for row in successful
    )

    overall_grounding_percent = (
        (total_grounded / total_transactions) * 100
        if total_transactions
        else 0.0
    )

    reconciled_count = sum(
        row["reconciled"] is True
        for row in successful
    )

    print()
    print("=" * 110)
    print("FINAL SUMMARY")
    print(f"FILES: {len(files)}")
    print(f"SUCCESSFUL: {len(successful)}")
    print(f"FAILED: {len(failed)}")
    print(
        f"TOTAL WALL TIME: "
        f"{total_wall:.2f} seconds "
        f"({total_wall / 60:.2f} minutes)"
    )
    print(
        f"AVERAGE PER SUCCESSFUL FILE: "
        f"{average_seconds:.2f} seconds"
    )
    print(f"TOTAL TRANSACTIONS: {total_transactions}")
    print(f"TOTAL GROUNDED: {total_grounded}")
    print(f"TOTAL UNGROUNDED: {total_ungrounded}")
    print(
        f"OVERALL GROUNDING: "
        f"{overall_grounding_percent:.2f}%"
    )
    print(
        f"RECONCILED DOCUMENTS: "
        f"{reconciled_count}/{len(successful)}"
    )
    print(f"CSV: {OUTPUT.resolve()}")


if __name__ == "__main__":
    main()
