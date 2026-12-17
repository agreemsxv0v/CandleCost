"""Decrypt a backup into a new SQLite file you can inspect or copy over the live database (with the app stopped).
Usage: python scripts/restore_backup.py data/backups/candlecast-YYYYMMDD-HHMMSS.db.enc restored.db"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.backup import restore_to  # noqa: E402

if len(sys.argv) != 3:
    sys.exit(__doc__)
restore_to(Path(sys.argv[1]), Path(sys.argv[2]))
print(f"Restored to {sys.argv[2]}. Stop the app, then replace data/candlecast.db with it if you want to roll back.")
