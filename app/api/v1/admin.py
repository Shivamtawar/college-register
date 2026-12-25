"""Organiser routes. Unprotected until authentication is added."""

import csv
import io
from uuid import UUID

from fastapi import APIRouter, Response

from app.api.deps import Store
from app.schemas.api import (
    EventCreate,
    EventOut,
    EventStats,
    EventUpdate,
    ParticipantOut,
    Stats,
    UserOut,
)
from app.schemas.models import RegistrationStatus
from app.services import events, registrations
from app.storage.memory import MemoryStore

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/events", response_model=EventOut, status_code=201)
async def create_event(data: EventCreate, store: Store):
    return events.to_out(store, await events.create_event(store, data))


@router.get("/events", response_model=list[EventOut])
async def list_events(store: Store):
    return [events.to_out(store, e) for e in store.events()]


@router.patch("/events/{event_id}", response_model=EventOut)
async def update_event(event_id: UUID, data: EventUpdate, store: Store):
    return events.to_out(store, await events.update_event(store, event_id, data))


@router.post("/events/{event_id}/publish", response_model=EventOut)
async def publish_event(event_id: UUID, store: Store):
    return events.to_out(store, await events.publish_event(store, event_id))


@router.post("/events/{event_id}/cancel", response_model=EventOut)
async def cancel_event(event_id: UUID, store: Store):
    return events.to_out(store, await events.cancel_event(store, event_id))


@router.delete("/events/{event_id}", status_code=204)
async def delete_event(event_id: UUID, store: Store):
    await events.delete_event(store, event_id)


def _participants(
    store: MemoryStore, event_id: UUID, status: RegistrationStatus | None
) -> list[ParticipantOut]:
    events.get_event(store, event_id)
    return [
        ParticipantOut(
            registration_id=r.id,
            status=r.status,
            waitlist_position=registrations.waitlist_position(store, r),
            registered_at=r.registered_at,
            user=UserOut(**store.get_user(r.user_id).model_dump()),
        )
        for r in store.registrations(event_id=event_id, status=status)
    ]


@router.get("/events/{event_id}/registrations", response_model=list[ParticipantOut])
async def list_participants(event_id: UUID, store: Store, status: RegistrationStatus | None = None):
    return _participants(store, event_id, status)


def _safe_cell(value: object) -> str:
    """Stop spreadsheet apps from running user text as a formula."""
    text = str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@router.get("/events/{event_id}/registrations/export")
async def export_participants(event_id: UUID, store: Store, status: RegistrationStatus | None = None):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["name", "email", "roll_number", "department", "year", "phone", "status", "registered_at"]
    )
    for participant in _participants(store, event_id, status):
        row = participant.model_dump(mode="json")
        user = row["user"]
        writer.writerow(
            [
                _safe_cell(value)
                for value in (
                    user["name"],
                    user["email"],
                    user["roll_number"],
                    user["department"],
                    user["year"],
                    user["phone"],
                    row["status"],
                    row["registered_at"],
                )
            ]
        )
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="participants-{event_id}.csv"'},
    )


@router.delete("/registrations/{registration_id}", status_code=204)
async def remove_registration(registration_id: UUID, store: Store):
    await registrations.remove(store, registration_id)


@router.get("/stats", response_model=Stats)
async def stats(store: Store):
    per_event = []
    for event in store.events():
        confirmed = registrations.confirmed_count(store, event.id)
        per_event.append(
            EventStats(
                event_id=event.id,
                title=event.title,
                status=event.status,
                capacity=event.capacity,
                confirmed=confirmed,
                waitlisted=len(registrations.waitlist(store, event.id)),
                fill_rate=round(confirmed / event.capacity, 3),
            )
        )
    return Stats(
        students=len(store.users()),
        events=len(per_event),
        registrations=sum(r.is_active for r in store.registrations()),
        per_event=per_event,
    )
