import time

import pyotp
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crypto
from app.api.deps import current_user_row
from app.config import get_settings
from app.db.models import LoginEvent, User
from app.db.session import get_db
from app.security import create_access_token, hash_password, verify_password
from app.services import accounts
from app.timeutil import utc_iso

router = APIRouter(prefix="/auth", tags=["auth"])

# Per-IP limiter (in memory) in front of the per-account lockout that is stored in the database.
_failures: dict[str, list[float]] = {}
_DUMMY_HASH = hash_password("not-the-password")  # same work whether or not the username exists
BAD_LOGIN = "Incorrect username, password or code."


class LoginIn(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=256)
    code: str | None = Field(default=None, max_length=32)


class PasswordIn(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)


class ConfirmIn(BaseModel):
    password: str = Field(max_length=256)


class CodeIn(BaseModel):
    code: str = Field(max_length=32)


class DisableIn(BaseModel):
    password: str = Field(max_length=256)
    code: str = Field(max_length=32)


class RecoverIn(BaseModel):
    username: str = Field(max_length=64)
    recovery_code: str = Field(max_length=32)
    new_password: str = Field(max_length=256)


def _ip(request: Request) -> str:
    return request.client.host if request.client else "?"


def _ip_check(ip: str) -> list[float]:
    s = get_settings()
    recent = [t for t in _failures.get(ip, []) if time.time() - t < s.login_lockout_seconds]
    if len(recent) >= s.max_login_failures * 2:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Too many attempts from this device. Try again in {s.login_lockout_seconds} seconds.")
    return recent


def _ip_fail(ip: str, recent: list[float]) -> None:
    _failures[ip] = [*recent, time.time()]


def _user(db: Session, username: str) -> User | None:
    accounts.bootstrap_admin(db)
    return db.scalar(select(User).where(User.username == username))


def _locked(user: User) -> HTTPException:
    secs = accounts.lock_remaining(user)
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Too many failed attempts. Try again in {secs // 60 + 1} minute(s).")


def _token(user: User) -> dict:
    token, ttl = create_access_token(user.username, user.token_version)
    return {"access_token": token, "token_type": "bearer", "expires_in": ttl, "username": user.username}


def _confirm_password(db: Session, user: User, password: str, ip: str) -> None:
    """Sensitive actions ask for the password again, and wrong guesses count toward the lockout."""
    if accounts.lock_remaining(user):
        raise _locked(user)
    if not verify_password(password, user.password_hash):
        accounts.register_failure(db, user)
        accounts.log(db, user.username, ip, False, "confirm", "wrong password on a sensitive action")
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Incorrect password.")


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = _ip(request)
    recent = _ip_check(ip)
    user = _user(db, body.username)
    if user and accounts.lock_remaining(user):
        accounts.log(db, user.username, ip, False, "lockout", "login while locked")
        raise _locked(user)
    pass_ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not (user and pass_ok):
        _ip_fail(ip, recent)
        if user:
            accounts.register_failure(db, user)
        accounts.log(db, body.username, ip, False, "login", "wrong password" if user else "unknown user")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, BAD_LOGIN)
    if user.totp_enabled:
        if not body.code:
            return {"two_factor_required": True}  # password was right; ask for the second factor
        code = body.code.strip()
        good = accounts.check_totp(db, user, code) or accounts.use_recovery_code(db, user, code)
        if not good:
            _ip_fail(ip, recent)
            accounts.register_failure(db, user)
            accounts.log(db, user.username, ip, False, "2fa", "wrong code")
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, BAD_LOGIN)
    accounts.register_success(db, user)
    _failures.pop(ip, None)
    accounts.log(db, user.username, ip, True, "login", "with 2FA" if user.totp_enabled else "")
    return _token(user)


@router.get("/me")
def me(user: User = Depends(current_user_row)):
    return {"username": user.username, "two_factor": user.totp_enabled, "recovery_codes_left": len([x for x in user.recovery_hashes.split(",") if x]),
            "password_changed_at": utc_iso(user.password_changed_at)}


@router.post("/password")
def change_password(body: PasswordIn, request: Request, user: User = Depends(current_user_row), db: Session = Depends(get_db)):
    _confirm_password(db, user, body.current_password, _ip(request))
    problem = accounts.password_problem(body.new_password, user.username)
    if problem:
        raise HTTPException(422, problem)
    if body.new_password == body.current_password:
        raise HTTPException(422, "Choose a password different from the current one.")
    accounts.set_password(db, user, body.new_password)
    accounts.log(db, user.username, _ip(request), True, "password", "changed; other devices signed out")
    return _token(user)  # this device stays signed in, all others are signed out


@router.post("/logout-all")
def logout_all(request: Request, user: User = Depends(current_user_row), db: Session = Depends(get_db)):
    user.token_version += 1
    db.commit()
    accounts.log(db, user.username, _ip(request), True, "logout-all")
    return _token(user)


@router.post("/2fa/setup")
def two_factor_setup(body: ConfirmIn, request: Request, user: User = Depends(current_user_row), db: Session = Depends(get_db)):
    if user.totp_enabled:
        raise HTTPException(409, "Two-factor sign-in is already on.")
    _confirm_password(db, user, body.password, _ip(request))
    secret = pyotp.random_base32()
    user.totp_secret = crypto.encrypt(secret)
    db.commit()
    return {"secret": secret, "uri": pyotp.TOTP(secret).provisioning_uri(name=user.username, issuer_name=get_settings().app_name)}


@router.post("/2fa/enable")
def two_factor_enable(body: CodeIn, request: Request, user: User = Depends(current_user_row), db: Session = Depends(get_db)):
    if user.totp_enabled or not user.totp_secret:
        raise HTTPException(409, "Start the setup first.")
    if not accounts.check_totp(db, user, body.code):
        raise HTTPException(422, "That code is not right. Check the time on your phone and try the next code.")
    user.totp_enabled = True
    user.token_version += 1  # old sessions were opened without 2FA
    db.commit()
    codes = accounts.new_recovery_codes(db, user)
    accounts.log(db, user.username, _ip(request), True, "2fa", "enabled")
    return {**_token(user), "recovery_codes": codes}


@router.post("/2fa/disable")
def two_factor_disable(body: DisableIn, request: Request, user: User = Depends(current_user_row), db: Session = Depends(get_db)):
    if not user.totp_enabled:
        raise HTTPException(409, "Two-factor sign-in is not on.")
    _confirm_password(db, user, body.password, _ip(request))
    if not (accounts.check_totp(db, user, body.code) or accounts.use_recovery_code(db, user, body.code)):
        accounts.register_failure(db, user)
        raise HTTPException(403, "Incorrect code.")
    user.totp_enabled, user.totp_secret, user.last_totp_step = False, "", 0
    user.token_version += 1
    db.commit()
    accounts.log(db, user.username, _ip(request), True, "2fa", "disabled")
    return _token(user)


@router.post("/recovery-codes")
def regenerate_recovery_codes(body: ConfirmIn, request: Request, user: User = Depends(current_user_row), db: Session = Depends(get_db)):
    """Makes a fresh set of 10 one-time codes (the old set stops working). They are shown once, so save them offline."""
    _confirm_password(db, user, body.password, _ip(request))
    codes = accounts.new_recovery_codes(db, user)
    accounts.log(db, user.username, _ip(request), True, "recovery", "new codes generated")
    return {"recovery_codes": codes}


@router.post("/recover")
def recover(body: RecoverIn, request: Request, db: Session = Depends(get_db)):
    """Forgot password: a one-time recovery code sets a new password. Needs no email."""
    ip = _ip(request)
    recent = _ip_check(ip)
    user = _user(db, body.username)
    generic = HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid username or recovery code.")
    if user and accounts.lock_remaining(user):
        raise _locked(user)
    problem = accounts.password_problem(body.new_password, body.username)
    if problem:  # checked first so a weak password never wastes a recovery code
        raise HTTPException(422, problem)
    if not user or not accounts.use_recovery_code(db, user, body.recovery_code):
        _ip_fail(ip, recent)
        if user:
            accounts.register_failure(db, user)
        accounts.log(db, body.username, ip, False, "recovery", "bad code")
        raise generic
    accounts.set_password(db, user, body.new_password)
    accounts.log(db, user.username, ip, True, "recovery", "password reset with a recovery code")
    return {"ok": True}


@router.get("/history")
def history(user: User = Depends(current_user_row), db: Session = Depends(get_db)):
    rows = db.scalars(select(LoginEvent).where(LoginEvent.username == user.username).order_by(LoginEvent.id.desc()).limit(25)).all()
    return [{"at": utc_iso(r.at), "ip": r.ip, "ok": r.ok, "event": r.event, "detail": r.detail} for r in rows]
