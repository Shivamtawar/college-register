"""Records held in the store."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.core.config import utcnow


class Category(StrEnum):
    GAME = "game"
    TECHNICAL = "technical"
    CULTURAL = "cultural"
    SPORTS = "sports"
    WORKSHOP = "workshop"


class EventStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    CANCELLED = "cancelled"


class RegistrationStatus(StrEnum):
    CONFIRMED = "confirmed"
    WAITLISTED = "waitlisted"
    CANCELLED = "cancelled"


class User(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    name: str
    email: str
    roll_number: str
    department: str
    year: int
    phone: str
    created_at: datetime = Field(default_factory=utcnow)


class Event(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    title: str
    description: str
    category: Category
    venue: str
    starts_at: datetime
    ends_at: datetime
    registration_deadline: datetime
    capacity: int
    status: EventStatus = EventStatus.DRAFT
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    def overlaps(self, other: "Event") -> bool:
        return self.starts_at < other.ends_at and other.starts_at < self.ends_at


class Registration(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    event_id: UUID
    status: RegistrationStatus
    registered_at: datetime = Field(default_factory=utcnow)
    cancelled_at: datetime | None = None

    @property
    def is_active(self) -> bool:
        return self.status != RegistrationStatus.CANCELLED
