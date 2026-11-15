import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.enums import FolderStatus


class FolderCreate(BaseModel):
    drive_folder_url: str = Field(..., max_length=2048)

    @field_validator("drive_folder_url")
    @classmethod
    def must_be_http(cls, v: str) -> str:
        if not v.startswith(("https://", "http://")):
            raise ValueError("drive_folder_url must be an HTTP(S) URL")
        return v


class FolderClaimItem(BaseModel):
    folder_id: uuid.UUID
    claim_token: uuid.UUID


class FolderClaimRequest(BaseModel):
    folders: list[FolderClaimItem]


class FolderRead(BaseModel):
    id: uuid.UUID
    drive_folder_id: str
    name: str
    is_public: bool
    status: FolderStatus
    error_message: str | None
    image_count: int
    images_processed: int
    last_indexed_at: datetime | None
    last_searched_at: datetime | None
    created_at: datetime
    expires_at: datetime | None

    model_config = {"from_attributes": True}


class FolderCreated(FolderRead):
    claim_token: uuid.UUID | None = None


class AnonMutateRequest(BaseModel):
    claim_token: uuid.UUID


class FolderStatusResponse(BaseModel):
    status: FolderStatus
    error_message: str | None
    image_count: int
    images_processed: int
