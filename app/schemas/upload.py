from pydantic import BaseModel


class UploadFaqResponse(BaseModel):
    ingested_count: int
    collection: str = "faq"
