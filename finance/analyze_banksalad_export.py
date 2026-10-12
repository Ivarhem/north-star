#!/usr/bin/env python3
"""Lightweight local BankSalad export baseline analyzer.

Usage:
  python finance/analyze_banksalad_export.py path/to/export.csv
  python finance/analyze_banksalad_export.py path/to/export.xlsx

It intentionally keeps raw transaction data local and prints only aggregate summaries.
Because BankSalad export column names may vary, the script guesses common Korean/English
headers and falls back with a clear error listing available columns.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree as ET
from pathlib import Path

DATE_KEYS = ["date", "일자", "날짜", "거래일", "거래일시", "사용일", "승인일"]
AMOUNT_KEYS = ["amount", "금액", "거래금액", "이용금액", "출금", "입금", "결제금액"]
DESC_KEYS = ["description", "merchant", "memo", "내용", "적요", "가맹점", "사용처", "거래내용", "메모"]
CATEGORY_KEYS = ["category", "카테고리", "분류", "대분류", "소분류"]
TYPE_KEYS = ["type", "타입", "거래구분", "수입/지출", "입출금"]
TRANSFER_WORDS = ["이체", "대체", "송금", "transfer"]
INCOME_WORDS = ["급여", "월급", "salary", "income", "수입"]


def norm(s: object) -> str:
    return re.sub(r"\s+", "", str(s or "").strip().lower())


def pick(columns: list[str], candidates: list[str]) -> str | None:
    by_norm = {norm(c): c for c in columns}
    for cand in candidates:
        if norm(cand) in by_norm:
            return by_norm[norm(cand)]
    for col in columns:
        n = norm(col)
        if any(norm(cand) in n or n in norm(cand) for cand in candidates):
            return col
    return None


def parse_amount(value: object) -> Decimal:
    s = str(value or "").strip()
    if not s:
        return Decimal("0")
    neg = s.startswith("-") or s.endswith("-") or "출금" in s
    s = re.sub(r"[^0-9.]", "", s)
    if not s:
        return Decimal("0")
    try:
        amt = Decimal(s)
    except InvalidOperation:
        return Decimal("0")
    return -amt if neg else amt


def parse_date(value: object) -> str | None:
    s = str(value or "").strip()
    if not s:
        return None
    # YYYY-MM-DD, YYYY.MM.DD, YYYY/MM/DD, optional time
    m = re.search(r"(20\d{2})[.\-/년\s]+(\d{1,2})[.\-/월\s]+(\d{1,2})", s)
    if m:
        y, mo, d = map(int, m.groups())
        try:
            return dt.date(y, mo, d).isoformat()
        except ValueError:
            return None
    return None


def load_csv(path: Path) -> list[dict[str, object]]:
    for enc in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
        try:
            with path.open(newline="", encoding=enc) as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    raise SystemExit("Could not decode CSV. Try saving as UTF-8 CSV first.")


def load_xlsx(path: Path) -> list[dict[str, object]]:
    try:
        import openpyxl  # type: ignore
    except Exception:
        return load_xlsx_stdlib(path)
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception:
        # Some simple exports and synthetic fixtures omit optional OOXML
        # relationship parts that openpyxl requires. The bounded stdlib reader
        # below supports their flat worksheet shape without weakening privacy.
        return load_xlsx_stdlib(path)
    best: tuple[int, list[dict[str, object]]] = (0, [])
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        for header_idx, row in enumerate(rows[:30]):
            headers = [str(c or "").strip() for c in row]
            filled = [h for h in headers if h]
            if len(filled) < 3:
                continue
            score = sum(1 for keys in (DATE_KEYS, AMOUNT_KEYS, DESC_KEYS, CATEGORY_KEYS, TYPE_KEYS) if pick(filled, keys))
            if score < best[0]:
                continue
            out = []
            for data_row in rows[header_idx + 1 :]:
                rec = {headers[i]: data_row[i] if i < len(data_row) else None for i in range(len(headers)) if headers[i]}
                if any(v not in (None, "") for v in rec.values()):
                    out.append(rec)
            if out:
                best = (score, out)
    return best[1]


def xlsx_col_index(cell_ref: str) -> int:
    letters = re.match(r"([A-Z]+)", cell_ref.upper())
    if not letters:
        return 0
    idx = 0
    for ch in letters.group(1):
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def load_xlsx_stdlib(path: Path) -> list[dict[str, object]]:
    """Read simple XLSX exports without external dependencies.

    This intentionally covers the common flat-export shape: worksheet rows with
    shared strings, inline strings, booleans, and numeric cells. If an export
    needs formula evaluation or richer typing, installing openpyxl remains the
    better path.
    """
    ns = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    try:
        with zipfile.ZipFile(path) as zf:
            shared = load_xlsx_shared_strings(zf, ns)
            date_styles = load_xlsx_date_styles(zf, ns)
            sheet_names = sorted(name for name in zf.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name))
            best: tuple[int, list[dict[str, object]]] = (0, [])
            for sheet_name in sheet_names:
                rows = read_xlsx_sheet(zf, sheet_name, shared, date_styles, ns)
                if not rows:
                    continue
                for header_idx, row in enumerate(rows[:30]):
                    headers = [str(c or "").strip() for c in row]
                    filled = [h for h in headers if h]
                    if len(filled) < 3:
                        continue
                    score = sum(1 for keys in (DATE_KEYS, AMOUNT_KEYS, DESC_KEYS, CATEGORY_KEYS, TYPE_KEYS) if pick(filled, keys))
                    if score < best[0]:
                        continue
                    out = []
                    for data_row in rows[header_idx + 1 :]:
                        rec = {headers[i]: data_row[i] if i < len(data_row) else None for i in range(len(headers)) if headers[i]}
                        if any(v not in (None, "") for v in rec.values()):
                            out.append(rec)
                    if out:
                        best = (score, out)
            return best[1]
    except zipfile.BadZipFile:
        raise SystemExit("Could not read XLSX file. Try exporting as CSV.")


def load_xlsx_shared_strings(zf: zipfile.ZipFile, ns: dict[str, str]) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    strings = []
    for item in root.findall("a:si", ns):
        parts = [node.text or "" for node in item.findall(".//a:t", ns)]
        strings.append("".join(parts))
    return strings


def load_xlsx_date_styles(zf: zipfile.ZipFile, ns: dict[str, str]) -> set[int]:
    if "xl/styles.xml" not in zf.namelist():
        return set()
    root = ET.fromstring(zf.read("xl/styles.xml"))
    date_num_fmt_ids = {14, 15, 16, 17, 22, 27, 30, 36, 45, 46, 47, 50, 57}
    for fmt in root.findall(".//a:numFmts/a:numFmt", ns):
        try:
            fmt_id = int(fmt.attrib.get("numFmtId", ""))
        except ValueError:
            continue
        code = fmt.attrib.get("formatCode", "").lower()
        if any(ch in code for ch in ("y", "m", "d")) and not any(token in code for token in ("[h]", "[m]", "[s]")):
            date_num_fmt_ids.add(fmt_id)

    date_styles = set()
    cell_xfs = root.find("a:cellXfs", ns)
    if cell_xfs is None:
        return date_styles
    for idx, xf in enumerate(cell_xfs.findall("a:xf", ns)):
        try:
            fmt_id = int(xf.attrib.get("numFmtId", ""))
        except ValueError:
            continue
        if fmt_id in date_num_fmt_ids:
            date_styles.add(idx)
    return date_styles


def excel_serial_date(value: str) -> str:
    # Excel's 1900 date system includes a leap-year bug; 1899-12-30 matches
    # common spreadsheet library behavior for modern dates.
    serial = float(value)
    return (dt.datetime(1899, 12, 30) + dt.timedelta(days=serial)).date().isoformat()


def read_xlsx_sheet(zf: zipfile.ZipFile, sheet_name: str, shared: list[str], date_styles: set[int], ns: dict[str, str]) -> list[list[object]]:
    root = ET.fromstring(zf.read(sheet_name))
    rows: list[list[object]] = []
    for row in root.findall(".//a:sheetData/a:row", ns):
        values: list[object] = []
        for cell in row.findall("a:c", ns):
            ref = cell.attrib.get("r", "")
            col_idx = xlsx_col_index(ref)
            while len(values) < col_idx:
                values.append("")
            values.append(read_xlsx_cell(cell, shared, date_styles, ns))
        rows.append(values)
    return rows


def read_xlsx_cell(cell: ET.Element, shared: list[str], date_styles: set[int], ns: dict[str, str]) -> object:
    cell_type = cell.attrib.get("t")
    if cell_type == "inlineStr":
        return "".join(node.text or "" for node in cell.findall(".//a:t", ns))
    value = cell.find("a:v", ns)
    raw = value.text if value is not None else ""
    if cell_type == "s":
        try:
            return shared[int(raw)]
        except (ValueError, IndexError):
            return raw
    if cell_type == "b":
        return "TRUE" if raw == "1" else "FALSE"
    try:
        style_idx = int(cell.attrib.get("s", ""))
    except ValueError:
        style_idx = -1
    if raw and style_idx in date_styles:
        try:
            return excel_serial_date(raw)
        except ValueError:
            return raw
    return raw


def classify(rec: dict[str, object], amount: Decimal, desc_col: str | None, cat_col: str | None, type_col: str | None) -> str:
    text = " ".join(str(rec.get(c, "")) for c in (desc_col, cat_col, type_col) if c)
    low = text.lower()
    if any(w.lower() in low for w in TRANSFER_WORDS):
        return "transfer"
    if amount > 0 or any(w.lower() in low for w in INCOME_WORDS):
        return "income"
    return "spending"


def money(x: Decimal) -> str:
    return f"{int(x):,}"


def money_csv(x: Decimal) -> str:
    return str(int(x))


def load_merchant_rules(path: Path | None) -> list[dict[str, object]]:
    if not path:
        return []
    rule_path = path.expanduser()
    if not rule_path.exists():
        raise SystemExit(f"Merchant rules file not found: {rule_path}")
    data = json.loads(rule_path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise SystemExit("Merchant rules file must be a JSON list.")
    for idx, rule in enumerate(data, 1):
        if not isinstance(rule, dict) or not rule.get("canonical") or not isinstance(rule.get("patterns"), list):
            raise SystemExit(f"Invalid merchant rule #{idx}: expected canonical and patterns.")
    return data


def wildcard_match(pattern: str, value: str) -> bool:
    regex = re.escape(pattern).replace(r"\*", ".*")
    return re.search(regex, value, re.IGNORECASE) is not None


def normalize_merchant(desc: str, rules: list[dict[str, object]]) -> str:
    for rule in rules:
        patterns = [str(p) for p in rule.get("patterns", [])]
        if any(wildcard_match(pattern, desc) for pattern in patterns):
            return str(rule["canonical"])
    return desc


def choose_column(columns: list[str], explicit: str | None, candidates: list[str], label: str, required: bool = False) -> str | None:
    if explicit:
        if explicit in columns:
            return explicit
        raise SystemExit(f"Requested {label} column not found: {explicit}. Columns: " + ", ".join(columns))
    col = pick(columns, candidates)
    if required and not col:
        raise SystemExit(f"Could not find {label} column. Columns: " + ", ".join(columns))
    return col


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("export", type=Path)
    ap.add_argument("--markdown-output", type=Path, help="Write aggregate-only monthly review Markdown to this path")
    ap.add_argument("--date-column", help="Override detected date column name")
    ap.add_argument("--amount-column", help="Override detected amount column name")
    ap.add_argument("--desc-column", help="Override detected merchant/description column name")
    ap.add_argument("--category-column", help="Override detected category column name")
    ap.add_argument("--type-column", help="Override detected transaction type column name")
    ap.add_argument("--merchant-rules", type=Path, help="Optional JSON rules for canonical merchant grouping")
    args = ap.parse_args()
    path = args.export.expanduser()
    if not path.exists():
        raise SystemExit(f"File not found: {path}")
    rows = load_xlsx(path) if path.suffix.lower() in {".xlsx", ".xlsm"} else load_csv(path)
    if not rows:
        raise SystemExit("No rows found.")
    columns = list(rows[0].keys())
    date_col = choose_column(columns, args.date_column, DATE_KEYS, "date")
    amount_col = choose_column(columns, args.amount_column, AMOUNT_KEYS, "amount", required=True)
    desc_col = choose_column(columns, args.desc_column, DESC_KEYS, "merchant/description")
    cat_col = choose_column(columns, args.category_column, CATEGORY_KEYS, "category")
    type_col = choose_column(columns, args.type_column, TYPE_KEYS, "transaction type")
    merchant_rules = load_merchant_rules(args.merchant_rules)

    monthly = defaultdict(lambda: defaultdict(Decimal))
    categories = defaultdict(Decimal)
    merchants = defaultdict(Decimal)
    recurring = Counter()

    for rec in rows:
        amount = parse_amount(rec.get(amount_col))
        date = parse_date(rec.get(date_col)) if date_col else None
        month = date[:7] if date else "unknown"
        kind = classify(rec, amount, desc_col, cat_col, type_col)
        monthly[month][kind] += abs(amount)
        cat = str(rec.get(cat_col) or "uncategorized").strip() or "uncategorized"
        desc = str(rec.get(desc_col) or "unknown").strip() or "unknown"
        desc = normalize_merchant(desc, merchant_rules)
        if kind == "spending":
            categories[cat] += abs(amount)
            merchants[desc] += abs(amount)
            recurring[(desc, cat)] += 1

    monthly_rows = []
    for month in sorted(monthly):
        inc = monthly[month]["income"]
        spend = monthly[month]["spending"]
        trans = monthly[month]["transfer"]
        monthly_rows.append((month, inc, spend, trans, inc - spend))
    top_categories = sorted(categories.items(), key=lambda kv: kv[1], reverse=True)[:15]
    top_merchants = sorted(merchants.items(), key=lambda kv: kv[1], reverse=True)[:20]
    recurring_rows = [((desc, cat), count) for (desc, cat), count in recurring.most_common(30) if count >= 3]

    print(f"Rows analyzed: {len(rows)}")
    print(f"Detected columns: date={date_col or '-'}, amount={amount_col}, desc={desc_col or '-'}, category={cat_col or '-'}, type={type_col or '-'}")
    print("\nMonthly baseline")
    print("month,income,spending,transfers,net_before_transfers")
    for month, inc, spend, trans, net in monthly_rows:
        print(f"{month},{money_csv(inc)},{money_csv(spend)},{money_csv(trans)},{money_csv(net)}")

    print("\nTop spending categories")
    for cat, amt in top_categories:
        print(f"- {cat}: {money(amt)}")

    print("\nTop merchants / descriptions")
    for desc, amt in top_merchants:
        print(f"- {desc}: {money(amt)}")

    print("\nRecurring candidates (same merchant/category appears >=3 times)")
    for (desc, cat), count in recurring_rows:
        print(f"- {desc} [{cat}]: {count} charges")

    if args.markdown_output:
        out = args.markdown_output.expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            "# BankSalad Monthly Baseline",
            "",
            "Aggregate-only output from `finance/analyze_banksalad_export.py`.",
            "",
            f"- Rows analyzed: {len(rows)}",
            f"- Detected columns: date={date_col or '-'}, amount={amount_col}, desc={desc_col or '-'}, category={cat_col or '-'}, type={type_col or '-'}",
            "",
            "## Monthly baseline",
            "",
            "| Month | Income | Spending | Transfers | Net before transfers |",
            "|---|---:|---:|---:|---:|",
        ]
        lines += [f"| {month} | {money(inc)} | {money(spend)} | {money(trans)} | {money(net)} |" for month, inc, spend, trans, net in monthly_rows]
        lines += ["", "## Top spending categories", ""]
        lines += [f"- {cat}: {money(amt)}" for cat, amt in top_categories] or ["- None detected"]
        lines += ["", "## Top merchants / descriptions", ""]
        lines += [f"- {desc}: {money(amt)}" for desc, amt in top_merchants] or ["- None detected"]
        lines += ["", "## Recurring candidates", ""]
        lines += [f"- {desc} [{cat}]: {count} charges" for (desc, cat), count in recurring_rows] or ["- None detected"]
        lines += ["", "## Review prompts", "", "- Which recurring candidates are intentional?", "- Which merchants should be normalized/merged?", "- Any spending category that looks misclassified?", ""]
        out.write_text("\n".join(lines), encoding="utf-8")
        print(f"\nMarkdown written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
