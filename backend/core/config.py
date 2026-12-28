"""Demo or real use. The two never share data or keys by accident."""
import os
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
FRONTEND, EXAMPLES = PROJECT / "frontend", PROJECT / "examples"
# Everything the app writes lives here; the database is in a "demo" or "real" subfolder.
ROOT_DIR = Path(os.getenv("SMARTCLASS_DATA_DIR") or "data").resolve()


def demo() -> bool:
    return os.getenv("DEMO") == "1"


def services_allowed() -> bool:
    """A demo ignores Gemini, Google and Zoom keys that happen to be set on the computer: they cost money and
    would send files away. DEMO_USE_SERVICES=1 turns them on on purpose."""
    return not demo() or os.getenv("DEMO_USE_SERVICES") == "1"


def demo_language() -> str:
    """The language of the invented people and texts of a demo. A new visitor also starts in it."""
    return "he" if demo() and os.getenv("DEMO_LANGUAGE") == "he" else "en"


def on_railway() -> bool:
    return bool(os.getenv("RAILWAY_PROJECT_ID") or os.getenv("RAILWAY_ENVIRONMENT_NAME"))


def public_url() -> str:
    """The address students open. Railway tells its public domain by itself."""
    domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip()
    return (os.getenv("PUBLIC_URL", "").strip() or (f"https://{domain}" if domain else "")).rstrip("/")


def managed_access() -> bool:
    """ADMIN_MANAGED_ACCESS=1: only people of an active institution in the admin portal can sign in."""
    return os.getenv("ADMIN_MANAGED_ACCESS", "").strip() == "1"


def smart_scan() -> bool:
    """SMARTSCAN=0 hides the guided camera scan. The ordinary photo steps and the count by hand stay."""
    return os.getenv("SMARTSCAN", "").strip() != "0"


def check_hosting():
    """A public site must not show sign-in codes, and must not lose its data at the next deployment."""
    if not on_railway():
        return
    if demo():
        sys.exit("\nDEMO=1 shows sign-in codes to everyone, so it is refused on Railway. Remove the DEMO variable.\n")
    mount = os.getenv("RAILWAY_VOLUME_MOUNT_PATH", "")
    if not mount or not ROOT_DIR.is_relative_to(Path(mount).resolve()):
        sys.exit(f"\nThe data folder {ROOT_DIR} is not on a Railway volume, so every deployment would delete the data. "
                 "Attach a volume with the mount path /data.\n")


check_hosting()
