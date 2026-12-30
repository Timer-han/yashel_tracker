"""B05. Examples use offsets from a fixed day so interval lengths are visible."""

from datetime import date, timedelta

import pytest

from app.core.services.prayer_calculation import (
    REGULAR, CalculationError, calculate_by_dates, from_missed_days,
)


def day(offset):
    return date(2015, 1, 1) + timedelta(days=offset)


def event(start, end, nifas, **changes):
    return dict(conception_date=day(start), date=day(end), nifas_days=nifas, **changes)


def calculate(days, *, hayd=None, regular=True, **kwargs):
    if hayd is None:
        hayd = {"average_hayd": 5, "cycle_length": 28}
    return calculate_by_dates(day(0), day(days), regular, hayd, **kwargs)


def known(n):
    return {"use_total": True, "total_hayd_days": n}


@pytest.mark.parametrize("days,extra", [(0, 0), (1, 0), (99, 0), (100, 1), (199, 1), (200, 2), (365, 3)])
def test_explicit_zero_and_mandatory_reserve_only_on_date_based_totals(days, extra):
    result = calculate(days, hayd=known(0))
    assert not result.estimated and result.hayd_days == 0
    assert result.reserve == dict.fromkeys(REGULAR, extra)
    for key in REGULAR:
        assert result.counts[key] == days + extra
        assert from_missed_days(days)[key] == days
    assert result.counts["zuhr_safar"] == 0


def test_dates_keep_pregnancy_and_only_subtract_nifas_and_recorded_hayd_once():
    result = calculate_by_dates(
        date(2015, 1, 1), date(2025, 1, 1), False, known(520),
        births_data=[{"conception_date": date(2020, 1, 1), "date": date(2020, 10, 7), "nifas_days": 40}],
    )
    assert (result.period_days, result.eligible_days, result.nifas_days) == (3653, 3333, 40)
    assert (result.counts["fajr"], result.reserve["fajr"]) == (3123, 30)


def test_on_time_is_subtracted_per_type_before_the_reserve():
    result = calculate(205, hayd=known(5), on_time={"fajr": 101, "zuhr": 100, "witr": 200})
    assert [result.counts[k] for k in REGULAR] == [99, 101, 202, 202, 202, 0]
    assert [result.reserve[k] for k in REGULAR] == [0, 1, 2, 2, 2, 0]


@pytest.mark.parametrize("kind", ["births_data", "miscarriages_data"])
@pytest.mark.parametrize("after,hayd,total", [(3, 80, 767), (10, 150, 696)])
def test_changed_cycle_only_applies_after_event(kind, after, hayd, total):
    result = calculate(880, **{kind: [event(280, 560, 40, hayd_after=after)]})
    assert result.eligible_days == 560
    assert result.hayd_days == hayd
    assert result.counts["fajr"] == total


def test_two_kinds_in_date_order_and_changed_length_inherited_until_next_change():
    first = event(28, 228, 10, cycle_length_after=30, hayd_after=7)
    last = event(268, 548, 40, hayd_after=3)
    result = calculate(618, births_data=[last], miscarriages_data=[first])
    assert result == calculate(618, births_data=[last, first, first])
    assert result.hayd_days == 5 + 7 + 3
    assert result.eligible_days == 88
    assert result.nifas_days == 50


@pytest.mark.parametrize("offset,eligible", [(-35, 0), (0, 0), (28, 28), (80, 56)])
def test_menopause_ends_only_the_estimate(offset, eligible):
    result = calculate(56, menopause_date=day(offset))
    assert result.eligible_days == eligible
    assert result.counts["asr"] == 56 - eligible * 5 // 28


def test_clips_preperiod_nifas_and_late_pregnancy_to_the_selected_period():
    early = event(-290, -10, 40, hayd_after=6)
    late = event(58, 338, 40)
    result = calculate(100, births_data=[early, early, late])
    assert (result.eligible_days, result.nifas_days, result.hayd_days) == (28, 30, 6)
    assert result.counts["asr"] == 64


def test_nifas_ends_outside_period():
    result = calculate(301, births_data=[event(0, 280, 40)])
    assert (result.nifas_days, result.hayd_days, result.counts["isha"]) == (21, 0, 282)


def test_cycle_pause_does_not_reduce_debt_and_hayd_rounds_down_only_once():
    # 3 days before plus 3 after. Each contributes 15/28 day, together one whole day.
    result = calculate(356, births_data=[event(3, 283, 40, cycle_resume_date=day(353))])
    assert (result.eligible_days, result.hayd_days, result.counts["isha"]) == (6, 1, 318)


def test_irregular_uses_sums_over_same_cycles_and_exact_decimal_arithmetic():
    result = calculate(590, regular=False, hayd={"sample": {"cycles": 4, "hayd_days": 22, "days": 118}})
    assert result.hayd_days == 110
    assert result == calculate(590, regular=False, hayd={"average_hayd": 5.5, "cycle_length": 29.5})
    assert not result.used_default_cycle
    default = calculate(365, regular=False, hayd={"average_hayd": 5.5})
    assert default.used_default_cycle and default.hayd_days == 66


@pytest.mark.parametrize("options,code", [
    ({"hayd": known(70), "births_data": [event(0, 75, 0)]}, "hayd_total"),
    ({"hayd": {"use_total": True}}, "hayd_total"),
    ({"hayd": {"average_hayd": 0}}, "cycle"),
    ({"hayd": {"average_hayd": 6, "cycle_length": 20}}, "cycle"),
    ({"hayd": {"sample": {"cycles": 0, "hayd_days": 4, "days": 28}}, "regular": False}, "cycle"),
    ({"hayd": {"sample": {"cycles": 1, "hayd_days": 4, "days": 28}}}, "cycle"),
    ({"births_data": [event(0, 20, 41)]}, "nifas"),
    ({"births_data": [event(20, 20, 10)]}, "event_dates"),
    ({"births_data": [event(0, 20, 10, cycle_resume_date=day(29))]}, "resume"),
    ({"births_data": [event(0, 20, 30), event(0, 20, 20)]}, "overlap"),
    ({"births_data": [event(0, 20, 30), event(40, 60, 20)]}, "overlap"),
    ({"on_time": {"asr_safar": 1}}, "on_time"),
    ({"on_time": {"fajr": 84}}, "on_time"),
])
def test_conflicting_input_is_rejected_instead_of_changing_the_numbers(options, code):
    with pytest.raises(CalculationError, match=code):
        calculate(100, **options)


def test_overlapping_pregnancies_even_without_nifas_need_clarification():
    with pytest.raises(CalculationError, match="overlap"):
        calculate(100, births_data=[event(0, 40, 0), event(35, 75, 0)])


def test_long_pause_crossing_another_event_does_not_double_subtract_days():
    events = [event(28, 308, 30, cycle_resume_date=day(700)), event(400, 680, 40, hayd_after=3)]
    result = calculate(748, births_data=events)
    assert (result.eligible_days, result.nifas_days, result.hayd_days) == (56, 70, 8)


def test_menopause_during_pregnancy_clips_estimate_and_keeps_nifas_inside_period():
    result = calculate(365, births_data=[event(56, 336, 40)], menopause_date=day(100))
    assert (result.eligible_days, result.nifas_days, result.hayd_days) == (56, 29, 10)
    assert result.counts["asr"] == 329


def test_cycle_changes_follow_resume_dates_even_when_pauses_overlap():
    # The first event's parameters take effect last. Only days 700..727 remain.
    early = event(0, 280, 40, cycle_resume_date=day(700), hayd_after=3)
    late = event(360, 640, 40, cycle_resume_date=day(690), hayd_after=10)
    result = calculate(728, births_data=[early], miscarriages_data=[late])
    assert (result.eligible_days, result.hayd_days, result.counts["fajr"]) == (28, 3, 651)
    assert result == calculate(728, births_data=[late, early])


def test_known_hayd_ignores_cycle_fields_without_changing_original_events():
    birth = event(0, 280, 40, cycle_resume_date=day(365), hayd_after=9)
    result = calculate(365, hayd=known(7), births_data=[birth])
    assert (result.eligible_days, result.hayd_days, result.counts["asr"]) == (45, 7, 321)
    assert birth["cycle_resume_date"] == day(365)


def test_identical_event_of_a_different_kind_is_a_conflict():
    birth = event(0, 40, 10)
    assert calculate(90, births_data=[birth, birth]).nifas_days == 10
    with pytest.raises(CalculationError, match="overlap"):
        calculate(90, births_data=[birth], miscarriages_data=[birth])


@pytest.mark.parametrize("record,code", [
    (event(100, 120, 10), "conception_range"),
    (event(101, 140, 10), "conception_range"),
    (event(15, 50, 20, cycle_resume_date=day(101)), "resume"),
])
def test_event_input_respects_end_of_period(record, code):
    with pytest.raises(CalculationError, match=code):
        calculate(100, births_data=[record])


def test_return_on_last_boundary_skips_new_average():
    birth = event(0, 40, 10, cycle_resume_date=day(100), hayd_after=30)
    assert calculate(100, births_data=[birth]).eligible_days == 0
