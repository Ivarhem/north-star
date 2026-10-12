# Paper-trader runtime recovery — 2026-10-06

Authorization: owner continues paper-trader work in this session and retains prior authorization to restore normal operation. Owner supplied current SSH endpoint `clawd@172.31.255.10:22`; verified host `ivarhem-XPS-8900`, account `clawd`, cwd `/home/clawd`. Previous DDNS port 2222 refused connections. No global SSH configuration was edited.

## Observed faults and recovery

- After Ubuntu update/reboot, `/usr/bin/python3` resolved to Python 3.14.4. The existing `runtime-20260909-m5` virtualenv was created for Python 3.12.3 and retains packages/extensions under `lib/python3.12/site-packages`. Its generic `bin/python3 -> /usr/bin/python3` link caused `No module named uvicorn` and over 1000 web-service restarts.
- Preserved units, drop-ins, token helper and virtualenv symlinks/config at `/home/clawd/paper-trader-recovery-20261006`, directory mode 700. Stopped the failed web loop, atomically pinned only the runtime's `bin/python3` to the existing `/usr/bin/python3.12`, checked imports, then started web service. No dependency installation or product-source change.
- Token preflight failures were logged October 2–6 before reboot. Their historical root cause is not recoverable from the helper's generic error log alone. Current `/tmp/paper_trader_kis_token.json` was absent after reboot. Explicit bounded preflight made one actual token POST, got HTTP 200 and persisted a valid token with 86399 seconds remaining. The subsequent service preflight reused it, token_posts 0. This demonstrates the live refresh path; it does not retroactively establish the old failure cause.
- Started one normal bounded cycle at 22:26:21 KST, run `20807439ac6740feae180b5b0ce3733a`. No new schedule, selection policy, TTL relaxation, real order or account endpoint.

## Verification and acceptance

- Independent read-only checks: native Python 3.12.3 imports uvicorn 0.30.6, FastAPI 0.115.0, pandas, numpy, exchange_calendars and deployed terminal.web. `pip check`: no broken requirements.
- Web active/running with restart count 0 after recovery. Direct and certificate-validated HTTPS/Caddy root and health return 200; process alive. Protected overview/auth endpoints return 401 without a session. Logged-in browser behavior is not claimed.
- Actual cycle ended at 22:31:38 KST, exit 0 with verified cleanup and released lock. All 200 quote requests succeeded, source day 2026-10-06. Recommendations 10 and gainers 5 published with zero expired records. Their semantic partial states reflect unchanged eligibility/risk exclusions.
- Issues had 294 eligible records at evaluation 22:30:14, but the earliest article expired at 22:30:36 before publication at 22:31:22. Publisher correctly rejected that candidate and preserved prior history. One-off `revalidate_issues.py` reuses the exact saved bundle with hash validation, fresh normal analysis and existing supervisor/lease; only issues are staged/published, with recommendation/gainer pointers and attempts checked unchanged. No TTL edits, new collection, quote API call, product-code change or recurring job. Independent read-only review found no blocking defect. Result and monitor readback pending.

## Final verified result — 22:36 KST

Scoped issues recovery succeeded at 22:35:46: 293 valid articles published, 2 excluded by existing checks; original envelope hash verified and recommendation/gainer pointers and attempts unchanged. Provider calls 0. Original failed publication receipt preserved. Supervisor exit 0, cleanup verified, lease released.

Post-recovery monitor at 22:36:33 reports collection_state=collected, errors=[], recommendations 10 / gainers 5 / issues 293, expired_count=0 for every scope. Each scope remains semantic partial because normal eligibility/risk/expiry exclusions are retained; no data or outcome is promoted to full success. Web active, NRestarts0. Existing daily timer active, next run October7 17:10 KST. Monitor timer active, next run22:45 KST.

Evidence: `cycle-receipt.json`, `issues-revalidation-receipt.json`, `verified-state.json`. Verification is this operator-triggered recovery, not a later scheduled-cycle observation. The article-expiry boundary guard remains: a future candidate can still be rejected if it expires before commit; the one-off revalidation was not installed as an automatic retry. Current service and all three publication scopes are restored and fresh at the observed time.

## Rollback and residual limits

Original runtime links recorded in backup `runtime-links.json`: python -> python3, python3 -> /usr/bin/python3, python3.12 -> python3. Restoring the generic link on this updated OS would reintroduce the failure; prefer the pinned 3.12 runtime while its packages are in use. Unit/drop-in backups are pre-change evidence; data/publication history is preserved. No DB rewind.

Historical requirements drift remains: deployed requirements pin Pydantic 2.9.2, existing runtime has 2.13.5/core2.46.5. Dependency/import checks pass; versions were preserved during this recovery. Later interpreter upgrades require a rebuilt, validated environment, not a generic interpreter symlink.

Recovery success concerns service, collection and publication only. Economic returns, investment profitability, owner time and cash costs are not established.
