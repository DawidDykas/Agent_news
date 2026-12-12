"""Signed session cookies shared by the login routes and the dependencies."""

from dataclasses import dataclass
from functools import lru_cache

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from starlette.responses import Response

from app.config import PLACEHOLDER_SECRET_KEYS, SecuritySettings, get_settings

SALT = "agent-news-session"


class InsecureSessionKeyError(RuntimeError):
    """Raised when the app would sign sessions with a shipped placeholder key."""


def ensure_usable_secret_key(secret_key: str, *, debug: bool) -> None:
    """Refuse to start with a placeholder session key outside debug mode.

    Anyone who knows the placeholder can forge a session cookie, so a
    deployment must replace ``SECURITY__SECRET_KEY`` before it starts.

    :param secret_key: Value configured through ``SECURITY__SECRET_KEY``.
    :param debug: Active debug flag; debug mode is allowed to run the default.
    :returns: None
    :rtype: None
    :raises InsecureSessionKeyError: when the key is a placeholder and ``debug``
        is disabled.
    """
    if debug:
        return
    if secret_key in PLACEHOLDER_SECRET_KEYS:
        raise InsecureSessionKeyError(
            "SECURITY__SECRET_KEY is still a shipped placeholder; generate one "
            'with: python -c "import secrets; print(secrets.token_urlsafe(48))"',
        )


@dataclass(frozen=True)
class Session:
    """Decoded session payload.

    :param user_id: Identifier of the signed-in account.
    """

    user_id: str


class SessionCodec:
    """Sign, verify and attach the session cookie."""

    def __init__(self, settings: SecuritySettings) -> None:
        """Build the serializer from the configured secret.

        :param settings: Security settings holding the signing key and TTL.
        """
        self._settings = settings
        self._serializer = URLSafeTimedSerializer(
            settings.secret_key.get_secret_value(),
            salt=SALT,
        )

    @property
    def cookie_name(self) -> str:
        """Return the configured cookie name.

        :returns: Cookie name.
        :rtype: str
        """
        return self._settings.cookie_name

    @property
    def max_age(self) -> int:
        """Return the session lifetime in seconds.

        :returns: ``session_ttl_days`` expressed in seconds.
        :rtype: int
        """
        return self._settings.session_ttl_days * 86_400

    def dumps(self, user_id: str) -> str:
        """Sign a session token for the given account.

        :param user_id: Account identifier.
        :returns: Signed cookie value.
        :rtype: str
        """
        return self._serializer.dumps({"uid": user_id})

    def loads(self, token: str | None) -> Session | None:
        """Verify a cookie value and decode it.

        A missing, tampered or expired token yields ``None`` so callers can
        treat every failure as "not signed in".

        :param token: Raw cookie value.
        :returns: Decoded session or ``None``.
        :rtype: Session | None
        """
        if not token:
            return None
        try:
            payload = self._serializer.loads(token, max_age=self.max_age)
        except (BadSignature, SignatureExpired):
            return None
        user_id = payload.get("uid") if isinstance(payload, dict) else None
        return Session(user_id=user_id) if user_id else None

    def set_cookie(self, response: Response, user_id: str) -> None:
        """Attach a fresh session cookie to a response.

        :param response: Response that will carry the cookie.
        :param user_id: Account that just authenticated.
        """
        response.set_cookie(
            self.cookie_name,
            self.dumps(user_id),
            max_age=self.max_age,
            httponly=True,
            samesite="lax",
            secure=self._settings.cookie_secure,
            path="/",
        )

    def clear_cookie(self, response: Response) -> None:
        """Remove the session cookie from the client.

        :param response: Response that will expire the cookie.
        """
        response.delete_cookie(
            self.cookie_name,
            httponly=True,
            samesite="lax",
            secure=self._settings.cookie_secure,
            path="/",
        )


@lru_cache(maxsize=1)
def get_codec() -> SessionCodec:
    """Return the process-wide session codec built from the settings.

    :returns: Cached codec.
    :rtype: SessionCodec
    """
    return SessionCodec(get_settings().security)
