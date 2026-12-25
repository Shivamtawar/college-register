"""Seats, waitlist and time-clash rules."""

import logging
from uuid import UUID

from app.core.config import utcnow
from app.core.errors import AppError, NotFoundError
from app.schemas.api import RegistrationOut
from app.schemas.models import Event, EventStatus, Registration, RegistrationStatus
from app.services.users import get_user
from app.storage.memory import MemoryStore

log = logging.getLogger("fest.registrations")


def confirmed_count(store: MemoryStore, event_id: UUID) -> int:
    return len(store.registrations(event_id=event_id, status=RegistrationStatus.CONFIRMED))


def waitlist(store: MemoryStore, event_id: UUID) -> list[Registration]:
    return store.registrations(event_id=event_id, status=RegistrationStatus.WAITLISTED)


def waitlist_position(store: MemoryStore, registration: Registration) -> int | None:
    if registration.status != RegistrationStatus.WAITLISTED:
        return None
    ids = [r.id for r in waitlist(store, registration.event_id)]
    return ids.index(registration.id) + 1


def to_out(store: MemoryStore, registration: Registration) -> RegistrationOut:
    return RegistrationOut(
        registration_id=registration.id,
        event_id=registration.event_id,
        status=registration.status,
        waitlist_position=waitlist_position(store, registration),
    )


def clashing_event(store: MemoryStore, user_id: UUID, event: Event) -> Event | None:
    """Another event this user actively holds that overlaps `event`."""
    for registration in store.registrations(user_id=user_id):
        if not registration.is_active or registration.event_id == event.id:
            continue
        other = store.get_event(registration.event_id)
        if other and other.overlaps(event):
            return other
    return None


def promote(store: MemoryStore, event: Event) -> None:
    """Fill free seats from the waitlist. The caller must hold the lock."""
    if event.status != EventStatus.PUBLISHED:
        return
    free = event.capacity - confirmed_count(store, event.id)
    for registration in waitlist(store, event.id)[: max(free, 0)]:
        registration.status = RegistrationStatus.CONFIRMED
        log.info("promoted registration=%s event=%s", registration.id, event.id)


def _ensure_open(event: Event) -> None:
    if event.status != EventStatus.PUBLISHED or utcnow() >= event.registration_deadline:
        raise AppError("REGISTRATION_CLOSED", "Registration for this event is closed.")


def _public_event(store: MemoryStore, event_id: UUID) -> Event:
    event = store.get_event(event_id)
    if event is None or event.status == EventStatus.DRAFT:
        raise NotFoundError("Event")
    return event


def _cancel(store: MemoryStore, registration: Registration) -> None:
    registration.status = RegistrationStatus.CANCELLED
    registration.cancelled_at = utcnow()
    log.info("cancelled registration=%s event=%s", registration.id, registration.event_id)


async def register(store: MemoryStore, event_id: UUID, user_id: UUID) -> RegistrationOut:
    async with store.lock:
        get_user(store, user_id)
        event = _public_event(store, event_id)
        _ensure_open(event)
        if any(r.is_active for r in store.registrations(user_id=user_id, event_id=event_id)):
            raise AppError("ALREADY_REGISTERED", "You are already registered for this event.")
        if other := clashing_event(store, user_id, event):
            raise AppError("TIME_CLASH", f"This event overlaps with {other.title}.")

        has_seat = confirmed_count(store, event_id) < event.capacity
        registration = Registration(
            user_id=user_id,
            event_id=event_id,
            status=RegistrationStatus.CONFIRMED if has_seat else RegistrationStatus.WAITLISTED,
        )
        store.add_registration(registration)
        log.info("%s registration=%s event=%s", registration.status, registration.id, event_id)
        return to_out(store, registration)


async def cancel_own(store: MemoryStore, event_id: UUID, user_id: UUID) -> None:
    async with store.lock:
        get_user(store, user_id)
        event = _public_event(store, event_id)
        active = [r for r in store.registrations(user_id=user_id, event_id=event_id) if r.is_active]
        if not active:
            raise NotFoundError("Registration")
        _ensure_open(event)
        _cancel(store, active[0])
        promote(store, event)


async def remove(store: MemoryStore, registration_id: UUID) -> None:
    """Admin removal, allowed even after the deadline."""
    async with store.lock:
        registration = store.get_registration(registration_id)
        if registration is None:
            raise NotFoundError("Registration")
        if not registration.is_active:
            raise AppError("INVALID_STATUS", "This registration is already cancelled.")
        _cancel(store, registration)
        promote(store, store.get_event(registration.event_id))
