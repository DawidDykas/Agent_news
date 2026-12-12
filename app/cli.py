"""Administrative command line entry points.

Usage from the compose stack::

    docker compose exec api python -m app.cli create-admin --username admin
"""

import argparse
import getpass
import logging
import sys
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.auth.passwords import (
    WeakPasswordError,
    hash_password,
    validate_password_strength,
)
from app.db.repositories.user import UserRepository
from app.db.session import SessionLocal

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], Session]


def create_admin(
    username: str,
    password: str,
    *,
    session_factory: SessionFactory = SessionLocal,
) -> str:
    """Insert the operator account and return its identifier.

    :param username: Login name; surrounding whitespace is stripped.
    :param password: Plain-text password; validated against the policy.
    :param session_factory: Session factory, overridable in tests.
    :returns: Identifier of the created account.
    :rtype: str
    :raises WeakPasswordError: If the password is shorter than the policy.
    :raises ValueError: If the username is empty or already taken.
    """
    username = username.strip()
    if not username:
        raise ValueError("Username must not be empty.")
    validate_password_strength(password)

    session = session_factory()
    try:
        repo = UserRepository(session)
        if repo.get_by_username(username) is not None:
            raise ValueError(f"User {username!r} already exists.")
        user = repo.create_user(username=username, password_hash=hash_password(password))
        # Rows owned by the pre-auth "anonymous" id can only exist from before
        # the first account; move them so the personal feed survives.
        adopted = repo.adopt_anonymous_preferences(str(user.id))
        session.commit()
        logger.info("Created admin account %s (%s)", user.username, user.id)
        if adopted:
            logger.info("Moved %s anonymous preference row(s) to %s", adopted, user.username)
        return str(user.id)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def set_password(
    username: str,
    password: str,
    *,
    session_factory: SessionFactory = SessionLocal,
) -> str:
    """Replace the password hash of an existing account.

    :param username: Login name, matched case-insensitively.
    :param password: New plain-text password; validated against the policy.
    :param session_factory: Session factory, overridable in tests.
    :returns: Identifier of the updated account.
    :rtype: str
    :raises WeakPasswordError: If the password is shorter than the policy.
    :raises ValueError: If the account does not exist.
    """
    validate_password_strength(password)

    session = session_factory()
    try:
        repo = UserRepository(session)
        user = repo.get_by_username(username)
        if user is None:
            raise ValueError(f"User {username!r} does not exist.")
        repo.update(user, password_hash=hash_password(password))
        session.commit()
        logger.info("Password changed for %s", user.username)
        return str(user.id)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _read_password(password_stdin: bool) -> str:
    """Read the password from stdin or an interactive prompt.

    :param password_stdin: Read a single line from stdin instead of prompting.
    :returns: Password without the trailing newline.
    :rtype: str
    :raises ValueError: If the two interactive prompts differ.
    """
    if password_stdin:
        return sys.stdin.readline().rstrip("\n")
    first = getpass.getpass("Password: ")
    second = getpass.getpass("Repeat password: ")
    if first != second:
        raise ValueError("Passwords do not match.")
    return first


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and return the process exit code.

    :param argv: Command line arguments without the program name.
    :returns: ``0`` on success, non-zero on a rejected request.
    :rtype: int
    """
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (
        ("create-admin", "Create an operator account."),
        ("set-password", "Change the password of an existing account."),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--username", required=True, help="Login name.")
        command.add_argument(
            "--password-stdin",
            action="store_true",
            help="Read the password from stdin instead of prompting.",
        )

    args = parser.parse_args(argv)
    handler = create_admin if args.command == "create-admin" else set_password
    try:
        user_id = handler(args.username, _read_password(args.password_stdin))
    except WeakPasswordError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    verb = "Created admin" if args.command == "create-admin" else "Updated password for"
    print(f"{verb} {args.username.strip()!r} ({user_id})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
