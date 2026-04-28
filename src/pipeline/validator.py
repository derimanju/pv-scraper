from src.models import DataRecord

REQUIRED_FIELDS = ["kwh", "generation_hours"]


def validate(record: DataRecord) -> DataRecord:
    present = 0
    total = len(REQUIRED_FIELDS)

    for field in REQUIRED_FIELDS:
        val = getattr(record, field)
        if val is not None:
            present += 1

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
