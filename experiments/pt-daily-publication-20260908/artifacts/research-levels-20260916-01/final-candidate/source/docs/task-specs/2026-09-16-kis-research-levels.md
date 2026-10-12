# CR014 / PT-002·003·007·010

Goal: restore research-only P/S/T for explicit KIS adjusted close policy, from one independently verified response. Preserve original-price hold, unknown corporate-action coverage, original CR010 formula, six-decimal rounding, first binding and all source/selection/order/readonly boundaries.

Implementation: research_price_plan owns a versioned same-response comparison contract and invokes existing kis_prices verification. UI only explains that basis/limitation. No parser, default policy, acquisition job or trading logic change. Exact proposed operator delta: a new top-level version and price_contracts.kis_daily.price_basis=kis_adjusted_close; activate matching readDB policy explicitly.

Acceptance: synthetic KR/US collect→qualification→analysis→store→publish→query→actual renderer; P125/S100/T175; latest20 of100; original/forged/mixed/body/session/rounding/incompatible failures; immutable old plans and replay; same-input decisions unchanged; authenticated GET no writes/calculation. Existing binding/Yahoo tests reused only where relevant. No Chrome or external request.

Rollback: freeze source-only manifest/archive and exact149 forward/reverse roundtrip. Operator owns Ubuntu QA, separate new policy activation, deployment and bounded quote-only observation. Retain old plan versions/generations and DBs; never rewrite history. Local success is not observed numeric production levels or profitability.
