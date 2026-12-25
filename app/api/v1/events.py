from datetime import date as Date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import Store
from app.core.config import TIMEZONE, utcnow
from app.core.errors import NotFoundError
from app.schemas.api import EventOut, EventPage
from app.schemas.models import Category, EventStatus
from app.services import events

router = APIRouter(prefix="/events", tags=["events"])


@router.get("", response_model=EventPage)
async def list_events(
    store: Store,
    category: Category | None = None,
    date: Date | None = None,
    search: str | None = None,
    available_only: bool = False,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    found = [
        events.to_out(store, e)
        for e in store.events()
        if e.status == EventStatus.PUBLISHED
        and (category is None or e.category == category)
        and (date is None or e.starts_at.astimezone(TIMEZONE).date() == date)
        and (search is None or search.lower() in e.title.lower())
    ]
    if available_only:
        now = utcnow()
        found = [e for e in found if e.seats_left > 0 and now < e.registration_deadline]
    start = (page - 1) * limit
    return EventPage(items=found[start : start + limit], total=len(found), page=page, limit=limit)


@router.get("/{event_id}", response_model=EventOut)
async def get_event(event_id: UUID, store: Store):
    event = events.get_event(store, event_id)
    if event.status == EventStatus.DRAFT:
        raise NotFoundError("Event")
    return events.to_out(store, event)
