import unittest
from datetime import date, timedelta

from deal_scorer import Label, PricePoint, score
from deal_scorer.data import SCENARIOS, synthetic_history

START = date(2025, 1, 1)


def daily(*stretches):
    """Build daily history from (days, price) or (days, price, was_price)."""
    points = []
    for days, price, *was in stretches:
        for _ in range(days):
            day = START + timedelta(days=len(points))
            points.append(PricePoint(day, price, was[0] if was else None))
    return points


class ScoreTest(unittest.TestCase):
    def assertLabel(self, history, label, **kwargs):
        result = score(history, **kwargs)
        self.assertEqual(result.label, label, result.reason)
        return result

    def test_synthetic_scenarios_get_their_label_for_many_seeds(self):
        for seed in range(200):
            for name, points in synthetic_history(seed).items():
                with self.subTest(seed=seed, scenario=name):
                    self.assertLabel(points, SCENARIOS[name])

    def test_rare_drop_is_meaningful_without_a_was_price(self):
        result = self.assertLabel(daily((100, 100), (5, 70)), Label.MEANINGFUL)
        self.assertEqual(result.usual_price, 100)
        self.assertAlmostEqual(result.real_discount, 0.30)
        self.assertIsNone(result.claimed_discount)
        self.assertEqual(result.share_at_or_below, 0)

    def test_price_raised_just_before_the_sale_is_inflated(self):
        history = daily((90, 100), (14, 140), (3, 98, 140))
        result = self.assertLabel(history, Label.INFLATED)
        self.assertAlmostEqual(result.claimed_discount, 0.30)
        self.assertAlmostEqual(result.real_discount, 0.02)

    def test_slightly_overstated_was_price_can_still_be_meaningful(self):
        self.assertLabel(daily((100, 100), (5, 70, 110)), Label.MEANINGFUL)

    def test_price_increase_is_no_deal(self):
        self.assertLabel(daily((100, 100), (5, 130)), Label.NO_DEAL)

    def test_small_drop_is_no_deal(self):
        self.assertLabel(daily((100, 100), (5, 93)), Label.NO_DEAL)

    def test_long_lasting_drop_becomes_the_usual_price(self):
        drop = daily((100, 100), (30, 70))
        self.assertLabel(drop, Label.MEANINGFUL)
        self.assertLabel(daily((100, 100), (60, 70)), Label.NO_DEAL)

    def test_time_counts_rather_than_number_of_rows(self):
        # Ten rows at 60 cover ten days; three rows at 100 cover 42 known days.
        days = [(0, 100), (30, 100), (60, 100)] + [(80 + i, 60) for i in range(10)]
        points = [PricePoint(START + timedelta(days=d), p) for d, p in days]
        points.append(PricePoint(START + timedelta(days=90), 80))
        self.assertEqual(score(points).usual_price, 100)

    def test_as_of_ignores_later_prices(self):
        history = daily((100, 100), (5, 70), (20, 100))
        self.assertLabel(history, Label.MEANINGFUL, as_of=START + timedelta(days=102))
        self.assertLabel(history, Label.NO_DEAL)

    def test_too_little_or_stale_history_is_not_judged(self):
        self.assertLabel(daily((29, 100), (3, 70)), Label.INSUFFICIENT)
        self.assertLabel(daily((30, 100), (3, 70)), Label.MEANINGFUL)
        self.assertLabel(daily((1, 100)), Label.INSUFFICIENT)
        history = daily((100, 100))
        self.assertLabel(history, Label.INSUFFICIENT, as_of=date(2026, 1, 1))
        self.assertLabel(history, Label.INSUFFICIENT, as_of=date(2024, 1, 1))

    def test_long_gaps_are_not_treated_as_known_prices(self):
        points = [PricePoint(START, 100), PricePoint(START + timedelta(days=89), 70)]
        self.assertLabel(points, Label.INSUFFICIENT)

    def test_empty_history_is_an_error(self):
        with self.assertRaises(ValueError):
            score([])


if __name__ == "__main__":
    unittest.main()
