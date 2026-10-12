# Account Personalization and Broker API Plan

Status: long-term plan only. Do not implement account-level trading until the privacy, security, and authority gates below are designed and reviewed.

## Goal
Allow each user to connect their own broker/API credentials, account metadata, and optional execution preferences so paper_trader can become multi-account instead of a single personal project.

## Guardrails before implementation
- Keep current default as paper-only and read-only.
- Store API keys encrypted at rest with per-user ownership and rotation support.
- Separate read-only market/account access from order authority.
- Require explicit per-user opt-in before any live trading capability is enabled.
- Add audit logs for credential changes, read calls, generated recommendations, and any order-intent events.
- Never expose secrets in UI, logs, static artifacts, Telegram messages, or exported JSON.
- Add kill switch per user and global kill switch.
- Treat broker-specific order endpoints as a separate capability from recommendation generation.

## Suggested phases
1. User-scoped broker profile schema: broker name, account alias, masked account id, read-only status, trading disabled by default.
2. Secret storage layer: encrypted credential vault, rotation, revocation, health check, no plaintext artifacts.
3. Read-only personalization: account holdings, cash, open orders, and realized/unrealized PnL as private user context.
4. Recommendation personalization: overlay recommendations with each user’s holdings, concentration, risk budget, and tax/fee context.
5. Paper order simulation per account: per-user paper ledger before any real order support.
6. Live order intent workflow: explicit confirmation, dry-run preview, broker response capture, and rollback/stop procedures. See `live-kis-order-execution-design.md` for the single-account KIS execution design.

## Open questions
- Which brokers beyond KIS should be supported first?
- Should users self-host secrets, or should the service own encrypted storage?
- What approval UX is required before any real order is sent?
- What retention period is acceptable for account snapshots and audit logs?

## Current decision
Do not build this now. Keep it as a roadmap item while improving paper-only explainability, intraday overlays, and UI trust surfaces first.
