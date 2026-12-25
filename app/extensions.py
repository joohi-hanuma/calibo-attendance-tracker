from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utcnow() -> datetime:
    """Return naive UTC datetime compatible with MySQL DATETIME columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
