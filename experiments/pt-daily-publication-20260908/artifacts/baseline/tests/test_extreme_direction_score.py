from __future__ import annotations

import unittest

from tools.agents.extreme_direction_score_agent import FEATURES, feature_vector, fit_logistic, predict


class ExtremeDirectionScoreTests(unittest.TestCase):
    def row(self, label: int, scale: float) -> dict:
        return {"label": label, "features": {name: scale * (index + 1) for index, name in enumerate(FEATURES)}}

    def test_score_is_bounded_and_orders_separable_synthetic_rows(self) -> None:
        train = [self.row(0, -1 - index / 10) for index in range(12)] + [self.row(1, 1 + index / 10) for index in range(12)]
        model = fit_logistic(train)
        low, _, _ = predict(model, self.row(0, -2)["features"])
        high, _, _ = predict(model, self.row(1, 2)["features"])
        self.assertGreater(high, low)
        self.assertTrue(0 <= low <= 1 and 0 <= high <= 1)

    def test_missing_features_are_imputed_and_coverage_reported(self) -> None:
        train = [self.row(0, -1) for _ in range(8)] + [self.row(1, 1) for _ in range(8)]
        model = fit_logistic(train)
        probability, drivers, coverage = predict(model, feature_vector({}))
        self.assertTrue(0 <= probability <= 1)
        self.assertEqual(coverage, 0)
        self.assertLessEqual(len(drivers), 3)


if __name__ == "__main__":
    unittest.main()
