"""The users table and its case-insensitive lookup."""

import uuid

import pytest
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.db.models.user import User
from app.db.repositories.user import UserRepository


@pytest.fixture
def user_repo(db_engine):
    session = sessionmaker(bind=db_engine)()
    created = []
    try:
        yield UserRepository(session), created
    finally:
        session.execute(delete(User).where(User.username.like("Repo Test%")))
        session.commit()
        session.close()


def test_username_is_unique_ignoring_case(user_repo) -> None:
    repo, created = user_repo
    name = f"Repo Test {uuid.uuid4().hex[:6]}"
    user = repo.create_user(username=name, password_hash="hash")
    created.append(user)
    repo.session.commit()

    assert repo.get_by_username(name.upper()) is not None
    assert repo.get_by_username(f"  {name.lower()}  ") is not None

    with pytest.raises(Exception):
        repo.create_user(username=name.upper(), password_hash="other")
        repo.session.commit()
    repo.session.rollback()


def test_last_login_is_recorded(user_repo) -> None:
    repo, created = user_repo
    user = repo.create_user(
        username=f"Repo Test {uuid.uuid4().hex[:6]}",
        password_hash="hash",
    )
    created.append(user)
    repo.session.commit()
    assert user.last_login_at is None

    repo.touch_last_login(user)
    repo.session.commit()

    repo.session.refresh(user)
    assert user.last_login_at is not None
    assert user.is_active is True
    assert user.is_admin is True
