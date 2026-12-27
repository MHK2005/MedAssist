"""Declarative base for all ORM models.

Models are added from Phase 1 onward. Alembic imports this module to
discover metadata for autogenerate, so every model module must be
imported in app/models/__init__.py or migrations will come out empty.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
