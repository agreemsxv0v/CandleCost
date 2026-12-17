"""Encrypted nightly backup of the SQLite database. The copy is made with SQLite's online-backup API (safe while the app runs),
then encrypted, so a backup file is useless without DATA_ENCRYPTION_KEY."""
import logging
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

from sqlalchemy.engine import make_url

from app import crypto
from app.config import get_settings

log = logging.getLogger("candlecast.backup")


def _db_path() -> Path | None:
    url = make_url(get_settings().database_url)
    return Path(url.database) if url.drivername.startswith("sqlite") and url.database else None


def backup_dir() -> Path:
    return Path("data") / "backups"


def make_backup(dest_dir: Path | None = None) -> Path | None:
    s = get_settings()
    src = _db_path()
    if not s.backup_enabled or src is None or not src.exists():
        return None
    dest_dir = dest_dir or backup_dir()
    dest_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "snapshot.db"
        a, b = sqlite3.connect(src), sqlite3.connect(copy)
        try:
            a.backup(b)
        finally:
            b.close()
            a.close()
        out = dest_dir / f"candlecast-{datetime.now():%Y%m%d-%H%M%S}.db.enc"
        out.write_bytes(crypto.encrypt_bytes(copy.read_bytes()))
    for old in sorted(dest_dir.glob("candlecast-*.db.enc"))[:-s.backup_keep]:  # keep the newest N
        old.unlink()
    log.info("Backup written: %s", out.name)
    return out


def restore_to(backup: Path, target: Path) -> None:
    """Decrypt a backup into a plain SQLite file at `target` (never overwrites the live database)."""
    if target.exists():
        raise FileExistsError(f"{target} already exists; choose a new file name")
    target.write_bytes(crypto.decrypt_bytes(backup.read_bytes()))
