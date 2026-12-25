from app.main import create_app
from tests.conftest import API, event_payload, user_payload


def error_code(response) -> str:
    return response.json()["error"]["code"]


def test_health_and_seed_data(client):
    assert client.get(f"{API}/health").json() == {"status": "ok"}
    assert len(create_app(seed_data=True).state.store.events()) == 5


def test_user_profile_and_duplicates(client):
    payload = user_payload()
    created = client.post(f"{API}/users", json=payload).json()

    same_email = {**user_payload(), "email": payload["email"].upper()}
    assert error_code(client.post(f"{API}/users", json=same_email)) == "EMAIL_TAKEN"
    same_roll = {**user_payload(), "roll_number": payload["roll_number"].lower()}
    assert error_code(client.post(f"{API}/users", json=same_roll)) == "ROLL_NUMBER_TAKEN"

    url = f"{API}/users/{created['id']}"
    assert client.patch(url, json={"year": 4}).json()["year"] == 4
    assert error_code(client.patch(url, json={"year": None})) == "VALIDATION_ERROR"
    assert error_code(client.patch(url, json={"email": "x@example.edu"})) == "VALIDATION_ERROR"


def test_errors_use_one_format(client):
    assert error_code(client.get(f"{API}/nothing")) == "NOT_FOUND"
    assert error_code(client.get(f"{API}/users/not-a-uuid")) == "VALIDATION_ERROR"


def test_event_times_are_validated(client):
    payload = event_payload()
    payload["ends_at"] = payload["starts_at"]
    assert error_code(client.post(f"{API}/admin/events", json=payload)) == "VALIDATION_ERROR"

    naive = {**event_payload(), "starts_at": "2030-01-01T10:00:00"}
    assert error_code(client.post(f"{API}/admin/events", json=naive)) == "VALIDATION_ERROR"


def test_capacity_and_reschedule_rules(client, make_user, make_event, join):
    event_id = make_event(capacity=2)
    other_id = make_event(start=5)
    first, second, third = make_user(), make_user(), make_user()
    for user in (first, second, third):
        join(event_id, user)
    join(other_id, first)
    url = f"{API}/admin/events/{event_id}"

    assert error_code(client.patch(url, json={"capacity": 1})) == "CAPACITY_TOO_LOW"
    assert client.patch(url, json={"capacity": 3}).json()["waitlist_count"] == 0

    other = client.get(f"{API}/events/{other_id}").json()
    moved = {"starts_at": other["starts_at"], "ends_at": other["ends_at"]}
    assert error_code(client.patch(url, json=moved)) == "TIME_CLASH"


def test_status_rules(client, make_event):
    draft = make_event(publish=False)
    live = make_event()

    assert error_code(client.post(f"{API}/admin/events/{live}/publish")) == "INVALID_STATUS"
    assert error_code(client.delete(f"{API}/admin/events/{live}")) == "INVALID_STATUS"
    assert error_code(client.post(f"{API}/admin/events/{draft}/cancel")) == "INVALID_STATUS"
    assert client.delete(f"{API}/admin/events/{draft}").status_code == 204


def test_listing_filters(client, make_user, make_event, join):
    full = make_event(title="Chess Open")
    make_event(title="Code Sprint", category="technical", start=30)
    join(full, make_user())

    def titles(**params):
        return [e["title"] for e in client.get(f"{API}/events", params=params).json()["items"]]

    assert titles() == ["Chess Open", "Code Sprint"]
    assert titles(category="technical") == ["Code Sprint"]
    assert titles(search="chess") == ["Chess Open"]
    assert titles(available_only=True) == ["Code Sprint"]
    assert titles(page=2, limit=1) == ["Code Sprint"]


def test_participants_export_and_stats(client, make_event, join):
    event_id = make_event()
    user = client.post(f"{API}/users", json={**user_payload(), "name": "=1+1"}).json()
    join(event_id, user["id"])
    url = f"{API}/admin/events/{event_id}/registrations"

    assert client.get(url).json()[0]["user"]["id"] == user["id"]
    export = client.get(f"{url}/export")
    assert export.headers["content-type"].startswith("text/csv")
    assert "'=1+1" in export.text

    stats = client.get(f"{API}/admin/stats").json()
    assert (stats["students"], stats["events"], stats["registrations"]) == (1, 1, 1)
    assert stats["per_event"][0]["fill_rate"] == 1.0
