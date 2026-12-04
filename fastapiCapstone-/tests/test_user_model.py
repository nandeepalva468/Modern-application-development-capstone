from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import AlertRow, DeviceRow, UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse


def test_username_is_unique_and_users_table_is_added_without_replacing_existing_tables(
	tmp_path,
):
	engine = create_engine(f"sqlite:///{(tmp_path / 'users.db').as_posix()}")
	try:
		DeviceRow.__table__.create(engine)
		AlertRow.__table__.create(engine)
		with Session(engine) as session:
			session.add(DeviceRow(
				device_id="router-01",
				name="Main router",
				device_type="router",
				ip_address="192.0.2.1",
				status="online",
			))
			session.add(AlertRow(
				device_id="router-01",
				message="Existing alert",
				timestamp=datetime.now(timezone.utc),
			))
			session.commit()

		Base.metadata.create_all(engine)

		assert set(inspect(engine).get_table_names()) == {"devices", "alerts", "users"}
		username_index = next(
			index for index in inspect(engine).get_indexes("users")
			if index["column_names"] == ["username"]
		)
		assert username_index["unique"] == 1

		with Session(engine) as session:
			assert session.get(DeviceRow, "router-01") is not None
			assert session.scalar(select(AlertRow.message)) == "Existing alert"
			session.add(UserRow(
				username="viewer",
				hashed_password="not-a-plaintext-password",
				role="viewer",
			))
			session.flush()
			user = session.scalar(select(UserRow).where(UserRow.username == "viewer"))
			assert user is not None
			assert user.is_active is True
			assert user.created_at.utcoffset() == timedelta(0)

			session.add(UserRow(
				username="viewer",
				hashed_password="another-hash",
				role="admin",
			))
			with pytest.raises(IntegrityError):
				session.flush()
			session.rollback()

			session.add(UserRow(
				username="unsupported-role",
				hashed_password="another-hash",
				role="operator",
			))
			with pytest.raises(IntegrityError):
				session.flush()
	finally:
		engine.dispose()


def test_auth_schemas_keep_password_hash_out_of_user_responses():
	login = LoginRequest(username=" viewer ", password="correct-horse")
	assert login.username == "viewer"
	assert "correct-horse" not in repr(login.password)

	user = UserRow(
		username="viewer",
		hashed_password="stored-hash",
		role="viewer",
		is_active=True,
		created_at=datetime.now(timezone.utc),
	)
	response = UserResponse.model_validate(user, from_attributes=True)
	assert "hashed_password" not in UserResponse.model_fields
	assert "stored-hash" not in response.model_dump_json()
	assert response.model_dump()["username"] == "viewer"

	token = TokenResponse(access_token="opaque-token")
	assert token.token_type == "bearer"
