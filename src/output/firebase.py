import os
from datetime import datetime
import firebase_admin
from firebase_admin import credentials, firestore

from src.models import DataRecord
from src.output.base import OutputAdapter

class FirebaseAdapter(OutputAdapter):
    def __init__(self, service_account_path: str, collection_name: str = "pv_data"):
        self.service_account_path = service_account_path
        self.collection_name = collection_name
        self.db = None

    def setup(self) -> None:
        if not firebase_admin._apps:
            if self.service_account_path and os.path.exists(self.service_account_path):
                cred = credentials.Certificate(self.service_account_path)
                firebase_admin.initialize_app(cred)
            else:
                # Use Application Default Credentials (works automatically on Cloud Run)
                firebase_admin.initialize_app()
        self.db = firestore.client()

    def save(self, record: DataRecord) -> None:
        # We use a composite ID for the document to easily update/replace it
        doc_id = f"{record.account_id}_{record.data_type}_{record.period}"
        doc_ref = self.db.collection(self.collection_name).document(doc_id)
        
        # We don't maintain version history in Firebase like in SQLite to save space, 
        # but you could if you needed by appending a timestamp or using a subcollection.
        doc_ref.set({
            "account_id": record.account_id,
            "data_type": record.data_type,
            "period": record.period,
            "kwh": record.kwh,
            "generation_hours": record.generation_hours,
            "extra_fields": record.extra_fields,
            "completeness_score": record.completeness_score,
            "validation_status": record.validation_status,
            "collected_at": record.collected_at.isoformat(),
            "version": 1
        }, merge=True)

    def replace(self, record: DataRecord) -> None:
        # In this Firebase design, saving with the same doc_id replaces it.
        self.save(record)

    def query(self, account_id: str, data_type: str | None = None,
              period: str | None = None) -> list[DataRecord]:
        query_ref = self.db.collection(self.collection_name).where("account_id", "==", account_id)
        if data_type:
            query_ref = query_ref.where("data_type", "==", data_type)
        if period:
            query_ref = query_ref.where("period", "==", period)
            
        docs = query_ref.stream()
        results = []
        for doc in docs:
            d = doc.to_dict()
            results.append(DataRecord(
                account_id=d.get("account_id"),
                data_type=d.get("data_type"),
                period=d.get("period"),
                kwh=d.get("kwh"),
                generation_hours=d.get("generation_hours"),
                extra_fields=d.get("extra_fields", {}),
                completeness_score=d.get("completeness_score"),
                validation_status=d.get("validation_status"),
                collected_at=datetime.fromisoformat(d.get("collected_at")),
                version=d.get("version", 1)
            ))
        return results
