from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any, Literal
from uuid import UUID

from jose import JWTError, jwt
from pwdlib import PasswordHash
from pwdlib.hashers.bcrypt import BcryptHasher

from app.core.config import settings

AGENT_API_KEY_PREFIX = "op_agent_"

ROLE_SCOPES: dict[str, set[str]] = {
    "admin": {"*"},
    "operator": {
        "whoami:read",
        "projects:read",
        "projects:write",
        "tasks:read",
        "tasks:write",
        "workflows:read",
        "workflows:trigger",
        "approvals:read",
        "approvals:decide",
        "audit:read",
        "agents:read",
    },
    "viewer": {
        "whoami:read",
        "projects:read",
        "tasks:read",
        "workflows:read",
        "approvals:read",
        "audit:read",
    },
}

_password_hash = PasswordHash((BcryptHasher(),))


@dataclass(frozen=True)
class Actor:
    """Unified authenticated principal representing either a human user or an AI agent."""

    actor_type: Literal["human", "agent"]
    id: UUID
    name: str
    role_or_scopes: str | list[str]
    # Set only while the server runs an action that a human approved.
    approval_id: UUID | None = None

    def has_scope(self, required_scope: str) -> bool:
        """Check whether this actor possesses the requested RBAC/permission scope."""
        if self.actor_type == "human":
            role = str(self.role_or_scopes)
            granted = ROLE_SCOPES.get(role, set())
            if "*" in granted:
                return True
            return _scope_matches(granted, required_scope)

        scopes = (
            self.role_or_scopes
            if isinstance(self.role_or_scopes, list)
            else [str(self.role_or_scopes)]
        )
        return _scope_matches(set(scopes), required_scope)


def _scope_matches(granted_scopes: set[str], required_scope: str) -> bool:
    if "*" in granted_scopes or required_scope in granted_scopes:
        return True
    if ":" in required_scope:
        namespace = required_scope.split(":", 1)[0]
        if f"{namespace}:*" in granted_scopes:
            return True
    return False


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return _password_hash.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its stored bcrypt hash."""
    return _password_hash.verify(plain_password, hashed_password)


def create_access_token(
    subject: str | UUID,
    extra_claims: dict[str, Any] | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token for a human user."""
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "actor_type": "human",
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(
        payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token; raises ValueError if invalid."""
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
        )
    except JWTError as exc:
        raise ValueError("Invalid or expired authentication token.") from exc
    if "sub" not in payload:
        raise ValueError("Token missing subject claim.")
    return payload


def generate_agent_api_key() -> tuple[str, str, str]:
    """Generate a new agent API key returning (raw_key, key_prefix, sha256_hash)."""
    raw_key = f"{AGENT_API_KEY_PREFIX}{secrets.token_urlsafe(32)}"
    key_prefix = raw_key[:17]
    key_hash = hash_agent_api_key(raw_key)
    return raw_key, key_prefix, key_hash


def hash_agent_api_key(raw_key: str) -> str:
    """Compute the SHA-256 hex digest of an agent API key for safe storage/lookup."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def verify_agent_api_key(raw_key: str, expected_hash: str) -> bool:
    """Constant-time verification of a raw agent API key against a stored SHA-256 hash."""
    candidate_hash = hash_agent_api_key(raw_key)
    return hmac.compare_digest(candidate_hash, expected_hash)
