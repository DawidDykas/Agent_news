"""The create-admin command and its guards."""

import uuid

import pytest
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.auth.passwords import WeakPasswordError, verify_password
from app.cli import create_admin, main
from app.db.models.user import User


@pytest.fixture
def factory(db_engine):
    session_factory = sessionmaker(bind=db_engine)
    try:
        yield session_factory
    finally:
        session = session_factory()
        session.execute(delete(User).where(User.username.like("cli-%")))
        session.commit()
        session.close()


def test_creates_the_account_with_a_verifiable_hash(factory) -> None:
    name = f"cli-{uuid.uuid4().hex[:6]}"

    user_id = create_admin(name, "a-long-enough-password", session_factory=factory)

    session = factory()
    user = session.get(User, user_id)
    assert user is not None
    assert user.username == name
    assert user.is_admin is True
    assert verify_password("a-long-enough-password", user.password_hash) is True
    session.close()


def test_duplicate_username_is_rejected(factory) -> None:
    name = f"cli-{uuid.uuid4().hex[:6]}"
    create_admin(name, "a-long-enough-password", session_factory=factory)

    with pytest.raises(ValueError, match="already exists"):
        create_admin(name.upper(), "another-long-password", session_factory=factory)


def test_weak_password_is_rejected_before_any_write(factory) -> None:
    name = f"cli-{uuid.uuid4().hex[:6]}"

    with pytest.raises(WeakPasswordError):
        create_admin(name, "short", session_factory=factory)

    session = factory()
    session.close()
    session = factory()
    assert session.query(User).filter(User.username == name).count() == 0
    session.close()


def test_main_reports_exit_codes(factory, monkeypatch, capsys) -> None:
    name = f"cli-{uuid.uuid4().hex[:6]}"
    monkeypatch.setattr("app.cli.SessionLocal", factory)
    monkeypatch.setattr("sys.stdin", __import__("io").StringIO("a-long-enough-password\n"))

    assert main(["create-admin", "--username", name, "--password-stdin"]) == 0
    assert "Created admin" in capsys.readouterr().out

    monkeypatch.setattr("sys.stdin", __import__("io").StringIO("a-long-enough-password\n"))
    assert main(["create-admin", "--username", name.upper(), "--password-stdin"]) == 1
    assert "already exists" in capsys.readouterr().err

    monkeypatch.setattr("sys.stdin", __import__("io").StringIO("short\n"))
    assert main(["create-admin", "--username", f"cli-{uuid.uuid4().hex[:6]}", "--password-stdin"]) == 2


def test_first_admin_inherits_the_anonymous_preferences(factory, db_engine) -> None:
    from datetime import UTC, datetime

    from app.db.models import Category
    from app.db.models.summary import UserPreference
    from sqlalchemy import func, select

    session = factory()
    session.query(UserPreference).filter(UserPreference.user_id == "anonymous").delete()
    category = Category(name=f"Adopt {uuid.uuid4().hex[:6]}", keywords=["x"])
    session.add(category)
    session.commit()
    session.add(
        UserPreference(
            user_id="anonymous",
            category_id=category.id,
            weight=5,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        ),
    )
    session.commit()
    category_id = str(category.id)
    session.close()

    name = f"cli-{uuid.uuid4().hex[:6]}"
    user_id = create_admin(name, "a-long-enough-password", session_factory=factory)

    session = factory()
    owners = set(
        session.execute(
            select(UserPreference.user_id).where(UserPreference.category_id == category_id),
        ).scalars(),
    )
    assert owners == {user_id}
    session.execute(UserPreference.__table__.delete().where(UserPreference.category_id == category_id))
    session.execute(__import__("sqlalchemy").text("delete from categories where id = :i"), {"i": category_id})
    session.commit()
    session.close()
