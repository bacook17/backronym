"""Private first-attempt journal for the offline naming recorder."""

from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import tempfile


def digest(value):
    """Use the same stable encoding for run settings and saved progress."""
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(data.encode("utf-8")).hexdigest()


@contextmanager
def journal(output: Path, *, resume: bool):
    """Lock the private sidecar for the lifetime of a single recording process."""
    path = output.with_name(output.name + ".progress")
    if os.path.lexists(output) or path.is_symlink():
        raise FileExistsError("Choose a new output path.")
    if not resume:
        # SQLite may consume or delete these on opening a new database.
        if any(os.path.lexists(str(path) + suffix) for suffix in ("-journal", "-shm", "-wal")):
            raise FileExistsError("Choose a new progress file.")
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, timeout=0)) as db:
        db.execute("PRAGMA locking_mode=EXCLUSIVE")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN EXCLUSIVE")
        if not resume:
            db.execute("CREATE TABLE progress (id INTEGER PRIMARY KEY, body TEXT, checksum TEXT)")
        db.commit()
        yield Journal(db, resume)


class Journal:
    def __init__(self, db, resume):
        self.db = db
        self.resume = resume

    def start(self, run, targets):
        self.signature = digest([run, targets])
        if not self.resume:
            self.save(run)
            return
        row = self.db.execute("SELECT body, checksum FROM progress WHERE id=1").fetchone()
        if row is None or digest(row[0]) != row[1]:
            raise ValueError("Missing or damaged progress.")
        saved = json.loads(row[0])
        if saved["signature"] != self.signature:
            raise ValueError("Run settings differ.")
        previous = saved["run"]
        completed = list(previous["replies"])
        if completed != targets[:len(completed)]:
            raise ValueError("Invalid attempt order.")
        for key in ("replies", "seconds", "usage", "failures"):
            run[key] = previous[key]

    def save(self, run):
        body = json.dumps({"signature": self.signature, "run": run}, allow_nan=False)
        self.db.execute("INSERT OR REPLACE INTO progress VALUES (1, ?, ?)", (body, digest(body)))
        self.db.commit()


def publish(output, run):
    """Install a complete private JSON file atomically, never overwriting results."""
    fd, name = tempfile.mkstemp(dir=output.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(run, stream, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(name, output)
    finally:
        os.unlink(name)
