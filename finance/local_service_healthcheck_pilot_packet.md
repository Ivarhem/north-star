# Local Service Healthcheck Pilot Packet

Use this packet to validate the mini-kit before building real collectors or
touching private machines.

## Packet Contents

| Artifact | Use |
|---|---|
| `finance/local_service_healthcheck_quickstart.md` | run the fixture-only demo |
| `finance/reports/local_service_healthcheck_demo.md` | review the fake sample report |
| `finance/local_service_healthcheck_case_study.md` | explain the buyer pain and offer boundary |
| `finance/local_service_healthcheck_validation_script.md` | run a no-send validation conversation |
| `finance/local_service_healthcheck_validation_scorecard.md` | score the response after the conversation |
| `finance/local_service_healthcheck_validation_tracker.md` | track scored demand before building anything real |
| `finance/local_service_healthcheck_validation_targets.md` | choose the first fit and keep the ask small |

## Pilot Flow

1. Show the fake sample report first.
2. Pick one likely-fit persona from the target note.
3. Ask the short validation question from the script.
4. Use the five questions only if the person has real service-operation pain.
5. Score the conversation immediately after it ends.
6. Log the score in the tracker.
7. Do not build real collectors unless at least one response scores 7/10 or
   higher.

Only start this flow after Bayman chooses one person or channel. Do not
cold-send, broadcast, collect private infrastructure details, or turn the first
contact into a product pitch.

## Stop Conditions

- The person only wants a free script.
- They have no recurring operational pain.
- They need managed monitoring or incident response.
- They are uncomfortable with even a read-only local review.
- The next step would require credentials, logs, hostnames, IPs, or private
  screenshots.

## Next Build Only If Validated

If validation is strong, the next build should still be read-only and local:
a fixture-compatible collector interface that can accept sanitized command
outputs without network access or external account connections.
