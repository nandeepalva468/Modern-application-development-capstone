import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.db.database import get_session
from app.db.models import UserRow
from app.schemas import (
	CreateUserRequest,
	CreatedUserResponse,
	ManagedUserResponse,
	UpdateUserRoleRequest,
)
from app.security import hash_password


router = APIRouter(
	prefix="/users",
	tags=["users"],
	dependencies=[Depends(require_admin)],
)


@router.get("", response_model=list[ManagedUserResponse])
def list_users(
	session: Annotated[Session, Depends(get_session, scope="function")],
) -> list[UserRow]:
	return list(session.scalars(select(UserRow).order_by(UserRow.username)).all())


@router.post(
	"",
	response_model=CreatedUserResponse,
	status_code=status.HTTP_201_CREATED,
)
def create_user(
	request: CreateUserRequest,
	response: Response,
	session: Annotated[Session, Depends(get_session, scope="function")],
) -> CreatedUserResponse:
	if session.scalar(select(UserRow.id).where(UserRow.username == request.username)) is not None:
		raise HTTPException(status_code=409, detail="Username already exists")

	password = secrets.token_urlsafe(24)
	user = UserRow(
		username=request.username,
		hashed_password=hash_password(password),
		role=request.role,
		is_active=True,
	)
	session.add(user)
	try:
		session.flush()
	except IntegrityError:
		session.rollback()
		if session.scalar(select(UserRow.id).where(UserRow.username == request.username)) is None:
			raise
		raise HTTPException(status_code=409, detail="Username already exists") from None

	response.headers["Cache-Control"] = "no-store"
	return CreatedUserResponse(
		user=ManagedUserResponse.model_validate(user, from_attributes=True),
		password=password,
	)


@router.patch("/{user_id}/role", response_model=ManagedUserResponse)
def update_user_role(
	user_id: int,
	request: UpdateUserRoleRequest,
	current_user: Annotated[UserRow, Depends(require_admin)],
	session: Annotated[Session, Depends(get_session, scope="function")],
) -> UserRow:
	user = session.get(UserRow, user_id)
	if user is None:
		raise HTTPException(status_code=404, detail="User not found")
	if user.id == current_user.id and request.role != "admin":
		raise HTTPException(status_code=409, detail="You cannot remove your own admin role")
	user.role = request.role
	session.flush()
	return user


@router.delete("/{user_id}")
def delete_user(
	user_id: int,
	current_user: Annotated[UserRow, Depends(require_admin)],
	session: Annotated[Session, Depends(get_session, scope="function")],
) -> dict[str, str]:
	user = session.get(UserRow, user_id)
	if user is None:
		raise HTTPException(status_code=404, detail="User not found")
	if user.id == current_user.id:
		raise HTTPException(status_code=409, detail="You cannot delete your own account")
	session.delete(user)
	session.flush()
	return {"detail": "User deleted"}
