from src.models import DataRecord

# hourly 페이지에는 발전시간 컬럼이 없으므로 kwh만 필수
REQUIRED_FIELDS_BY_TYPE: dict[str, list[str]] = {
    "hourly": ["kwh"],
    "daily": ["kwh", "generation_hours"],
    "monthly": ["kwh", "generation_hours"],
    "yearly": ["kwh", "generation_hours"],
}
REQUIRED_FIELDS = ["kwh", "generation_hours"]  # 기본값 (집계 레코드용)


def validate(record: DataRecord) -> DataRecord:
    fields = REQUIRED_FIELDS_BY_TYPE.get(record.data_type, REQUIRED_FIELDS)
    present = sum(1 for f in fields if getattr(record, f) is not None)
    total = len(fields)

    score = (present / total) * 100.0

    # 이상값 탐지
    if record.kwh is not None and record.kwh < 0:
        record.validation_status = "failed"
        record.completeness_score = score
        return record

    if record.generation_hours is not None and record.generation_hours > 24:
        record.validation_status = "failed"
        record.completeness_score = score
        return record

    if score == 100.0:
        record.validation_status = "passed"
    elif score > 0:
        record.validation_status = "partial"
    else:
        record.validation_status = "failed"

    record.completeness_score = score
    return record
