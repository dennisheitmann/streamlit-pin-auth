"""Authentication helpers for the Streamlit app."""

import logging
import sys

# Log auth events to the server console (stderr). Without this, INFO messages are dropped.
_logger = logging.getLogger("auth")
if not _logger.handlers:
    _handler = logging.StreamHandler(sys.stderr)
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    _logger.addHandler(_handler)
    _logger.setLevel(logging.INFO)
    _logger.propagate = False