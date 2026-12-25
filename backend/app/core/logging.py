"""Logging configuration for the monolith."""

import logging


def configure_logging(debug: bool = True) -> None:
    """Configure consistent console logging format."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
