from abc import ABC, abstractmethod
from src.models import DataRecord


class OutputAdapter(ABC):
    @abstractmethod
    def setup(self) -> None: ...

    @abstractmethod
    def save(self, record: DataRecord) -> None: ...

    @abstractmethod
    def replace(self, record: DataRecord) -> None:
        """Delete all existing rows for (account_id, data_type, period) and insert fresh."""
        ...

    @abstractmethod
    def query(self, account_id: str, data_type: str | None = None,
              period: str | None = None) -> list[DataRecord]: ...
