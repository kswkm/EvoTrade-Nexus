"""Legacy guard for callers of the former create_all() initializer."""


def init_db() -> None:
    raise RuntimeError(
        "Automatic schema creation is disabled. Apply database revisions with "
        "'python -m alembic upgrade head'."
    )
