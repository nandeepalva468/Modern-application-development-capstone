# NetPulse Device API

NetPulse is a FastAPI-based Device Management and Monitoring API with comprehensive structured JSON logging and request tracing.

## Features

- **Device Management**: Register, retrieve, and manage IoT devices
- **Status Tracking**: Track device online/offline status with automatic alert generation
- **Structured Logging**: JSON-formatted logs with request tracing and sensitive field redaction
- **Request Tracing**: Request ID tracking across all API calls for end-to-end tracing
- **Alert Management**: Automatic alert generation for device state transitions
- **Comprehensive Testing**: 46+ integration and unit tests with 100% pass rate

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

The app creates a local SQLite database (`netpulse.db`) on startup. Devices and alerts persist across restarts.

### Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run only integration tests
pytest tests/test_integration_testclient.py -v

# Run with log output
pytest tests/ -v --log-level=INFO
```

## API Endpoints

### Health
- `GET /health` - Check API health status → `{"status": "ok"}`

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
- `GET /alerts/{alert_id}` - Get alert details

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
- `token` → `"***"`
- `api_key` → `"***"`
- `authorization` → `"***"`
- `secret` → `"***"`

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
│   ├── main.py                      # FastAPI application & exception handlers
│   ├── logging_config.py            # Structlog configuration with JSON output
│   ├── models.py                    # Pydantic request/response schemas
│   ├── db/
│   │   ├── database.py              # SQLAlchemy engine and session setup
│   │   └── models.py                # SQLAlchemy ORM models (DeviceRow, AlertRow)
│   ├── middleware/
│   │   └── request_id.py            # Request ID middleware (extract/generate & trace)
│   ├── routes/
│   │   ├── devices.py               # Device endpoints with business logging
│   │   ├── alerts.py                # Alert endpoints
│   │   └── health.py                # Health check endpoint
│   ├── services/
│   │   ├── device_service.py        # Device business logic and alert creation
│   │   └── device_repository.py     # Device data access
│   └── alerts/
│       └── offline_alerts.py        # Alert rules (online→offline triggers alert)
├── tests/
│   ├── conftest.py                  # Pytest configuration and fixtures
│   ├── test_integration_testclient.py    # 16 integration tests with TestClient
│   ├── test_sqlite_api.py           # 30+ SQLite API endpoint tests
│   └── test_database.py             # Database ORM tests
├── requirements.txt                 # Python dependencies
├── pytest.ini                       # Pytest configuration (log_level=INFO)
├── netpulse.db                      # SQLite database (created on first run)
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
# Full test suite (46+ tests)
pytest tests/ -v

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
- Ensure all 46+ tests pass: `pytest tests/ -v`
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
