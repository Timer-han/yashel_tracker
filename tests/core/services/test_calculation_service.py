from datetime import date

from app.core.services.calculation_service import CalculationService

PRAYER_KEYS = ['fajr', 'zuhr', 'asr', 'maghrib', 'isha', 'witr']
SAFAR_KEYS = ['zuhr_safar', 'asr_safar', 'isha_safar']


def make_service() -> CalculationService:
    return CalculationService()


def test_male_simple_counts_days_between_maturity_and_start():
    result = make_service().calculate_male_prayers_simple(date(2020, 1, 1), date(2020, 1, 11))
    assert all(result[key] == 10 for key in PRAYER_KEYS)
    assert all(result[key] == 0 for key in SAFAR_KEYS)


def test_male_simple_returns_zero_when_maturity_not_before_start():
    equal = make_service().calculate_male_prayers_simple(date(2020, 1, 1), date(2020, 1, 1))
    after = make_service().calculate_male_prayers_simple(date(2020, 1, 11), date(2020, 1, 1))
    assert all(v == 0 for v in equal.values())
    assert all(v == 0 for v in after.values())


def test_male_with_breaks_adds_break_days_on_top():
    result = make_service().calculate_male_prayers_with_breaks(date(2020, 1, 1), date(2020, 1, 11), break_days=5)
    assert all(result[key] == 15 for key in PRAYER_KEYS)


def test_female_complex_returns_zero_when_maturity_not_before_period_end():
    result = make_service().calculate_female_prayers_complex(
        maturity_date=date(2020, 1, 1),
        prayer_start_date=date(2020, 1, 1),
        regular_cycle=True,
        hayd_data={'use_total': False, 'average_hayd': 5},
    )
    assert all(v == 0 for v in result.values())


def test_female_complex_excludes_average_hayd_days_over_a_year():
    result = make_service().calculate_female_prayers_complex(
        maturity_date=date(2020, 1, 1),
        prayer_start_date=date(2021, 1, 1),
        regular_cycle=True,
        hayd_data={'use_total': False, 'average_hayd': 5},
    )
    # 366 days (2020 is a leap year) minus ~60 days of hayd, plus the 1% safety margin.
    assert all(result[key] == 309 for key in PRAYER_KEYS)
    assert all(result[key] == 0 for key in SAFAR_KEYS)


def test_female_complex_use_total_hayd_days_is_capped_by_remaining_days():
    result = make_service().calculate_female_prayers_complex(
        maturity_date=date(2020, 1, 1),
        prayer_start_date=date(2021, 1, 1),
        regular_cycle=True,
        hayd_data={'use_total': True, 'total_hayd_days': 40},
    )
    assert all(result[key] == 329 for key in PRAYER_KEYS)


def test_female_complex_excludes_nifas_and_pregnancy_from_a_birth():
    result = make_service().calculate_female_prayers_complex(
        maturity_date=date(2020, 1, 1),
        prayer_start_date=date(2021, 1, 1),
        regular_cycle=True,
        hayd_data={'use_total': False, 'average_hayd': 5},
        births_data=[{
            'date': date(2020, 6, 1),
            'conception_date': date(2019, 9, 5),
            'nifas_days': 40,
        }],
    )
    # Pregnancy + nifas around the birth meaningfully reduce the missed-prayer count
    # compared to the no-events case (309 days) above.
    assert all(result[key] == 147 for key in PRAYER_KEYS)
    assert all(result[key] < 309 for key in PRAYER_KEYS)


def test_estimate_maturity_age_female_is_eight_and_a_half_years():
    maturity = make_service().estimate_maturity_age(date(2000, 1, 1), is_female=True)
    assert maturity == date(2008, 7, 1)


def test_estimate_maturity_age_male_is_eleven_and_a_half_years():
    maturity = make_service().estimate_maturity_age(date(2000, 1, 1), is_female=False)
    assert maturity == date(2011, 7, 2)
