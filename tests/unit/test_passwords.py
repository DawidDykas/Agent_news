"""Argon2id hashing and the password policy."""

import time

import pytest

from app.auth.passwords import (
    MIN_PASSWORD_LENGTH,
    WeakPasswordError,
    burn_verification_time,
    hash_password,
    needs_rehash,
    validate_password_strength,
    verify_password,
)


def test_hash_round_trip() -> None:
    password_hash = hash_password("correct horse battery staple")

    assert password_hash.startswith("$argon2id$")
    assert verify_password("correct horse battery staple", password_hash) is True
    assert verify_password("wrong password entirely", password_hash) is False


def test_every_hash_has_its_own_salt() -> None:
    first = hash_password("same-password-123")
    second = hash_password("same-password-123")

    assert first != second
    assert verify_password("same-password-123", first) is True
    assert verify_password("same-password-123", second) is True


@pytest.mark.parametrize("broken", ["", "not-a-hash", "$argon2id$garbage"])
def test_malformed_hashes_fail_closed(broken) -> None:
    assert verify_password("whatever-password", broken) is False


def test_unknown_username_still_spends_verification_time() -> None:
    started = time.perf_counter()
    burn_verification_time("some-password-123")
    elapsed = time.perf_counter() - started

    assert elapsed > 0.001


def test_rehash_detects_other_parameters() -> None:
    from argon2 import PasswordHasher

    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash("pw")
    assert needs_rehash(weak) is True
    assert needs_rehash(hash_password("pw")) is False
    assert needs_rehash("garbage") is True


def test_password_policy_rejects_short_passwords() -> None:
    with pytest.raises(WeakPasswordError):
        validate_password_strength("a" * (MIN_PASSWORD_LENGTH - 1))

    validate_password_strength("a" * MIN_PASSWORD_LENGTH)
