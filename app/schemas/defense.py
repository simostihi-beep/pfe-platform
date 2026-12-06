"""Schémas Pydantic pour la planification des soutenances (US5)."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.user import UserResponse

JURY_MIN, JURY_MAX = 2, 5


def _to_utc(value: datetime) -> datetime:
    """Normalise en UTC (une date sans fuseau est considérée comme UTC)."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class DefenseCreate(BaseModel):
    project_id: int
    date_time: datetime = Field(..., description="Début de la soutenance (ISO 8601)")
    room: str = Field(..., min_length=1, max_length=100)
    jury_ids: list[int] = Field(
        ..., min_length=JURY_MIN, max_length=JURY_MAX, description="IDs des encadrants"
    )

    _utc = field_validator("date_time")(_to_utc)

    @field_validator("jury_ids")
    @classmethod
    def unique_jury(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise ValueError("un membre du jury est présent plusieurs fois")
        return value


class DefenseUpdate(BaseModel):
    date_time: datetime | None = None
    room: str | None = Field(None, min_length=1, max_length=100)
    jury_ids: list[int] | None = Field(None, min_length=JURY_MIN, max_length=JURY_MAX)

    @field_validator("date_time")
    @classmethod
    def utc(cls, value: datetime | None) -> datetime | None:
        return _to_utc(value) if value else value

    @field_validator("jury_ids")
    @classmethod
    def unique_jury(cls, value: list[int] | None) -> list[int] | None:
        if value is not None and len(set(value)) != len(value):
            raise ValueError("un membre du jury est présent plusieurs fois")
        return value


class DefenseResponse(BaseModel):
    id: int
    project_id: int
    date_time: datetime
    room: str
    jury_members: list[UserResponse]

    model_config = ConfigDict(from_attributes=True)
