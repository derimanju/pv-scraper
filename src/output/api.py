import csv
import io
import os
import sqlite3
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from src.output.sqlite import SQLiteAdapter


def create_app_from_config() -> FastAPI:
    """uvicorn --factory 용 래퍼: config.yaml의 DB 경로에서 adapter 생성."""
    import yaml
    with open("config/config.yaml") as f:
        cfg = yaml.safe_load(f)
    path = cfg["output"]["path"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    adapter = SQLiteAdapter(path)
    adapter.setup()
    return create_app(adapter)


def create_app(adapter: SQLiteAdapter) -> FastAPI:
    app = FastAPI(title="Hyosung PV Data API")

    @app.get("/accounts")
    def list_accounts():
        with sqlite3.connect(adapter.path) as conn:
            rows = conn.execute(
                "SELECT DISTINCT account_id FROM generation_data"
            ).fetchall()
        return {"accounts": [r[0] for r in rows]}

    @app.get("/accounts/{account_id}/data")
    def get_data(account_id: str, data_type: str | None = None,
                 period: str | None = None):
        records = adapter.query(account_id, data_type, period)
        if not records:
            raise HTTPException(status_code=404, detail="No data found")
        return {
            "account_id": account_id,
            "records": [
                {
                    "data_type": r.data_type,
                    "period": r.period,
                    "kwh": r.kwh,
                    "generation_hours": r.generation_hours,
                    "completeness_score": r.completeness_score,
                    "validation_status": r.validation_status,
                    "extra_fields": r.extra_fields,
                    "version": r.version,
                    "collected_at": r.collected_at.isoformat(),
                }
                for r in records
            ],
        }

    @app.get("/accounts/{account_id}/export")
    def export_csv(account_id: str, data_type: str | None = None):
        records = adapter.query(account_id, data_type)
        if not records:
            raise HTTPException(status_code=404, detail="No data found")

        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            "account_id", "data_type", "period", "kwh",
            "generation_hours", "completeness_score",
            "validation_status", "collected_at", "version",
        ])
        writer.writeheader()
        for r in records:
            writer.writerow({
                "account_id": r.account_id,
                "data_type": r.data_type,
                "period": r.period,
                "kwh": r.kwh,
                "generation_hours": r.generation_hours,
                "completeness_score": r.completeness_score,
                "validation_status": r.validation_status,
                "collected_at": r.collected_at.isoformat(),
                "version": r.version,
            })

        output.seek(0)
        filename = f"{account_id}_{data_type or 'all'}.csv"
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    return app
