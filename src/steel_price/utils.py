from __future__ import annotations

import hashlib
import logging
from pathlib import Path


def configure_logging(log_dir: Path) -> logging.Logger:
    """Configure console and file logging for ingestion runs."""
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("steelbenchmarker_ingestion")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    file_handler = logging.FileHandler(log_dir / "steelbenchmarker_ingestion.log")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


def sha256_file(path: Path) -> str:
    """Return a SHA-256 checksum for a local file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
