import logging
import sys


def setup_logging() -> logging.Logger:
    # Render bắt stdout, không cần ghi file
    logger = logging.getLogger("oracle_bot")
    logger.setLevel(logging.INFO)
    if logger.handlers:
        return logger

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    )
    logger.addHandler(handler)
    return logger


logger = setup_logging()
