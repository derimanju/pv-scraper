import pytest
from src.models import DataRecord
from src.pipeline.validator import validate


def _make_record(**kwargs):
    defaults = dict(account_id="acc1", data_type="hourly", period="2026-04-28 14:00")
    defaults.update(kwargs)
    return DataRecord(**defaults)


def test_passed_when_all_fields_present():
    r = _make_record(kwh=100.0, generation_hours=2.5)
    result = validate(r)
    assert result.validation_status == "passed"
    assert result.completeness_score == 100.0


def test_hourly_passed_with_kwh_only():
    # hourly 페이지는 generation_hours 컬럼이 없으므로 kwh만 있어도 passed
    r = _make_record(data_type="hourly", kwh=50.0, generation_hours=None)
    result = validate(r)
    assert result.validation_status == "passed"
    assert result.completeness_score == 100.0


def test_partial_when_kwh_missing():
    # daily/monthly/yearly에서는 kwh+generation_hours 모두 필수
    r = _make_record(data_type="daily", period="2026-04-28", kwh=None, generation_hours=2.5)
    result = validate(r)
    assert result.validation_status == "partial"
    assert result.completeness_score == 50.0


def test_failed_when_all_missing():
    r = _make_record(data_type="daily", period="2026-04-28", kwh=None, generation_hours=None)
    result = validate(r)
    assert result.validation_status == "failed"
    assert result.completeness_score == 0.0


def test_failed_when_kwh_negative():
    r = _make_record(kwh=-1.0, generation_hours=2.5)
    result = validate(r)
    assert result.validation_status == "failed"


def test_failed_when_generation_hours_exceeds_24():
    r = _make_record(kwh=100.0, generation_hours=25.0)
    result = validate(r)
    assert result.validation_status == "failed"
