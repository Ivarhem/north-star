# Analyzer Kit Public Readiness

Internal checklist for deciding whether the local-first BankSalad analyzer kit is ready to share publicly or reuse as a paid setup/template asset.

## Current verdict

Keep internal for now. The kit is technically reusable as a fake-data demo, but it should not be packaged as a product until Bayman's own monthly baseline and recurring-charge review are clean enough to make the workflow credible.

## Ready gates

| Gate | Status | Notes |
|---|---|---|
| Fake sample flow runs end to end | pass | `sh finance/run_sample_finance_kit.sh` writes aggregate sample reports |
| Core scripts compile | pass | `analyze_banksalad_export.py`, `cluster_banksalad_merchants.py`, `target_gap_calculator.py` compile |
| Analyzer smoke test passes | pass | `sh finance/test_banksalad_analyzer.sh` |
| Raw finance data excluded from public package | pass | `.gitignore` excludes `finance/exports/`, `finance/reports/`, personal monthly packets, weekly action files, and `__pycache__/`; fake sample CSV remains trackable |
| README usable by a stranger | pass | `finance/PUBLIC_QUICKSTART.md` exists and the fake sample flow passed from a clean temp directory |
| Packaging manifest exists | pass | `finance/PUBLIC_MANIFEST.md` lists reusable kit files and private exclusions |
| Manifest clean-copy flow runs | pass | copied only manifest-listed public files to a temp directory; smoke test and sample flow passed |
| Column mapping resilience | partial | explicit column overrides exist; stdlib XLSX fallback now handles simple flat exports and Excel serial dates; more real export variants would improve confidence |
| Privacy story | pass | `finance/PUBLIC_QUICKSTART.md` explains local-only analyzer behavior, optional local Ollama clustering, and what not to share |
| Monetization angle | hold | explicit decision: no product/demo packaging until Bayman's baseline review is cleaner |

## Public package should include

- analyzer scripts
- `finance/requirements.txt` for optional XLSX support dependency
- fake sample CSV
- sample output reports
- baseline template
- recurring-charge prompt
- debt/fixed-obligation template
- merchant normalization rules and notes
- short privacy-first quickstart

## Public package should exclude

- `finance/exports/`
- real BankSalad-derived reports
- Bayman's monthly review files
- any memory/workspace notes

## Verification

- 2026-05-20: copied the public-kit files to a clean temp directory and ran `sh finance/run_sample_finance_kit.sh`; fake sample reports were generated successfully.
- 2026-05-20: checked publish boundary with `git check-ignore`; private exports/reports/review packets are ignored, while `finance/sample_banksalad_export.csv` is trackable. Analyzer smoke test still passes.
- 2026-05-20: added `finance/PUBLIC_MANIFEST.md` so public-kit copy/publish steps have an explicit include/exclude list.
- 2026-05-20: tightened `finance/PUBLIC_QUICKSTART.md` privacy copy: core analyzer does not upload data or call external APIs; optional clustering uses local Ollama if enabled; sharing checklist points to the public manifest.
- 2026-05-20: copied only manifest-listed public files to a clean temp directory; `bash finance/test_banksalad_analyzer.sh` and `bash finance/run_sample_finance_kit.sh` both passed.
- 2026-05-24: repeated manifest-only clean temp copy check; `bash finance/test_banksalad_analyzer.sh` and `bash finance/run_sample_finance_kit.sh` both passed.
- 2026-05-25: after subscription-review prompt updates, `bash finance/test_banksalad_analyzer.sh`, `bash finance/run_sample_finance_kit.sh`, and `python3 -m py_compile finance/analyze_banksalad_export.py finance/cluster_banksalad_merchants.py finance/target_gap_calculator.py` passed.
- 2026-05-25: added `finance/requirements.txt` with the optional XLSX dependency and updated public docs/manifest to install via `python3 -m pip install -r finance/requirements.txt`; smoke test and py_compile passed.
- 2026-05-25 06:33 KST: repeated local verification; `bash finance/run_sample_finance_kit.sh` generated fake sample baseline and merchant-cluster reports, and `python3 -m py_compile finance/analyze_banksalad_export.py finance/cluster_banksalad_merchants.py finance/target_gap_calculator.py` passed.
- 2026-05-25 07:03 KST: copied only manifest Include files to a clean temp directory; `bash finance/test_banksalad_analyzer.sh` and `bash finance/run_sample_finance_kit.sh` passed there with fake sample data.
- 2026-05-25 08:03 KST: repeated manifest-only clean temp copy check; `bash finance/test_banksalad_analyzer.sh`, `bash finance/run_sample_finance_kit.sh`, and `python3 -m py_compile finance/analyze_banksalad_export.py finance/cluster_banksalad_merchants.py finance/target_gap_calculator.py` passed there with fake sample data.
- 2026-05-25 10:03 KST: repeated manifest-only clean temp copy check; `bash finance/test_banksalad_analyzer.sh`, `bash finance/run_sample_finance_kit.sh`, and `python3 -m py_compile finance/analyze_banksalad_export.py finance/cluster_banksalad_merchants.py finance/target_gap_calculator.py` passed there with fake sample data.
- 2026-05-25 19:33 KST: documented direct `cluster_banksalad_merchants.py --merchant-rules` usage in README and public quickstart after the clustering script gained normalized merchant support. Repeated manifest-only clean temp copy check; `py_compile`, `bash finance/test_banksalad_analyzer.sh`, and `bash finance/run_sample_finance_kit.sh` passed there with fake sample data.
- 2026-05-26 04:33 KST: added stdlib XLSX fallback so the real BankSalad XLSX can regenerate without local `openpyxl`. Verified `bash finance/test_banksalad_analyzer.sh`, `python3 -m py_compile finance/analyze_banksalad_export.py finance/cluster_banksalad_merchants.py finance/target_gap_calculator.py`, `bash finance/run_sample_finance_kit.sh`, and `bash finance/regenerate_real_banksalad_reports.sh`.

## Next low-friction improvement

Return focus to the private aggregate review in `finance/NEXT_ACTION.md`: the
current four noisy buckets, debt/fixed obligations, and delivery/convenience
leakage.

Do not spend more heartbeat cycles re-running public-kit verification unless
one of the manifest-listed files changes. The reusable-kit path is already
verified enough; the real unlock is Bayman's fresh classification of
`쿠팡(쿠페이)`, `Google Play`, `인터넷상거래`, and `GS25`.
