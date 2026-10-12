# openbankingd Authorization URL Worksheet

Purpose: prepare the next `openbankingd` revival step without making browser OAuth, token exchange, banking API, service restart, or Caddy changes.

## Fixed local values

These values are known from the deployed local bridge/config inspection.

```text
callback URL: https://ivarhem.asuscomm.com/openbanking/callback
app root path: /openbanking
local service: 127.0.0.1:8010
public health check: https://ivarhem.asuscomm.com/openbanking/healthz
configured token URL: https://testapi.openbanking.or.kr/oauth/2.0/token
```

Official reference to use when filling the blanks:

- KFTC Open Banking OAuth page: `https://developers.kftc.or.kr/dev/openapi/open-banking/oauth`
- Provider-console comparison checklist:
  `finance/openbankingd_provider_console_checklist.md`

## Public-doc check

Checked 2026-05-21 against the public KFTC OAuth page above.

Confirmed from the public page:

- Open Banking follows OAuth 2.0.
- User authentication/account registration uses the Authorization Code Grant
  3-legged flow.
- Some APIs use the Client Credentials Grant 2-legged flow.
- Account registration is performed through the Open Banking registration page;
  the client should not directly collect the user's bank/account details.

Still not confirmed from the public page alone:

- exact test authorization endpoint
- app's registered redirect URI
- app-specific client ID
- exact scope string for the intended first test
- provider-specific extra parameters

Those blanks likely require the KFTC developer console or existing local config,
not a browser OAuth attempt.

Rechecked 2026-05-25 using public KFTC developer pages only. No OAuth attempt,
token exchange, banking endpoint call, service restart, or config change was
made.

Additional public-page clues:

- Balance and transaction-list Open Banking API pages show production API
  resource URLs under `https://openapi.openbanking.or.kr/v2.0/...`.
- Balance and transaction-list pages both describe using an access token
  obtained during inquiry-service account registration.
- Balance and transaction-list pages indicate `[scope = inquiry]`.
- Account-info pages may use different scopes such as `sa`; do not assume the
  Open Banking inquiry scope covers Account Info APIs.

Still not resolved:

- The public crawl did not expose the exact test authorization endpoint.
- The configured token endpoint is still the test token endpoint, so the
  authorization endpoint must be confirmed from the provider console or private
  developer docs before constructing any auth URL.

## Flow Choice

The KFTC OAuth docs distinguish:

- user/account registration flow: OAuth 2.0 Authorization Code Grant, 3-legged
- client-only flow: OAuth 2.0 Client Credentials Grant, 2-legged

`openbankingd` currently has `/callback` and `/exchange`, so this worksheet assumes the 3-legged authorization-code path. If the intended task is a client-only API, stop and make a separate worksheet instead of reusing this one.

## Fill Before Any OAuth Attempt

Do not paste secrets into this file. Use placeholders for anything sensitive.

```text
environment: test / production
authorization endpoint:
token endpoint:
client_id: <public id only, if safe to record>
registered redirect_uri:
response_type:
scope:
state format:
additional required parameters:
```

For the authorization-code flow, the expected `response_type` value is `code`;
still confirm that exact value in the KFTC console/docs before any browser
OAuth attempt.

## Provider Console Copy Template

Use this when comparing the KFTC provider console or private developer docs.
Record only non-secret values and replace private identifiers with
`<configured>`.

```text
environment shown in console:
authorization endpoint host:
registered redirect_uri:
allowed scopes for inquiry:
scope separator / encoding rule:
required non-secret extra parameters:
secret/client-secret present in console? yes / no / unknown
```

If the console only exposes a masked client ID or secret, record `present` or
`configured`; do not copy the value into workspace notes.

## Comparison

```text
Does registered redirect_uri exactly equal callback URL? yes / no / unknown
Does auth endpoint environment match token endpoint environment? yes / no / unknown
Does token-exchange redirect_uri match auth-request redirect_uri byte-for-byte? yes / no / unknown
Are scope separators and encoding confirmed from official docs? yes / no / unknown
Are provider-specific required parameters present? yes / no / unknown
```

## Safe Stop Rule

Stop after filling this worksheet unless Bayman explicitly approves the next step. The next step could be one of:

- browser-only authorization redirect test
- callback capture only
- token exchange via `/exchange`
- service/config/Caddy change

Any token exchange, banking endpoint call, service restart, or Caddy edit needs explicit approval first.
