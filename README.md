# College Fest Registration API

FastAPI backend for fest event registration. See [PRD.md](PRD.md).

**No database and no authentication yet.** Data is lost on restart, and anyone who can reach the server can act as any user or admin. Keep it local.

## Run

Needs Python 3.12 or newer.

```bash
python3 -m venv venv            # skip if venv/ already exists
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API docs: http://127.0.0.1:8000/docs

Run a single worker only. Each worker would hold its own data.

## Test

```bash
python -m pytest
```

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `APP_TIMEZONE` | `Asia/Kolkata` | Time zone used in responses and the `date` filter |
| `SEED_DATA` | `true` | Load sample events at startup |

## Try it

```bash
# 1. Create a student and copy the returned id
curl -X POST http://127.0.0.1:8000/api/v1/users -H 'Content-Type: application/json' \
  -d '{"name":"Asha","email":"asha@example.edu","roll_number":"CS1","department":"CSE","year":3,"phone":"9876543210"}'

# 2. Pick an event id
curl http://127.0.0.1:8000/api/v1/events

# 3. Register
curl -X POST http://127.0.0.1:8000/api/v1/events/EVENT_ID/registrations \
  -H 'Content-Type: application/json' -d '{"user_id":"USER_ID"}'
```
