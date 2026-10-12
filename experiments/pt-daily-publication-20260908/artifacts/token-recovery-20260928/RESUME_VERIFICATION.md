# Recovery readback — 2026-09-28
Remote identity verified: ivarhem-XPS-8900 / clawd / /home/clawd.
10:09:25–10:13:11 cycle 62d1700a449d4ee5b2188442917a5909 exited 0 but semantic partial. Token preflight reused valid token, token_posts=0. Existing daily 17:10 timer active; ExecStartPre token_preflight.py loaded.
Latest run coverage: 200 quote requests, 200 kis_current_validity_failed, no successful price sources. Recommendations/gainers publication remained old/expired; issues published.
One quote-only diagnostic at 2026-09-28T02:34:37Z: 083420.KS, source day 2026-09-23; source_validity stale/expired, valid_until 2026-09-27T06:30:00Z. It passed latest completed session comparison but exceeded configured 345600-second age. No validity thresholds changed; no orders or account endpoints called; diagnostic token issuance none (legacy_readonly).
Conclusion: token preflight installation verified, live quote transport verified, end-to-end fresh publication NOT yet verified. Await next completed-session data and existing 17:10 scheduled cycle; do not certify successful recovery from exit code 0.
