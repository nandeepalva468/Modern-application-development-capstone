import os
from pathlib import Path
import secrets

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"
_PLACEHOLDER_SECRET = "replace-with-a-random-secret"
_provided_secret = os.environ.get("JWT_SECRET_KEY")

load_dotenv(ENV_FILE, override=False)


def _persist_generated_secret(secret: str) -> None:
	lines = ENV_FILE.read_text().splitlines() if ENV_FILE.exists() else []
	lines = [
		line for line in lines
		if line.partition("=")[0].strip() != "JWT_SECRET_KEY"
	]
	lines.append(f"JWT_SECRET_KEY={secret}")

	file_descriptor = os.open(ENV_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
	with os.fdopen(file_descriptor, "w") as env_file:
		env_file.write("\n".join(lines) + "\n")
	os.chmod(ENV_FILE, 0o600)


def _load_jwt_secret() -> str:
	secret = os.environ.get("JWT_SECRET_KEY", "").strip()
	if secret == _PLACEHOLDER_SECRET:
		if _provided_secret is not None:
			raise RuntimeError("JWT_SECRET_KEY must not be the example placeholder")
		secret = ""

	if not secret:
		secret = secrets.token_urlsafe(64)
		_persist_generated_secret(secret)
		os.environ["JWT_SECRET_KEY"] = secret

	if len(secret.encode("utf-8")) < 32:
		raise RuntimeError("JWT_SECRET_KEY must contain at least 32 bytes")
	return secret


JWT_SECRET_KEY = _load_jwt_secret()
JWT_ALGORITHM = "HS256"
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = 30

_DEFAULT_CORS_ORIGINS = (
	"http://localhost:5173",
	"http://127.0.0.1:5173",
)
CORS_ORIGINS = [
	origin.strip().rstrip("/")
	for origin in os.environ.get("CORS_ORIGINS", ",".join(_DEFAULT_CORS_ORIGINS)).split(",")
	if origin.strip()
]
CORS_METHODS = ["GET", "POST", "PATCH", "DELETE"]
CORS_HEADERS = ["Authorization", "Content-Type", "X-Request-ID"]
