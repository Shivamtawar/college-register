from uuid import UUID

from fastapi import APIRouter

from app.api.deps import Store
from app.schemas.api import RegistrationCreate, RegistrationOut
from app.services import registrations

router = APIRouter(prefix="/events/{event_id}/registrations", tags=["registrations"])


@router.post("", response_model=RegistrationOut, status_code=201)
async def register(event_id: UUID, data: RegistrationCreate, store: Store):
    return await registrations.register(store, event_id, data.user_id)


@router.delete("/{user_id}", status_code=204)
async def cancel(event_id: UUID, user_id: UUID, store: Store):
    await registrations.cancel_own(store, event_id, user_id)
