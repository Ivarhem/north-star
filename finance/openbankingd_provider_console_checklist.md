# openbankingd Provider Console Checklist

Start with `finance/openbankingd_next_step_decision.md`, then use this beside
`finance/openbankingd_auth_url_worksheet.md` when the KFTC developer console or
private app registration is available. Do not paste secrets into this file.

## Goal

Confirm whether the previous `openbankingd` blocker is an OAuth parameter
mismatch before any browser OAuth attempt, token exchange, banking API call,
service restart, or Caddy edit.

## Safe Values To Compare

| Field | Expected from local bridge | Console value | Match |
|---|---|---|---|
| Environment | test, because token URL is test | | unknown |
| Redirect URI | `https://ivarhem.asuscomm.com/openbanking/callback` | | unknown |
| App root path | `/openbanking` | | n/a |
| Token endpoint | `https://testapi.openbanking.or.kr/oauth/2.0/token` | | unknown |
| Authorization endpoint | must match token environment | | unknown |
| Response type | `code` for authorization-code flow | | unknown |
| Scope for first inquiry test | likely inquiry, confirm in console/docs | | unknown |

## Do Not Record

- client secret
- access token or refresh token
- real authorization code
- bank account identifiers
- user sequence number or fintech use number if tied to a real user
- screenshots containing private app/account data

## Mismatch Classes To Check First

1. Test token endpoint paired with production authorization endpoint.
2. Console callback URI differs by path, scheme, host, or trailing slash.
3. Scope string or separator differs from the intended inquiry API.
4. Authorization-request `redirect_uri` differs from the `redirect_uri`
   parameter later submitted to `/exchange`.
5. The intended API actually needs client-credentials flow, not the existing
   `/callback` and `/exchange` authorization-code flow.

## Stop Rule

If any required console value is unknown, stop with the worksheet still marked
`unknown`. Do not infer missing OAuth values from memory or from production API
resource URLs.
