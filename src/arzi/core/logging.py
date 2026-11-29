"""Logging setup shared by the web service and the voice agent."""

import logging


def setup_logging(level: int = logging.INFO) -> None:
    """Configure a concise, timestamped log format once per process."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
