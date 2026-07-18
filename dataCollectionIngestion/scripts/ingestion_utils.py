"""Shared utilities for RecoMart ingestion scripts: logging + retry + raw storage paths."""
import functools
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INGESTION_DIR = Path(__file__).resolve().parents[1]
DATA_LAKE_RAW = PROJECT_ROOT / "data" / "raw"
LOG_DIR = INGESTION_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)

    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")

    file_handler = logging.FileHandler(LOG_DIR / "ingestion.log")
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(fmt)
    logger.addHandler(stream_handler)

    return logger


def retry(max_attempts: int = 3, delay_seconds: float = 2.0):
    """Simple retry decorator with exponential backoff, logging each attempt/failure."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            logger = get_logger(func.__module__)
            last_exc = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as exc:  # noqa: BLE001 - intentional broad catch for retry
                    last_exc = exc
                    logger.warning(
                        "Attempt %d/%d failed for %s: %s", attempt, max_attempts, func.__name__, exc
                    )
                    if attempt < max_attempts:
                        time.sleep(delay_seconds * attempt)
            logger.error("All %d attempts failed for %s", max_attempts, func.__name__)
            raise last_exc
        return wrapper
    return decorator


def partitioned_dir(source: str, data_type: str, when: datetime | None = None) -> Path:
    """Return (and create) a partitioned raw-data directory: raw/<source>/<type>/dt=YYYY-MM-DD/."""
    when = when or datetime.now(timezone.utc)
    path = DATA_LAKE_RAW / source / data_type / f"dt={when.strftime('%Y-%m-%d')}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def run_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def add_scheduling_args(parser) -> None:
    """Adds --loop/--interval-seconds so a script can self-schedule periodic runs."""
    parser.add_argument(
        "--loop", action="store_true",
        help="Keep running periodically instead of exiting after one fetch.",
    )
    parser.add_argument(
        "--interval-seconds", type=int, default=3600,
        help="Seconds to wait between fetches when --loop is set (default: 3600 = hourly).",
    )


def run_periodically(run_once_fn, loop: bool, interval_seconds: int) -> int:
    """
    Runs run_once_fn() a single time, or repeatedly forever with a sleep
    in between if loop=True. This is what makes ingestion "automated and
    periodic" even when triggered directly (not just via an external
    scheduler like Airflow).
    """
    logger = get_logger(run_once_fn.__module__)
    if not loop:
        return run_once_fn()

    logger.info("Starting periodic ingestion loop: every %d seconds (Ctrl+C to stop)", interval_seconds)
    while True:
        run_once_fn()
        logger.info("Sleeping %d seconds until next scheduled fetch", interval_seconds)
        time.sleep(interval_seconds)
