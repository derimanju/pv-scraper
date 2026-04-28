from src.models import DataRecord
from datetime import datetime


def _sum_records(records: list[DataRecord], account_id: str,
                 data_type: str, period: str) -> DataRecord:
    valid = [r for r in records if r.validation_status != "failed"]

    kwh_values = [r.kwh for r in valid if r.kwh is not None]
    hours_values = [r.generation_hours for r in valid if r.generation_hours is not None]

    total_kwh = sum(kwh_values) if kwh_values else None
    total_hours = sum(hours_values) if hours_values else None
    score = (len(valid) / len(records) * 100.0) if records else 0.0

    return DataRecord(
        account_id=account_id,
        data_type=data_type,
        period=period,
        kwh=total_kwh,
        generation_hours=total_hours,
        completeness_score=score,
        validation_status="passed" if score == 100.0 else ("partial" if score > 0 else "failed"),
    )


def aggregate_daily(hourly_records: list[DataRecord], account_id: str, date: str) -> DataRecord:
    return _sum_records(hourly_records, account_id, "daily", date)


def aggregate_monthly(daily_records: list[DataRecord], account_id: str, month: str) -> DataRecord:
    return _sum_records(daily_records, account_id, "monthly", month)


def aggregate_yearly(monthly_records: list[DataRecord], account_id: str, year: str) -> DataRecord:
    return _sum_records(monthly_records, account_id, "yearly", year)
