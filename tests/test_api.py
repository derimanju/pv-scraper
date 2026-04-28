import pytest
import tempfile
from fastapi.testclient import TestClient
from src.models import DataRecord
from src.output.sqlite import SQLiteAdapter
from src.output.api import create_app

@pytest.fixture
def client(tmp_path):
    adapter = SQLiteAdapter(str(tmp_path / "test.db"))
    adapter.setup()
    r = DataRecord(account_id="acc1", data_type="hourly",
                   period="2026-04-28 14:00", kwh=100.0,
                   generation_hours=2.5, validation_status="passed",
                   completeness_score=100.0)
    adapter.save(r)
    app = create_app(adapter)
    return TestClient(app)

def test_get_all_accounts(client):
    res = client.get("/accounts")
    assert res.status_code == 200
    assert "acc1" in res.json()["accounts"]

def test_get_account_data(client):
    res = client.get("/accounts/acc1/data?data_type=hourly")
    assert res.status_code == 200
    data = res.json()
    assert len(data["records"]) == 1
    assert data["records"][0]["kwh"] == 100.0
    assert data["records"][0]["completeness_score"] == 100.0

def test_get_account_data_404(client):
    res = client.get("/accounts/nonexistent/data")
    assert res.status_code == 404

def test_export_csv(client):
    res = client.get("/accounts/acc1/export?data_type=hourly")
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "acc1" in res.text
