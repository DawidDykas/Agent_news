"""User lookups used by the login form and the admin CLI."""

from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db.models.summary import UserPreference
from app.db.models.user import User
from app.db.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Queries over operator accounts."""

    def __init__(self, session: Session) -> None:
        """Bind the repository to the ``users`` table.

        :param session: Active SQLAlchemy session.
        """
        super().__init__(session, User)

    def get_by_username(self, username: str) -> User | None:
        """Find an account by username, ignoring case.

        :param username: Typed username.
        :returns: Matching account or ``None``.
        :rtype: User | None
        """
        stmt = select(User).where(func.lower(User.username) == username.strip().lower())
        return self.session.execute(stmt).scalar_one_or_none()

    def count_users(self) -> int:
        """Count existing accounts.

        :returns: Number of rows in ``users``.
        :rtype: int
        """
        return self.session.execute(select(func.count(User.id))).scalar_one()

    def create_user(
        self,
        *,
        username: str,
        password_hash: str,
        is_admin: bool = True,
    ) -> User:
        """Insert an account and flush it.

        :param username: Display username; must be unique ignoring case.
        :param password_hash: Argon2id hash produced by the password helper.
        :param is_admin: Whether the account may administer the app.
        :returns: Persisted account.
        :rtype: User
        """
        return self.create(
            username=username.strip(),
            password_hash=password_hash,
            is_admin=is_admin,
        )

    def touch_last_login(self, user: User) -> User:
        """Record a successful sign-in.

        :param user: Account that just authenticated.
        :returns: The updated account.
        :rtype: User
        """
        return self.update(user, last_login_at=datetime.now(UTC))

    def adopt_anonymous_preferences(self, user_id: str) -> int:
        """Move preferences owned by the pre-auth ``anonymous`` id to an account.

        :param user_id: Identifier of the account that should own them.
        :returns: Number of rows reassigned.
        :rtype: int
        """
        result = self.session.execute(
            update(UserPreference)
            .where(UserPreference.user_id == "anonymous")
            .values(user_id=user_id),
        )
        return result.rowcount or 0
