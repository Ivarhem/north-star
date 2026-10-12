# Polestar validator sync

Status: complete; validators and finance smoke pass; 3 reviews pass.

Objective: make the canonical Python validator enforce the activated event-chain policy.

Baseline: runtime state and JS validator use no fixed cadence, safe completion chaining, event-only empty slots, and metered unlimited execution/verification; Python still requires the retired hourly contract.

Decision: change validator and negative tests only. Do not mutate policy, Goal, scheduler, or authority.

Acceptance: current state passes both validators; legacy cadence, unsafe trigger/autonomy, timed empty retry, and restored execution caps fail; finance smoke tests and three read-only reviews pass.

Rollback: revert only this validator/test patch; runtime state is untouched.
