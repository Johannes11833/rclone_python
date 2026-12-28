import logging
from rich.logging import RichHandler

logger = logging.getLogger("rclone_python")

if not logger.handlers:
    # without the path, long links are not split into two lines in terminals with 80 columns
    handler = RichHandler(show_path=False)
    handler.setFormatter(logging.Formatter("%(message)s", datefmt="[%X]"))
    logger.addHandler(handler)

logger.setLevel(logging.INFO)
logger.propagate = False
