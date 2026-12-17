"""Account rules: password policy, lockout, two-factor codes, recovery codes. No HTTP here."""
import secrets
import time
from datetime import datetime, timedelta, timezone

import pyotp
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import crypto
from app.config import get_settings
from app.db.models import LoginEvent, User
from app.security import hash_password

COMMON = {"password", "password123", "123456789012", "qwertyuiop12", "iloveyou1234", "admin1234567", "letmein12345", "welcome12345"}
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I confusion
RECOVERY_COUNT = 10


def now() -> datetime:
    return datetime.now(timezone.utc)


def password_problem(password: str, username: str) -> str | None:
    if len(password) < 12:
        return "Use at least 12 characters. A few random words in a row is a good, easy-to-remember choice."
    if len(password) > 128:
        return "Use 128 characters or fewer."
    low = password.lower()
    if low in COMMON or username.lower() in low:
        return "That password is too easy to guess, or contains your username."
    if len(set(password)) < 5:
        return "Use a wider mix of characters."
    return None


def bootstrap_admin(db: Session) -> None:
    """First start: create the user from ADMIN_USERNAME / ADMIN_PASSWORD_HASH in .env. After that the database is the source of truth."""
    s = get_settings()
    if s.admin_username and s.admin_password_hash and db.scalar(select(User.id).limit(1)) is None:
        db.add(User(username=s.admin_username, password_hash=s.admin_password_hash))
        db.commit()


def log(db: Session, username: str, ip: str, ok: bool, event: str, detail: str = "") -> None:
    db.add(LoginEvent(username=username[:64], ip=ip[:64], ok=ok, event=event, detail=detail[:120]))
    db.execute(delete(LoginEvent).where(LoginEvent.at < now() - timedelta(days=90)))  # keep three months of history
    db.commit()


def lock_remaining(user: User) -> int:
    if user.locked_until is None:
        return 0
    until = user.locked_until if user.locked_until.tzinfo else user.locked_until.replace(tzinfo=timezone.utc)
    return max(0, int((until - now()).total_seconds()))


def register_failure(db: Session, user: User) -> None:
    """Persistent, escalating lockout: after the allowed failures each further miss doubles the wait, up to 15 minutes."""
    s = get_settings()
    user.failed_count += 1
    over = user.failed_count - s.max_login_failures
    if over >= 0:
        user.locked_until = now() + timedelta(seconds=min(900, s.login_lockout_seconds * 2 ** over))
    db.commit()


def register_success(db: Session, user: User) -> None:
    user.failed_count, user.locked_until = 0, None
    db.commit()


# ---- two-factor (TOTP) ----
def totp_for(user: User) -> pyotp.TOTP:
    return pyotp.TOTP(crypto.decrypt(user.totp_secret))


def check_totp(db: Session, user: User, code: str) -> bool:
    """Accepts the current 30-second code (plus one either side for clock drift). A code can be used only once."""
    code = code.strip().replace(" ", "")
    if not (code.isdigit() and len(code) == 6) or not user.totp_secret:
        return False
    t, step = totp_for(user), int(time.time() // 30)
    for s in (step - 1, step, step + 1):
        if s > user.last_totp_step and secrets.compare_digest(t.at(s * 30), code):
            user.last_totp_step = s
            db.commit()
            return True
    return False


# ---- recovery codes ----
def new_recovery_codes(db: Session, user: User) -> list[str]:
    codes = ["-".join("".join(secrets.choice(CODE_ALPHABET) for _ in range(4)) for _ in range(3)) for _ in range(RECOVERY_COUNT)]
    user.recovery_hashes = ",".join(crypto.keyed_hash(c) for c in codes)
    db.commit()
    return codes


def use_recovery_code(db: Session, user: User, code: str) -> bool:
    h = crypto.keyed_hash(code.strip().upper())
    stored = [x for x in user.recovery_hashes.split(",") if x]
    match = next((x for x in stored if secrets.compare_digest(x, h)), None)
    if match is None:
        return False
    stored.remove(match)  # single use
    user.recovery_hashes = ",".join(stored)
    db.commit()
    return True


def set_password(db: Session, user: User, new_password: str) -> None:
    user.password_hash = hash_password(new_password)
    user.token_version += 1
    user.password_changed_at = now()
    user.failed_count, user.locked_until = 0, None
    db.commit()
