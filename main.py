from __future__ import annotations

import os
from loguru import logger

from lextool.config import load_settings, ensure_directories
from lextool.pipeline import process_all_invoices


def main() -> None:
    settings = load_settings()
    logger.remove()
    logger.add(lambda msg: print(msg, end=""), level=settings.log_level)
    ensure_directories(settings)
    logger.info("Starting LexTool pipeline")
    process_all_invoices(settings)
    logger.info("All done")


if __name__ == "__main__":
    # Workaround for Python 3.13 threading shutdown issue
    # Suppresses harmless __del__ exceptions from dummy threads during interpreter shutdown
    # This prevents confusing error messages that don't affect functionality
    # See: https://github.com/python/cpython/issues/102512
    try:
        import threading  # noqa: F401
        _del = getattr(threading, "_DeleteDummyThreadOnDel", None)
        if _del is not None and hasattr(_del, "__del__"):
            try:
                _del.__del__ = lambda self: None  # type: ignore[attr-defined]
            except Exception:
                pass
    except Exception:
        pass
    main()

    input("Press Enter to exit...")


