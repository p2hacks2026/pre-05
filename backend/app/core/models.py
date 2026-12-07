from datetime import UTC, datetime

from pydantic import AwareDatetime, BaseModel, Field, field_validator


class HatState(BaseModel, validate_assignment=True):
    hat_id: str = Field(min_length=1)
    connected: bool = False
    last_seen_at: AwareDatetime | None = None

    @field_validator("last_seen_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime | None) -> datetime | None:
        return value.astimezone(UTC) if value is not None else None
