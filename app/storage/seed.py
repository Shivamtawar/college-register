"""Sample events, dated from today so registration is always open."""

from datetime import timedelta

from app.core.config import TIMEZONE, utcnow
from app.schemas.models import Category, Event, EventStatus
from app.storage.memory import MemoryStore

# title, category, venue, days from today, start hour, hours long, seats
SAMPLES = [
    ("BGMI Showdown", Category.GAME, "Lab 3", 30, 10, 3, 100),
    ("Chess Open", Category.GAME, "Library Hall", 30, 11, 4, 2),
    ("Code Sprint", Category.TECHNICAL, "Lab 1", 31, 10, 2, 60),
    ("Battle of Bands", Category.CULTURAL, "Main Stage", 31, 17, 3, 12),
    ("Robotics Workshop", Category.WORKSHOP, "Seminar Room", 32, 9, 3, 30),
]


def seed(store: MemoryStore) -> None:
    today = utcnow().astimezone(TIMEZONE).replace(hour=0, minute=0, second=0, microsecond=0)
    for title, category, venue, days, hour, hours, seats in SAMPLES:
        starts_at = today + timedelta(days=days, hours=hour)
        store.add_event(
            Event(
                title=title,
                description=f"{title} at the college fest.",
                category=category,
                venue=venue,
                starts_at=starts_at,
                ends_at=starts_at + timedelta(hours=hours),
                registration_deadline=starts_at - timedelta(days=1),
                capacity=seats,
                status=EventStatus.PUBLISHED,
            )
        )
