from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class DataRecord:
    account_id: str
    data_type: str          # hourly / daily / monthly / yearly
    period: str             # "2026-04-28 14:00" / "2026-04-28" / "2026-04" / "2026"
    kwh: float | None = None
    generation_hours: float | None = None
    extra_fields: dict = field(default_factory=dict)
    completeness_score: float = 0.0
    validation_status: str = "pending"  # pending / passed / partial / failed
    collected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1
