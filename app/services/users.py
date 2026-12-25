from uuid import UUID

from app.core.errors import AppError, NotFoundError
from app.schemas.api import UserCreate, UserUpdate
from app.schemas.models import User
from app.storage.memory import MemoryStore


def get_user(store: MemoryStore, user_id: UUID) -> User:
    user = store.get_user(user_id)
    if user is None:
        raise NotFoundError("User")
    return user


async def create_user(store: MemoryStore, data: UserCreate) -> User:
    email = data.email.lower()
    roll_number = data.roll_number.upper()
    async with store.lock:
        users = store.users()
        if any(u.email == email for u in users):
            raise AppError("EMAIL_TAKEN", "A profile with this email already exists.")
        if any(u.roll_number == roll_number for u in users):
            raise AppError("ROLL_NUMBER_TAKEN", "A profile with this roll number already exists.")
        user = User(**data.model_dump(exclude={"email", "roll_number"}), email=email, roll_number=roll_number)
        store.add_user(user)
    return user


async def update_user(store: MemoryStore, user_id: UUID, data: UserUpdate) -> User:
    async with store.lock:
        user = get_user(store, user_id)
        for name, value in data.model_dump(exclude_unset=True).items():
            setattr(user, name, value)
    return user
