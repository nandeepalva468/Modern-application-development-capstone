from typing import Annotated
import hmac

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_session
from app.db.models import UserRow
from app.security import account_token_version, decode_access_token


_bearer_scheme = HTTPBearer(auto_error=False)


def authentication_error() -> HTTPException:
	return HTTPException(
		status_code=status.HTTP_401_UNAUTHORIZED,
		detail="Invalid authentication credentials",
		headers={"WWW-Authenticate": "Bearer"},
	)


def get_current_user(
	credentials: Annotated[
		HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)
	],
	session: Annotated[Session, Depends(get_session, scope="function")],
) -> UserRow:
	if credentials is None or credentials.scheme.lower() != "bearer":
		raise authentication_error()

	try:
		claims = decode_access_token(credentials.credentials)
	except jwt.InvalidTokenError:
		raise authentication_error() from None

	username = claims["sub"]
	user = session.scalar(select(UserRow).where(UserRow.username == username))
	if (
		user is None
		or not user.is_active
		or not hmac.compare_digest(claims["ver"], account_token_version(user.hashed_password))
	):
		raise authentication_error()
	return user


def require_admin(
	current_user: Annotated[UserRow, Depends(get_current_user)],
) -> UserRow:
	if current_user.role != "admin":
		raise HTTPException(
			status_code=status.HTTP_403_FORBIDDEN,
			detail="Insufficient permissions",
		)
	return current_user
