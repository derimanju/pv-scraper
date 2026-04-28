import pytest
from src.models import DataRecord
from src.pipeline.normalizer import normalize, parse_raw_rows

def test_parse_number_with_comma():
    rows = [{"발전량(kWh)": "1,234.56", "발전시간(h)": "2.5", "기타": "값"}]
    record = parse_raw_rows(rows, account_id="acc1", data_type="hourly", period="2026-04-28 14:00")
    assert record.kwh == 1234.56
    assert record.generation_hours == 2.5

def test_parse_zero_kwh():
    rows = [{"발전량(kWh)": "0", "발전시간(h)": "0"}]
    record = parse_raw_rows(rows, account_id="acc1", data_type="hourly", period="2026-04-28 00:00")
    assert record.kwh == 0.0
    assert record.generation_hours == 0.0

def test_parse_empty_string_as_none():
    rows = [{"발전량(kWh)": "", "발전시간(h)": ""}]
    record = parse_raw_rows(rows, account_id="acc1", data_type="hourly", period="2026-04-28 00:00")
    assert record.kwh is None
    assert record.generation_hours is None

def test_extra_columns_stored_in_extra_fields():
    rows = [{"발전량(kWh)": "100", "발전시간(h)": "1.0", "CO2절감(kg)": "50"}]
    record = parse_raw_rows(rows, account_id="acc1", data_type="hourly", period="2026-04-28 01:00")
    assert "CO2절감(kg)" in record.extra_fields
