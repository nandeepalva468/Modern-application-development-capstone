from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import authentication_error, get_current_user
from app.db.database import get_session
from app.db.models import UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import (
	DUMMY_PASSWORD_HASH,
	create_access_token,
	verify_password,
)


router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=TokenResponse)
def login(
	login_request: LoginRequest,
	session: Annotated[Session, Depends(get_session, scope="function")],
) -> TokenResponse:
	user = session.scalar(
		select(UserRow).where(UserRow.username == login_request.username)
	)
	stored_hash = user.hashed_password if user is not None else DUMMY_PASSWORD_HASH
	password_valid = verify_password(
		login_request.password.get_secret_value(), stored_hash
	)
	if user is None or not user.is_active or not password_valid:
		raise authentication_error()

	return TokenResponse(access_token=create_access_token(user.username, user.hashed_password))


@router.get("/me", response_model=UserResponse)
def current_user_profile(
	user: Annotated[UserRow, Depends(get_current_user)],
) -> UserResponse:
	return UserResponse.model_validate(user, from_attributes=True)
