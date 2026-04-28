from abc import ABC, abstractmethod
from src.models import DataRecord


class OutputAdapter(ABC):
    @abstractmethod
    def setup(self) -> None: ...

    @abstractmethod
    def save(self, record: DataRecord) -> None: ...

    @abstractmethod
    def query(self, account_id: str, data_type: str | None = None,
              period: str | None = None) -> list[DataRecord]: ...
