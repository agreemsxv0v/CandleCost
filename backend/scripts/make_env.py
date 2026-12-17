"""Create backend/.env with a fresh secret key and a hashed admin password.
Usage: python scripts/make_env.py <username>   (the password is read from the prompt, never written in plain text)"""
import getpass
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.crypto import new_key  # noqa: E402
from app.security import hash_password  # noqa: E402

env = Path(__file__).resolve().parents[1] / ".env"
if env.exists():
    sys.exit(".env already exists; delete it first if you want to regenerate")
user = sys.argv[1] if len(sys.argv) > 1 else input("Username: ")
pw = getpass.getpass("Password: ")
env.write_text(
    f"DATABASE_URL=sqlite:///./data/candlecast.db\nSECRET_KEY={secrets.token_urlsafe(48)}\nADMIN_USERNAME={user}\n"
    f"ADMIN_PASSWORD_HASH={hash_password(pw)}\nACCESS_TOKEN_MINUTES=720\nDATA_ENCRYPTION_KEY={new_key()}\n"
)
print(f"Wrote {env}")
