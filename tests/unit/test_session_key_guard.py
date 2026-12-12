"""The session signing key must not stay on a shipped placeholder."""

import pytest

from app.auth.session import InsecureSessionKeyError, ensure_usable_secret_key
from app.config import DEFAULT_SECRET_KEY, PLACEHOLDER_SECRET_KEYS

STRONG_KEY = "m" + "x" * 63


@pytest.mark.parametrize("placeholder", sorted(PLACEHOLDER_SECRET_KEYS))
def test_placeholder_key_refuses_to_start_outside_debug(placeholder: str) -> None:
    with pytest.raises(InsecureSessionKeyError) as error:
        ensure_usable_secret_key(placeholder, debug=False)

    assert "SECURITY__SECRET_KEY" in str(error.value)


@pytest.mark.parametrize("placeholder", sorted(PLACEHOLDER_SECRET_KEYS))
def test_placeholder_key_is_tolerated_in_debug(placeholder: str) -> None:
    assert ensure_usable_secret_key(placeholder, debug=True) is None


def test_generated_key_passes_in_both_modes() -> None:
    assert ensure_usable_secret_key(STRONG_KEY, debug=False) is None
    assert ensure_usable_secret_key(STRONG_KEY, debug=True) is None


def test_default_constant_is_covered_by_the_guard() -> None:
    assert DEFAULT_SECRET_KEY in PLACEHOLDER_SECRET_KEYS
