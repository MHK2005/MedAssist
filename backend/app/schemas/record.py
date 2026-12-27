from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int
    title: str
    record_type: str
    original_filename: str
    mime_type: str
    size_bytes: int
    created_at: datetime
