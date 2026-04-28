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
