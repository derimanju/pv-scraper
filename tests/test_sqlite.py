import pytest
import tempfile
import os
from src.models import DataRecord
from src.output.sqlite import SQLiteAdapter

@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test.db")

def test_save_and_retrieve(db_path):
    adapter = SQLiteAdapter(db_path)
    adapter.setup()
    r = DataRecord(account_id="acc1", data_type="hourly",
                   period="2026-04-28 14:00", kwh=100.0,
                   generation_hours=2.5, validation_status="passed",
                   completeness_score=100.0)
    adapter.save(r)
    results = adapter.query(account_id="acc1", data_type="hourly")
    assert len(results) == 1
    assert results[0].kwh == 100.0
    assert results[0].generation_hours == 2.5

def test_upsert_increments_version(db_path):
    adapter = SQLiteAdapter(db_path)
    adapter.setup()
    r = DataRecord(account_id="acc1", data_type="hourly",
                   period="2026-04-28 14:00", kwh=100.0,
                   generation_hours=2.5, validation_status="passed",
                   completeness_score=100.0)
    adapter.save(r)
    r2 = DataRecord(account_id="acc1", data_type="hourly",
                    period="2026-04-28 14:00", kwh=110.0,
                    generation_hours=2.5, validation_status="passed",
                    completeness_score=100.0)
    adapter.save(r2)
    results = adapter.query(account_id="acc1", data_type="hourly",
                            period="2026-04-28 14:00")
    assert len(results) == 2
    assert results[1].version == 2


def test_replace_removes_old_rows(db_path):
    adapter = SQLiteAdapter(db_path)
    adapter.setup()
    r = DataRecord(account_id="acc1", data_type="daily",
                   period="2026-04-28", kwh=300.0,
                   generation_hours=5.0, validation_status="passed",
                   completeness_score=100.0)
    adapter.save(r)
    adapter.save(r)  # version 2

    updated = DataRecord(account_id="acc1", data_type="daily",
                         period="2026-04-28", kwh=500.0,
                         generation_hours=8.0, validation_status="passed",
                         completeness_score=100.0)
    adapter.replace(updated)

    results = adapter.query(account_id="acc1", data_type="daily",
                            period="2026-04-28")
    assert len(results) == 1
    assert results[0].kwh == 500.0
    assert results[0].version == 1


def test_replace_does_not_affect_other_periods(db_path):
    adapter = SQLiteAdapter(db_path)
    adapter.setup()
    r1 = DataRecord(account_id="acc1", data_type="daily",
                    period="2026-04-27", kwh=200.0,
                    generation_hours=4.0, validation_status="passed",
                    completeness_score=100.0)
    r2 = DataRecord(account_id="acc1", data_type="daily",
                    period="2026-04-28", kwh=300.0,
                    generation_hours=5.0, validation_status="passed",
                    completeness_score=100.0)
    adapter.save(r1)
    adapter.save(r2)

    replacement = DataRecord(account_id="acc1", data_type="daily",
                             period="2026-04-28", kwh=400.0,
                             generation_hours=6.0, validation_status="passed",
                             completeness_score=100.0)
    adapter.replace(replacement)

    all_daily = adapter.query(account_id="acc1", data_type="daily")
    assert len(all_daily) == 2
    periods = {r.period: r.kwh for r in all_daily}
    assert periods["2026-04-27"] == 200.0
    assert periods["2026-04-28"] == 400.0
