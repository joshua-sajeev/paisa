from datetime import date

from backend.services.demo_seed import IST, build_demo_plan


def test_dec_22_cutoff_is_yesterday_and_balances_non_negative() -> None:
    today = date(2026, 12, 22)
    plan = build_demo_plan(today=today)
    yesterday = date(2026, 12, 21)

    dates = [t.occurred_at.astimezone(IST).date() for t in plan.transactions]
    assert all(d <= yesterday for d in dates)
    assert any(d.month == 10 for d in dates)
    assert any(d.month == 11 for d in dates)
    assert any(d.month == 12 for d in dates)
    assert all(
        (not j.rollover if j.name == "Leisure" else j.rollover) for j in plan.jars
    )
    assert all(b >= 0 for b in plan.account_balances.values())
    assert all(b >= 0 for b in plan.jar_balances.values())
    by_name = {a.name: plan.account_balances[a.id] for a in plan.accounts}
    assert by_name["SBI"] > 0
    assert by_name["FBI"] > 0


def test_jan_1_has_nov_dec_and_no_jan_txns_since_cutoff_is_dec_31() -> None:
    today = date(2027, 1, 1)
    plan = build_demo_plan(today=today)
    dates = [t.occurred_at.astimezone(IST).date() for t in plan.transactions]
    assert all(d <= date(2026, 12, 31) for d in dates)
    assert any(d.month == 11 for d in dates)
    assert any(d.month == 12 for d in dates)
    assert not any(d.month == 1 and d.year == 2027 for d in dates)


def test_multiple_intraday_txns_in_current_month() -> None:
    today = date(2026, 12, 22)
    plan = build_demo_plan(today=today)
    dec_txns = [
        t for t in plan.transactions if t.occurred_at.astimezone(IST).month == 12
    ]
    by_day: dict[date, list[int]] = {}
    for t in dec_txns:
        d = t.occurred_at.astimezone(IST).date()
        by_day.setdefault(d, []).append(t.occurred_at.astimezone(IST).hour)
    assert any(len(hours) > 1 and len(set(hours)) > 1 for hours in by_day.values())
