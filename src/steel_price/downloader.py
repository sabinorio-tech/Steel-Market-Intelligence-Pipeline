from __future__ import annotations

import logging
import time
from pathlib import Path

import requests


PDF_MAGIC = b"%PDF"


class DownloadError(RuntimeError):
    """Raised when SteelBenchmarker PDF download or validation fails."""


def validate_pdf_response(response: requests.Response) -> bytes:
    """Validate HTTP status, content type, and PDF magic bytes."""
    if response.status_code != 200:
        raise DownloadError(f"Expected status 200, got {response.status_code}")

    content_type = response.headers.get("Content-Type", "")
    if "application/pdf" not in content_type.lower():
        raise DownloadError(f"Expected application/pdf Content-Type, got {content_type!r}")

    content = response.content
    if not content.startswith(PDF_MAGIC):
        raise DownloadError("Downloaded file does not begin with %PDF")

    return content


def download_pdf(
    url: str,
    output_path: Path,
    timeout_seconds: int,
    retries: int,
    logger: logging.Logger,
) -> Path:
    """Download the SteelBenchmarker history PDF with retries and validation."""
    logger.info("download_start source_url=%s output_path=%s", url, output_path)
    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, timeout=timeout_seconds)
            content = validate_pdf_response(response)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_bytes(content)
            logger.info(
                "download_success attempt=%s status_code=%s bytes=%s output_path=%s",
                attempt,
                response.status_code,
                len(content),
                output_path,
            )
            return output_path
        except (requests.RequestException, DownloadError) as exc:
            last_error = exc
            logger.warning("download_attempt_failed attempt=%s error=%s", attempt, exc)
            if attempt < retries:
                time.sleep(min(2**attempt, 10))

    raise DownloadError(f"Failed to download valid PDF after {retries} attempts: {last_error}")
