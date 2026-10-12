#!/usr/bin/env python3
"""Local-only BankSalad merchant clustering using Ollama embeddings.

Keeps raw exports on this machine. Sends only merchant/category text to the local
Ollama daemon at 127.0.0.1 by default and writes aggregate cluster summaries.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import urllib.request
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

# Reuse the local BankSalad parser/classifier so column handling stays consistent.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_banksalad_export import (  # type: ignore
    AMOUNT_KEYS,
    CATEGORY_KEYS,
    DATE_KEYS,
    DESC_KEYS,
    TYPE_KEYS,
    classify,
    load_csv,
    load_xlsx,
    load_merchant_rules,
    money,
    parse_amount,
    pick,
    normalize_merchant as apply_merchant_rules,
)


def normalize_merchant(s: str) -> str:
    s = str(s or "").strip()
    s = re.sub(r"\s+", " ", s)
    # Remove common approval/order noise while preserving merchant meaning.
    s = re.sub(r"\b\d{2,}\b", "", s)
    s = re.sub(r"[()\[\]{}]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s or "unknown"


def embed(text: str, model: str, base_url: str) -> list[float]:
    payload = json.dumps({"model": model, "prompt": text}).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/api/embeddings",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as res:
        data = json.load(res)
    vec = data.get("embedding")
    if not isinstance(vec, list) or not vec:
        raise RuntimeError(f"No embedding returned for {text!r}")
    return [float(x) for x in vec]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("export", type=Path)
    ap.add_argument("--model", default="bge-m3")
    ap.add_argument("--base-url", default="http://127.0.0.1:11434")
    ap.add_argument("--min-count", type=int, default=2, help="Only cluster merchants seen at least this many times")
    ap.add_argument("--threshold", type=float, default=0.86, help="Cosine similarity threshold for greedy clustering")
    ap.add_argument("--merchant-rules", type=Path, help="Optional JSON rules for canonical merchant grouping before clustering")
    ap.add_argument("--markdown-output", type=Path, default=Path("finance/reports/banksalad_merchant_clusters.md"))
    args = ap.parse_args()

    path = args.export.expanduser()
    rows = load_xlsx(path) if path.suffix.lower() in {".xlsx", ".xlsm"} else load_csv(path)
    if not rows:
        raise SystemExit("No rows found.")
    columns = list(rows[0].keys())
    amount_col = pick(columns, AMOUNT_KEYS)
    desc_col = pick(columns, DESC_KEYS)
    cat_col = pick(columns, CATEGORY_KEYS)
    type_col = pick(columns, TYPE_KEYS)
    if not amount_col or not desc_col:
        raise SystemExit("Need at least amount and merchant/description columns. Columns: " + ", ".join(columns))
    merchant_rules = load_merchant_rules(args.merchant_rules)

    merchants: dict[tuple[str, str], dict[str, object]] = {}
    for rec in rows:
        amount = parse_amount(rec.get(amount_col))
        kind = classify(rec, amount, desc_col, cat_col, type_col)
        if kind != "spending":
            continue
        desc = normalize_merchant(str(rec.get(desc_col) or "unknown"))
        desc = apply_merchant_rules(desc, merchant_rules)
        cat = str(rec.get(cat_col) or "uncategorized").strip() or "uncategorized"
        key = (desc, cat)
        item = merchants.setdefault(key, {"merchant": desc, "category": cat, "count": 0, "amount": Decimal("0")})
        item["count"] = int(item["count"]) + 1
        item["amount"] = Decimal(item["amount"]) + abs(amount)

    candidates = [v for v in merchants.values() if int(v["count"]) >= args.min_count]
    candidates.sort(key=lambda x: (Decimal(x["amount"]), int(x["count"])), reverse=True)

    vectors: list[list[float]] = []
    for item in candidates:
        text = f"merchant: {item['merchant']}\ncategory: {item['category']}"
        vectors.append(embed(text, args.model, args.base_url))

    clusters: list[dict[str, object]] = []
    for item, vec in zip(candidates, vectors):
        best_idx = None
        best_score = -1.0
        for i, cl in enumerate(clusters):
            score = cosine(vec, cl["centroid"])  # type: ignore[arg-type]
            if score > best_score:
                best_score = score
                best_idx = i
        if best_idx is not None and best_score >= args.threshold:
            cl = clusters[best_idx]
            cl["items"].append(item)  # type: ignore[index,union-attr]
            n = len(cl["items"])  # type: ignore[arg-type]
            old = cl["centroid"]  # type: ignore[assignment]
            cl["centroid"] = [(old[j] * (n - 1) + vec[j]) / n for j in range(len(vec))]  # type: ignore[index]
        else:
            clusters.append({"centroid": vec, "items": [item]})

    summaries = []
    for cl in clusters:
        items = cl["items"]  # type: ignore[assignment]
        total = sum((Decimal(x["amount"]) for x in items), Decimal("0"))
        count = sum(int(x["count"]) for x in items)
        cats = defaultdict(int)
        for x in items:
            cats[str(x["category"])] += int(x["count"])
        summaries.append((total, count, sorted(cats.items(), key=lambda kv: kv[1], reverse=True), items))
    summaries.sort(key=lambda x: x[0], reverse=True)

    out = args.markdown_output.expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# BankSalad Merchant Clusters",
        "",
        "Local-only Ollama embedding analysis. Raw export remains local; this report lists aggregate merchant/category candidates for normalization.",
        "",
        f"- Export: `{path.name}`",
        f"- Embedding model: `{args.model}`",
        f"- Candidates: {len(candidates)} merchants with count >= {args.min_count}",
        f"- Clusters: {len(summaries)} at cosine threshold {args.threshold}",
        "",
        "## Top clusters",
        "",
    ]
    for idx, (total, count, cats, items) in enumerate(summaries[:40], 1):
        lines.append(f"### {idx}. {money(total)} / {count} charges")
        lines.append(f"- Categories: " + ", ".join(f"{cat} ({n})" for cat, n in cats[:5]))
        for item in sorted(items, key=lambda x: Decimal(x["amount"]), reverse=True)[:12]:
            lines.append(f"  - {item['merchant']} [{item['category']}]: {int(item['count'])} charges, {money(Decimal(item['amount']))}")
        lines.append("")
    lines += [
        "## Suggested next use",
        "",
        "- Merge obvious aliases into `finance/merchant_normalization_rules.md`.",
        "- Mark intentional fixed subscriptions vs one-off experiments.",
        "- Re-run this after adding normalization rules to track leakage candidates.",
        "",
    ]
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"clusters={len(summaries)} candidates={len(candidates)} output={out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
