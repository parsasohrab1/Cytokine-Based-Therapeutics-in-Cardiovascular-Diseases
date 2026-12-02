import os
from pathlib import Path

_db = Path(__file__).resolve().parent / "_test.sqlite"
if _db.exists():
    _db.unlink()
os.environ["DATABASE_URL"] = "sqlite:///" + _db.as_posix()
os.environ.pop("REDIS_URL", None)
