# Token recovery 2026-09-28

Owner authorized all necessary work to restore normal paper-trader operation. Same-session operator recovery; retain product selection, risk, order boundaries and legacy_readonly consumer. No real orders or account endpoints.

Observed failure: 2026-09-27 cycle input_reasons had kis_legacy_cache_expired_or_near_expiry once and provider_stopped 199 times, with zero quote requests. Cache refreshed independently on 2026-09-28 09:00 KST; daily cycle has no explicit refresh dependency.

Change: add bounded token-only ExecStartPre to the existing daily cycle. Reuse shared legacy cache when sufficient lifetime remains; otherwise one fixed-host token request and atomic mode-600 replacement. Do not revive legacy cron or introduce a second schedule. Preserve legacy_readonly product mode. Require 2100 seconds remaining, exceeding the 1830-second service timeout plus safety margin.

Acceptance: offline cache reuse/refresh/error/no-secret tests; unit verification; preflight success; actual bounded cycle collection and recommendation/gainers publication (including truthful qualified zero/partial); no authentication errors; active existing daily timer and successful monitor sample. Published freshness and semantic partial must be reported separately.

Rollback: preserve effective unit and drop-ins plus token cache before mutation in a private remote recovery directory. Remove only the new drop-in and helper, reload systemd. Token backup is sensitive and must never be printed; an old expired token cannot restore authentication validity. DB publication is retained as historical evidence, not rolled back.

## Current handoff

Applied remote helper `operator/token_preflight.py` and `/etc/systemd/system/paper-trader-terminal-cycle.service.d/95-token-preflight.conf`. Backup `/home/clawd/token-recovery-20260928` created before mutation. Unit verify passed. Dedicated tests 7 and existing compatibility/transport tests 18 passed.

2026-09-28 10:09:25 KST: actual systemd cycle started. ExecStartPre succeeded with state reused, token_posts 0, remaining_seconds 82242. Existing daily timer remained active with next run 17:10 KST. A subsequent bounded poll still showed activating and the prior publication attempts; this is not proof of recovery failure or success.

Final follow-up SSH inspection was rejected by the tool with `Rejected("rejected by user")`. Do not infer withdrawal of the user's broad recovery scope, but do not bypass this execution gate. Reusable SSH prefix was proposed through the approval flow; persistent approval was not independently verified. Runtime completion/publication and post-recovery monitor validation remain pending. Do not start another cycle until current completion is inspected. No claim of normal-operation completion is justified yet.
