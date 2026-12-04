# Logging Safety and Sensitive Data Redaction

## Overview

This application implements structured JSON logging with built-in redaction of sensitive fields. This document explains the safety mechanisms, limitations, and best practices for secure logging.

## Redaction Processor

The structlog redaction processor automatically masks values for sensitive field names before JSON serialization. This is a **last-resort safety net**, not a primary defense against accidental secret exposure.

### Redacted Field Names (Case-Insensitive)

The following field names are automatically redacted with the value `"***"`:
- `password`
- `hashed_password`
- `token`
- `access_token`
- `refresh_token`
- `api_key`
- `authorization`
- `secret`
- `jwt_secret_key`

Field name matching is **case-insensitive**, so `PASSWORD`, `Password`, `password`, and `PaSsWoRd` are all redacted.

### How Redaction Works

```python
import structlog

logger = structlog.get_logger(__name__)

# Sensitive field is automatically redacted
logger.info(
    "login_attempt",
    user_id="user-123",
    token="secret-token-value",  # Will be logged as "***"
)
```

**Output:**
```json
{
  "event": "login_attempt",
  "user_id": "user-123",
  "token": "***",
  "level": "info",
  "timestamp": "2026-12-01T12:25:49Z"
}
```

### Exact Field Name Matching

Redaction performs exact matching on field names only. Similar field names are **not** redacted:

- ✅ `token` → Redacted
- ❌ `token_id` → Not redacted (preserved as-is)
- ❌ `token_value` → Not redacted
- ✅ `api_key` → Redacted
- ❌ `api_version` → Not redacted
- ✅ `password` → Redacted
- ✅ `hashed_password` → Redacted
- ❌ `password_hash` → Not redacted
- ✅ `access_token` → Redacted
- ✅ `refresh_token` → Redacted
- ✅ `authorization` → Redacted
- ❌ `auth_token` → Not redacted (but would be redacted if field name was just `token`)

This design prevents false negatives (missing actual sensitive fields) while reducing false positives (redacting safe fields that happen to contain the word "secret").

## Critical Limitations: Redaction is NOT Enough

**Redaction is a last-resort safety net. It is NOT sufficient on its own to prevent secret exposure.**

Developers must still follow these practices:

### ❌ DO NOT Log Whole Request/Response Bodies

Redaction cannot help if you log entire payloads:

```python
# BAD - Redaction cannot help here
logger.info("request_received", body=request_body)
# If body contains credentials, they won't be redacted

# GOOD - Log only relevant fields
logger.info("user_login", user_id=user_id, timestamp=timestamp)
```

### ❌ DO NOT Log Nested Sensitive Structures

Redaction only works on top-level field names:

```python
# BAD - Nested secrets are NOT redacted
logger.info("auth_response", user_object={
    "id": "user-123",
    "token": "secret-token"  # Not redacted (nested inside dict)
})

# GOOD - Extract only safe fields
logger.info("auth_response", user_id=user_object["id"])
```

### ❌ DO NOT Log Personal Data

Redaction is for technical secrets, not personal information:

```python
# BAD - Personal data not redacted
logger.info("user_registration", email=email, phone=phone, address=address)

# GOOD - Log only necessary safe identifiers
logger.info("user_registration", user_id=user_id)
```

### ❌ DO NOT Log Configuration with Secrets

Redaction won't help if you dump entire config objects:

```python
# BAD - Config objects contain nested secrets
logger.info("app_startup", config=config_dict)

# GOOD - Log only relevant config settings
logger.info("app_startup", debug_mode=debug_mode, port=port)
```

### ❌ DO NOT Log Exception Messages Containing Secrets

Exception messages may contain sensitive information:

```python
# BAD - Exception message might contain database URL
except DatabaseError as e:
    logger.exception("db_connection_failed")  # Logs full exception details

# GOOD - Log only the error type, re-raise for FastAPI handling
except DatabaseError as e:
    logger.error("db_connection_failed", exc_type=type(e).__name__)
    raise
```

## Design Principles

The logging system follows these principles:

1. **Principle of Least Logging**: Log only what's needed for debugging and monitoring
2. **Safe by Default**: Only log known-safe fields, never dump arbitrary data
3. **Explicit Sensitivity**: Mark sensitive fields with well-known names (password, token, etc.)
4. **Redaction as Backup**: Redaction catches accidental oversight, not careless logging

## Best Practices

### 1. Design Logging with Safety in Mind

Before adding any log statement, ask:
- What information is necessary for debugging?
- Does this field contain user data, credentials, or sensitive configuration?
- Could this information help an attacker?

```python
# GOOD - Only log safe identifiers and status
logger.info("device_registered", device_id=device_id)
logger.warning("device_not_found", device_id=device_id, error_type="DeviceNotFound")
```

### 2. Use Structured Logging with Explicit Fields

Always use named fields, never string interpolation:

```python
# BAD - Might contain secrets
logger.info(f"Device {device_id} registered with status {status}")

# GOOD - Explicit, structured fields
logger.info("device_registered", device_id=device_id, status=status)
```

### 3. Log at Appropriate Levels

- **INFO**: Successful business events (device registered, alert created)
- **WARNING**: Recoverable errors (device not found, duplicate registration)
- **ERROR**: Unexpected failures (database connection lost)

```python
logger.info("device_registered", device_id=device_id)
logger.warning("device_not_found", device_id=device_id)
logger.error("db_error", exc_type=type(exc).__name__)
```

### 4. Redaction in Action

The redaction processor catches honest mistakes:

```python
# If a developer accidentally logs a token value:
logger.info("debug_info", token=api_token)  # Logged as "***"

# But redaction won't help if the whole object is logged:
logger.info("debug_info", config=os.environ)  # DON'T DO THIS
```

## Testing Redaction

The application includes comprehensive tests in [tests/test_sensitive_field_redaction.py](/tests/test_sensitive_field_redaction.py):

```bash
pytest tests/test_sensitive_field_redaction.py -v
```

Tests verify:
- Sensitive fields are redacted
- Safe fields are preserved
- Redaction works with mixed-case field names
- Similar field names are not affected

## Implementation Details

The redaction processor is implemented in [app/logging_config.py](/app/logging_config.py):

```python
def redact_sensitive_fields(logger, name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
	"""
	Redact values for sensitive field names (case-insensitive match on keys).
	This is a last-resort safety net: developers must still avoid logging whole bodies,
	personal data, and nested sensitive structures.
	"""
	redacted = {}
	for key, value in event_dict.items():
		if key.lower() in SENSITIVE_FIELD_NAMES:
			redacted[key] = REDACTED_VALUE
		else:
			redacted[key] = value
	return redacted
```

The processor is inserted in the structlog configuration **before** JSONRenderer:

```python
structlog.configure(
	processors=[
		structlog.contextvars.merge_contextvars,
		structlog.processors.add_log_level,
		structlog.processors.TimeStamper(fmt="iso"),
		redact_sensitive_fields,  # Redact before JSON serialization
		structlog.processors.JSONRenderer(),
	],
	...
)
```

## Deployment Considerations

### Log Aggregation Systems

If logs are sent to a centralized logging system (ELK, Splunk, CloudWatch, etc.):
1. Redaction happens **before** serialization, so aggregation systems receive already-redacted data
2. No additional configuration needed in the aggregation system
3. Sensitive fields are protected in transit and at rest

### Log Retention

- Redacted logs can be safely retained for longer periods
- Still apply appropriate retention policies based on legal/compliance requirements
- Remember: redaction is a safety net, not a substitute for proper data handling

### Compliance

- Redaction helps with **data minimization** (logging only necessary data)
- It does **not** constitute "encryption at rest" for compliance purposes
- For sensitive workloads (PII, payment data, healthcare), implement additional controls:
  - Log encryption
  - Access control
  - Audit trails for log access

## See Also

- [Structured Logging Implementation](./README.md#logging)
- [Request Tracing with Request IDs](./README.md#request-tracing)
- [Exception Handling and Logging](./app/main.py)
