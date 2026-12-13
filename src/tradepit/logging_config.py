"""Process-wide logging setup driven by TRADEPIT_LOG_LEVEL."""

from __future__ import annotations

import logging


def configure_logging(level: str = "INFO") -> None:
    """Configure the root `tradepit` logger once per process."""
    name = (level or "INFO").strip().upper()
    numeric = getattr(logging, name, None)
    if not isinstance(numeric, int):
        numeric = logging.INFO

    logger = logging.getLogger("tradepit")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        )
        logger.addHandler(handler)
    logger.setLevel(numeric)
    logger.propagate = False
