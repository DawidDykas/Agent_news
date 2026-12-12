"""Password hashing and verification backed by Argon2id."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

MIN_PASSWORD_LENGTH = 12

_hasher = PasswordHasher()

# Verifying against a dummy hash keeps the response time of an unknown
# username close to the one of a wrong password.
_DUMMY_HASH = _hasher.hash("timing-equalisation-placeholder")


class WeakPasswordError(ValueError):
    """Raised when a password does not meet the minimum policy."""


def validate_password_strength(password: str) -> None:
    """Reject passwords shorter than :data:`MIN_PASSWORD_LENGTH` characters.

    :param password: Candidate password from a form or the CLI.
    :raises WeakPasswordError: If the password is too short.
    """
    if len(password) < MIN_PASSWORD_LENGTH:
        raise WeakPasswordError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.",
        )


def hash_password(password: str) -> str:
    """Hash a password with Argon2id and the library defaults.

    :param password: Plain-text password.
    :returns: Encoded Argon2id hash.
    :rtype: str
    """
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Check a password against a stored hash.

    A malformed or empty hash is treated as a failed login rather than an
    error, so a corrupted row cannot crash the login route.

    :param password: Plain-text password.
    :param password_hash: Stored Argon2id hash.
    :returns: ``True`` when the password matches.
    :rtype: bool
    """
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """Report whether a stored hash uses outdated parameters.

    :param password_hash: Stored Argon2id hash.
    :returns: ``True`` when the hash should be replaced after a successful login.
    :rtype: bool
    """
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def burn_verification_time(password: str) -> None:
    """Spend the same time as a real verification for an unknown username.

    :param password: Password submitted by the client; never stored.
    """
    verify_password(password, _DUMMY_HASH)
