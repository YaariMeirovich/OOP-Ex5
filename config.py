"""Demo or real use. The two never share data or keys by accident."""
import os
from pathlib import Path

# Everything the app writes lives here; the database is in a "demo" or "real" subfolder.
ROOT_DIR = Path(os.getenv("SMARTCLASS_DATA_DIR") or "data").resolve()


def demo() -> bool:
    return os.getenv("DEMO") == "1"


def services_allowed() -> bool:
    """A demo ignores Gemini, Google and Zoom keys that happen to be set on the computer: they cost money and
    would send files away. DEMO_USE_SERVICES=1 turns them on on purpose."""
    return not demo() or os.getenv("DEMO_USE_SERVICES") == "1"
