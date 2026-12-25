# PRD: College Fest Registration Backend

## 1. Overview

A REST API, built with FastAPI, where students browse fest events and games and register for them. Every event has a limited number of seats. This version is backend only, with **no database and no authentication**. Both will be added later.

### Goals
- Students can create a profile, find events, register, and cancel.
- An event is never overbooked, even when many students register at the same moment.
- When an event is full, students can join a waitlist and are moved up automatically.
- Organisers can manage events and see who registered.

### Out of scope (v1)
Database, authentication and roles, frontend, payments, team registration, email/SMS notifications, QR check-in, certificates.

### What this means in v1
- **Data is held in memory** and is lost whenever the server restarts.
- **The app runs as a single process** (one Uvicorn worker). Several workers would each keep separate data and could overbook.
- **Callers are not verified.** Anyone can act as any user by sending their `user_id`, and anyone can call the admin routes. Do not expose this version publicly or load real student data into it.

## 2. Users

| Who | Does |
|---|---|
| Student | Creates a profile, browses events, registers, cancels, views own registrations |
| Organiser | Manages events, views participants, exports lists |

These are not enforced in v1. Organiser routes sit under `/admin` so they can be protected later without changing paths.

## 3. Business rules

1. **Seats:** confirmed registrations can never exceed an event's capacity.
2. **One per event:** a student can hold only one active (confirmed or waitlisted) registration per event. After cancelling, they can register again.
3. **Waitlist:** registering for a full event creates a `waitlisted` registration, ordered by the time of registration.
4. **Promotion:** when a confirmed seat is freed or capacity is increased, the earliest waitlisted students become confirmed.
5. **Time clash:** a student cannot hold active registrations (confirmed or waitlisted) for two events whose times overlap. An event ending at 2:00 does not clash with one starting at 2:00.
6. **Window:** registration and cancellation are allowed only while the event is `published` and before its registration deadline.
7. **Event cancellation:** cancelling an event cancels all of its registrations.
8. **Capacity changes:** capacity cannot be set below the current confirmed count.
9. **Rescheduling:** an event cannot be moved to a time that clashes for a registered student.

Event statuses: `draft` → `published` → `cancelled`. Only a draft can be deleted.

## 4. Data model

These are Pydantic models kept in in-memory dictionaries, keyed by id.

**User**

| Field | Type | Notes |
|---|---|---|
| id | UUID | |
| name | string | |
| email | string | unique, stored lowercase |
| roll_number | string | unique |
| department | string | |
| year | int | 1–5 |
| phone | string | |
| created_at | datetime | |

**Event**

| Field | Type | Notes |
|---|---|---|
| id | UUID | |
| title | string | |
| description | string | |
| category | enum | `game`, `technical`, `cultural`, `sports`, `workshop` |
| venue | string | |
| starts_at, ends_at | datetime with time zone | `ends_at` > `starts_at` |
| registration_deadline | datetime with time zone | not after `starts_at` |
| capacity | int | greater than 0 |
| status | enum | `draft`, `published`, `cancelled` |
| created_at, updated_at | datetime | |

**Registration**

| Field | Type | Notes |
|---|---|---|
| id | UUID | |
| user_id | UUID | |
| event_id | UUID | |
| status | enum | `confirmed`, `waitlisted`, `cancelled` |
| registered_at | datetime | sets waitlist order |
| cancelled_at | datetime | optional |

Seats left and waitlist size are calculated from the registrations, not stored.

## 5. API specification

Base path: `/api/v1`. Requests and responses are JSON, except the CSV export.

### 5.1 Users

| Method | Path | Purpose |
|---|---|---|
| POST | `/users` | Create a student profile and return its `id` |
| GET | `/users/{user_id}` | View a profile |
| PATCH | `/users/{user_id}` | Update name, phone, department, year |
| GET | `/users/{user_id}/registrations` | List a student's registrations, with status and waitlist position |

### 5.2 Events

| Method | Path | Purpose |
|---|---|---|
| GET | `/events` | List published events |
| GET | `/events/{event_id}` | Event details with seats left and waitlist size |

`GET /events` query parameters: `category`, `date`, `search` (title), `available_only`, `page` (default 1), `limit` (default 20, max 100). Sorted by `starts_at`.

### 5.3 Registrations

| Method | Path | Purpose |
|---|---|---|
| POST | `/events/{event_id}/registrations` | Take a seat, or join the waitlist if full. Body: `user_id` |
| DELETE | `/events/{event_id}/registrations/{user_id}` | Cancel a registration or leave the waitlist |

### 5.4 Admin

| Method | Path | Purpose |
|---|---|---|
| POST | `/admin/events` | Create an event (starts as draft) |
| GET | `/admin/events` | List all events, including drafts and cancelled |
| PATCH | `/admin/events/{event_id}` | Edit an event |
| POST | `/admin/events/{event_id}/publish` | Publish a draft |
| POST | `/admin/events/{event_id}/cancel` | Cancel an event and its registrations |
| DELETE | `/admin/events/{event_id}` | Delete a draft |
| GET | `/admin/events/{event_id}/registrations` | List participants, filter by status |
| GET | `/admin/events/{event_id}/registrations/export` | Download participants as CSV |
| DELETE | `/admin/registrations/{registration_id}` | Remove a registration, even after the deadline |
| GET | `/admin/stats` | Totals: students, events, registrations, fill rate per event |

### 5.5 System

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Service health |

### 5.6 Example payloads

`POST /api/v1/users`
```json
{
  "name": "Asha Verma",
  "email": "asha@example.edu",
  "roll_number": "CS21045",
  "department": "CSE",
  "year": 3,
  "phone": "9876543210"
}
```
Returns `201` with the profile, including its `id`.

`GET /api/v1/events/{event_id}`
```json
{
  "id": "7f1c...",
  "title": "BGMI Showdown",
  "category": "game",
  "venue": "Lab 3",
  "starts_at": "2027-02-12T10:00:00+05:30",
  "ends_at": "2027-02-12T13:00:00+05:30",
  "registration_deadline": "2027-02-10T23:59:00+05:30",
  "capacity": 100,
  "seats_left": 0,
  "waitlist_count": 7,
  "status": "published"
}
```

`POST /api/v1/events/{event_id}/registrations`
```json
{ "user_id": "c31d..." }
```
Returns `201`:
```json
{
  "registration_id": "a92b...",
  "event_id": "7f1c...",
  "status": "waitlisted",
  "waitlist_position": 8
}
```

## 6. Errors

All errors use one format:
```json
{ "error": { "code": "TIME_CLASH", "message": "This event overlaps with Chess Open." } }
```

| HTTP | Code | When |
|---|---|---|
| 404 | `NOT_FOUND` | User, event, or registration does not exist, or a draft is requested on a public route |
| 409 | `EMAIL_TAKEN`, `ROLL_NUMBER_TAKEN` | Duplicate profile |
| 409 | `ALREADY_REGISTERED` | Active registration already exists |
| 409 | `TIME_CLASH` | Overlaps another registration, or a new event time would |
| 409 | `REGISTRATION_CLOSED` | Deadline passed or event not published |
| 409 | `CAPACITY_TOO_LOW` | Capacity below confirmed count |
| 409 | `INVALID_STATUS` | Action not allowed in the event's current status |
| 422 | `VALIDATION_ERROR` | Bad input |

## 7. Seat concurrency (most important requirement)

If 1 seat is left and 50 students register together, exactly 1 is confirmed and 49 are waitlisted.

With in-memory storage, a single shared `asyncio.Lock` guards every operation that changes registrations or capacity:
1. Acquire the lock.
2. Check status, deadline, duplicate, and time clash.
3. If confirmed registrations are below capacity, add `confirmed`. Otherwise add `waitlisted`.
4. Release the lock.

Cancellation, admin removal, and capacity changes use the same lock and promote from the waitlist before releasing it. Promotion needs no clash check, because waitlisted registrations already count toward clashes.

## 8. Non-functional requirements

- **Reliability:** no overbooking under any load.
- **Swappable storage:** routes and services reach data only through a storage layer, so a database can replace it without changing the API.
- **Seed data:** a few sample events are loaded at startup, since data does not survive a restart.
- **Time:** stored in UTC, returned as ISO 8601 with offset (`Asia/Kolkata` by default).
- **Docs:** Swagger UI at `/docs`.
- **Logging:** log every request, and every registration, cancellation, and promotion.

## 9. Tech stack

FastAPI, Python 3.12 or newer, Pydantic v2, Uvicorn, pytest with httpx.

```
app/
  main.py
  core/        config, errors
  storage/     in-memory store and seed data
  schemas/     data, request and response models
  api/v1/      users, events, registrations, admin
  services/    registration and waitlist logic
tests/
requirements.txt
```

## 10. Milestones

| # | Deliverable |
|---|---|
| 1 | Project setup, in-memory store, error format, health check |
| 2 | User profiles |
| 3 | Admin event management, public event listing, seed data |
| 4 | Registration, cancellation, waitlist, clash check |
| 5 | Participant lists, CSV export, stats |
| 6 | Tests |

## 11. Acceptance criteria

- All endpoints in section 5 work and appear in `/docs`.
- A test with 50 simultaneous registrations for 1 seat confirms exactly 1.
- Cancelling a confirmed seat promotes the first waitlisted student.
- Duplicate, clashing, and late registrations are rejected with the codes in section 6.

## 12. Later

1. **Database:** PostgreSQL with SQLAlchemy and Alembic, with row locks replacing the in-memory lock.
2. **Authentication:** sign-up, login, JWT, and student/admin roles. `user_id` will come from the token instead of the request.
3. **Other:** team events, paid registration, notifications, QR check-in, certificates.
