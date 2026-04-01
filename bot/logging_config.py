import logging
import os
import sys

import structlog


class _DualWriter:
    """Пишет JSON-строки structlog в файл и в stdout (Docker logs)."""

    def __init__(self, path: str) -> None:
        self._f = open(path, "a", encoding="utf-8")

    def write(self, s: str) -> None:
        self._f.write(s)
        sys.stdout.write(s)

    def flush(self) -> None:
        self._f.flush()
        sys.stdout.flush()


def configure_logging(service_name: str) -> None:
    os.makedirs("logs", exist_ok=True)
    path = os.path.join("logs", f"{service_name}.log")
    writer = _DualWriter(path)
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=writer),
        cache_logger_on_first_use=True,
    )
