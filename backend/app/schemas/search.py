import uuid

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    folder_id: uuid.UUID
    query: str = Field(..., min_length=1, max_length=500)
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=5000)
    min_score: float = Field(default=0.15, ge=0.0, le=1.0)


class SearchResultItem(BaseModel):
    id: uuid.UUID
    filename: str
    drive_file_id: str
    thumbnail_r2_key: str
    preview_r2_key: str
    file_size: int
    width: int
    height: int
    score: float


class SearchResponse(BaseModel):
    results: list[SearchResultItem]
    total: int
