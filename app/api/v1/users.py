from uuid import UUID

from fastapi import APIRouter

from app.api.deps import Store
from app.schemas.api import UserCreate, UserOut, UserRegistrationOut, UserUpdate
from app.services import registrations, users

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserOut, status_code=201)
async def create_user(data: UserCreate, store: Store):
    return await users.create_user(store, data)


@router.get("/{user_id}", response_model=UserOut)
async def get_user(user_id: UUID, store: Store):
    return users.get_user(store, user_id)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(user_id: UUID, data: UserUpdate, store: Store):
    return await users.update_user(store, user_id, data)


@router.get("/{user_id}/registrations", response_model=list[UserRegistrationOut])
async def list_user_registrations(user_id: UUID, store: Store):
    users.get_user(store, user_id)
    result = []
    for registration in store.registrations(user_id=user_id):
        event = store.get_event(registration.event_id)
        result.append(
            UserRegistrationOut(
                **registrations.to_out(store, registration).model_dump(),
                event_title=event.title,
                starts_at=event.starts_at,
                ends_at=event.ends_at,
                venue=event.venue,
                registered_at=registration.registered_at,
            )
        )
    return result
