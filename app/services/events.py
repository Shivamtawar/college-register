from datetime import UTC, datetime
from uuid import UUID

from app.core.config import utcnow
from app.core.errors import AppError, InvalidInputError, NotFoundError
from app.schemas.api import EventCreate, EventOut, EventUpdate
from app.schemas.models import Event, EventStatus, RegistrationStatus
from app.services import registrations
from app.storage.memory import MemoryStore


def get_event(store: MemoryStore, event_id: UUID) -> Event:
    event = store.get_event(event_id)
    if event is None:
        raise NotFoundError("Event")
    return event


def to_out(store: MemoryStore, event: Event) -> EventOut:
    confirmed = registrations.confirmed_count(store, event.id)
    return EventOut(
        **event.model_dump(exclude={"created_at", "updated_at"}),
        seats_left=event.capacity - confirmed,
        waitlist_count=len(registrations.waitlist(store, event.id)),
    )


def _to_utc(values: dict) -> dict:
    return {k: v.astimezone(UTC) if isinstance(v, datetime) else v for k, v in values.items()}


def _check_times(event: Event) -> None:
    if event.ends_at <= event.starts_at:
        raise InvalidInputError("ends_at must be after starts_at.")
    if event.registration_deadline > event.starts_at:
        raise InvalidInputError("registration_deadline cannot be after starts_at.")


async def create_event(store: MemoryStore, data: EventCreate) -> Event:
    event = Event(**_to_utc(data.model_dump()))
    _check_times(event)
    async with store.lock:
        store.add_event(event)
    return event


async def update_event(store: MemoryStore, event_id: UUID, data: EventUpdate) -> Event:
    async with store.lock:
        event = get_event(store, event_id)
        if event.status == EventStatus.CANCELLED:
            raise AppError("INVALID_STATUS", "A cancelled event cannot be edited.")

        # Check the edited copy first, so a rejected request changes nothing.
        changes = _to_utc(data.model_dump(exclude_unset=True))
        edited = event.model_copy(update={**changes, "updated_at": utcnow()})
        _check_times(edited)
        if edited.capacity < registrations.confirmed_count(store, event_id):
            raise AppError("CAPACITY_TOO_LOW", "Capacity cannot be below the confirmed count.")
        if (edited.starts_at, edited.ends_at) != (event.starts_at, event.ends_at):
            for r in store.registrations(event_id=event_id):
                if r.is_active and registrations.clashing_event(store, r.user_id, edited):
                    raise AppError("TIME_CLASH", "The new time clashes for a registered student.")

        store.add_event(edited)
        registrations.promote(store, edited)
    return edited


async def publish_event(store: MemoryStore, event_id: UUID) -> Event:
    async with store.lock:
        event = get_event(store, event_id)
        if event.status != EventStatus.DRAFT:
            raise AppError("INVALID_STATUS", "Only a draft can be published.")
        event.status = EventStatus.PUBLISHED
        event.updated_at = utcnow()
    return event


async def cancel_event(store: MemoryStore, event_id: UUID) -> Event:
    async with store.lock:
        event = get_event(store, event_id)
        if event.status != EventStatus.PUBLISHED:
            raise AppError("INVALID_STATUS", "Only a published event can be cancelled.")
        event.status = EventStatus.CANCELLED
        event.updated_at = utcnow()
        for registration in store.registrations(event_id=event_id):
            if registration.is_active:
                registration.status = RegistrationStatus.CANCELLED
                registration.cancelled_at = utcnow()
    return event


async def delete_event(store: MemoryStore, event_id: UUID) -> None:
    async with store.lock:
        if get_event(store, event_id).status != EventStatus.DRAFT:
            raise AppError("INVALID_STATUS", "Only a draft can be deleted.")
        store.delete_event(event_id)
