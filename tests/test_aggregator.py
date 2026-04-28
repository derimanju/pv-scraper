import pytest
from src.models import DataRecord
from src.pipeline.aggregator import aggregate_daily, aggregate_monthly, aggregate_yearly


def _hourly(period: str, kwh: float, hours: float) -> DataRecord:
    return DataRecord(account_id="acc1", data_type="hourly",
                      period=period, kwh=kwh, generation_hours=hours,
                      validation_status="passed", completeness_score=100.0)


def test_aggregate_daily_sums_kwh_and_hours():
    records = [
        _hourly("2026-04-28 00:00", 10.0, 1.0),
        _hourly("2026-04-28 01:00", 20.0, 1.0),
        _hourly("2026-04-28 02:00", 30.0, 1.0),
    ]
    daily = aggregate_daily(records, account_id="acc1", date="2026-04-28")
    assert daily.kwh == 60.0
    assert daily.generation_hours == 3.0
    assert daily.data_type == "daily"
    assert daily.period == "2026-04-28"


def test_aggregate_daily_excludes_failed_records():
    records = [
        _hourly("2026-04-28 00:00", 10.0, 1.0),
        DataRecord(account_id="acc1", data_type="hourly", period="2026-04-28 01:00",
                   kwh=None, generation_hours=None, validation_status="failed"),
    ]
    daily = aggregate_daily(records, account_id="acc1", date="2026-04-28")
    assert daily.kwh == 10.0


def test_aggregate_monthly_sums_daily():
    daily_records = [
        DataRecord(account_id="acc1", data_type="daily", period="2026-04-01",
                   kwh=100.0, generation_hours=5.0, validation_status="passed"),
        DataRecord(account_id="acc1", data_type="daily", period="2026-04-02",
                   kwh=200.0, generation_hours=6.0, validation_status="passed"),
    ]
    monthly = aggregate_monthly(daily_records, account_id="acc1", month="2026-04")
    assert monthly.kwh == 300.0
    assert monthly.period == "2026-04"
    assert monthly.data_type == "monthly"


def test_aggregate_yearly_sums_monthly():
    monthly_records = [
        DataRecord(account_id="acc1", data_type="monthly", period="2026-01",
                   kwh=1000.0, generation_hours=50.0, validation_status="passed"),
        DataRecord(account_id="acc1", data_type="monthly", period="2026-02",
                   kwh=2000.0, generation_hours=60.0, validation_status="passed"),
    ]
    yearly = aggregate_yearly(monthly_records, account_id="acc1", year="2026")
    assert yearly.kwh == 3000.0
    assert yearly.period == "2026"
    assert yearly.data_type == "yearly"


def test_aggregate_daily_preserves_zero_kwh():
    records = [
        _hourly("2026-04-28 00:00", 0.0, 0.0),
        _hourly("2026-04-28 01:00", 0.0, 0.0),
    ]
    daily = aggregate_daily(records, account_id="acc1", date="2026-04-28")
    assert daily.kwh == 0.0
    assert daily.generation_hours == 0.0
