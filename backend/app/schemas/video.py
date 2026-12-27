import uuid
from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints, model_validator

from app.schemas import Name, RoleName

T = TypeVar("T")
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Location = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class SourceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    description: Description = ""
    location: Location = ""
    source_type: Literal["rtsp", "upload"]
    stream_url: SecretStr | None = None
    is_enabled: bool = True
    authorization_confirmed: bool = False

    @model_validator(mode="after")
    def check_url(self):
        if self.source_type == "rtsp":
            if self.stream_url is None:
                raise ValueError("An RTSP source needs a stream URL")
            if not self.authorization_confirmed:
                raise ValueError("Confirm that you are authorized to access this camera")
        elif self.stream_url is not None:
            raise ValueError("Only RTSP sources have a stream URL")
        return self


class SourcePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    description: Description | None = None
    location: Location | None = None
    stream_url: SecretStr | None = None
    is_enabled: bool | None = None

    @model_validator(mode="after")
    def no_nulls(self):
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Fields cannot be set to null")
        return self


class SourceOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    location: str
    source_type: str
    masked_url: str | None
    is_enabled: bool
    connection_status: str
    last_checked_at: datetime | None
    created_by: str | None
    created_at: datetime
    updated_at: datetime


class VideoOut(BaseModel):
    id: uuid.UUID
    source_id: uuid.UUID | None
    source_name: str | None
    uploaded_by: str | None
    original_filename: str
    size_bytes: int
    sha256: str
    status: str
    rejection_reason: str | None
    duration_seconds: float | None
    fps: float | None
    width: int | None
    height: int | None
    codec: str | None
    created_at: datetime
    updated_at: datetime


class JobIn(BaseModel):
    video_id: uuid.UUID


class JobOut(BaseModel):
    id: uuid.UUID
    video_id: uuid.UUID
    video_name: str
    job_type: str
    status: str
    attempts: int
    error_message: str | None
    result: dict | None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class UploadOut(BaseModel):
    video: VideoOut
    job: JobOut


class UserPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_active: bool | None = None
    role: RoleName | None = None

    @model_validator(mode="after")
    def something(self):
        if self.is_active is None and self.role is None:
            raise ValueError("Provide is_active or role")
        return self


class AuditOut(BaseModel):
    id: uuid.UUID
    user_email: str | None
    action: str
    ip_address: str | None
    details: dict = Field(default_factory=dict)
    created_at: datetime
