# openbankingd Revival Notes

Purpose: capture the smallest safe next step for reviving `openbankingd` without touching external banking APIs until Bayman explicitly approves.

## Known local clue

- `tmp_patch_caddy_openbanking.py` suggests a planned Caddy route:
  - path: `/openbanking*`
  - upstream: `127.0.0.1:8010`
- Workspace search on 2026-05-15 found no local repo/artifact beyond:
  - `tmp_patch_caddy_openbanking.py`
  - `finance/openbankingd_revival_notes.md`

## 2026-05-20 safe host check

Checked only local host/service state on the Ubuntu service host as `clawd`; no banking endpoint calls, token exchange, service restart, or Caddy edits.

- Repo exists: `/service/services/openbankingd`
- Listener exists: `127.0.0.1:8010`
- System service exists and is active: `openbankingd.service`
- Local health check passes: `GET http://127.0.0.1:8010/healthz` returns `{"status":"ok"}`
- App root path: `/openbanking`
- Configured redirect URI: `https://ivarhem.asuscomm.com/openbanking/callback`
- Token URL is the test Open Banking endpoint from `.env.example`/runtime metadata.

This confirms the old route hypothesis: the bridge expects `/openbanking/*` to proxy to local port `8010`, with callback handling at `/openbanking/callback`.

## 2026-05-20 safe public route check

Checked only health endpoints; no banking endpoint calls, token exchange, service restart, or Caddy edits.

- Local health still passes: `GET http://127.0.0.1:8010/healthz` returns `{"status":"ok"}`
- Public route passes: `GET https://ivarhem.asuscomm.com/openbanking/healthz` returns `{"status":"ok"}`

This means the service and Caddy route are already wired for basic reachability. The remaining revival risk is likely OAuth/client/auth parameter handling, not host routing.

## 2026-05-24 safe public route recheck

Checked only health endpoints; no banking endpoint calls, token exchange, service restart, or Caddy edits.

- Public route still passes: `GET https://ivarhem.asuscomm.com/openbanking/healthz` returns `{"status":"ok"}`
- Mac localhost `127.0.0.1:8010` does not listen, which is expected because the deployed bridge is on the Ubuntu service host.

This keeps the next useful step unchanged: fill the authorization URL worksheet before any OAuth/browser/token test.

## 2026-05-26 safe public route recheck

Checked only the public health endpoint; no banking endpoint calls, token
exchange, service restart, or Caddy edits.

- Public route still passes: `GET https://ivarhem.asuscomm.com/openbanking/healthz`
  returns `{"status":"ok"}`

This confirms host routing is still not the blocker. Keep the next step on the
offline authorization URL worksheet/provider-console parameter comparison.

## 2026-05-25 safe repo recheck

Read-only inspection on the Ubuntu service host; no secrets were printed, and no
banking endpoint call, token exchange, service restart, or config/Caddy edit was
made.

- Repo is still `/service/services/openbankingd`.
- Auth-related code references remain limited to config/meta/callback/exchange;
  no authorization URL builder was found in `README.md`, `.env.example`,
  `app/config.py`, or `app/main.py`.
- The repo worktree has local runtime/development changes and untracked
  `.env`, `.venv/`, and `app/__pycache__/`; do not overwrite or clean these
  during finance heartbeat work.

Implication: the next safe progress step is still offline/provider-console
parameter comparison, not local route or service debugging.

## 2026-05-20 safe code inspection

Read only `README.md`, `.env.example`, `app/config.py`, and `app/main.py` on the Ubuntu service host. No secrets were printed, and no runtime state was changed.

- The app exposes `/healthz`, `/meta`, `/callback`, and `/exchange`.
- `/callback` only captures and masks the authorization result parameters: `code`, `scope`, `client_info`, `state`, `error`, and `error_description`.
- `/exchange` posts `code`, `client_id`, `client_secret`, `redirect_uri`, and `grant_type=authorization_code` to the configured token URL.
- There is no route or helper that constructs the upstream Open Banking authorization URL.

Implication: if the prior failure was an auth/redirect parameter mismatch, it was probably in the external/manual authorization URL or client registration settings, not in an auth-start builder inside `openbankingd`.

## Authorization URL paper checklist

Before any browser/OAuth attempt, reconstruct the upstream authorization URL offline and compare each field against the Open Banking app registration. Do not paste secrets into notes.

Known from local config:

- `redirect_uri`: `https://ivarhem.asuscomm.com/openbanking/callback`
- token endpoint configured for test environment: `https://testapi.openbanking.or.kr/oauth/2.0/token`
- app root path: `/openbanking`
- worksheet: `finance/openbankingd_auth_url_worksheet.md`
- provider-console checklist:
  `finance/openbankingd_provider_console_checklist.md`
- official OAuth reference: `https://developers.kftc.or.kr/dev/openapi/open-banking/oauth`

Fields to verify from official docs or the provider console before use:

- authorization endpoint for the same environment as the token URL
- `response_type` expected for authorization-code flow
- public `client_id`
- exact `redirect_uri`, including scheme, host, path, and trailing slash behavior
- requested `scope` values and separator format
- `state` value handling
- any Open Banking specific fields such as user sequence, fintech use number, organization code, or service type

Most likely mismatch classes:

- test authorization endpoint paired with production client registration, or the reverse
- registered callback URI differs from `/openbanking/callback`
- missing or malformed scope/provider-specific parameters
- manual auth URL encodes `redirect_uri` differently from the `redirect_uri`
  parameter later submitted to `/exchange`
- using the 2-legged client credentials flow when the bridge is expecting the 3-legged callback/code flow, or the reverse

## Safe local-only checks

Run these before any real auth/API call:

```bash
# On the host expected to run openbankingd
find /service/services -maxdepth 2 -iname '*openbank*' -o -iname '*banking*'
ss -ltnp | grep ':8010' || true
systemctl --user status openbankingd 2>/dev/null || true
systemctl status openbankingd 2>/dev/null || true
```

If a repo exists, inspect only config schema/docs first, not secrets:

```bash
grep -R "auth\|redirect\|client_id\|scope\|token" -n README* docs .env.example config* 2>/dev/null | head -n 80
```

## Decision needed later

Before calling any token-exchange/banking endpoint or changing Caddy/systemd, ask Bayman for approval and confirm intended environment:

- local Mac vs Ubuntu service host
- sandbox vs production banking API
- whether existing credentials are already configured in a secret store
- whether the next test should be only public route reachability, OAuth callback capture, or full token exchange

## Hypothesis to verify

The prior blocker was likely an auth/redirect parameter mismatch. The route above implies the expected public/local callback path may have been `/openbanking/...` proxied to port `8010`. Since `openbankingd` does not currently build the authorization URL, verify the upstream auth URL/client registration parameters before trying any token exchange.

## Next safe check

When Bayman wants to revive this, the next non-destructive check is to fill the authorization URL paper checklist from official docs/provider-console values, then compare it with the registered callback URI. Do not call `/exchange`, banking endpoints, restart services, or edit Caddy without explicit approval.

## Approval-ready next step

Ask for a narrow console-only session, not a live OAuth test:

```text
openbankingd next step: compare KFTC console values against the offline worksheet only.
No browser OAuth redirect, token exchange, banking API call, service restart, or Caddy edit.
```

During that session, fill only non-secret fields in:

- `finance/openbankingd_auth_url_worksheet.md`
- `finance/openbankingd_provider_console_checklist.md`
- `finance/openbankingd_next_step_decision.md`

Stop as soon as any required value is unknown. The decision after that is
whether Bayman wants a browser-only callback capture test, a token exchange
test, or no further revival work.
