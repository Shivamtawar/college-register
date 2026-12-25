import asyncio
from datetime import timedelta

from httpx import ASGITransport, AsyncClient

from app.core.config import utcnow
from tests.conftest import API, user_payload


def error_code(response) -> str:
    return response.json()["error"]["code"]


def event(client, event_id):
    return client.get(f"{API}/events/{event_id}").json()


def statuses(client, user_id):
    return [r["status"] for r in client.get(f"{API}/users/{user_id}/registrations").json()]


def test_full_event_goes_to_waitlist_then_promotes_in_order(client, make_user, make_event, join):
    event_id = make_event(capacity=1)
    first, second, third = make_user(), make_user(), make_user()

    assert join(event_id, first).json()["status"] == "confirmed"
    assert join(event_id, second).json()["waitlist_position"] == 1
    assert join(event_id, third).json()["waitlist_position"] == 2

    assert client.delete(f"{API}/events/{event_id}/registrations/{first}").status_code == 204
    assert statuses(client, second) == ["confirmed"]
    assert statuses(client, third) == ["waitlisted"]
    assert event(client, event_id)["waitlist_count"] == 1


def test_duplicate_is_rejected_and_rejoin_after_cancel_works(client, make_user, make_event, join):
    event_id = make_event()
    user = make_user()
    join(event_id, user)

    assert error_code(join(event_id, user)) == "ALREADY_REGISTERED"
    client.delete(f"{API}/events/{event_id}/registrations/{user}")
    assert join(event_id, user).status_code == 201


def test_time_clash_counts_waitlist_but_not_back_to_back(client, make_user, make_event, join):
    full = make_event(capacity=1)
    overlapping = make_event(start=1)
    back_to_back = make_event(start=2)
    holder, user = make_user(), make_user()
    join(full, holder)
    assert join(full, user).json()["status"] == "waitlisted"

    assert error_code(join(overlapping, user)) == "TIME_CLASH"
    assert join(back_to_back, user).status_code == 201


def test_closed_after_deadline_but_admin_can_remove(app, client, make_user, make_event, join):
    event_id = make_event(capacity=1)
    first, second, late = make_user(), make_user(), make_user()
    registration_id = join(event_id, first).json()["registration_id"]
    join(event_id, second)
    for stored in app.state.store.events():
        stored.registration_deadline = utcnow() - timedelta(minutes=1)

    assert error_code(join(event_id, late)) == "REGISTRATION_CLOSED"
    cancel = client.delete(f"{API}/events/{event_id}/registrations/{first}")
    assert error_code(cancel) == "REGISTRATION_CLOSED"
    assert client.delete(f"{API}/admin/registrations/{registration_id}").status_code == 204
    assert statuses(client, second) == ["confirmed"]


def test_draft_is_hidden_and_cannot_be_joined(client, make_user, make_event, join):
    event_id = make_event(publish=False)

    assert client.get(f"{API}/events/{event_id}").status_code == 404
    assert join(event_id, make_user()).status_code == 404
    assert client.get(f"{API}/events").json()["total"] == 0


def test_cancelling_an_event_cancels_registrations(client, make_user, make_event, join):
    event_id = make_event()
    first, second = make_user(), make_user()
    join(event_id, first)
    join(event_id, second)

    assert client.post(f"{API}/admin/events/{event_id}/cancel").status_code == 200
    assert statuses(client, first) == ["cancelled"]
    assert statuses(client, second) == ["cancelled"]
    assert error_code(join(event_id, make_user())) == "REGISTRATION_CLOSED"


def test_fifty_simultaneous_requests_for_one_seat(app, make_event):
    event_id = make_event(capacity=1)

    async def rush():
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            users = [await client.post(f"{API}/users", json=user_payload()) for _ in range(50)]
            return await asyncio.gather(
                *(
                    client.post(
                        f"{API}/events/{event_id}/registrations",
                        json={"user_id": u.json()["id"]},
                    )
                    for u in users
                )
            )

    results = [r.json()["status"] for r in asyncio.run(rush())]
    assert results.count("confirmed") == 1
    assert results.count("waitlisted") == 49
