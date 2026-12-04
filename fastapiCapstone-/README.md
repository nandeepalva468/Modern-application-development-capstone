# NetPulse Device API

NetPulse is a FastAPI-based Device Management and Monitoring API with comprehensive structured JSON logging and request tracing.

## Features

- **Device Management**: Register, retrieve, and manage IoT devices
- **Status Tracking**: Track device online/offline status with automatic alert generation
- **Structured Logging**: JSON-formatted logs with request tracing and sensitive field redaction
- **Request Tracing**: Request ID tracking across all API calls for end-to-end tracing
- **Alert Management**: Automatic alert generation for device state transitions
- **Comprehensive Testing**: Backend suite currently has 104 passing tests

## Authentication and authorization

`POST /auth/login` checks Argon2 password hashes and returns a 30-minute HS256
bearer token. `GET /auth/me` returns the authenticated user's profile without
the stored password hash. Tokens require a subject, issue time, and expiration;
each request checks that the account is active, that the token matches the
account's current password hash, and reads its current role from SQLite.
Tokens issued before account-bound token validation was added must sign in
again. Authentication failures are generic 401 responses; non-admin writes
return 403.

No users are seeded or created automatically. Provision the first admin through
a trusted administrative process before using the protected API; there is no
public registration endpoint. Once signed in, an admin can create and delete
users and change their admin/viewer roles from **Manage users**. A generated initial
password is displayed only once; share it securely before dismissing it or
leaving the page. Password reset is not currently available. Admins cannot
remove their own admin role or delete their own account. Deletion is permanent,
requires confirmation in the dashboard, and invalidates the deleted user's
tokens, including if the username is later reused.

On startup, if no `JWT_SECRET_KEY` is configured, a strong random key is
generated and saved in `fastapiCapstone-/.env` with owner-only permissions.
The `.env` file is ignored by Git. `.env.example` contains placeholders, not a
usable key. Set `CORS_ORIGINS` to a comma-separated list of exact frontend
origins when changing the local Vite defaults.

### React dashboard

Start the API, then run the frontend from the repository root:

```bash
cd ../frontend
cp .env.example .env.local
npm install
npm run dev
```

The Vite app calls the backend directly using `VITE_API_BASE_URL` (default
`http://127.0.0.1:8000`) and the API's root routes; there is no proxy prefix.
The backend's local CORS origins include both `http://localhost:5173` and
`http://127.0.0.1:5173`. Sign-in is available only for accounts provisioned
through a trusted process. The JWT and profile remain in memory for the active
page session only; logout clears them and the dashboard state. Admin accounts
see device registration and status controls, while viewers have read-only
controls. Admins also have access to user management. The API remains the
authorization boundary.

## Running NetPulse

### Prerequisites
- Python 3.14+
- SQLite3
- FastAPI, Uvicorn, SQLAlchemy

### Installation

```bash
# Clone or navigate to the project
cd fastapiCapstone-

# Create and activate virtual environment (if needed)
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Starting the Server

**Development Mode (with auto-reload):**
```bash
python -m uvicorn app.main:app --reload
```
- Accessible at: http://127.0.0.1:8000
- API Documentation at: http://127.0.0.1:8000/docs
- ReDoc at: http://127.0.0.1:8000/redoc

**Production Mode:**
```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The app creates a local SQLite database (`netpulse.db`) on startup. Devices and
alerts persist across restarts. Configure a production signing secret and CORS
origins through the deployment environment, and deploy behind HTTPS and
appropriate request-rate controls.

### Running Tests

```bash
# Run all tests
python -m pytest -q

# Run only integration tests
pytest tests/test_integration_testclient.py -v

# Run with log output
pytest tests/ -v --log-level=INFO
```

## API Endpoints

### Authentication
- `POST /auth/login` - Exchange username/password for an access token
- `GET /auth/me` - Return the current user's safe profile (authentication required)

### Health
- `GET /health` - Check API health status → `{"status": "ok"}`

### Route access

| Access | Routes |
| --- | --- |
| Public | `POST /auth/login`, `GET /health`, `/docs`, `/redoc`, `/openapi.json` |
| Active user (viewer or admin) | `GET /auth/me`; `GET /devices`, `/devices/summary`, `/devices/{device_id}`, `/devices/{device_id}/probe`; `GET /alerts`; `GET /analytics/devices` |
| Admin only | `POST /devices`; `PATCH /devices/{device_id}/status`; `GET /users`, `POST /users`, `PATCH /users/{user_id}/role`, `DELETE /users/{user_id}` |

### User management

- `GET /users` — list safe user profiles (admin only)
- `POST /users` — create an active user using `{"username": "...", "role": "viewer"}` or role `admin` (admin only). The response contains the generated initial `password` once and is marked `Cache-Control: no-store`; it never includes a password hash.
- `PATCH /users/{user_id}/role` — set `{"role": "admin"}` or `{"role": "viewer"}` (admin only). A user cannot remove their own admin role; role changes are enforced on the target's next request, including for existing tokens.
- `DELETE /users/{user_id}` — permanently delete another user (admin only). Returns 409 for self-deletion and 404 for a missing user; the deleted user's existing tokens can no longer be used.

### Devices
- `GET /devices` - List all devices
- `POST /devices` - Register a new device (returns 201)
  ```json
  {
    "device_id": "router-01",
    "name": "Main Router",
    "device_type": "router",
    "ip_address": "192.168.1.10",
    "status": "online"  // optional, defaults to "online"
  }
  ```
- `GET /devices/{device_id}` - Get device details
- `PATCH /devices/{device_id}/status` - Update device status (returns 200)
  ```json
  {
    "status": "online"  // "online" or "offline"
  }
  ```
- `GET /devices/summary` - Get device totals, status counts, and device types
- `GET /devices/{device_id}/probe` - Simulate device probe

### Alerts
- `GET /alerts` - List all alerts (created when device goes online→offline)

### Hands-on 7: safe demo alerts, JOIN and HAVING

The actual tables are `devices(device_id, name, device_type, ip_address, status)`
and `alerts(id, device_id, message, timestamp)`. The analytics repository joins
`alerts.device_id = devices.device_id` explicitly; SQLite has no declared foreign
key and the ORM has no `relationship()`. Being offline alone does not create an
alert: the normal application creates one on an online-to-offline transition.

Run from this backend directory using the existing Python environment:

```bash
# macOS/Linux; choose EXISTING router, switch and server IDs, in that order.
venv/bin/python -m scripts.seed_demo_alerts seed \
  --devices branch-router-02 cisco-edge-switch-01 app-server-01

# Repeat the identical command: inserted_ids is empty; existing_ids has four IDs.
venv/bin/python -m scripts.seed_demo_alerts seed \
  --devices branch-router-02 cisco-edge-switch-01 app-server-01

# Reversible cleanup: deletes ONLY the four exact reserved demo messages.
venv/bin/python -m scripts.seed_demo_alerts cleanup

venv/bin/python -m pytest -q
```

With an activated environment, use `python` instead of `venv/bin/python`, including
on Windows. `--db PATH` overrides the database; its default is this backend's
`netpulse.db`, independent of the shell working directory. `--backup-dir PATH`
overrides the default ignored `backups/` directory.

Every invocation checks the existing schema, takes a consistent SQLite online
backup with a unique filename, checks backup integrity, and only then starts a
write transaction. The JSON result prints the backup path and inserted, existing,
or deleted alert IDs. Missing databases/tables are never created. Invalid targets,
conflicting markers, or backup failures stop with an error and no record changes.

The four full messages in `scripts/seed_demo_alerts.py:DEMO_MESSAGES` are reserved
for this seed. They are visibly marked `[DEMO NetPulse Hands-on 7: n/4]`. The router
receives two events and the switch/server receive one each. Existing demo IDs,
timestamps, and messages are retained on repeat runs. Concurrent seed checks are
serialized; no index or schema change is needed. Cleanup matches the four complete
messages, not a broad `DEMO` prefix, and never modifies device rows or other alerts.
To change target devices, clean up first, then seed with the new IDs.

Validate `GET /analytics/devices` in Swagger and reload the dashboard:

- INNER JOIN associates each demo alert with its actual device name.
- LEFT OUTER JOIN plus `COUNT(alerts.id)` includes devices with no alerts as zero.
- GROUP BY counts alerts for each device without multiplying device summary totals.
- HAVING `COUNT(alerts.id) >= 2` selects the router with two demo alerts (and any
  other devices already having repeated alerts).
- The latest-alert subquery returns one newest event per existing device with
  alerts; timestamps are ordered as instants, with higher alert ID breaking ties.

There are **four new demo alerts**, not necessarily four total alerts: pre-existing
alerts remain. Total/online/offline device counts must not change after seeding.
Use demo cleanup rather than restoring the whole backup to undo this activity;
restoring a snapshot would discard any legitimate records created afterward.

From the repository root, after reviewing changes and passing validation:

```bash
git diff --check
# Stage reviewed Hands-on 7 source files explicitly, then commit with attribution.
git commit -m "capstone 7 completed" \
  -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
git tag -a hands-on-07-completed -m "NetPulse Hands-on 7 validated"
git archive --format=zip --prefix=NetPulse_HandsOn07/ \
  --output=NetPulse_HandsOn07_Source.zip hands-on-07-completed
```

The root `.gitattributes` excludes local databases, secrets/configuration,
dependencies, caches, backups and build outputs from `git archive`, including
previously tracked Python bytecode. The safe `.env.example` remains included.
The ZIP contains committed source only; backups and evidence stay local.

Device types are `router`, `switch`, or `server`; IP addresses must be IPv4. Device names are trimmed and must not be blank. For local React development, CORS allows `http://localhost:5173` and `http://127.0.0.1:5173`; other browser origins are not allowed.

### Device search and filtering

`GET /devices` accepts these optional query parameters:

| Parameter | Behavior |
| --- | --- |
| `search` | Case-insensitive partial match across `device_id`, `name`, or `ip_address`. Uses SQL LIKE semantics (`%` and `_` are wildcards); an empty string matches all devices. |
| `status` | Exact match: `online` or `offline`. |
| `device_type` | Exact match: `router`, `switch`, or `server`. |
| `limit` | Integer from 1 to 100. Without a limit or positive offset, returns all matches. |
| `offset` | Nonnegative integer, default 0. A positive offset without a limit uses a page size of 50. |

Search and filters are combined with AND. Results are ordered by `device_id`
ascending before applying offset and limit. Successful responses remain JSON
arrays (`200`), including `[]` for no matches. Invalid filter values or pagination
bounds return `422` with field-specific validation details.

Examples:

```text
GET /devices?search=cisco
GET /devices?status=offline
GET /devices?device_type=switch
GET /devices?search=Branch&status=offline&device_type=router
GET /devices?status=online&limit=10&offset=0
```

### Read-only device analytics

`GET /analytics/devices` returns `200` with global device and alert analytics.
It uses the same scoped SQLite session, structured request logging, and
`X-Request-ID` middleware as existing endpoints. It does not update records.

The actual tables are:

- `devices(device_id, name, device_type, ip_address, status)`, with `device_id`
  as the primary key.
- `alerts(id, device_id, message, timestamp)`, with `id` as the primary key.
  `timestamp` is stored as ISO datetime text by `AlertTimestamp`.

There is no declared foreign key or ORM relationship; queries explicitly join
`alerts.device_id = devices.device_id`.

Response semantics:

- Device totals are derived from SQL `COUNT` / `GROUP BY device_type, status`,
  independently of alert joins to avoid counting a device more than once.
- `devices_by_type` always includes router, switch, and server, including zero
  counts. `devices_by_type_and_status` lists only groups that exist, sorted by
  device type and status.
- `total_alerts` counts every alert, including any legacy orphan alerts.
- `alert_counts_per_device` uses a LEFT OUTER JOIN and `COUNT(alerts.id)` so
  devices with no alerts have count 0. Results are ordered by device ID.
- `repeated_alert_devices` uses an INNER JOIN, GROUP BY, and `HAVING COUNT >= 2`.
  Results are ordered by alert count descending, then device ID.
- `latest_alerts` returns one latest alert for each existing device with alerts,
  newest first. A correlated NOT EXISTS subquery uses AND/OR conditions to
  eliminate older alerts. SQLite `julianday(timestamp)` compares timestamps in
  UTC (naive legacy timestamps are treated as UTC); equal values at SQLite's
  millisecond precision are resolved by larger alert ID. Original timestamp
  values remain unchanged in the response.
- Orphans are excluded from the joined device lists. Empty databases return
  zero totals and empty lists. Devices without alerts are omitted from
  `latest_alerts` and `repeated_alert_devices`, not from the per-device counts.

Example response for one offline router with two alerts:

```json
{
  "total_devices": 1,
  "online_count": 0,
  "offline_count": 1,
  "devices_by_type": {"router": 1, "switch": 0, "server": 0},
  "devices_by_type_and_status": [
    {"device_type": "router", "status": "offline", "count": 1}
  ],
  "total_alerts": 2,
  "alert_counts_per_device": [
    {"device_id": "router-01", "name": "Main Router", "alert_count": 2}
  ],
  "repeated_alert_devices": [
    {"device_id": "router-01", "name": "Main Router", "alert_count": 2}
  ],
  "latest_alerts": [
    {
      "id": 2,
      "device_id": "router-01",
      "message": "Device router-01 went offline.",
      "timestamp": "2026-12-01T09:00:00Z"
    }
  ]
}
```

`EXPLAIN QUERY PLAN` on the existing 22-device / 4-alert database showed device
and alert scans for aggregate queries, a temporary B-tree for grouping/sorting,
use of the existing device primary-key index for INNER JOINs, and an automatic
covering index on `alerts.device_id` for the LEFT JOIN. The latest-alert query
uses a correlated scalar subquery that scans candidate alerts. No permanent
index was added: the current data volume does not justify a schema change.
Revisit an alert-device/time index and the latest-alert strategy if alert volume
grows; these read-only queries currently prioritize the existing schema.

## Structured Logging

NetPulse uses **structlog** to output structured JSON logs. Each log entry contains standardized fields for easy parsing and correlation.

### Sample Log Output

When running the server, each request produces JSON logs like:

```json
{"event": "device_registration_requested", "device_id": "router-01", "request_id": "abc123def456", "level": "info", "timestamp": "2026-12-01T09:27:22.294972Z"}
{"event": "device_registered", "device_id": "router-01", "request_id": "abc123def456", "level": "info", "timestamp": "2026-12-01T09:27:22.295000Z"}
{"event": "device_status_changed", "device_id": "router-01", "new_status": "offline", "request_id": "xyz789", "level": "info", "timestamp": "2026-12-01T09:28:00.123456Z"}
{"event": "offline_alert_created", "device_id": "router-01", "request_id": "xyz789", "level": "info", "timestamp": "2026-12-01T09:28:00.124000Z"}
{"event": "request_completed", "method": "PATCH", "path": "/devices/router-01/status", "status_code": 200, "duration_ms": 5.42, "request_id": "xyz789", "level": "info", "timestamp": "2026-12-01T09:28:00.125000Z"}
```

### Standard Log Fields

| Field | Type | Description |
|-------|------|-------------|
| `event` | string | Event name (e.g., "device_registered", "request_completed") |
| `level` | string | Log level: "info", "warning", "error" |
| `timestamp` | string | ISO 8601 timestamp in UTC |
| `request_id` | string | Unique request identifier for end-to-end tracing (auto-generated or from X-Request-ID header) |
| `device_id` | string | Identifies the device being operated on (safe to log) |
| `method` | string | HTTP method (GET, POST, PATCH, etc.) |
| `path` | string | Request path without query string |
| `status_code` | int | HTTP response status code |
| `duration_ms` | float | Request duration in milliseconds |
| `error_type` | string | Error type for domain errors (e.g., "DeviceAlreadyExists") |

### Business Events

#### Device Registration Requested
```json
{"event": "device_registration_requested", "device_id": "router-01", "request_id": "...", "level": "info"}
```

#### Device Registered
```json
{"event": "device_registered", "device_id": "router-01", "request_id": "...", "level": "info"}
```

#### Device Status Changed
```json
{"event": "device_status_changed", "device_id": "router-01", "new_status": "offline", "request_id": "...", "level": "info"}
```

#### Offline Alert Created
```json
{"event": "offline_alert_created", "device_id": "router-01", "request_id": "...", "level": "info"}
```

#### Request Completed
```json
{"event": "request_completed", "method": "PATCH", "path": "/devices/router-01/status", "status_code": 200, "duration_ms": 5.42, "request_id": "...", "level": "info"}
```

#### Error Events (Warning Level)
```json
{"event": "device_conflict", "error_type": "DeviceAlreadyExists", "device_id": "router-01", "request_id": "...", "level": "warning"}
```

## Request Tracing

### Understanding `request_id` vs `device_id`

**`request_id`** (Unique per HTTP request):
- Either extracted from the `X-Request-ID` header (1-64 characters, alphanumeric + underscore/hyphen)
- Or auto-generated as a 32-character lowercase hex string (UUID format)
- Included in ALL log entries for that request
- Included in HTTP response headers
- **Purpose**: End-to-end tracing of a single request across the system

**`device_id`** (Identifies the device):
- Specified when registering a device (e.g., "router-01")
- Included in logs related to that device
- NOT unique per request (same device appears in multiple requests)
- **Purpose**: Filtering logs and events by specific device

### Example: Tracing a Device Status Change

Make a request with custom X-Request-ID:
```bash
curl -X PATCH http://127.0.0.1:8000/devices/router-01/status \
  -H "X-Request-ID: op-transition-401" \
  -H "Content-Type: application/json" \
  -d '{"status": "offline"}'
```

**Response includes:**
```
X-Request-ID: op-transition-401
```

**All related log events contain:**
```json
{
  "request_id": "op-transition-401",
  "device_id": "router-01"
}
```

You can correlate all events for this request by filtering for `request_id: "op-transition-401"`:

```bash
# Parse logs and correlate by request_id
grep 'op-transition-401' server.log | jq .

# Expected events in order:
# 1. device_status_changed
# 2. offline_alert_created (if online→offline)
# 3. request_completed
```

## Logging Levels and Usage

NetPulse uses three log levels, each indicating the severity and type of event:

### INFO Level
Used for normal operational events:
- ✓ Device registration
- ✓ Device status changes
- ✓ Alert creation
- ✓ Successful request completion

**When to log INFO:**
- Normal workflow events
- Successful operations
- State transitions
- Request completions with 2xx status codes

**Example:**
```json
{"event": "device_registered", "device_id": "router-01", "level": "info"}
{"event": "request_completed", "status_code": 200, "level": "info"}
```

### WARNING Level
Used for domain errors (expected failure cases):
- ✓ Device not found (404)
- ✓ Device already exists (409)
- ✓ Duplicate registration attempts

**When to log WARNING:**
- Recoverable errors
- Expected failure cases
- Business rule violations
- Request completions with 4xx status codes

**Example:**
```json
{"event": "device_conflict", "error_type": "DeviceAlreadyExists", "device_id": "router-01", "level": "warning"}
{"event": "request_completed", "status_code": 409, "level": "warning"}
```

### ERROR Level
Used for unexpected exceptions:
- ✓ Database connection errors
- ✓ Unhandled exceptions
- ✓ System errors
- ✓ Request completions with 5xx status codes

**When to log ERROR:**
- Unexpected failures
- Unrecoverable errors
- System exceptions
- Stack traces

**Example:**
```json
{"event": "unhandled_exception", "error_type": "DatabaseError", "level": "error", "traceback": "..."}
```

## Safe Logging Rules

NetPulse follows strict security practices. When adding features or logging, follow these rules:

### ✓ SAFE to Log
- Device IDs: `"device_id": "router-01"`
- Device names: `"name": "Main Router"`
- Status values: `"status": "offline"`
- IP addresses: `"ip_address": "192.168.1.1"` (private networks)
- Event names and timestamps
- Request metrics (duration, status code, method, path without query string)
- Error types: `"error_type": "DeviceNotFound"` (not raw messages)
- HTTP methods and status codes

### ✗ NEVER Log
- Request/response bodies or payloads
- Database connection URLs or credentials
- Authentication tokens or API keys
- Passwords or secrets
- Personal data (emails, phone numbers)
- Raw exception messages (they may contain secrets)
- Query strings (they may contain sensitive data)
- Request headers with auth tokens
- Internal system paths or configuration details

### Automatic Redaction (Last-Resort Safety Net)

NetPulse includes a redaction processor that automatically replaces values for these field names (case-insensitive):
- `password` → `"***"`
- `hashed_password` → `"***"`
- `token` → `"***"`
- `access_token` → `"***"`
- `refresh_token` → `"***"`
- `api_key` → `"***"`
- `authorization` → `"***"`
- `secret` → `"***"`
- `jwt_secret_key` → `"***"`

**Important**: This is a last-resort safety net only. **Developers must still avoid logging whole bodies or personal data.** The redaction processor catches accidental includes of these fields but cannot protect against logging entire request bodies or other sensitive structures.

## Architecture: Synchronous SQLAlchemy with ASGI

NetPulse uses a **synchronous SQLAlchemy ORM with Uvicorn's ASGI framework**. This combination works well for many use cases but has important implications to understand:

### How It Works
1. Each HTTP request gets a dependency-injected SQLAlchemy Session
2. Routes use synchronous ORM queries (no `await`)
3. Uvicorn runs the synchronous code in a thread pool (default: 10 workers)
4. Database commits on success, rolls back on failure

### Trade-offs

**Advantages:**
- ✓ Simpler code (no `async/await` complexity)
- ✓ Full SQLAlchemy ORM features available
- ✓ Works well for small-to-moderate load
- ✓ Easy to debug (synchronous stack traces)
- ✓ Good for I/O-bound operations with low-to-moderate concurrency

**Limitations:**
- ✗ Each request holds a database connection (limits concurrency)
- ✗ Blocking I/O in async context (not ideal for high throughput)
- ✗ Limited to ~10 concurrent database operations by default
- ✗ No built-in support for connection pooling tuning

### Performance Characteristics

| Metric | Synchronous ORM | Async ORM |
|--------|-----------------|-----------|
| Concurrent Users | < 500 | 500+ |
| Connection Limit | Moderate | High |
| Throughput | Low-Moderate | High |
| Code Complexity | Low | High |
| Debugging | Easy | Harder |

### When Current Architecture Works
- ✓ Internal APIs with < 500 concurrent users
- ✓ Departmental applications
- ✓ Proof-of-concepts and MVPs
- ✓ Systems with low-latency database (local/LAN)
- ✓ Moderate request volume (< 1000 req/sec)

### When to Migrate to Async

Consider migrating to async SQLAlchemy when:
- ✗ Production systems with > 500 concurrent users
- ✗ High-throughput APIs (> 1000 req/sec)
- ✗ High-latency database operations (remote DB, complex queries)
- ✗ Real-time event streaming or WebSocket requirements
- ✗ Microservices architecture with many external API calls

### Migration Strategy (If Needed)

To migrate to async SQLAlchemy:

1. **Install async driver:**
   ```bash
   pip install asyncpg  # for PostgreSQL
   # or aiosqlite for SQLite (limited production use)
   ```

2. **Update database connection:**
   ```python
   # Before (synchronous)
   engine = create_engine("sqlite:///netpulse.db")
   
   # After (asynchronous)
   engine = create_async_engine("postgresql+asyncpg://user:pass@host/db")
   SessionLocal = sessionmaker(engine, class_=AsyncSession)
   ```

3. **Update routes:**
   ```python
   # Before
   def get_device(device_id: str):
       return service.get_device(device_id)
   
   # After
   async def get_device(device_id: str):
       return await service.get_device(device_id)
   ```

4. **Update service layer:**
   ```python
   # All database queries need `await`
   device = await session.execute(select(DeviceRow).where(...))
   ```

For now, the synchronous architecture is appropriate and maintainable for NetPulse's use case.

## Project Structure

```
fastapiCapstone-/
├── app/
│   ├── main.py                      # FastAPI application, CORS, and exception handlers
│   ├── config.py                    # Signing-key and CORS configuration
│   ├── auth.py                      # Bearer-token and admin dependencies
│   ├── security.py                  # Argon2 password and JWT helpers
│   ├── models.py                    # Device and alert Pydantic schemas
│   ├── schemas.py                   # Login, user-response, and token-response schemas
│   ├── dependencies.py              # Session, service, and repository dependencies
│   ├── events.py                    # Offline alert creation
│   ├── logging_config.py            # Structlog configuration and sensitive-field redaction
│   ├── db/
│   │   ├── database.py              # SQLAlchemy engine and session setup
│   │   └── models.py                # DeviceRow, AlertRow, and UserRow
│   ├── middleware/
│   │   └── request_id.py            # Request ID middleware and request tracing
│   ├── repositories/
│   │   ├── contracts.py              # Repository interfaces
│   │   ├── sqlalchemy_device_repository.py
│   │   └── sqlalchemy_analytics_repository.py
│   ├── routes/
│   │   ├── devices.py               # Device endpoints
│   │   ├── alerts.py                # Alert listing
│   │   ├── analytics.py             # Device analytics
│   │   ├── auth.py                  # Login and current-user profile
│   │   └── health.py                # Health check endpoint
│   ├── services/
│   │   ├── device_service.py        # Device business logic
│   │   └── probe.py                 # Simulated device probe
├── tests/
│   ├── test_auth.py                 # Isolated authentication and access-control tests
│   ├── test_database.py             # Database and startup lifecycle tests
│   ├── test_sqlite_api.py           # SQLite API integration tests
│   └── test_user_model.py           # User persistence and safe schema tests
├── requirements.txt                 # Python dependencies
├── .env.example                     # Placeholder-only local configuration
├── pytest.ini                       # Pytest configuration (log_level=INFO)
├── netpulse.db                      # SQLite database (created on first run)
├── SECURITY_ASSESSMENT.md           # Scoped security assessment
└── README.md                        # This file
```

## Examples

### Register a Device
```bash
curl -X POST http://127.0.0.1:8000/devices \
  -H "Content-Type: application/json" \
  -d '{
    "device_id": "router-01",
    "name": "Main Router",
    "device_type": "router",
    "ip_address": "192.168.1.10"
  }'

# Response: 201 Created
# {
#   "device_id": "router-01",
#   "name": "Main Router",
#   "device_type": "router",
#   "ip_address": "192.168.1.10",
#   "status": "online"
# }
```

### Update Device Status with Tracing
```bash
curl -X PATCH http://127.0.0.1:8000/devices/router-01/status \
  -H "X-Request-ID: op-transition-123" \
  -H "Content-Type: application/json" \
  -d '{"status": "offline"}'

# Response: 200 OK
# X-Request-ID: op-transition-123
# {
#   "device_id": "router-01",
#   "status": "offline"
# }

# This generates:
# - device_status_changed event
# - offline_alert_created event
# - request_completed event
# All with request_id="op-transition-123"
```

### List Alerts
```bash
curl http://127.0.0.1:8000/alerts

# Response: 200 OK
# [
#   {
#     "alert_id": 1,
#     "device_id": "router-01",
#     "message": "Device router-01 went offline.",
#     "created_at": "2026-12-01T09:28:00.123456+00:00"
#   }
# ]
```

### Parse JSON Logs
```bash
# Start server and capture JSON logs
python -m uvicorn app.main:app --reload 2>&1 | grep -E '^\{' | jq .

# Filter by request_id
grep 'op-transition-123' server.log | jq . | grep -E 'event|request_id'

# Filter by event type
grep '"event":"device_registered"' server.log | jq .

# Count events
grep '"event":"request_completed"' server.log | wc -l

# Find warning-level events
grep '"level":"warning"' server.log | jq .
```

## Testing

```bash
# Full test suite (91 tests)
python -m pytest -q

# Integration tests only (16 tests)
pytest tests/test_integration_testclient.py -v

# Single test
pytest tests/test_integration_testclient.py::test_device_online_to_offline_creates_alert -v

# With output capture
pytest tests/ -v -s

# With coverage
pytest tests/ --cov=app --cov-report=html
```

## Troubleshooting

### No JSON Logs Appearing
- Ensure log level is INFO in `pytest.ini`
- Check that uvicorn is not suppressing logs: `--log-level info`
- Verify structlog is outputting JSON: check for `{` at start of logs

### Database Locked
- Ensure only one process accesses the database
- Delete `netpulse.db` and restart to reset

### Port 8000 Already in Use
```bash
kill -9 $(lsof -t -i :8000)
```

### Tests Failing
- Activate virtual environment: `source venv/bin/activate`
- Install dependencies: `pip install -r requirements.txt`
- Run from project root directory
- Check database not locked by another process

## Development

When adding new features:

1. **Create endpoint** in `app/routes/`
2. **Add business logic** in `app/services/device_service.py`
3. **Log with structlog:**
   ```python
   import structlog
   logger = structlog.get_logger()
   logger.info("event_name", device_id="...", other_safe_field="...")
   ```
4. **Never log:**
   - Request bodies
   - Credentials or tokens
   - Personal data
   - Raw exception messages
5. **Add tests** to `tests/test_integration_testclient.py`
6. **Run full suite:** `pytest tests/ -v`
7. **Commit with message** including what was tested

## Contributing

Pull requests welcome! Please:
- Follow safe logging rules (see section above)
- Add integration tests for new endpoints
- Ensure all 91 tests pass: `python -m pytest -q`
- Document API changes in README.md
- Use camelCase for JSON keys (following existing schema)

## Support

For issues or questions:
- Check API docs at http://localhost:8000/docs (when running)
- Review this README for logging and architecture details
- See test examples in `tests/test_integration_testclient.py`
- Check error responses (409 for duplicates, 404 for not found)

## License

Proprietary - NetPulse Device Management System
