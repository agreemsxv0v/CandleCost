from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import User
from app.db.session import get_db
from app.security import decode_token

bearer = HTTPBearer(auto_error=False)


def current_user_row(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    decoded = decode_token(cred.credentials) if cred else None
    user = db.scalar(select(User).where(User.username == decoded[0])) if decoded else None
    # The token must match the user's current version: changing the password or "log out everywhere" invalidates older tokens.
    if not user or decoded[1] != user.token_version:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    return user


def current_user(user: User = Depends(current_user_row)) -> str:
    return user.username
