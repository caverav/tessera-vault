from __future__ import annotations

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def init_db() -> None:
    from . import models  # noqa: F401 - register models on the metadata

    db.create_all()
