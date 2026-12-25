"""Request and response bodies."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    PlainSerializer,
    StringConstraints,
    model_validator,
)

from app.core.config import TIMEZONE
from app.schemas.models import Category, EventStatus, RegistrationStatus

LocalDateTime = Annotated[
    datetime,
    PlainSerializer(lambda value: value.astimezone(TIMEZONE).isoformat(), return_type=str),
]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?\d{10,15}$")]
Year = Annotated[int, Field(ge=1, le=5)]
Capacity = Annotated[int, Field(gt=0)]
Description = Annotated[str, StringConstraints(max_length=5000)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Patch(Input):
    """A partial update: fields may be left out, but not set to null."""

    @model_validator(mode="after")
    def reject_nulls(self):
        nulls = [name for name in self.model_fields_set if getattr(self, name) is None]
        if nulls:
            raise ValueError(f"cannot be null: {', '.join(sorted(nulls))}")
        return self


# Users


class UserCreate(Input):
    name: Text
    email: EmailStr
    roll_number: Text
    department: Text
    year: Year
    phone: Phone


class UserUpdate(Patch):
    name: Text | None = None
    department: Text | None = None
    year: Year | None = None
    phone: Phone | None = None


class UserOut(BaseModel):
    id: UUID
    name: str
    email: str
    roll_number: str
    department: str
    year: int
    phone: str
    created_at: LocalDateTime


# Events


class EventCreate(Input):
    title: Text
    description: Description = ""
    category: Category
    venue: Text
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    registration_deadline: AwareDatetime
    capacity: Capacity


class EventUpdate(Patch):
    title: Text | None = None
    description: Description | None = None
    category: Category | None = None
    venue: Text | None = None
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    registration_deadline: AwareDatetime | None = None
    capacity: Capacity | None = None


class EventOut(BaseModel):
    id: UUID
    title: str
    description: str
    category: Category
    venue: str
    starts_at: LocalDateTime
    ends_at: LocalDateTime
    registration_deadline: LocalDateTime
    capacity: int
    seats_left: int
    waitlist_count: int
    status: EventStatus


class EventPage(BaseModel):
    items: list[EventOut]
    total: int
    page: int
    limit: int


# Registrations


class RegistrationCreate(Input):
    user_id: UUID


class RegistrationOut(BaseModel):
    registration_id: UUID
    event_id: UUID
    status: RegistrationStatus
    waitlist_position: int | None


class UserRegistrationOut(RegistrationOut):
    event_title: str
    starts_at: LocalDateTime
    ends_at: LocalDateTime
    venue: str
    registered_at: LocalDateTime


class ParticipantOut(BaseModel):
    registration_id: UUID
    status: RegistrationStatus
    waitlist_position: int | None
    registered_at: LocalDateTime
    user: UserOut


# Stats


class EventStats(BaseModel):
    event_id: UUID
    title: str
    status: EventStatus
    capacity: int
    confirmed: int
    waitlisted: int
    fill_rate: float


class Stats(BaseModel):
    students: int
    events: int
    registrations: int
    per_event: list[EventStats]
