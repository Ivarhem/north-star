# Scheduled channel migration

Status: In progress

Current checkpoint: legacy daily disabled/unloaded on 2026-08-15; legacy weekly retained pending app evidence.

## Objective
Make Codex desktop Scheduled the primary North Star channel without losing a working weekly path.

## Baseline
- Legacy daily: loaded, prior failure.
- Legacy weekly: loaded, healthy.
- App daily: ACTIVE, local, daily 09:20.
- App weekly: ACTIVE, local, Monday 09:00.
- App prompts read local status/instructions and prohibit external sends.

## Decision and gates
1. Disable and boot out only legacy daily.
2. Observe one real app-daily run and evidence that status/instruction files were used.
3. Observe or manually validate one app-weekly run, then separately disable legacy weekly.
4. Keep general Telegram bridge, plists, and logs intact through at least one successful weekly cycle plus 7 days.

## Acceptance
- App daily and weekly remain ACTIVE.
- Legacy daily is disabled and unloaded; weekly and general bridge remain loaded.
- No Telegram delivery originates from app tasks.

## Rollback
`launchctl enable gui/501/ai.codex.north-star-daily` then `launchctl bootstrap gui/501 /Users/ivarhem/Library/LaunchAgents/ai.codex.north-star-daily.plist`.

## Review decision
Three read-only reviewers conditionally approved staged migration and rejected simultaneous removal before outcome evidence.

## Next evidence
- App daily: first scheduled result after 2026-08-16 09:20 KST.
- App weekly: first scheduled result after 2026-08-17 09:00 KST.
- Earliest retirement review: 2026-08-24, if both results succeed and no channel gap is observed.
