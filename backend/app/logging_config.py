"""Shared structured JSON logging configuration for all Python services."""

import logging

from pythonjsonlogger import jsonlogger


def setup_logging(service_name: str, level: str = "INFO") -> None:
    """Configure structured JSON logging for the given service.

    All log records will be emitted as JSON to stdout with fields:
    timestamp, level, service, name, message (plus any extra fields).
    """
    handler = logging.StreamHandler()
    formatter = jsonlogger.JsonFormatter(
        fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
        rename_fields={"asctime": "timestamp", "levelname": "level"},
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Inject service name into every log record automatically
    old_factory = logging.getLogRecordFactory()

    def record_factory(*args, **kwargs):
        record = old_factory(*args, **kwargs)
        record.service = service_name
        return record

    logging.setLogRecordFactory(record_factory)
