"""Online SQLite backup and non-destructive restore into a new local slot."""
import argparse
import hashlib
import json
import re
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / ".local"
NAME = re.compile(r"[a-zA-Z0-9_-]{1,48}")


def checked(name):
    if not NAME.fullmatch(name):
        raise ValueError("Tên bản sao hoặc slot không hợp lệ.")
    return name


def copy_db(source, dest):
    if not source.is_file():
        raise ValueError("Chưa có cơ sở dữ liệu nguồn.")
    # Exclusive creation protects live stores and concurrent restore requests.
    with dest.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as reader:
            with closing(sqlite3.connect(dest)) as writer:
                reader.backup(writer)
                if writer.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                    raise ValueError("Kiểm tra SQLite thất bại.")
                writer.execute("SELECT id, owner, body FROM trips LIMIT 0")
    except BaseException:
        dest.unlink(missing_ok=True)
        raise


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def backup(root, slot="main"):
    source = root / (checked(slot) + ".sqlite3")
    tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:12]
    folder = root / "backups" / tag
    folder.mkdir(parents=True)
    target = folder / "trips.sqlite3"
    copy_db(source, target)
    (folder / "manifest.json").write_text(json.dumps({"sha256": digest(target), "version": 1}), encoding="utf-8")
    return tag


def restore(root, tag, slot):
    folder = root / "backups" / checked(tag)
    source = folder / "trips.sqlite3"
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("version") != 1 or digest(source) != manifest.get("sha256"):
        raise ValueError("Fingerprint của bản sao không khớp.")
    copy_db(source, root / (checked(slot) + ".sqlite3"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("backup").add_argument("--slot", default="main")
    r = sub.add_parser("restore")
    r.add_argument("tag")
    r.add_argument("--slot", required=True)
    args = parser.parse_args()
    if args.action == "backup":
        print(backup(ROOT, args.slot))
    else:
        restore(ROOT, args.tag, args.slot)
        print(f"python -m src.server --slot {args.slot}")


if __name__ == "__main__":
    main()
