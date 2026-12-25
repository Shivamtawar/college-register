"""In-memory storage. Replace this class to add a database."""

import asyncio
from uuid import UUID

from app.schemas.models import Event, Registration, RegistrationStatus, User


class MemoryStore:
    def __init__(self) -> None:
        self._users: dict[UUID, User] = {}
        self._events: dict[UUID, Event] = {}
        self._registrations: dict[UUID, Registration] = {}
        # Guards every change, so checks and writes happen as one step.
        self.lock = asyncio.Lock()

    # Users

    def add_user(self, user: User) -> None:
        self._users[user.id] = user

    def get_user(self, user_id: UUID) -> User | None:
        return self._users.get(user_id)

    def users(self) -> list[User]:
        return list(self._users.values())

    # Events

    def add_event(self, event: Event) -> None:
        self._events[event.id] = event

    def get_event(self, event_id: UUID) -> Event | None:
        return self._events.get(event_id)

    def delete_event(self, event_id: UUID) -> None:
        del self._events[event_id]

    def events(self) -> list[Event]:
        return sorted(self._events.values(), key=lambda e: e.starts_at)

    # Registrations

    def add_registration(self, registration: Registration) -> None:
        self._registrations[registration.id] = registration

    def get_registration(self, registration_id: UUID) -> Registration | None:
        return self._registrations.get(registration_id)

    def registrations(
        self,
        *,
        user_id: UUID | None = None,
        event_id: UUID | None = None,
        status: RegistrationStatus | None = None,
    ) -> list[Registration]:
        """Matching registrations, oldest first."""
        return [
            r
            for r in self._registrations.values()
            if (user_id is None or r.user_id == user_id)
            and (event_id is None or r.event_id == event_id)
            and (status is None or r.status == status)
        ]
