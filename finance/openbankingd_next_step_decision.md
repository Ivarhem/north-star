# openbankingd Next Step Decision

Purpose: make the next `openbankingd` revival choice explicit without touching
browser OAuth, token exchange, banking APIs, service restarts, or Caddy.

## Current state

- service health is already confirmed through `/openbanking/healthz`
- routing is not the active blocker
- likely blocker remains OAuth/client/redirect parameter alignment
- the offline worksheet and provider-console checklist already exist

## Choose exactly one next step

```text
1. console-only comparison
2. browser-only callback capture
3. token exchange test
4. stop revival for now
```

## What each choice means

`console-only comparison`

- fill only non-secret values in:
  - `finance/openbankingd_auth_url_worksheet.md`
  - `finance/openbankingd_provider_console_checklist.md`
- do not open a live OAuth redirect
- do not call `/exchange`

`browser-only callback capture`

- allowed only after the worksheet comparison is complete
- open the auth URL and confirm what lands on `/openbanking/callback`
- do not exchange the returned code for a token

`token exchange test`

- allowed only after callback capture looks correct
- submit the captured authorization code to `/exchange`
- stop after confirming success or the exact failure class

`stop revival for now`

- leave the bridge as-is
- focus on BankSalad visibility or other finance work instead

## Default recommendation

If Bayman wants to resume this later, start with `console-only comparison`.
It is the smallest step that can still eliminate the most likely mismatch class.
