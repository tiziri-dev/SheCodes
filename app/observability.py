"""Logs JSON et compteur de requêtes, sans mots de passe ni jetons."""

from collections import Counter
from datetime import datetime, timezone
import json
import logging
import os
import sys
from threading import Lock
from typing import Any


def _get_log_level() -> str:
    try:
        from app.config import settings  # type: ignore

        level = getattr(settings, "LOG_LEVEL", None)
        if level:
            return str(level).upper()
    except Exception:
        pass
    return os.getenv("LOG_LEVEL", "INFO").upper()


class JsonFormatter(logging.Formatter):
    """Formate chaque log en JSON propre, sans exposer de secrets."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Champs contextuels optionnels passés via `extra={"event": ..., ...}`
        for key in ("event", "request_id", "user_id", "role", "status_code", "duration_ms"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(_get_log_level())

    # Évite les doublons de logs si Uvicorn ou SQLAlchemy ont déjà des handlers
    for noisy_logger in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uv_log = logging.getLogger(noisy_logger)
        uv_log.handlers = []
        uv_log.propagate = True


request_counts: Counter[str] = Counter()
request_counts_lock = Lock()


def count_request(status_code: int) -> None:
    with request_counts_lock:
        request_counts[str(status_code)] += 1


def snapshot_counts() -> dict[str, int]:
    with request_counts_lock:
        return dict(request_counts)