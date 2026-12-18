"""Restore test: decrypt a backup into a temporary file and check it is a healthy database. Never touches the live database.
Usage: python scripts/verify_backup.py [data/backups/candlecast-YYYYMMDD-HHMMSS.db.enc]   (default: the newest backup)"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.backup import backup_dir, verify  # noqa: E402

files = [Path(sys.argv[1])] if len(sys.argv) > 1 else sorted(backup_dir().glob("candlecast-*.db.enc"))[-1:]
if not files:
    sys.exit("No backup found.")
result = verify(files[0])
print(json.dumps(result, indent=2))
sys.exit(0 if result["ok"] else 1)
