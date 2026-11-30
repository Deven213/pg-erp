import logging


def configure_logging(level: str = "INFO") -> None:
    """Plain structured-ish logs. Never log request bodies, tokens or connection strings."""
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
