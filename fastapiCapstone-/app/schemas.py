from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, SecretStr, StringConstraints


UserRole = Literal["admin", "viewer"]


class LoginRequest(BaseModel):
	username: Annotated[
		str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
	]
	password: Annotated[SecretStr, Field(min_length=1, max_length=1024)]


class UserResponse(BaseModel):
	username: str
	role: UserRole
	is_active: bool
	created_at: datetime


class TokenResponse(BaseModel):
	access_token: str
	token_type: Literal["bearer"] = "bearer"


class CreateUserRequest(BaseModel):
	username: Annotated[
		str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
	]
	role: UserRole


class UpdateUserRoleRequest(BaseModel):
	role: UserRole


class ManagedUserResponse(UserResponse):
	id: int


class CreatedUserResponse(BaseModel):
	user: ManagedUserResponse
	password: str
