# NetPulse security assessment

## Scope and limits

This code-level review covers the Hands-on 7 FastAPI backend and React dashboard:
routes, auth dependencies, schemas, database/repositories, services, logging,
CORS, frontend authentication flow, and rendering. It does not assess host/deployment configuration,
dependency advisories, or data in a production environment. No users are seeded
or created automatically.

Classifications describe observed controls, not a penetration test. No
confirmed exploitable vulnerability was found in the reviewed code. Deployment
follow-ups are called out separately from the classifications.

## Findings

| Area | Classification | Evidence and limits |
| --- | --- | --- |
| Authentication | **Already protected** | `POST /auth/login` verifies Argon2 hashes and returns a short-lived HS256 token. Tokens include a keyed account version tied to the stored password hash, so deleting and recreating an account does not revive its former tokens. Data routes require a valid Bearer token; missing, invalid, expired, inactive-user, and deleted-user cases return the same 401 with `WWW-Authenticate: Bearer`. Unknown usernames use a dummy Argon2 verification. The React app keeps the token and profile in memory only, gates dashboard mounting on `GET /auth/me`, and clears the session on 401/logout. Login rate limiting is not implemented and should be provided before untrusted exposure. |
| Authorization | **Already protected** | Active users can read data routes. Device writes and user-management routes require the current database role to be `admin`; roles are not trusted from token claims. Viewers receive 403 for those operations. Admins cannot remove their own admin role or delete their own account. The UI hides administrative controls for viewers and confirms deletions, but the backend remains the enforcement boundary. |
| Validation | **Already protected** | Device IDs are nonblank and capped at 64 characters, names at 120, search terms at 120, and login usernames at 64. Password input is length-bounded and represented by `SecretStr`; password-related validation errors remove submitted values. Device type/status and IPv4 validation remain in place. |
| SQL queries | **Already protected** | Application repositories use SQLAlchemy expressions and bind request values. User lookup uses a bound equality expression; no request-derived raw SQL was introduced. |
| XSS | **Already protected** | The API returns JSON, and React renders values through JSX text nodes, including the login and dashboard. No HTML-writing sink was found in `frontend/src`. |
| Error handling | **Already protected** | Authentication failures are deliberately generic; permission failures return 403. Validation responses sanitize password-related inputs. Existing device errors remain JSON 404/409 responses. No password or hash is returned by profile or error responses. |
| Secrets | **Already protected** | If `JWT_SECRET_KEY` is absent, configuration creates a 64-byte cryptographically random signing key in ignored `fastapiCapstone-/.env` with owner-only permissions; configured keys shorter than 32 bytes are rejected. `.env.example` contains only a placeholder. Admin-created passwords are generated server-side, stored as Argon2 hashes, and returned once with `Cache-Control: no-store`; they must be shared securely. Production should provide the signing key through a secret manager/environment and use HTTPS. |
| Logging | **Already protected** | Login does not log credentials or hashes. The redactor masks exact case-insensitive fields including `password`, `hashed_password`, access/refresh tokens, and `jwt_secret_key`. It does not mask the alternate key name `password_hash` and does not recurse into nested values; never log arbitrary credential structures. |
| CORS | **Already protected** | Origins are configured through `CORS_ORIGINS`; local defaults are only `http://localhost:5173` and `http://127.0.0.1:5173`. Methods are GET/POST/PATCH/DELETE and request headers are limited to Authorization, Content-Type, and X-Request-ID. CORS is not an access-control substitute. |

## Route access matrix

| Access | Routes |
| --- | --- |
| Public | `POST /auth/login`, `GET /health`, `/docs`, `/redoc`, `/openapi.json` |
| Active viewer or admin | `GET /auth/me`; `GET /devices`, `/devices/summary`, `/devices/{device_id}`, `/devices/{device_id}/probe`; `GET /alerts`; `GET /analytics/devices` |
| Admin only | `POST /devices`; `PATCH /devices/{device_id}/status`; `GET /users`, `POST /users`, `PATCH /users/{user_id}/role`, `DELETE /users/{user_id}` |

The probe endpoint first reads the device, then waits and returns a simulated
result. It performs no network probe and does not mutate database state.

## Frontend authentication behavior

The dashboard and its protected requests mount only after login and profile
verification succeed. Bearer credentials are attached only to requests built
for the configured backend URL. A 401 clears the in-memory session and returns
to login; a 403 displays a permission error without logging the user out.
Logout clears the session and unmounts dashboard state, aborting active requests.
The frontend does not persist tokens or passwords. Local development uses the
backend directly at its root routes and allows both Vite origins on port 5173.

## Remaining deployment decisions

- No default or demo accounts are inserted. A trusted provisioning process is
  required for the first admin; that admin can create further users. Password
  reset is not implemented, so generated initial passwords must be saved and
  distributed securely.
- Add request-rate limiting/abuse controls for login before public exposure.
- Set production CORS origins and signing secrets in deployment configuration;
  use HTTPS and an appropriate secret rotation policy.
- Logging redaction is exact-key and top-level only. Never log request bodies,
  password material, or nested credential objects.

## Verification

The pre-authentication baseline was **89 passed** with one pre-existing
Starlette/httpx deprecation warning; the reference count of 54 did not match
this workspace. After implementing authentication, the scoped existing API,
database, and logging regression selection reported **54 passed**. The final
backend suite after frontend authentication reported **101 passed** with the
same single deprecation warning. After adding admin user management, the suite
reported **103 passed** with that warning. After adding user deletion and
account-bound tokens, it reported **104 passed** with the same warning.
The frontend `npm run build` and `npm run lint` completed successfully,
including TypeScript compilation. Browser verification confirmed the
unauthenticated login page and generic 401 response for a nonexistent account;
an authenticated dashboard/admin/viewer browser flow remains pending until
accounts are provisioned. The login card fit a 375px viewport. Local database
counts remained at 22 devices and 8 alerts before account provisioning.
User-management browser checks used an isolated database and verified account
creation, the one-time password display, role changes, viewer UI restrictions,
and deletion confirmation and cancellation.
`pip check` found no broken requirements.
