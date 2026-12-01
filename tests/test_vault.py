import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from scripts.vault import ROOT, backup, restore


class BackupTest(unittest.TestCase):
    def test_online_backup_restore_and_integrity(self):
        ROOT.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp)
            with closing(sqlite3.connect(root / "main.sqlite3")) as db, db:
                db.execute("CREATE TABLE trips(id TEXT, owner TEXT, body TEXT)")
                db.execute("INSERT INTO trips VALUES ('trip', 'hashed', 'pending')")
            tag = backup(root)
            restore(root, tag, "recovered")
            with closing(sqlite3.connect(root / "recovered.sqlite3")) as db:
                self.assertEqual(db.execute("SELECT body FROM trips").fetchone(), ("pending",))
            with self.assertRaises(FileExistsError):
                restore(root, tag, "main")
            with (root / "backups" / tag / "trips.sqlite3").open("ab") as target:
                target.write(b"changed")
            with self.assertRaises(ValueError):
                restore(root, tag, "invalid")
            self.assertFalse((root / "invalid.sqlite3").exists())
