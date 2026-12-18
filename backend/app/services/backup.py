"""Encrypted nightly backup of the SQLite database. The copy is made with SQLite's online-backup API (safe while the app runs),
then encrypted, so a backup file is useless without DATA_ENCRYPTION_KEY."""
import json
import logging
import shutil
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
    _prune(dest_dir, s.backup_keep)
    log.info("Backup written: %s", out.name)
    result = verify(out)                       # prove the file we just wrote can really be restored
    if s.backup_copy_dir:
        try:
            copy_dir = Path(s.backup_copy_dir)
            copy_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(out, copy_dir / out.name)
            _prune(copy_dir, s.backup_keep)
            result["copied_to"] = str(copy_dir)
        except OSError as e:
            result["copy_error"] = type(e).__name__
            log.error("Could not copy the backup to %s: %s", s.backup_copy_dir, type(e).__name__)
    _write_status(result)
    return out


def _prune(folder: Path, keep: int) -> None:
    for old in sorted(folder.glob("candlecast-*.db.enc"))[:-keep]:  # keep the newest N
        old.unlink()


STATUS_FILE = Path("data") / "backup_status.json"
CRITICAL_TABLES = ("users", "stocks", "prices_daily", "journal_trades")


def verify(backup: Path) -> dict:
    """Restore test: decrypt the backup into a temporary file, run SQLite's integrity check and count the rows in the key tables."""
    out = {"file": backup.name, "checked_at": datetime.now().isoformat(timespec="seconds"), "ok": False}
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "restored.db"
        try:
            restore_to(backup, target)
            con = sqlite3.connect(target)
            try:
                out["integrity"] = con.execute("PRAGMA integrity_check").fetchone()[0]
                have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                out["rows"] = {t: con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in CRITICAL_TABLES if t in have}
                out["missing"] = [t for t in CRITICAL_TABLES if t not in have]
            finally:
                con.close()
            out["ok"] = out["integrity"] == "ok" and not out["missing"]
        except Exception as e:                  # wrong key, corrupt file, anything: the backup is not usable
            out["error"] = type(e).__name__
    if not out["ok"]:
        log.error("Backup restore test FAILED for %s: %s", backup.name, out.get("error") or out.get("integrity") or out.get("missing"))
    return out


def _write_status(result: dict) -> None:
    try:
        STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATUS_FILE.write_text(json.dumps(result), encoding="utf-8")
    except OSError:
        pass


def last_status() -> dict | None:
    try:
        return json.loads(STATUS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def restore_to(backup: Path, target: Path) -> None:
    """Decrypt a backup into a plain SQLite file at `target` (never overwrites the live database)."""
    if target.exists():
        raise FileExistsError(f"{target} already exists; choose a new file name")
    target.write_bytes(crypto.decrypt_bytes(backup.read_bytes()))
