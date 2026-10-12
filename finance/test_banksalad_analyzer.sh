#!/usr/bin/env bash
set -euo pipefail

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
TMP_CSV=$(mktemp /tmp/banksalad_sample.XXXXXX.csv)
TMP_XLSX=$(mktemp /tmp/banksalad_sample.XXXXXX.xlsx)
TMP_OUT=$(mktemp /tmp/banksalad_sample.XXXXXX.out)
TMP_RULES=$(mktemp /tmp/banksalad_rules.XXXXXX.json)
trap 'rm -f "$TMP_CSV" "$TMP_XLSX" "$TMP_OUT" "$TMP_RULES"' EXIT

cat > "$TMP_CSV" <<'CSV'
날짜,금액,가맹점,카테고리,거래구분
2026-05-01,3000000,ACME 급여,급여,입금
2026-05-02,-12000,Example Subscription,구독,출금
2026-05-03,-12000,Example Subscription Korea,구독,출금
2026-05-04,-12000,Example Subscription Seoul,구독,출금
2026-05-05,-50000,마트,식비,출금
CSV

python3 "$ROOT/finance/analyze_banksalad_export.py" "$TMP_CSV" > "$TMP_OUT"

grep -q '2026-05,3000000,86000,0,2914000' "$TMP_OUT"
! grep -q 'Example Subscription \[구독\]: 3 charges' "$TMP_OUT"

python3 - "$TMP_XLSX" <<'PY'
import sys
import zipfile
from xml.sax.saxutils import escape

path = sys.argv[1]
rows = [
    ["날짜", "금액", "가맹점", "카테고리", "거래구분"],
    ["2026-05-01", "3000000", "ACME 급여", "급여", "입금"],
    ["2026-05-02", "-12000", "Example Subscription", "구독", "출금"],
    ["2026-05-03", "-12000", "Example Subscription Korea", "구독", "출금"],
    ["2026-05-04", "-12000", "Example Subscription Seoul", "구독", "출금"],
    ["2026-05-05", "-50000", "마트", "식비", "출금"],
]

def cell_ref(row, col):
    name = ""
    col += 1
    while col:
        col, rem = divmod(col - 1, 26)
        name = chr(65 + rem) + name
    return f"{name}{row}"

sheet_rows = []
for r_idx, row in enumerate(rows, 1):
    cells = []
    for c_idx, value in enumerate(row):
        cells.append(
            f'<c r="{cell_ref(r_idx, c_idx)}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
        )
    sheet_rows.append(f'<row r="{r_idx}">' + "".join(cells) + "</row>")

with zipfile.ZipFile(path, "w") as zf:
    zf.writestr("[Content_Types].xml", """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>""")
    zf.writestr("_rels/.rels", """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>""")
    zf.writestr("xl/workbook.xml", """<?xml version="1.0" encoding="UTF-8"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheets><sheet name="Sheet1" sheetId="1" r:id="rId1" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/></sheets>
</workbook>""")
    zf.writestr("xl/worksheets/sheet1.xml", """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetData>""" + "".join(sheet_rows) + """</sheetData>
</worksheet>""")
PY

python3 "$ROOT/finance/analyze_banksalad_export.py" "$TMP_XLSX" > "$TMP_OUT"

grep -q '2026-05,3000000,86000,0,2914000' "$TMP_OUT"

# `-S` suppresses site-packages and proves the stdlib XLSX path independently
# of whether openpyxl happens to be installed on the workstation.
python3 -S "$ROOT/finance/analyze_banksalad_export.py" "$TMP_XLSX" > "$TMP_OUT"
grep -q '2026-05,3000000,86000,0,2914000' "$TMP_OUT"

python3 "$ROOT/finance/analyze_banksalad_export.py" "$TMP_CSV" \
  --date-column 날짜 \
  --amount-column 금액 \
  --desc-column 가맹점 \
  --category-column 카테고리 \
  --type-column 거래구분 > "$TMP_OUT"

grep -q 'Detected columns: date=날짜, amount=금액, desc=가맹점, category=카테고리, type=거래구분' "$TMP_OUT"

cat > "$TMP_RULES" <<'JSON'
[
  {"canonical": "Example Subscription", "patterns": ["Example Subscription*"]}
]
JSON

python3 "$ROOT/finance/analyze_banksalad_export.py" "$TMP_CSV" --merchant-rules "$TMP_RULES" > "$TMP_OUT"

grep -q 'Example Subscription \[구독\]: 3 charges' "$TMP_OUT"

echo 'banksalad analyzer smoke test passed'
