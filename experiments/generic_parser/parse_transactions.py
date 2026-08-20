from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

DATE_PATTERN = re.compile(
    r"^(?:"
    r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}"
    r"|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}"
    r"|\d{1,2}[-/.]\d{1,2}"
    r"|\d{1,2}\s+[^\W\d_]{3,12}\s+\d{2,4}"
    r"|[^\W\d_]{3,12}\s+\d{1,2},?\s+\d{2,4}"
    r"|\d{4}年\d{1,2}月\d{1,2}日"
    r"|\d{4}년\s*\d{1,2}월\s*\d{1,2}일"
    r")$",
    re.I | re.UNICODE,
)

AMOUNT_PATTERN = re.compile(
    r"^\(?[-+]?\s*"
    r"(?:[$€£¥￥₽₩₹₨]\s*)?"
    r"\d[\d\s.,'’]*"
    r"(?:\s*(?:CR|DR))?\)?$",
    re.I | re.UNICODE,
)

HEADER_ALIASES = {
    "date": {
        "date", "transaction date", "txn date", "posting date", "value date",
        "datum", "buchungsdatum",
        "data", "data operazione",
        "fecha", "fecha operación", "fecha operacion", "fecha valor",
        "дата",
        "日期", "交易日期",
        "日付", "取引日",
        "날짜", "거래일",
        "التاريخ", "تاريخ",
    },
    "description": {
        "description", "details", "narration", "particulars",
        "transaction details",
        "libelle", "libellé", "libelle reference", "libellé référence", "libelle referenc e", "libelle referenc", "operation", "opération",
        "buchungstext", "verwendungszweck", "beschreibung",
        "descrizione", "causale", "operazione",
        "concepto", "descripción", "descripcion", "detalle", "movimiento",
        "descrição", "descricao",
        "detalle de operación", "detalle de operacion",
        "описание", "операция", "назначение",
        "交易说明", "交易摘要", "摘要", "说明",
        "取引内容", "摘要",
        "거래 내용", "거래내용", "적요",
        "الوصف", "وصف", "التفاصيل", "البيان",
    },
    "debit": {
        "debit", "withdrawal", "withdrawals", "money out", "paid out",
        "débit", "debit", "retrait",
        "soll", "belastung",
        "dare", "addebito", "uscite",
        "cargo", "cargos", "débito", "debito", "adeudo", "adeudos",
        "списание", "дебет", "расход",
        "支出", "借方", "扣款",
        "出金", "お支払金額",
        "출금", "지급",
        "مدين", "المدين",
    },
    "credit": {
        "credit", "deposit", "deposits", "money in", "paid in",
        "crédit", "credit", "versement",
        "haben", "gutschrift",
        "avere", "accredito", "entrate",
        "abono", "abonos", "crédito", "credito", "ingreso", "ingresos",
        "зачисление", "кредит", "приход",
        "收入", "贷方", "存入",
        "入金", "お預り金額",
        "입금", "예금",
        "دائن", "الدائن",
    },
    "amount": {
        "amount", "transaction amount",
        "montant", "betrag", "importo", "importe", "monto", "сумма",
        "金额", "金額", "금액",
        "المبلغ", "مبلغ",
    },
    "balance": {
        "balance", "running balance", "available balance",
        "solde", "solde disponible",
        "saldo", "saldo disponible", "saldo contable", "kontostand",
        "баланс", "остаток",
        "余额", "餘額",
        "残高",
        "잔액",
        "الرصيد", "رصيد", "الرصيد المتاح",
    },
}


OPENING_BALANCE_ALIASES = {
    "opening balance",
    "starting balance",
    "beginning balance",
    "balance brought forward",
    "solde initial",
    "solde de départ",
    "anfangssaldo",
    "anfangsbestand",
    "saldo iniziale",
    "saldo di apertura",
    "saldo inicial",
    "saldo de apertura",
    "saldo anterior",
    "начальный остаток",
    "входящий остаток",
    "期初余额",
    "期初餘額",
    "繰越残高",
    "前月繰越",
    "이월 잔액",
    "기초 잔액",
    "الرصيد الافتتاحي",
    "رصيد افتتاحي",
}



@dataclass(frozen=True)
class Column:
    name: str
    center: float
    x0: float
    x1: float


def reconstruct_lines(pages: list[dict[str, Any]], y_tolerance: float = 3.0) -> list[dict[str, Any]]:
    """Group PyMuPDF words into ordered visual lines using vertical proximity."""
    lines: list[dict[str, Any]] = []
    for page in pages:
        page_words = sorted(
            page.get("words", []),
            key=lambda item: (
                item["bounding_box"]["y0"],
                item["bounding_box"]["x0"],
            ),
        )
        clusters: list[list[dict[str, Any]]] = []
        for word in page_words:
            word_y = float(word["bounding_box"]["y0"])
            target = None
            for cluster in reversed(clusters[-4:]):
                cluster_y = sum(float(item["bounding_box"]["y0"]) for item in cluster) / len(cluster)
                if abs(word_y - cluster_y) <= y_tolerance:
                    target = cluster
                    break
            if target is None:
                clusters.append([word])
            else:
                target.append(word)

        for visual_line_number, words in enumerate(clusters):
            ordered = sorted(words, key=lambda item: item["bounding_box"]["x0"])
            x0 = min(item["bounding_box"]["x0"] for item in ordered)
            y0 = min(item["bounding_box"]["y0"] for item in ordered)
            x1 = max(item["bounding_box"]["x1"] for item in ordered)
            y1 = max(item["bounding_box"]["y1"] for item in ordered)
            lines.append(
                {
                    "page_number": page["page_number"],
                    "block_number": min(int(item["block_number"]) for item in ordered),
                    "line_number": visual_line_number,
                    "text": " ".join(item["text"] for item in ordered),
                    "words": ordered,
                    "bounding_box": {
                        "x0": x0,
                        "y0": y0,
                        "x1": x1,
                        "y1": y1,
                        "page_width": page["width"],
                        "page_height": page["height"],
                        "coordinate_origin": "top_left",
                    },
                }
            )
    return sorted(lines, key=lambda line: (line["page_number"], line["bounding_box"]["y0"], line["bounding_box"]["x0"]))


def _normalize_label(value: str) -> str:
    """
    Normalize multilingual labels while preserving non-Latin scripts.

    Spaces inserted by OCR between adjacent Chinese/Japanese/Korean
    characters are removed so values such as ``日 期`` and ``交易 说 明``
    match ``日期`` and ``交易说明``.
    """
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = re.sub(r"[^\w\s]", " ", normalized, flags=re.UNICODE)
    normalized = normalized.replace("_", " ")
    normalized = re.sub(r"\s+", " ", normalized).strip()

    cjk_pattern = (
        r"(?<=[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff"
        r"\uac00-\ud7af])\s+"
        r"(?=[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff"
        r"\uac00-\ud7af])"
    )

    while re.search(cjk_pattern, normalized):
        normalized = re.sub(cjk_pattern, "", normalized)

    return normalized


def _is_opening_balance_description(value: str | None) -> bool:
    """Return True when a row describes a non-transaction opening balance."""
    if not value:
        return False

    normalized = _normalize_label(value)
    return any(
        alias == normalized or alias in normalized
        for alias in OPENING_BALANCE_ALIASES
    )


def _canonical_header(word_text: str) -> str | None:
    normalized = _normalize_label(word_text)
    for canonical, aliases in HEADER_ALIASES.items():
        if normalized in aliases:
            return canonical
    return None


def detect_transaction_header(lines: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Find a likely transaction-table header and derive column positions."""
    for index, line in enumerate(lines):
        detected: list[Column] = []
        for word in line["words"]:
            canonical = _canonical_header(word["text"])
            if canonical:
                bbox = word["bounding_box"]
                detected.append(
                    Column(
                        name=canonical,
                        center=(bbox["x0"] + bbox["x1"]) / 2,
                        x0=bbox["x0"],
                        x1=bbox["x1"],
                    )
                )

        names = {column.name for column in detected}
        has_core = "date" in names and "description" in names and "balance" in names
        has_money = bool(names.intersection({"debit", "credit", "amount"}))
        if has_core and has_money:
            unique: dict[str, Column] = {}
            for column in detected:
                unique.setdefault(column.name, column)
            columns = sorted(unique.values(), key=lambda item: item.center)
            return {
                "line_index": index,
                "page_number": line["page_number"],
                "text": line["text"],
                "columns": [column.__dict__ for column in columns],
                "bounding_box": line["bounding_box"],
            }
    return None


def _column_boundaries(columns: list[dict[str, Any]]) -> list[tuple[str, float, float]]:
    ordered = sorted(columns, key=lambda item: item["center"])
    boundaries: list[tuple[str, float, float]] = []
    for index, column in enumerate(ordered):
        left = float("-inf") if index == 0 else (ordered[index - 1]["center"] + column["center"]) / 2
        right = float("inf") if index == len(ordered) - 1 else (column["center"] + ordered[index + 1]["center"]) / 2
        boundaries.append((column["name"], left, right))
    return boundaries


def _assign_words(line: dict[str, Any], boundaries: list[tuple[str, float, float]]) -> dict[str, list[dict[str, Any]]]:
    assigned = {name: [] for name, _, _ in boundaries}
    for word in line["words"]:
        bbox = word["bounding_box"]
        center = (bbox["x0"] + bbox["x1"]) / 2
        for name, left, right in boundaries:
            if left <= center < right:
                assigned[name].append(word)
                break
    return assigned


def _join_words(words: list[dict[str, Any]]) -> str | None:
    value = " ".join(word["text"] for word in sorted(words, key=lambda item: item["bounding_box"]["x0"])).strip()
    return value or None



LEADING_DATE_PATTERN = re.compile(
    r"^\s*("
    r"\d{4}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{1,2}"
    r"|\d{1,2}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{2,4}"
    r"|\d{1,2}\s*[-/.]\s*\d{1,2}"
    r")",
    re.UNICODE,
)


DATE_SEPARATOR_TRANSLATION = str.maketrans(
    {
        "\u2010": "-",  # HYPHEN
        "\u2011": "-",  # NON-BREAKING HYPHEN
        "\u2012": "-",  # FIGURE DASH
        "\u2013": "-",  # EN DASH
        "\u2212": "-",  # MINUS SIGN
    }
)



def _recover_date_column_description_spillover(
    date_words: list[dict[str, Any]],
    *,
    date_value: str | None,
) -> str | None:
    """
    Recover description words that fall slightly inside the Date column.

    Column assignment is geometric, so a word near the Date/Description
    midpoint can occasionally be assigned to Date even though the actual
    leading date has already been identified.

    Example:

        Date bucket:
            15/10/2022  Agio

        Description bucket:
            découvert

    The actual date tokens are consumed first. Remaining alphabetic words
    from the Date bucket are treated as description spillover.

    This does not depend on language, bank, or specific transaction names.
    """

    if not date_words or not date_value:
        return None

    normalized_date = _normalize_label(
        str(date_value)
    )

    remaining_date_tokens = re.findall(
        r"\w+",
        normalized_date,
        flags=re.UNICODE,
    )

    spillover_words: list[dict[str, Any]] = []

    for word in sorted(
        date_words,
        key=lambda item: float(
            item["bounding_box"]["x0"]
        ),
    ):
        raw_word = str(
            word.get("text") or ""
        ).strip()

        if not raw_word:
            continue

        normalized_word = _normalize_label(
            raw_word
        )

        word_tokens = re.findall(
            r"\w+",
            normalized_word,
            flags=re.UNICODE,
        )

        if not word_tokens:
            continue

        candidate_remaining = list(
            remaining_date_tokens
        )

        is_date_component = True

        for token in word_tokens:
            if token not in candidate_remaining:
                is_date_component = False
                break

            candidate_remaining.remove(token)

        if is_date_component:
            remaining_date_tokens = (
                candidate_remaining
            )
            continue

        # Recover only words containing letters.
        #
        # Numeric fragments are intentionally ignored so account numbers,
        # amounts, references, and malformed date pieces are not pulled into
        # the description merely because of geometric proximity.
        if re.search(
            r"[^\W\d_]",
            normalized_word,
            flags=re.UNICODE,
        ):
            spillover_words.append(word)

    return _join_words(spillover_words)

def _normalize_date_separators(value: str) -> str:
    """Normalize Unicode dash variants commonly emitted by PDF fonts."""
    return value.translate(DATE_SEPARATOR_TRANSLATION)


def _extract_leading_date(value: str | None) -> str | None:
    """Extract and compact a date split by OCR at the start of a row."""
    if not value:
        return None

    normalized = _normalize_date_separators(
        unicodedata.normalize("NFKC", value)
    )
    match = LEADING_DATE_PATTERN.match(normalized)

    if not match:
        return None

    return re.sub(r"\s*([./-])\s*", r"\1", match.group(1))


def _remove_date_remainder_from_description(
    description: str,
    *,
    full_line_text: str,
) -> str:
    """
    Remove OCR date fragments that leaked from the date column into Description.

    Example:
        ``07- 04 전기 요금`` -> ``전기 요금``
    when the full row starts with ``2026- 07- 04``.
    """
    leading_date = LEADING_DATE_PATTERN.match(
        _normalize_date_separators(
            unicodedata.normalize("NFKC", full_line_text)
        )
    )

    if not leading_date:
        return description.strip()

    date_parts = re.findall(r"\d+", leading_date.group(1))

    cleaned = description.strip()

    # OCR column boundaries commonly leave month/day fragments at the beginning
    # of Description, while the year remains in the Date column.
    possible_prefixes: list[str] = []

    if len(date_parts) >= 3:
        year, month, day = date_parts[-3:]
        possible_prefixes.extend(
            [
                rf"^\s*{re.escape(month)}\s*[-/.]\s*{re.escape(day)}\s*",
                rf"^\s*{re.escape(day)}\s*",
                rf"^\s*{re.escape(year)}\s*[-/.]\s*"
                rf"{re.escape(month)}\s*[-/.]\s*{re.escape(day)}\s*",
            ]
        )

    for pattern in possible_prefixes:
        updated = re.sub(pattern, "", cleaned, count=1)

        if updated != cleaned:
            cleaned = updated
            break

    return cleaned.strip()


def _is_date(value: str | None) -> bool:
    """Return True when a value resembles a supported multilingual date."""
    if value is None:
        return False

    compact = _normalize_date_separators(
        unicodedata.normalize("NFKC", value)
    ).strip()
    compact = re.sub(r"\s+", " ", compact)
    compact = re.sub(r"\s*([./-])\s*", r"\1", compact)

    if not compact or not DATE_PATTERN.fullmatch(compact):
        return False

    localized = (
        compact.replace("年", "-")
        .replace("月", "-")
        .replace("日", "")
        .replace("년", "-")
        .replace("월", "-")
        .replace("일", "")
    )
    localized = re.sub(r"\s*-\s*", "-", localized).strip("- ")

    formats = (
        "%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d",
        "%d/%m/%Y", "%m/%d/%Y",
        "%d-%m-%Y", "%m-%d-%Y",
        "%d.%m.%Y", "%m.%d.%Y",
        "%d/%m/%y", "%m/%d/%y",
        "%d-%m-%y", "%m-%d-%y",
        "%d.%m.%y", "%m.%d.%y",
        "%d %b %Y", "%d %B %Y",
        "%d %b %y", "%d %B %y",
        "%b %d %Y", "%B %d %Y",
        "%b %d, %Y", "%B %d, %Y",
    )

    for fmt in formats:
        try:
            datetime.strptime(localized, fmt)
            return True
        except ValueError:
            continue

    for fmt in (
        "%m/%d", "%d/%m", "%m-%d", "%d-%m",
        "%m.%d", "%d.%m",
    ):
        separator = "/" if "/" in fmt else "-" if "-" in fmt else "."
        try:
            datetime.strptime(
                f"{localized}{separator}2000",
                f"{fmt}{separator}%Y",
            )
            return True
        except ValueError:
            continue

    # Month-name dates in non-English languages are retained as valid when
    # their shape matched DATE_PATTERN. Canonical normalization is handled
    # later using statement locale metadata.
    return bool(re.search(r"[^\W\d_]", compact, re.UNICODE))


def _clean_amount(value: str | None) -> str | None:
    """Parse common international bank-statement number formats."""
    if not value:
        return None

    compact = unicodedata.normalize("NFKC", value).strip().upper()

    if not AMOUNT_PATTERN.fullmatch(compact):
        return None

    negative = (
        compact.startswith("-")
        or compact.startswith("(")
        or compact.endswith("DR")
    )

    compact = re.sub(r"(CR|DR)$", "", compact).strip()
    compact = compact.replace("(", "").replace(")", "")
    compact = re.sub(r"[$€£¥￥₽₩₹₨]", "", compact)
    compact = compact.replace("’", "'").replace("'", "")
    compact = re.sub(r"\s+", "", compact)
    compact = compact.replace("+", "").lstrip("-")

    if not compact or not re.search(r"\d", compact):
        return None

    if "," in compact and "." in compact:
        # The rightmost separator is normally the decimal separator.
        if compact.rfind(",") > compact.rfind("."):
            compact = compact.replace(".", "").replace(",", ".")
        else:
            compact = compact.replace(",", "")
    elif "," in compact:
        parts = compact.split(",")
        if len(parts[-1]) in {1, 2}:
            compact = "".join(parts[:-1]) + "." + parts[-1]
        else:
            compact = "".join(parts)
    elif "." in compact:
        parts = compact.split(".")
        if len(parts) > 2:
            if len(parts[-1]) in {1, 2}:
                compact = "".join(parts[:-1]) + "." + parts[-1]
            else:
                compact = "".join(parts)
        elif len(parts[-1]) == 3:
            compact = "".join(parts)

    try:
        number = float(compact)
    except ValueError:
        return None

    return f"{-number if negative else number:.2f}"



def _financial_tokens_from_line(
    line: dict[str, Any],
    *,
    minimum_x: float | None = None,
) -> list[tuple[float, str]]:
    """
    Return financial tokens from a row, ordered from left to right.

    Adjacent numeric PDF words are merged when they represent one amount
    containing a space thousands separator, such as ``1 759,00``.
    """
    words = sorted(
        line["words"],
        key=lambda item: float(item["bounding_box"]["x0"]),
    )

    tokens: list[tuple[float, str]] = []
    index = 0

    while index < len(words):
        word = words[index]
        bbox = word["bounding_box"]
        x0 = float(bbox["x0"])
        x1 = float(bbox["x1"])
        center = (x0 + x1) / 2

        if minimum_x is not None and center < minimum_x:
            index += 1
            continue

        raw_text = str(word.get("text") or "")
        cleaned = _clean_amount(raw_text)

        if cleaned is None:
            index += 1
            continue

        if index + 1 < len(words):
            next_word = words[index + 1]
            next_bbox = next_word["bounding_box"]
            next_x0 = float(next_bbox["x0"])
            next_x1 = float(next_bbox["x1"])
            gap = next_x0 - x1

            next_text = str(next_word.get("text") or "").strip()
            combined_text = f"{raw_text} {next_text}".strip()
            combined_cleaned = _clean_amount(combined_text)

            first_is_integer_group = bool(
                re.fullmatch(r"\d{1,3}", raw_text.strip())
            )
            second_is_grouped_decimal = bool(
                re.fullmatch(
                    r"\d{3}(?:[.,]\d{1,2})?",
                    next_text,
                )
            )

            if (
                0 <= gap <= 6.0
                and first_is_integer_group
                and second_is_grouped_decimal
                and combined_cleaned is not None
            ):
                combined_center = (x0 + next_x1) / 2
                tokens.append((combined_center, combined_cleaned))
                index += 2
                continue

        tokens.append((center, cleaned))
        index += 1

    return tokens

def _recover_row_amounts(
    *,
    line: dict[str, Any],
    debit: str | None,
    credit: str | None,
    balance: str | None,
    has_balance_column: bool,
    minimum_financial_x: float | None = None,
) -> tuple[str | None, str | None, str | None]:
    """
    Recover missing or OCR-damaged financial values from row tokens.

    Explicit Debit/Credit assignments are authoritative when the detected
    columns already produced one transaction amount and a running balance.
    Token-based recovery is used only when those structured assignments are
    incomplete or unusable.

    For a row with at least two financial tokens:
    - the rightmost token is treated as the running balance;
    - the token immediately to its left is treated as the transaction amount.

    When the amount side is unknown, the recovered amount is temporarily
    placed in Credit. Running-balance validation can later move it to Debit
    when the balance decreases.
    """
    tokens = _financial_tokens_from_line(
        line,
        minimum_x=minimum_financial_x,
    )

    if not tokens:
        return debit, credit, balance

    values = [value for _, value in tokens]

    if len(values) == 1:
        if has_balance_column and balance is None:
            balance = values[0]

        return debit, credit, balance

    # Preserve a valid explicit-column parse. This prevents native tables with
    # Date/Description/Debit/Credit/Balance headers from being overwritten by
    # the generic OCR fallback.
    exactly_one_explicit_amount = (debit is None) != (credit is None)

    if exactly_one_explicit_amount and balance is not None:
        return debit, credit, balance

    recovered_amount = values[-2]
    recovered_balance = values[-1]

    if balance is None:
        balance = recovered_balance

    if debit is None and credit is None:
        return None, recovered_amount, balance

    # If both money columns were populated because OCR merged or duplicated
    # values, use the conservative fallback and let balance movement determine
    # the correct side later.
    if debit is not None and credit is not None:
        return None, recovered_amount, balance

    return debit, credit, balance


def _line_bbox(lines: list[dict[str, Any]]) -> dict[str, Any]:
    first = lines[0]["bounding_box"]
    return {
        "x0": min(line["bounding_box"]["x0"] for line in lines),
        "y0": min(line["bounding_box"]["y0"] for line in lines),
        "x1": max(line["bounding_box"]["x1"] for line in lines),
        "y1": max(line["bounding_box"]["y1"] for line in lines),
        "page_width": first["page_width"],
        "page_height": first["page_height"],
        "coordinate_origin": "top_left",
    }




def _label_similarity(value: str, alias: str) -> float:
    """Return a conservative similarity score for OCR-damaged header labels."""
    normalized_value = _normalize_label(value)
    normalized_alias = _normalize_label(alias)

    if not normalized_value or not normalized_alias:
        return 0.0

    if normalized_value == normalized_alias:
        return 1.0

    if (
        normalized_value.startswith(normalized_alias)
        or normalized_alias.startswith(normalized_value)
    ):
        shorter = min(len(normalized_value), len(normalized_alias))
        longer = max(len(normalized_value), len(normalized_alias))
        if shorter >= 5:
            return shorter / longer

    return SequenceMatcher(
        None,
        normalized_value,
        normalized_alias,
    ).ratio()


def _canonical_header_phrase(
    phrase: str,
    *,
    minimum_similarity: float = 0.84,
) -> str | None:
    """Resolve a possibly OCR-damaged multiword header phrase."""
    normalized = _normalize_label(phrase)

    if not normalized:
        return None

    best_name: str | None = None
    best_score = 0.0

    for canonical, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            score = _label_similarity(normalized, alias)

            if score > best_score:
                best_name = canonical
                best_score = score

    if best_score >= minimum_similarity:
        return best_name

    return None


def _detect_columns_from_lines(
    candidate_lines: list[dict[str, Any]],
) -> list[Column]:
    """
    Detect table columns across one or more neighboring visual lines.

    The best match per canonical column is selected by similarity first.
    This prevents a wide phrase such as ``Dare (€) Avere (€)`` from
    overriding the exact ``Dare`` and ``Avere`` header positions.
    """
    candidates: dict[str, list[tuple[float, int, float, Column]]] = {}

    for line in candidate_lines:
        words = sorted(
            line["words"],
            key=lambda item: item["bounding_box"]["x0"],
        )

        for phrase_length in range(min(4, len(words)), 0, -1):
            for start_index in range(
                0,
                len(words) - phrase_length + 1,
            ):
                end_index = start_index + phrase_length
                phrase_words = words[start_index:end_index]
                phrase = " ".join(
                    word["text"] for word in phrase_words
                )

                canonical = _canonical_header_phrase(phrase)

                if canonical is None:
                    continue

                normalized_phrase = _normalize_label(phrase)
                best_alias_score = max(
                    _label_similarity(normalized_phrase, alias)
                    for alias in HEADER_ALIASES[canonical]
                )

                x0 = min(
                    float(word["bounding_box"]["x0"])
                    for word in phrase_words
                )
                x1 = max(
                    float(word["bounding_box"]["x1"])
                    for word in phrase_words
                )
                width = x1 - x0

                column = Column(
                    name=canonical,
                    center=(x0 + x1) / 2,
                    x0=x0,
                    x1=x1,
                )

                candidates.setdefault(canonical, []).append(
                    (
                        best_alias_score,
                        phrase_length,
                        width,
                        column,
                    )
                )

    selected: list[Column] = []

    for canonical, matches in candidates.items():
        # Highest similarity wins. For equal scores, prefer fewer words and
        # then a narrower box so exact labels keep their true column center.
        best = max(
            matches,
            key=lambda item: (
                item[0],
                -item[1],
                -item[2],
            ),
        )
        selected.append(best[3])

    return sorted(selected, key=lambda item: item.center)



def _infer_missing_money_column(
    candidate_lines: list[dict[str, Any]],
    columns: list[Column],
) -> list[Column]:
    """
    Recover one unreadable debit/credit header from its geometric position.

    Example: Chinese OCR may read ``收入`` as ``WA``. When Date,
    Description, Debit, and Balance are known, an unidentified header token
    between Debit and Balance is treated as the missing Credit column.
    """
    by_name = {column.name: column for column in columns}

    if "balance" not in by_name:
        return columns

    missing_name: str | None = None
    left_column: Column | None = None

    if "debit" in by_name and "credit" not in by_name:
        missing_name = "credit"
        left_column = by_name["debit"]
    elif "credit" in by_name and "debit" not in by_name:
        missing_name = "debit"
        left_column = by_name.get("description")

    if missing_name is None or left_column is None:
        return columns

    balance = by_name["balance"]
    known_ranges = [
        (column.x0, column.x1)
        for column in columns
    ]

    candidates: list[Column] = []

    for line in candidate_lines:
        for word in line["words"]:
            bbox = word["bounding_box"]
            x0 = float(bbox["x0"])
            x1 = float(bbox["x1"])
            center = (x0 + x1) / 2
            normalized = _normalize_label(word["text"])

            if not normalized:
                continue

            if not (left_column.center < center < balance.center):
                continue

            overlaps_known = any(
                not (x1 < known_x0 or x0 > known_x1)
                for known_x0, known_x1 in known_ranges
            )

            if overlaps_known:
                continue

            # Ignore currency symbols, brackets, and numeric-only fragments.
            if not re.search(r"[^\W\d_]", normalized, re.UNICODE):
                continue

            candidates.append(
                Column(
                    name=missing_name,
                    center=center,
                    x0=x0,
                    x1=x1,
                )
            )

    if not candidates:
        return columns

    # Prefer the candidate closest to the midpoint between the known money
    # column and Balance.
    expected_center = (left_column.center + balance.center) / 2
    inferred = min(
        candidates,
        key=lambda column: abs(column.center - expected_center),
    )

    return sorted(columns + [inferred], key=lambda item: item.center)


def _header_from_window(
    lines: list[dict[str, Any]],
    line_index: int,
    *,
    maximum_lines: int = 3,
) -> dict[str, Any] | None:
    """
    Detect a transaction header split across neighboring visual lines.

    Supports headers where structural labels are distributed across
    multiple visual rows, for example:

        DEBIT CREDIT
        DATE DESCRIPTION
        EUR EUR

    or:

        DATE DEBIT CREDIT BALANCE
        DESCRIPTION

    The starting line must itself look like a genuine table-header row.
    Ordinary prose containing isolated words such as "date", "balance",
    or "description" must not start a header window.
    """

    starting_line = lines[line_index]

    # Totals and balance-summary rows may contain words that are also valid
    # column aliases (for example Arabic "المدين" / "الدائن"). They must
    # never be allowed to start a transaction-header window.
    if _is_summary_or_balance_row(starting_line["text"]):
        return None

    leading_date = _extract_leading_date(
        starting_line["text"]
    )

    starting_has_date_token = any(
        _is_date(str(word.get("text") or ""))
        for word in starting_line.get("words", [])
    )

    # A real transaction row must never be interpreted as a header.
    # RTL reconstruction can place the date at the end of the text even
    # though it remains a distinct date word in the row coordinates.
    if (
        (
            leading_date is not None
            and _is_date(leading_date)
        )
        or starting_has_date_token
    ):
        return None

    page_number = starting_line["page_number"]

    starting_columns = _detect_columns_from_lines(
        [starting_line]
    )

    starting_names = {
        column.name
        for column in starting_columns
    }

    structural_names = {
        "date",
        "description",
        "debit",
        "credit",
        "amount",
        "balance",
    }

    money_names = {
        "debit",
        "credit",
        "amount",
    }

    # The first visual row must contain a plausible table-header
    # combination rather than merely one or two structural words
    # embedded in prose.
    #
    # Valid examples:
    #
    #     DEBIT CREDIT
    #     DATE DESCRIPTION
    #     DATE DEBIT CREDIT BALANCE
    #     DATE DESCRIPTION AMOUNT
    #
    # Invalid examples:
    #
    #     Account Transactions by date with daily balance information
    #     Account Transactions by type with detailed description
    #
    # A starting row is therefore accepted when it either:
    #
    #   1. contains at least one actual debit/credit/amount heading, or
    #   2. contains both Date and Description.
    #
    # Balance by itself is intentionally not considered sufficient money
    # evidence because prose frequently contains words such as "balance".
    starting_has_money = bool(
        starting_names.intersection(
            money_names
        )
    )

    starting_has_date_description = (
        "date" in starting_names
        and "description" in starting_names
    )

    if not (
        starting_has_money
        or starting_has_date_description
    ):
        return None

    window: list[dict[str, Any]] = []
    header_start_index = line_index

    # Some statements place money-column labels immediately above the
    # primary header line.
    if line_index > 0:
        previous_line = lines[
            line_index - 1
        ]

        if (
            previous_line["page_number"]
            == page_number
        ):
            previous_date = _extract_leading_date(
                previous_line["text"]
            )

            previous_has_date_token = any(
                _is_date(str(word.get("text") or ""))
                for word in previous_line.get("words", [])
            )

            # Never pull an actual transaction row or a totals/summary row
            # backwards into a header window.
            previous_is_transaction = (
                (
                    previous_date is not None
                    and _is_date(previous_date)
                )
                or previous_has_date_token
            )

            previous_is_summary = _is_summary_or_balance_row(
                previous_line["text"]
            )

            if (
                not previous_is_transaction
                and not previous_is_summary
            ):
                previous_columns = (
                    _detect_columns_from_lines(
                        [previous_line]
                    )
                )

                previous_names = {
                    column.name
                    for column in previous_columns
                }

                if previous_names.intersection(
                    money_names
                ):
                    window.append(
                        previous_line
                    )
                    header_start_index = (
                        line_index - 1
                    )

    window.append(starting_line)

    def _complete_header(
        candidate_lines: list[
            dict[str, Any]
        ],
    ) -> tuple[list[Column], bool]:
        columns = _detect_columns_from_lines(
            candidate_lines
        )

        columns = _infer_missing_money_column(
            candidate_lines,
            columns,
        )

        names = {
            column.name
            for column in columns
        }

        has_core = (
            "date" in names
            and "description" in names
        )

        has_money = bool(
            names.intersection(
                money_names
            )
        )

        return (
            columns,
            has_core and has_money,
        )

    columns, complete = _complete_header(
        window
    )

    # If the current line/window is already a complete header,
    # return immediately. Do not inspect or absorb subsequent rows.
    if complete:
        return {
            "line_index": header_start_index,
            "end_line_index": line_index,
            "page_number": page_number,
            "text": " | ".join(
                line["text"]
                for line in window
            ),
            "columns": [
                column.__dict__
                for column in columns
            ],
            "bounding_box": _line_bbox(
                window
            ),
        }

    # Look at the next few visual rows because bilingual and stacked
    # headers may distribute Date, Description and money labels across
    # separate lines.
    remaining_lines = (
        maximum_lines - 1
    )

    for candidate_index, candidate in enumerate(
        lines[
            line_index + 1:
            line_index + 1 + remaining_lines
        ],
        start=line_index + 1,
    ):
        if (
            candidate["page_number"]
            != page_number
        ):
            break

        # Never absorb a real transaction row into the header window.
        candidate_date = (
            _extract_leading_date(
                candidate["text"]
            )
        )

        candidate_has_date_token = any(
            _is_date(str(word.get("text") or ""))
            for word in candidate.get("words", [])
        )

        if (
            (
                candidate_date is not None
                and _is_date(candidate_date)
            )
            or candidate_has_date_token
        ):
            break

        normalized_candidate = (
            _normalize_label(
                candidate["text"]
            )
        )

        # Opening-balance text marks statement data rather than another
        # table-header row.
        if (
            normalized_candidate.startswith(
                "solde debiteur"
            )
            or normalized_candidate.startswith(
                "solde crediteur"
            )
            or normalized_candidate.startswith(
                "opening balance"
            )
            or normalized_candidate.startswith(
                "starting balance"
            )
            or normalized_candidate.startswith(
                "beginning balance"
            )
        ):
            break

        candidate_columns = (
            _detect_columns_from_lines(
                [candidate]
            )
        )

        candidate_names = {
            column.name
            for column in candidate_columns
        }

        # Ignore unrelated prose while looking for the remaining
        # structural pieces of a stacked header.
        if not candidate_names.intersection(
            structural_names
        ):
            continue

        window.append(candidate)

        columns, complete = (
            _complete_header(window)
        )

        if not complete:
            continue

        return {
            "line_index": header_start_index,
            "end_line_index": (
                candidate_index
            ),
            "page_number": page_number,
            "text": " | ".join(
                line["text"]
                for line in window
            ),
            "columns": [
                column.__dict__
                for column in columns
            ],
            "bounding_box": _line_bbox(
                window
            ),
        }

    return None


def _section_amount_side(text: str) -> str | None:
    """
    Determine how an Amount column should be interpreted in the active section.

    The section heading, not the transaction description, determines whether
    an unsigned amount represents a debit or credit.
    """
    normalized = _normalize_label(text)

    credit_sections = (
        "deposits and other credits",
        "deposits and credits",
        "other credits",
        "credits",
    )
    debit_sections = (
        "withdrawals and other debits",
        "withdrawals and debits",
        "other debits",
        "account service charges and fees",
        "service charges and fees",
        "fees and charges",
        "debits",
    )

    if any(section in normalized for section in credit_sections):
        return "credit"

    if any(section in normalized for section in debit_sections):
        return "debit"

    return None


def _split_amount_column(
    words: list[dict[str, Any]],
) -> tuple[str | None, str | None]:
    """
    Split a Date/Description/Amount column into description spillover and amount.

    Long descriptions may extend into the visual Amount column. The rightmost
    valid financial token is treated as the amount, while preceding words are
    returned as description text.
    """
    ordered = sorted(
        words,
        key=lambda item: item["bounding_box"]["x0"],
    )

    for index in range(len(ordered) - 1, -1, -1):
        candidate = _clean_amount(ordered[index]["text"])

        if candidate is None:
            continue

        spillover_words = ordered[:index]
        spillover = _join_words(spillover_words)

        return spillover, candidate

    return _join_words(ordered), None




def _decimal_amount(value: str | None) -> Decimal | None:
    """Convert a normalized amount string into Decimal safely."""
    if value is None:
        return None

    try:
        return Decimal(value)
    except (InvalidOperation, ValueError):
        return None


def _infer_amount_side_from_balance(
    *,
    debit: str | None,
    credit: str | None,
    previous_balance: str | None,
    current_balance: str | None,
    tolerance: Decimal = Decimal("0.02"),
) -> tuple[str | None, str | None]:
    """
    Correct an ambiguous debit/credit assignment using running-balance movement.

    This is especially useful for right-aligned financial columns where OCR word
    centers can fall just across a geometric column boundary.
    """
    previous = _decimal_amount(previous_balance)
    current = _decimal_amount(current_balance)

    if previous is None or current is None:
        return debit, credit

    debit_value = _decimal_amount(debit)
    credit_value = _decimal_amount(credit)

    if (debit_value is None) == (credit_value is None):
        return debit, credit

    amount = debit_value if debit_value is not None else credit_value

    if amount is None:
        return debit, credit

    difference = current - previous

    if abs(abs(difference) - abs(amount)) > tolerance:
        return debit, credit

    normalized_amount = f"{abs(amount):.2f}"

    if difference < 0:
        return normalized_amount, None

    if difference > 0:
        return None, normalized_amount

    return debit, credit


FOOTER_MARKERS = {
    # English
    "synthetic test document",
    "not a real bank statement",
    "not a real bank",
    "end of statement",
    "page total",

    # Chinese Simplified
    "合成测试文件",
    "非真实银行账户",

    # Chinese Traditional / Taiwan
    "合成測試文件",
    "非真實銀行帳戶",

    # Japanese
    "合成テスト文書",
    "実在の銀行口座ではありません",

    # Korean
    "합성 테스트 문서",
    "실제 은행 계좌가 아닙니다",

    # Arabic
    "مستند اصطناعي",
    "لا يمثل حسابا مصرفيا حقيقيا",
}


def _is_footer_or_document_note(value: str | None) -> bool:
    """Detect footer text that must not extend the previous transaction."""
    if not value:
        return False

    normalized = _normalize_label(value)

    # Normalize both the incoming line and each configured marker. This is
    # required for CJK/Korean text because _normalize_label() removes OCR-
    # inserted spaces between adjacent script characters.
    if any(
        _normalize_label(marker) in normalized
        for marker in FOOTER_MARKERS
    ):
        return True

    # Arabic native-PDF reconstruction is coordinate ordered, so RTL prose
    # can appear word-reversed even though the page itself is correct.
    rtl_footer_markers = (
        "اصطناعي مستند",
        "حقيقيا مصرفيا حسابا يمثل لا",
        "الحسابات كشوف",
        "استخراج",
    )

    normalized_rtl_markers = tuple(
        _normalize_label(marker)
        for marker in rtl_footer_markers
    )

    if (
        normalized_rtl_markers[0] in normalized
        and any(
            marker in normalized
            for marker in normalized_rtl_markers[1:]
        )
    ):
        return True

    # Arabic page-number forms such as:
    #   "2 من 2 صفحة"
    # and the opposite textual order sometimes produced by extraction.
    if re.fullmatch(
        r"(?:\d+\s+من\s+\d+\s+صفحة|صفحة\s+\d+\s+من\s+\d+)",
        normalized,
    ):
        return True

    return False


SUMMARY_ROW_MARKERS = {
    # Generic / English
    "total",
    "subtotal",
    "closing balance",
    "ending balance",
    "balance carried forward",

    # Spanish / Portuguese
    "saldo final",
    "saldo de cierre",
    "saldo al cierre",

    # French
    "solde crediteur",
    "solde créditeur",
    "solde debiteur",
    "solde débiteur",
    "crediteur au",
    "créditeur au",
    "debiteur au",
    "débiteur au",

    # Chinese Simplified
    "支出合计",
    "收入合计",
    "期末余额",
    "期初余额",

    # Chinese Traditional / Taiwan
    "支出合計",
    "收入合計",
    "期末餘額",
    "期初餘額",

    # Japanese
    "出金合計",
    "入金合計",
    "期末残高",
    "繰越残高",

    # Korean
    "출금 합계",
    "입금 합계",
    "기말 잔액",
    "이월 잔액",

    # Arabic
    "إجمالي",
    "الرصيد الختامي",
    "الرصيد الافتتاحي",
}


def _is_summary_or_balance_row(value: str | None) -> bool:
    """Return True for totals and balance summaries that are not transactions."""
    if not value:
        return False

    normalized = _normalize_label(value)
    return any(
        _normalize_label(marker) in normalized
        for marker in SUMMARY_ROW_MARKERS
    )


def _transaction_signature(
    transaction: dict[str, Any],
) -> tuple[str, str, str, str]:
    """Build a stable signature for comparing repeated transaction rows."""
    return (
        str(transaction.get("transaction_date") or "").strip(),
        _normalize_label(
            str(transaction.get("raw_description") or "")
        ),
        str(transaction.get("debit") or "").strip(),
        str(transaction.get("credit") or "").strip(),
    )


def _select_repeated_statement_copy(
    transactions: list[dict[str, Any]],
    headers: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Keep one canonical copy when a document repeats nearly identical statement
    tables on multiple pages.

    Genuine multi-page statements are preserved unless page-level transaction
    signatures overlap by at least 90 percent.
    """
    warnings: list[str] = []

    header_pages = {
        int(header["page_number"])
        for header in headers
        if header.get("page_number") is not None
    }

    transactions_by_page: dict[int, list[dict[str, Any]]] = {}

    for transaction in transactions:
        page_number = transaction.get("page_number")

        if page_number is None:
            continue

        transactions_by_page.setdefault(
            int(page_number),
            [],
        ).append(transaction)

    candidate_pages = [
        page_number
        for page_number, page_transactions
        in transactions_by_page.items()
        if (
            page_number in header_pages
            and len(page_transactions) >= 5
        )
    ]

    if len(candidate_pages) < 2:
        return transactions, warnings

    signatures_by_page = {
        page_number: {
            _transaction_signature(transaction)
            for transaction in transactions_by_page[page_number]
        }
        for page_number in candidate_pages
    }

    duplicate_pages: set[int] = set()

    for left_index, left_page in enumerate(candidate_pages):
        left_signatures = signatures_by_page[left_page]

        if not left_signatures:
            continue

        for right_page in candidate_pages[left_index + 1:]:
            right_signatures = signatures_by_page[right_page]

            if not right_signatures:
                continue

            overlap = len(
                left_signatures.intersection(right_signatures)
            )

            smaller_size = min(
                len(left_signatures),
                len(right_signatures),
            )

            similarity = overlap / smaller_size

            if similarity >= 0.90:
                duplicate_pages.update(
                    {left_page, right_page}
                )

    if len(duplicate_pages) < 2:
        return transactions, warnings

    def page_quality(page_number: int) -> tuple[int, int, int]:
        page_transactions = transactions_by_page[page_number]

        contaminated_description_count = 0
        missing_description_count = 0

        structural_markers = (
            "montants des depenses",
            "montants des dépenses",
            "montants des recettes",
        )

        for transaction in page_transactions:
            description = str(
                transaction.get("raw_description") or ""
            ).strip()

            normalized_description = _normalize_label(
                description
            )

            if not normalized_description:
                missing_description_count += 1

            if any(
                marker in normalized_description
                for marker in structural_markers
            ):
                contaminated_description_count += 1

        return (
            len(page_transactions),
            -contaminated_description_count,
            -missing_description_count,
        )

    selected_page = max(
        duplicate_pages,
        key=lambda page_number: (
            page_quality(page_number),
            -page_number,
        ),
    )

    unrelated_transactions = [
        transaction
        for transaction in transactions
        if int(transaction.get("page_number") or -1)
        not in duplicate_pages
    ]

    selected_transactions = list(
        transactions_by_page[selected_page]
    )

    final_transactions = (
        unrelated_transactions
        + selected_transactions
    )

    final_transactions.sort(
        key=lambda transaction: (
            int(transaction.get("page_number") or 0),
            int(transaction.get("sequence_number") or 0),
        )
    )

    for sequence_number, transaction in enumerate(
        final_transactions,
        start=1,
    ):
        transaction["sequence_number"] = sequence_number

    warnings.append(
        "repeated_statement_copies_detected:"
        f"selected_page_{selected_page}:"
        f"ignored_pages_{','.join(map(str, sorted(duplicate_pages - {selected_page})))}"
    )

    return final_transactions, warnings

def parse_native_transactions(
    pages: list[dict[str, Any]],
    transaction_builder: Callable[..., dict[str, Any]],
    *,
    document_id: str,
    statement_id: str,
    account_id: str,
    currency: str | None = None,
) -> dict[str, Any]:
    """
    Parse coordinate-aligned transaction tables from native or OCR page words.

    The parser supports:
    - Five-column Date/Description/Debit/Credit/Balance tables.
    - Repeated headers on later pages.
    - Section-based Date/Description/Amount tables.
    - Credit/debit interpretation from explicit section headings.
    """
    lines = reconstruct_lines(pages)

    first_header: dict[str, Any] | None = None
    detected_headers: list[dict[str, Any]] = []
    current_boundaries: list[tuple[str, float, float]] | None = None
    active_amount_side: str | None = None

    transactions: list[dict[str, Any]] = []
    warnings: list[str] = []
    pending_description: list[str] = []
    previous_running_balance: str | None = None

    skip_through_line_index = -1
    current_page_number: int | None = None
    current_page_transaction_count = 0

    for line_index, line in enumerate(lines):
        line_page_number = int(line["page_number"])

        if (
            current_page_number is not None
            and line_page_number != current_page_number
        ):
            current_boundaries = None
            active_amount_side = None
            pending_description.clear()
            previous_running_balance = None
            current_page_transaction_count = 0

        current_page_number = line_page_number

        if line_index <= skip_through_line_index:
            continue

        section_side = _section_amount_side(line["text"])

        if section_side is not None:
            active_amount_side = section_side
            pending_description.clear()
            continue

        header = _header_from_window(lines, line_index)

        if header is not None:
            if first_header is None:
                first_header = header

            detected_headers.append(header)
            current_boundaries = _column_boundaries(header["columns"])
            pending_description.clear()
            skip_through_line_index = int(
                header.get("end_line_index", line_index)
            )
            continue

        if current_boundaries is None:
            continue

        assigned = _assign_words(line, current_boundaries)
        values = {
            name: _join_words(words)
            for name, words in assigned.items()
        }
        date_value = (
            _extract_leading_date(line["text"])
            or values.get("date")
        )

        if not _is_date(date_value):
            continuation = (
                values.get("description")
                or line["text"]
            )

            normalized_line = _normalize_label(line["text"])

            # Currency labels and auxiliary header text may appear immediately
            # below the detected header. Ignore them without deactivating the
            # current table boundaries.
            structural_non_transaction_lines = {
                "euros",
                "euros euros",
                "debit credit",
                "date libelle reference",
                "montants des recettes",
                "montants des depenses",
            }

            if normalized_line in structural_non_transaction_lines:
                pending_description.clear()
                continue

            normalized_continuation = _normalize_label(continuation)
            opening_balance_prefixes = (
                "solde debiteur au",
                "solde débiteur au",
                "opening balance",
                "starting balance",
                "beginning balance",
                "saldo inicial",
                "saldo de apertura",
                "saldo anterior",
            )

            # An opening-balance label appears before the first transaction.
            # Ignore it while keeping the active table boundaries.
            if (
                current_page_transaction_count == 0
                and (
                    normalized_line.startswith(opening_balance_prefixes)
                    or normalized_continuation.startswith(
                        opening_balance_prefixes
                    )
                )
            ):
                pending_description.clear()
                continue

            # Totals and closing-balance summaries terminate the active table.
            if (
                _is_summary_or_balance_row(line["text"])
                or _is_summary_or_balance_row(continuation)
            ):
                pending_description.clear()
                current_boundaries = None
                active_amount_side = None
                previous_running_balance = None

                warnings.append(
                    f"summary_row_ignored_on_page_"
                    f"{line['page_number']}"
                )
                continue

            if continuation and not re.search(
                r"[\w\d]",
                continuation,
                re.UNICODE,
            ):
                continuation = None

            if _is_footer_or_document_note(line["text"]):
                pending_description.clear()
                current_boundaries = None
                active_amount_side = None
                continue

            has_financial_value = any(
                _clean_amount(values.get(name))
                for name in (
                    "debit",
                    "credit",
                    "amount",
                    "balance",
                )
            )

            if (
                transactions
                and continuation
                and not has_financial_value
            ):
                existing_description = str(
                    transactions[-1].get(
                        "raw_description",
                        "",
                    )
                )

                combined_description = (
                    f"{existing_description} {continuation}"
                ).strip()

                if len(combined_description) > 300:
                    pending_description.clear()
                    current_boundaries = None
                    active_amount_side = None

                    warnings.append(
                        f"oversized_description_stopped_on_page_"
                        f"{line['page_number']}"
                    )
                    continue

                transactions[-1]["raw_description"] = (
                    combined_description
                )
                transactions[-1]["cleaned_description"] = (
                    combined_description
                )

                if transactions[-1].get(
                    "source_bounding_box"
                ):
                    transactions[-1][
                        "source_bounding_box"
                    ] = _line_bbox(
                        [
                            line,
                            {
                                "bounding_box": transactions[-1][
                                    "source_bounding_box"
                                ]
                            },
                        ]
                    )
                else:
                    transactions[-1][
                        "source_bounding_box"
                    ] = line["bounding_box"]

            elif continuation:
                pending_description.append(
                    continuation
                )

            continue

        description = values.get("description") or ""
        description = _remove_date_remainder_from_description(
            description,
            full_line_text=line["text"],
        )

        date_column_spillover = (
            _recover_date_column_description_spillover(
                assigned.get("date", []),
                date_value=date_value,
            )
        )

        if date_column_spillover:
            description = " ".join(
                part
                for part in (
                    date_column_spillover,
                    description,
                )
                if part
            ).strip()

        if pending_description:
            description = " ".join(
                pending_description + [description]
            ).strip()
            pending_description.clear()

        debit = _clean_amount(values.get("debit"))
        credit = _clean_amount(values.get("credit"))
        balance = _clean_amount(values.get("balance"))

        money_boundary_lefts = [
            left
            for name, left, _right in current_boundaries
            if name in {"debit", "credit", "amount", "balance"}
            and left != float("-inf")
        ]
        minimum_financial_x = (
            min(money_boundary_lefts)
            if money_boundary_lefts
            else None
        )

        has_balance_column = any(
            name == "balance"
            for name, _left, _right in current_boundaries
        )

        debit, credit, balance = _recover_row_amounts(
            line=line,
            debit=debit,
            credit=credit,
            balance=balance,
            has_balance_column=has_balance_column,
            minimum_financial_x=minimum_financial_x,
        )

        amount_spillover: str | None = None
        amount: str | None = None

        if "amount" in assigned:
            amount_spillover, amount = _split_amount_column(
                assigned["amount"]
            )

        if amount_spillover:
            description = " ".join(
                part
                for part in (description, amount_spillover)
                if part
            ).strip()

        if amount is not None and debit is None and credit is None:
            unsigned_amount = (
                amount[1:]
                if amount.startswith("-")
                else amount
            )

            if active_amount_side == "debit":
                debit = unsigned_amount
            elif active_amount_side == "credit":
                credit = unsigned_amount
            elif amount.startswith("-"):
                debit = unsigned_amount
            else:
                credit = unsigned_amount

        debit, credit = _infer_amount_side_from_balance(
            debit=debit,
            credit=credit,
            previous_balance=previous_running_balance,
            current_balance=balance,
        )

        if debit and debit.startswith("-"):
            debit = debit[1:]

        if credit and credit.startswith("-"):
            warnings.append(
                f"negative_credit_on_page_{line['page_number']}"
            )
            credit = credit[1:]

        is_first_balance_only_row = (
            not transactions
            and previous_running_balance is None
            and balance is not None
            and debit is None
            and credit is None
            and amount is None
        )

        if (
            balance is not None
            and _is_opening_balance_description(description)
        ) or is_first_balance_only_row:
            # Opening-balance rows are statement metadata, not transactions.
            # Some OCR engines omit the opening-balance description entirely,
            # especially for Japanese text, so the first dated row containing
            # only a running balance is also treated as the opening balance.
            previous_running_balance = balance
            continue

        if (
            _is_summary_or_balance_row(line["text"])
            or _is_summary_or_balance_row(description)
        ):
            warnings.append(
                f"summary_row_ignored_on_page_{line['page_number']}"
            )
            pending_description.clear()
            continue

        if len(description) > 300:
            warnings.append(
                f"oversized_description_ignored_on_page_{line['page_number']}"
            )
            current_boundaries = None
            active_amount_side = None
            pending_description.clear()
            continue

        if debit is None and credit is None:
            warnings.append(
                f"missing_amount_on_page_{line['page_number']}"
            )
            continue

        transaction = transaction_builder(
            document_id=document_id,
            statement_id=statement_id,
            account_id=account_id,
            sequence_number=len(transactions) + 1,
            raw_description=description,
            debit=debit,
            credit=credit,
            running_balance=balance,
            transaction_date=re.sub(
                r"\s*([./-])\s*",
                r"\1",
                date_value,
            ),
            currency=currency,
            page_number=line["page_number"],
            source_bounding_box=line["bounding_box"],
        )

        transaction["row_confidence"] = (
            0.85 if balance is not None else 0.75
        )
        transaction["review_status"] = (
            "not_required" if balance is not None else "pending"
        )
        transaction["amount_interpretation"] = (
            active_amount_side
            if amount is not None
            else "explicit_columns"
        )

        transactions.append(transaction)
        current_page_transaction_count += 1

        if balance is not None:
            previous_running_balance = balance

    transactions, repeated_copy_warnings = (
        _select_repeated_statement_copy(
            transactions,
            detected_headers,
        )
    )
    warnings.extend(repeated_copy_warnings)

    if first_header is None:
        return {
            "header": None,
            "headers": [],
            "lines": lines,
            "transactions": [],
            "warnings": ["transaction_header_not_found"],
        }

    return {
        "header": first_header,
        "headers": detected_headers,
        "lines": lines,
        "transactions": transactions,
        "warnings": warnings,
    }