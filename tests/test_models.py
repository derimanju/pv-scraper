from datetime import datetime
from src.models import DataRecord


def test_datarecord_defaults():
    r = DataRecord(account_id="acc1", data_type="hourly", period="2026-04-28 14:00")
    assert r.kwh is None
    assert r.generation_hours is None
    assert r.extra_fields == {}
    assert r.completeness_score == 0.0
    assert r.validation_status == "pending"
    assert r.version == 1
    assert isinstance(r.collected_at, datetime)


def test_datarecord_with_values():
    r = DataRecord(
        account_id="acc1",
        data_type="daily",
        period="2026-04-28",
        kwh=123.45,
        generation_hours=5.5,
    )
    assert r.kwh == 123.45
    assert r.generation_hours == 5.5
