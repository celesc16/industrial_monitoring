from datetime import datetime, timezone


def utc_now_naive() -> datetime:
    """Devuelve la hora actual en UTC como datetime naive.

    SQLite no guarda zona horaria, por eso las fechas se persisten
    siempre naive en UTC.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)
