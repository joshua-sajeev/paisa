import unittest
from datetime import date

from backend_python.services.demo_seed import IST, build_demo_plan


class TestDemoSeed(unittest.TestCase):
    def test_dec_22_cutoff_is_yesterday_and_balances_non_negative(self) -> None:
        today = date(2026, 12, 22)
        plan = build_demo_plan(today=today)
        yesterday = date(2026, 12, 21)

        dates = [t.occurred_at.astimezone(IST).date() for t in plan.transactions]
        self.assertTrue(all(d <= yesterday for d in dates))
        self.assertTrue(any(d.month == 10 for d in dates))
        self.assertTrue(any(d.month == 11 for d in dates))
        self.assertTrue(any(d.month == 12 for d in dates))
        self.assertTrue(all(j.rollover for j in plan.jars))
        self.assertTrue(all(b >= 0 for b in plan.account_balances.values()))
        self.assertTrue(all(b >= 0 for b in plan.jar_balances.values()))
        by_name = {a.name: plan.account_balances[a.id] for a in plan.accounts}
        self.assertGreater(by_name["SBI"], 0)
        self.assertGreater(by_name["Federal Bank"], 0)

    def test_jan_1_has_nov_dec_and_no_jan_txns_since_cutoff_is_dec_31(self) -> None:
        today = date(2027, 1, 1)
        plan = build_demo_plan(today=today)
        dates = [t.occurred_at.astimezone(IST).date() for t in plan.transactions]
        self.assertTrue(all(d <= date(2026, 12, 31) for d in dates))
        self.assertTrue(any(d.month == 11 for d in dates))
        self.assertTrue(any(d.month == 12 for d in dates))
        self.assertFalse(any(d.month == 1 and d.year == 2027 for d in dates))

    def test_multiple_intraday_txns_in_current_month(self) -> None:
        today = date(2026, 12, 22)
        plan = build_demo_plan(today=today)
        dec_txns = [t for t in plan.transactions if t.occurred_at.astimezone(IST).month == 12]
        by_day: dict[date, list[int]] = {}
        for t in dec_txns:
            d = t.occurred_at.astimezone(IST).date()
            by_day.setdefault(d, []).append(t.occurred_at.astimezone(IST).hour)
        self.assertTrue(any(len(hours) > 1 and len(set(hours)) > 1 for hours in by_day.values()))


if __name__ == "__main__":
    unittest.main()
