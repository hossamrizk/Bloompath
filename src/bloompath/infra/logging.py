import logging


def configure_logging(level: int = logging.INFO) -> None:
    """One plain line per record; the engine already logs JSON payloads."""
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
