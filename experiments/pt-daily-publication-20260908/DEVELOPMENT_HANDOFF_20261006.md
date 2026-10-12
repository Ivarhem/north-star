# Paper-Trader development handoff — 2026-10-06

The user approved this arrangement with “추천안 진행해 줘”. Goal and scope decisions are coordinated in parent thread `01a11186-d1cd-74b4-88da-aa5f4893a02b`. Future authorized source edits have one location: the Ubuntu development checkout below. This is a development handoff; it grants no deployment, service restart, broker access or live trading authority.

## Locations and responsibility

- SSH: `ivarhem@ivarhem.asuscomm.com`, port `2222`, existing authentication and strict host-key checking.
- Development workspace: `/home/ivarhem/paper-trader-development`.
- Standalone Git repository: `/home/ivarhem/paper-trader-development/paper-trader`.
- Branch: `handoff/ubuntu-20261006`.
- Initial source-preservation commit: `905fe6fa3adfc99a715c3b0d90e40cb3fb0cec75`.
- Dedicated environment: `/home/ivarhem/paper-trader-development/.venv` (Python 3.12).
- Runtime remains `/service/services/paper_trader_releases/terminal-20261006-investment-loop-02`; never use it as the development checkout.
- Mac archive/reference checkout: `/Users/ivarhem/projects/north-star/experiments/pt-daily-publication-20260908/paper-trader`. It must not receive parallel product edits while Ubuntu is the development location.

This record defines the development location and one-writer rule. No message was sent to the old Mac session, no session was interrupted, and no filesystem lock or scheduler was installed. Before any later writer starts, inspect current task state and Git changes. If another writer is active, stop the conflicting write and report it. The historical completed North Star execution-owner record remains historical; this handoff does not re-enable its old tasks or change its budgets.

## Reproducible verification

Run from the new workspace:

```sh
/home/ivarhem/paper-trader-development/.venv/bin/python -B /home/ivarhem/paper-trader-development/handoff/verify.py
```

The verifier runs all `tests_terminal.test_*` modules, checks source hashes before/after and runs `pip check`. It supplies no production database, runtime configuration or credentials. Results are stored in `handoff/ubuntu-verification.json` and `handoff/unittest.*.log`. The first two failed attempts are retained in `handoff/attempt-1/` and `handoff/attempt-2/`: missing `httpx`, then missing adjacent fixed public test evidence.

Sixteen existing public security-master/oracle/format-definition files required by two tests are preserved under `artifacts/universe-restoration-20260915-01/evidence/`. Their hashes are in `handoff/official-test-fixtures-v2-manifest.json`; their archive hash is `021cd457910a118a3750f87ea344ddba53f045715b38b4c13e865ef9d99ac2e6`. Keep these fixtures beside the repository, or use the existing explicit fixture-path overrides. They are historical offline fixtures, not current market inputs or account records.

Install development dependencies only into the dedicated environment using `paper-trader/requirements-dev.txt`. The original requirements omitted `httpx`; the new file pins `httpx==0.28.1`, matching the previously verified Mac test environment. `handoff/requirements-verified.lock` records every installed package after the test run. Production's Python environment and its different Pydantic version are not modified or used by the tests. The new environment still depends on the host's `/usr/bin/python3.12`; it is not a container image.

Use `handoff/ubuntu-verification.json` as the actual result, not this prose. Test success is implementation evidence, not investment performance or proof of later scheduled operation.

## Preserved baseline and recovery

Mac baseline: `/Users/ivarhem/Documents/Codex/2026-10-06/task/handoff-20261006/`.

The archive `baseline.tar.gz` contains 178 current source/document files plus nine campaign/verification files. SHA-256: `664ce7ba2713fd5a855feb2d9775ae3bca81bd838e91871a7d7f2ffcefa55189`. The manifest includes the old Git HEAD, dirty-file inventory and per-file hashes. The original Mac Git repository remains intact; Git internals, ignored files, credentials and operational databases were not copied.

Ubuntu also retains the archive and manifest under `handoff/`. The runtime has not been redeployed or restarted. Development rollback therefore needs no production change: preserve any new Ubuntu work, then explicitly choose the retained Mac checkout or the Ubuntu baseline commit as the writer's source. Do not force-reset a dirty checkout. Restore only handoff documentation from the Mac `mac-before/` copies after checking for subsequent edits; remove newly added handoff documents only if they have no later changes. Never overwrite newer mission receipts with an older state snapshot.

Future release deployment, production verification and any source ownership change require their own explicit scope. Current approval ends with development preparation, tests and coordination records.
