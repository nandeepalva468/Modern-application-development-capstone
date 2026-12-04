from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app import config, main
from app.db import database
from app.db.models import AlertRow, DeviceRow, UserRow
from app.security import (
	DUMMY_PASSWORD_HASH,
	account_token_version,
	create_access_token,
	hash_password,
)


_PASSWORD = "correct-test-password"
_PASSWORD_HASH = hash_password(_PASSWORD)
_USERS = (
	("admin-user", "admin", True),
	("viewer-user", "viewer", True),
	("inactive-user", "admin", False),
)


@pytest.fixture
def auth_client(tmp_path, monkeypatch):
	engine = create_engine(
		f"sqlite:///{(tmp_path / 'auth.db').as_posix()}",
		connect_args={"check_same_thread": False},
	)
	monkeypatch.setattr(main, "engine", engine)
	monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))

	try:
		with TestClient(main.app) as client:
			with Session(engine) as session:
				session.add_all([
					UserRow(
						username=username,
						hashed_password=_PASSWORD_HASH,
						role=role,
						is_active=is_active,
					)
					for username, role, is_active in _USERS
				])
				session.commit()
			yield client, engine
	finally:
		engine.dispose()


def _login(client: TestClient, username: str) -> dict[str, str]:
	response = client.post(
		"/auth/login",
		json={"username": username, "password": _PASSWORD},
	)
	assert response.status_code == 200
	return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _assert_bearer_unauthorized(response) -> None:
	assert response.status_code == 401
	assert response.json() == {"detail": "Invalid authentication credentials"}
	assert response.headers["www-authenticate"] == "Bearer"


def test_login_profile_is_safe_and_docs_remain_public(auth_client):
	client, _ = auth_client
	headers = _login(client, "admin-user")
	token = headers["Authorization"].removeprefix("Bearer ")
	claims = jwt.decode(
		token,
		config.JWT_SECRET_KEY,
		algorithms=["HS256"],
		options={"require": ["sub", "iat", "exp", "ver"]},
	)
	assert claims["exp"] - claims["iat"] == 30 * 60

	profile = client.get("/auth/me", headers=headers)
	assert profile.status_code == 200
	assert profile.json()["username"] == "admin-user"
	assert profile.json()["role"] == "admin"
	assert set(profile.json()) == {"username", "role", "is_active", "created_at"}
	assert _PASSWORD_HASH not in profile.text
	assert "hashed_password" not in profile.text

	assert client.get("/health").status_code == 200
	assert client.get("/docs").status_code == 200
	assert client.get("/openapi.json").status_code == 200


def test_invalid_credentials_are_generic_and_unknown_user_uses_dummy_hash(
	auth_client, caplog, monkeypatch
):
	client, _ = auth_client
	import app.routes.auth as auth_routes

	verified_hashes = []

	def record_verification(password: str, stored_hash: str) -> bool:
		verified_hashes.append(stored_hash)
		return False

	monkeypatch.setattr(auth_routes, "verify_password", record_verification)
	unknown = client.post(
		"/auth/login",
		json={"username": "absent-user", "password": "do-not-log-this"},
	)
	_assert_bearer_unauthorized(unknown)
	assert verified_hashes == [DUMMY_PASSWORD_HASH]
	assert "do-not-log-this" not in caplog.text


def test_wrong_password_and_malformed_stored_hash_fail_safely(auth_client):
	client, engine = auth_client
	wrong_password = client.post(
		"/auth/login",
		json={"username": "admin-user", "password": "wrong-password"},
	)
	_assert_bearer_unauthorized(wrong_password)

	with Session(engine) as session:
		session.add(UserRow(
			username="malformed-hash-user",
			hashed_password="not-a-valid-password-hash",
			role="viewer",
		))
		session.commit()

	malformed = client.post(
		"/auth/login",
		json={"username": "malformed-hash-user", "password": _PASSWORD},
	)
	_assert_bearer_unauthorized(malformed)


def test_password_validation_errors_do_not_echo_password(auth_client):
	client, _ = auth_client
	sentinel = "sensitive-password-payload"
	response = client.post(
		"/auth/login",
		json={"username": "admin-user", "password": {"nested": sentinel}},
	)
	assert response.status_code == 422
	assert sentinel not in response.text

	oversized = "do-not-echo-" + "x" * 1024
	response = client.post(
		"/auth/login",
		json={"username": "admin-user", "password": oversized},
	)
	assert response.status_code == 422
	assert oversized not in response.text


def test_missing_expired_tampered_and_incomplete_tokens_are_rejected(auth_client):
	client, _ = auth_client
	_assert_bearer_unauthorized(client.get("/auth/me"))

	now = datetime.now(timezone.utc)
	claims = {
		"sub": "admin-user",
		"iat": now,
		"exp": now + timedelta(minutes=5),
		"ver": account_token_version(_PASSWORD_HASH),
	}
	expired = jwt.encode(
		{
			"sub": "admin-user",
			"iat": now - timedelta(minutes=5),
			"exp": now - timedelta(minutes=1),
			"ver": claims["ver"],
		},
		config.JWT_SECRET_KEY,
		algorithm="HS256",
	)
	wrong_signature = jwt.encode(claims, "x" * 64, algorithm="HS256")
	without_subject = jwt.encode(
		{"iat": now, "exp": now + timedelta(minutes=5), "ver": claims["ver"]},
		config.JWT_SECRET_KEY,
		algorithm="HS256",
	)
	without_issued_at = jwt.encode(
		{"sub": "admin-user", "exp": now + timedelta(minutes=5), "ver": claims["ver"]},
		config.JWT_SECRET_KEY,
		algorithm="HS256",
	)
	without_expiration = jwt.encode(
		{"sub": "admin-user", "iat": now, "ver": claims["ver"]},
		config.JWT_SECRET_KEY,
		algorithm="HS256",
	)
	wrong_algorithm = jwt.encode(claims, config.JWT_SECRET_KEY, algorithm="HS384")
	without_version = jwt.encode(
		{"sub": "admin-user", "iat": now, "exp": now + timedelta(minutes=5)},
		config.JWT_SECRET_KEY,
		algorithm="HS256",
	)
	bad_version = jwt.encode(
		{**claims, "ver": "not-a-valid-version"},
		config.JWT_SECRET_KEY,
		algorithm="HS256",
	)

	for token in (
		"not-a-token",
		expired,
		wrong_signature,
		without_subject,
		without_issued_at,
		without_expiration,
		wrong_algorithm,
		without_version,
		bad_version,
	):
		_assert_bearer_unauthorized(
			client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
		)


def test_inactive_and_deleted_users_cannot_use_tokens_or_login(auth_client):
	client, engine = auth_client
	_assert_bearer_unauthorized(client.post(
		"/auth/login",
		json={"username": "inactive-user", "password": _PASSWORD},
	))
	_assert_bearer_unauthorized(client.get(
		"/auth/me",
		headers={"Authorization": f"Bearer {create_access_token('inactive-user', _PASSWORD_HASH)}"},
	))

	with Session(engine) as session:
		session.add(UserRow(
			username="deleted-user",
			hashed_password=_PASSWORD_HASH,
			role="viewer",
		))
		session.commit()
		deleted_token = create_access_token("deleted-user", _PASSWORD_HASH)
		session.delete(session.scalar(
			select(UserRow).where(UserRow.username == "deleted-user")
		))
		session.commit()

	_assert_bearer_unauthorized(client.get(
		"/auth/me",
		headers={"Authorization": f"Bearer {deleted_token}"},
	))


def test_data_routes_require_authentication_and_viewers_are_read_only(auth_client):
	client, engine = auth_client
	for path in ("/devices", "/alerts", "/analytics/devices"):
		_assert_bearer_unauthorized(client.get(path))

	admin_headers = _login(client, "admin-user")
	device = {
		"device_id": "router-01",
		"name": "Main router",
		"device_type": "router",
		"ip_address": "192.0.2.10",
	}
	created = client.post("/devices", json=device, headers=admin_headers)
	assert created.status_code == 201
	status_update = client.patch(
		"/devices/router-01/status",
		json={"status": "offline"},
		headers=admin_headers,
	)
	assert status_update.status_code == 200

	viewer_headers = _login(client, "viewer-user")
	assert client.get("/devices", headers=viewer_headers).status_code == 200
	assert client.get("/devices/summary", headers=viewer_headers).status_code == 200
	assert client.get("/devices/router-01", headers=viewer_headers).status_code == 200
	assert client.get("/devices/router-01/probe", headers=viewer_headers).status_code == 200
	assert client.get("/alerts", headers=viewer_headers).status_code == 200
	assert client.get("/analytics/devices", headers=viewer_headers).status_code == 200
	assert client.post(
		"/devices",
		json={**device, "device_id": "router-02"},
		headers=viewer_headers,
	).status_code == 403
	assert client.patch(
		"/devices/router-01/status",
		json={"status": "online"},
		headers=viewer_headers,
	).status_code == 403

	with Session(engine) as session:
		persisted = session.get(DeviceRow, "router-01")
		assert persisted is not None
		assert persisted.status == "offline"
		assert session.get(DeviceRow, "router-02") is None
		assert len(session.scalars(select(AlertRow)).all()) == 1


def test_admin_requirement_uses_current_database_role(auth_client):
	client, engine = auth_client
	viewer_headers = _login(client, "viewer-user")

	with Session(engine) as session:
		viewer = session.scalar(
			select(UserRow).where(UserRow.username == "viewer-user")
		)
		assert viewer is not None
		viewer.role = "admin"
		session.commit()

	response = client.post(
		"/devices",
		json={
			"device_id": "role-updated",
			"name": "Role updated device",
			"device_type": "router",
			"ip_address": "192.0.2.11",
		},
		headers=viewer_headers,
	)
	assert response.status_code == 201


def test_admin_creates_user_with_one_time_password_and_safe_listing(auth_client, caplog):
	client, engine = auth_client
	admin_headers = _login(client, "admin-user")
	created = client.post(
		"/users", json={"username": " new-viewer ", "role": "viewer"},
		headers=admin_headers,
	)
	assert created.status_code == 201
	assert created.headers["cache-control"] == "no-store"
	body = created.json()
	assert body["user"]["username"] == "new-viewer"
	assert body["user"]["role"] == "viewer"
	assert set(body["user"]) == {"id", "username", "role", "is_active", "created_at"}
	password = body["password"]
	assert len(password) >= 32
	assert password not in caplog.text

	with Session(engine) as session:
		user = session.get(UserRow, body["user"]["id"])
		assert user is not None
		assert password != user.hashed_password
		assert user.hashed_password.startswith("$argon2")

	login = client.post("/auth/login", json={"username": "new-viewer", "password": password})
	assert login.status_code == 200
	listed = client.get("/users", headers=admin_headers)
	assert listed.status_code == 200
	assert any(user["username"] == "new-viewer" for user in listed.json())
	assert password not in listed.text
	assert "hashed_password" not in listed.text

	duplicate = client.post(
		"/users", json={"username": "new-viewer", "role": "admin"},
		headers=admin_headers,
	)
	assert duplicate.status_code == 409
	assert password not in duplicate.text
	assert client.post(
		"/users", json={"username": " ", "role": "viewer"}, headers=admin_headers
	).status_code == 422
	assert client.post(
		"/users", json={"username": "another", "role": "unknown"}, headers=admin_headers
	).status_code == 422


def test_user_management_requires_admin_and_role_changes_apply_immediately(auth_client):
	client, engine = auth_client
	admin_headers = _login(client, "admin-user")
	viewer_headers = _login(client, "viewer-user")
	with Session(engine) as session:
		viewer_id = session.scalar(select(UserRow.id).where(UserRow.username == "viewer-user"))
		admin_id = session.scalar(select(UserRow.id).where(UserRow.username == "admin-user"))

	_assert_bearer_unauthorized(client.get("/users"))
	assert client.get("/users", headers=viewer_headers).status_code == 403
	assert client.post(
		"/users", json={"username": "forbidden", "role": "admin"}, headers=viewer_headers
	).status_code == 403
	assert client.patch(
		f"/users/{viewer_id}/role", json={"role": "admin"}, headers=viewer_headers
	).status_code == 403
	assert client.patch(
		f"/users/{admin_id}/role", json={"role": "viewer"}, headers=admin_headers
	).status_code == 409
	assert client.patch(
		"/users/99999/role", json={"role": "admin"}, headers=admin_headers
	).status_code == 404
	assert client.patch(
		f"/users/{viewer_id}/role", json={"role": "invalid"}, headers=admin_headers
	).status_code == 422

	promoted = client.patch(
		f"/users/{viewer_id}/role", json={"role": "admin"}, headers=admin_headers
	)
	assert promoted.status_code == 200
	assert promoted.json()["role"] == "admin"
	assert client.get("/users", headers=viewer_headers).status_code == 200
	demoted = client.patch(
		f"/users/{viewer_id}/role", json={"role": "viewer"}, headers=admin_headers
	)
	assert demoted.status_code == 200
	assert client.get("/users", headers=viewer_headers).status_code == 403
	with Session(engine) as session:
		assert session.get(UserRow, viewer_id).role == "viewer"
		assert session.get(UserRow, admin_id).role == "admin"
		assert session.scalar(select(UserRow.id).where(UserRow.username == "forbidden")) is None


def test_admin_can_delete_user_and_old_token_stays_invalid_after_recreation(auth_client):
	client, engine = auth_client
	admin_headers = _login(client, "admin-user")
	viewer_headers = _login(client, "viewer-user")
	with Session(engine) as session:
		viewer_id = session.scalar(select(UserRow.id).where(UserRow.username == "viewer-user"))
		admin_id = session.scalar(select(UserRow.id).where(UserRow.username == "admin-user"))

	_assert_bearer_unauthorized(client.delete(f"/users/{viewer_id}"))
	assert client.delete(f"/users/{admin_id}", headers=viewer_headers).status_code == 403
	assert client.delete(f"/users/{admin_id}", headers=admin_headers).status_code == 409
	assert client.delete("/users/99999", headers=admin_headers).status_code == 404
	assert client.delete(f"/users/{viewer_id}", headers=admin_headers).status_code == 200
	assert client.delete(f"/users/{viewer_id}", headers=admin_headers).status_code == 404
	_assert_bearer_unauthorized(client.get("/auth/me", headers=viewer_headers))
	_assert_bearer_unauthorized(client.post(
		"/auth/login", json={"username": "viewer-user", "password": _PASSWORD}
	))

	recreated = client.post(
		"/users", json={"username": "viewer-user", "role": "admin"}, headers=admin_headers
	)
	assert recreated.status_code == 201
	_assert_bearer_unauthorized(client.get("/auth/me", headers=viewer_headers))
	new_login = client.post(
		"/auth/login",
		json={"username": "viewer-user", "password": recreated.json()["password"]},
	)
	assert new_login.status_code == 200
	with Session(engine) as session:
		assert session.get(UserRow, admin_id) is not None
		assert session.scalar(select(UserRow).where(UserRow.username == "viewer-user")).role == "admin"


def test_device_input_limits_and_security_headers(auth_client):
	client, _ = auth_client
	admin_headers = _login(client, "admin-user")
	base_device = {
		"device_id": "bounded-device",
		"name": "Device",
		"device_type": "router",
		"ip_address": "192.0.2.12",
	}
	for payload in (
		{**base_device, "device_id": "d" * 65},
		{**base_device, "name": "n" * 121},
	):
		assert client.post(
			"/devices", json=payload, headers=admin_headers
		).status_code == 422
	invalid_username = client.post(
		"/auth/login",
		json={"username": "u" * 65, "password": _PASSWORD},
	)
	assert invalid_username.status_code == 422
	assert client.get(
		f"/devices/{'d' * 65}",
		headers=admin_headers,
	).status_code == 422
	assert client.get(
		"/devices",
		params={"search": "s" * 121},
		headers=admin_headers,
	).status_code == 422

	response = client.get("/health")
	assert response.status_code == 200
	assert response.headers["x-content-type-options"] == "nosniff"
	assert response.headers["x-frame-options"] == "DENY"
	assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_cors_is_limited_to_frontend_origins_and_required_headers(auth_client):
	client, _ = auth_client
	origin = "http://localhost:5173"
	preflight = client.options(
		"/devices",
		headers={
			"Origin": origin,
			"Access-Control-Request-Method": "POST",
			"Access-Control-Request-Headers": "authorization,content-type,x-request-id",
		},
	)
	assert preflight.status_code == 200
	assert preflight.headers["access-control-allow-origin"] == origin
	assert "authorization" in preflight.headers["access-control-allow-headers"].lower()
	assert "DELETE" in preflight.headers["access-control-allow-methods"]
	assert "PUT" not in preflight.headers["access-control-allow-methods"]
	delete_preflight = client.options(
		"/users/1",
		headers={
			"Origin": origin,
			"Access-Control-Request-Method": "DELETE",
			"Access-Control-Request-Headers": "authorization",
		},
	)
	assert delete_preflight.status_code == 200
	assert delete_preflight.headers["access-control-allow-origin"] == origin
	assert preflight.headers["x-content-type-options"] == "nosniff"
	assert preflight.headers["x-frame-options"] == "DENY"
	assert preflight.headers["referrer-policy"] == "strict-origin-when-cross-origin"

	untrusted = client.options(
		"/devices",
		headers={
			"Origin": "https://untrusted.example",
			"Access-Control-Request-Method": "GET",
		},
	)
	assert untrusted.status_code == 400
	assert "access-control-allow-origin" not in untrusted.headers

	assert client.get("/health", headers={"Origin": origin}).headers[
		"access-control-allow-origin"
	] == origin
