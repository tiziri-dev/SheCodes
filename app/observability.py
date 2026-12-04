"""Logs JSON et compteur de requêtes, sans mots de passe ni jetons."""

import json
import logging
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from threading import Lock


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            },
            ensure_ascii=False,
        )


def configure_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())


request_counts: Counter[str] = Counter()
request_counts_lock = Lock()


def count_request(status_code: int) -> None:
    with request_counts_lock:
        request_counts[str(status_code)] += 1


def snapshot_counts() -> dict[str, int]:
    with request_counts_lock:
        return dict(request_counts)