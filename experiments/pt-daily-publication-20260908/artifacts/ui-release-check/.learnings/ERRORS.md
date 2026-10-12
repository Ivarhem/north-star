# Errors

Command failures and integration errors.

---

## 2026-05-11 - paper_trader seed candidate check path/quoting errors
- Context: checking monitoring-seed candidates after adding supply/매수주체 proxy scoring.
- Error 1: assumed DB path `data/paper_trader.db`; actual DB is repo-root `paper_trader.db` from `app.config.get_settings().database_path`.
- Error 2: nested SSH heredoc quoting stripped quotes around `timeframe=1d`, causing SQLite `unrecognized token: "1d"`.
- Better approach: for remote Python with SQL/string literals, write local script to `/tmp`, scp it, then run remotely; use `get_settings().database_path` or confirmed repo-root DB path.

## 2026-05-11 - supply scout helper patch missed insertion
- Context: wiring investor-flow seed into improvement loop and expanding supply_close_strength_scout scan scope.
- Error: string replacement expected `market_of` with tuple-style suffix check, but file used explicit `or`, so helper functions were not inserted; runtime failed with `NameError: seed_symbols_from`.
- Fix: inserted `read_json` and `seed_symbols_from` with a targeted patch, then reran py_compile and supply scout smoke.
- Practice: after text patches, grep for newly referenced helper definitions before running agent smoke tests.

- 2026-07-12: Remote paper_trader host lacks rg; use grep/find fallback for exploratory probes from Telegram sessions.

- 2026-07-12: Remote inline patch script failed because shell quoting let HTML <span> be parsed as redirection; use scp temp scripts for HTML/JS patches.

- 2026-07-12: Remote org review probe failed because nested SSH Python lost quotes around /tmp JSON paths; use scp temp scripts or double-check quoting for Python snippets.
- 2026-07-12: Tried reading local OpenClaw skill path on remote host; skill files are local workspace context, not project-host files.
- 2026-07-12: Nested SSH heredoc quoting again stripped string quotes in org artifact probe, causing Python SyntaxError. Use a scp temp script for remote JSON probes instead of inline nested heredocs.
- 2026-07-12: Nested SSH heredoc quoting stripped tuple string quotes during org cleanup verification. Stop using inline nested heredocs in Telegram SSH probes; scp a temp verifier script instead.
## 2026-07-12T07:09:44Z
- paper_trader: command probe bug while inspecting org improvement JSON used datetime without importing the module correctly and later used an unquoted path suffix check, causing NameError. Fix: use small robust remote Python scripts with explicit imports and avoid unquoted identifiers in Telegram SSH probes.
## 2026-07-12T07:10:55Z
- paper_trader: another Telegram SSH probe failed because nested shell quoting stripped quotes in a Python one-liner. Fix: for JSON probes prefer scp temp scripts or python3 -c with carefully escaped single-quote boundary.
## 2026-07-12T07:12:01Z
- paper_trader: heredoc JSON status probe again lost string quotes through nested Telegram/SSH quoting. Fix: stop using heredocs for these probes in Telegram; scp a temp script or use simple python3 -c one-liners only.
## 2026-07-12T07:13:34Z
- paper_trader: JSON status probe failed because evaluation payload summary can be a string while guardian summary is a dict. Fix: type-check summary before calling .get in compact artifact probes.
## 2026-07-12T07:14:41Z
- paper_trader: curl/grep cache-buster check failed due nested quote around grep pattern. Fix: use python urllib/string search for HTML checks instead of shell grep patterns with quotes.
