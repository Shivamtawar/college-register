from datetime import timedelta
from itertools import count

import pytest
from fastapi.testclient import TestClient

from app.core.config import utcnow
from app.main import create_app

API = "/api/v1"
_numbers = count(1)


def user_payload() -> dict:
    n = next(_numbers)
    return {
        "name": f"Student {n}",
        "email": f"student{n}@example.edu",
        "roll_number": f"CS{n:05d}",
        "department": "CSE",
        "year": 3,
        "phone": "9876543210",
    }


def event_payload(**overrides) -> dict:
    """An event starting `start` hours after a point ten days from now."""
    start = overrides.pop("start", 0)
    hours = overrides.pop("hours", 2)
    base = utcnow().replace(microsecond=0) + timedelta(days=10)
    starts_at = base + timedelta(hours=start)
    return {
        "title": "Chess Open",
        "category": "game",
        "venue": "Hall",
        "starts_at": starts_at.isoformat(),
        "ends_at": (starts_at + timedelta(hours=hours)).isoformat(),
        "registration_deadline": (starts_at - timedelta(days=1)).isoformat(),
        "capacity": 1,
        **overrides,
    }


@pytest.fixture
def app():
    return create_app(seed_data=False)


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def make_user(client):
    def make() -> str:
        response = client.post(f"{API}/users", json=user_payload())
        assert response.status_code == 201, response.text
        return response.json()["id"]

    return make


@pytest.fixture
def make_event(client):
    def make(publish: bool = True, **overrides) -> str:
        response = client.post(f"{API}/admin/events", json=event_payload(**overrides))
        assert response.status_code == 201, response.text
        event_id = response.json()["id"]
        if publish:
            assert client.post(f"{API}/admin/events/{event_id}/publish").status_code == 200
        return event_id

    return make


@pytest.fixture
def join(client):
    def join(event_id: str, user_id: str):
        return client.post(f"{API}/events/{event_id}/registrations", json={"user_id": user_id})

    return join
