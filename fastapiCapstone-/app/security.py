from datetime import datetime, timedelta, timezone
import hmac
import secrets
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError

from app import config


_password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = _password_hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
	return _password_hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
	try:
		return _password_hasher.verify(password, stored_hash)
	except PwdlibError:
		return False


def account_token_version(hashed_password: str) -> str:
	return hmac.digest(
		config.JWT_SECRET_KEY.encode("utf-8"),
		b"netpulse-account-token-version:" + hashed_password.encode("utf-8"),
		"sha256",
	).hex()


def create_access_token(subject: str, hashed_password: str) -> str:
	now = datetime.now(timezone.utc)
	claims = {
		"sub": subject,
		"iat": now,
		"exp": now + timedelta(minutes=config.JWT_ACCESS_TOKEN_EXPIRE_MINUTES),
		"ver": account_token_version(hashed_password),
	}
	return jwt.encode(
		claims,
		config.JWT_SECRET_KEY,
		algorithm=config.JWT_ALGORITHM,
	)


def decode_access_token(token: str) -> dict[str, Any]:
	claims = jwt.decode(
		token,
		config.JWT_SECRET_KEY,
		algorithms=[config.JWT_ALGORITHM],
		options={"require": ["sub", "iat", "exp", "ver"]},
	)
	if not isinstance(claims.get("sub"), str) or not claims["sub"]:
		raise jwt.InvalidTokenError("Token subject is invalid")
	version = claims.get("ver")
	if (
		not isinstance(version, str)
		or len(version) != 64
		or any(character not in "0123456789abcdef" for character in version)
	):
		raise jwt.InvalidTokenError("Token account version is invalid")
	return claims
