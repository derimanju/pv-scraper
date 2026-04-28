from src.models import DataRecord

KWH_COLUMN_KEYWORDS = ["발전량", "kwh", "생산량"]
HOURS_COLUMN_KEYWORDS = ["발전시간", "시간"]


def _parse_float(value: str) -> float | None:
    if value is None or value.strip() == "" or value.strip() == "-":
        return None
    cleaned = value.replace(",", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def _find_column(columns: list[str], keywords: list[str]) -> str | None:
    for col in columns:
        for kw in keywords:
            if kw.lower() in col.lower():
                return col
    return None


def parse_raw_rows(rows: list[dict], account_id: str, data_type: str, period: str) -> DataRecord:
    if not rows:
        return DataRecord(account_id=account_id, data_type=data_type, period=period)

    columns = list(rows[0].keys())
    kwh_col = _find_column(columns, KWH_COLUMN_KEYWORDS)
    hours_col = _find_column(columns, HOURS_COLUMN_KEYWORDS)

    total_kwh = None
    total_hours = None
    extra: dict = {}

    for row in rows:
        if kwh_col:
            val = _parse_float(row.get(kwh_col, ""))
            if val is not None:
                total_kwh = (total_kwh or 0.0) + val

        if hours_col:
            val = _parse_float(row.get(hours_col, ""))
            if val is not None:
                total_hours = (total_hours or 0.0) + val

        for col, cell in row.items():
            if col not in (kwh_col, hours_col):
                extra.setdefault(col, []).append(cell)

    return DataRecord(
        account_id=account_id,
        data_type=data_type,
        period=period,
        kwh=total_kwh,
        generation_hours=total_hours,
        extra_fields={k: v[0] if len(v) == 1 else v for k, v in extra.items()},
    )


def normalize(rows: list[dict], account_id: str, data_type: str, period: str) -> DataRecord:
    return parse_raw_rows(rows, account_id=account_id, data_type=data_type, period=period)
