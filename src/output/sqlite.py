import sqlite3
import json
from datetime import datetime
from src.models import DataRecord
from src.output.base import OutputAdapter

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS generation_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL,
    data_type TEXT NOT NULL,
    period TEXT NOT NULL,
    kwh REAL,
    generation_hours REAL,
    extra_fields TEXT,
    completeness_score REAL,
    validation_status TEXT,
    collected_at TEXT,
    version INTEGER DEFAULT 1
)
"""


class SQLiteAdapter(OutputAdapter):
    def __init__(self, path: str):
        self.path = path

    def setup(self) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.execute(CREATE_TABLE)

    def save(self, record: DataRecord) -> None:
        with sqlite3.connect(self.path) as conn:
            row = conn.execute(
                "SELECT MAX(version) FROM generation_data "
                "WHERE account_id=? AND data_type=? AND period=?",
                (record.account_id, record.data_type, record.period)
            ).fetchone()
            version = (row[0] or 0) + 1

            conn.execute(
                "INSERT INTO generation_data "
                "(account_id, data_type, period, kwh, generation_hours, "
                "extra_fields, completeness_score, validation_status, collected_at, version) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    record.account_id, record.data_type, record.period,
                    record.kwh, record.generation_hours,
                    json.dumps(record.extra_fields, ensure_ascii=False),
                    record.completeness_score, record.validation_status,
                    record.collected_at.isoformat(), version,
                )
            )

    def replace(self, record: DataRecord) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.execute(
                "DELETE FROM generation_data WHERE account_id=? AND data_type=? AND period=?",
                (record.account_id, record.data_type, record.period),
            )
            conn.execute(
                "INSERT INTO generation_data "
                "(account_id, data_type, period, kwh, generation_hours, "
                "extra_fields, completeness_score, validation_status, collected_at, version) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    record.account_id, record.data_type, record.period,
                    record.kwh, record.generation_hours,
                    json.dumps(record.extra_fields, ensure_ascii=False),
                    record.completeness_score, record.validation_status,
                    record.collected_at.isoformat(), 1,
                ),
            )

    def query(self, account_id: str, data_type: str | None = None,
              period: str | None = None) -> list[DataRecord]:
        sql = "SELECT * FROM generation_data WHERE account_id=?"
        params: list = [account_id]
        if data_type:
            sql += " AND data_type=?"
            params.append(data_type)
        if period:
            sql += " AND period=?"
            params.append(period)
        sql += " ORDER BY version ASC"

        with sqlite3.connect(self.path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql, params).fetchall()

        return [
            DataRecord(
                account_id=r["account_id"],
                data_type=r["data_type"],
                period=r["period"],
                kwh=r["kwh"],
                generation_hours=r["generation_hours"],
                extra_fields=json.loads(r["extra_fields"] or "{}"),
                completeness_score=r["completeness_score"],
                validation_status=r["validation_status"],
                collected_at=datetime.fromisoformat(r["collected_at"]),
                version=r["version"],
            )
            for r in rows
        ]
