
from sqlalchemy.orm import Session
from pwdlib import PasswordHash

from app.models.user import User


# Initialise password hashing
password_hasher = PasswordHash.recommended()


def authenticate_user(
    db: Session,
    username: str,
    password: str
) -> User | None:

    # Find the user by username
    user = (
        db.query(User)
        .filter(User.username == username)
        .first()
    )

    # Check whether the user exists
    if user is None:
        return None

    # Check whether the account is active
    if not user.is_active:
        return None

    # Verify the supplied password
    if not password_hasher.verify(
        password,
        user.password_hash
    ):
        return None

    # Authentication successful
    return user


def hash_password(password: str) -> str:
    return password_hasher.hash(password)
