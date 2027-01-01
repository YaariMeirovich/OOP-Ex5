"""Visual theme: "light" (default), "future" (dark) or "classic", the look of the Ex2 website.

    python manage.py theme future      switch the look; the same command with light or classic
    python manage.py theme             show which one is on

Only one word is saved, in theme.txt in the data folder. Light and future are one extra stylesheet each
(frontend/css/themes) on top of the classic ones, so code, features and data are the same in all three.
The running server uses the new choice from the next page load; no restart is needed."""
import sys

from fastapi import APIRouter
from fastapi.responses import Response

from backend.core import assets
from backend.core.config import FRONTEND, ROOT_DIR

THEMES = ("light", "future", "classic")
FOLDER = FRONTEND / "css" / "themes"
CHOICE = ROOT_DIR / "theme.txt"
router = APIRouter()


def current() -> str:
    try:
        choice = CHOICE.read_text(encoding="utf-8").strip()
    except OSError:
        return THEMES[0]
    return choice if choice in THEMES else THEMES[0]


@router.get("/theme.css", include_in_schema=False)
def stylesheet():
    """The last stylesheet of every page; empty in the classic look."""
    headers = {"Cache-Control": "no-cache"}
    if (name := current()) == "classic":
        return Response("/* classic look: nothing to add */\n", media_type="text/css", headers=headers)
    return Response(
        assets.versioned((FOLDER / f"{name}.css").read_text(encoding="utf-8")), media_type="text/css", headers=headers
    )


if __name__ == "__main__":
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1] not in THEMES):
        sys.exit("Usage: python manage.py theme [light|future|classic]")
    if len(sys.argv) == 2:
        ROOT_DIR.mkdir(parents=True, exist_ok=True)
        CHOICE.write_text(sys.argv[1] + "\n", encoding="utf-8")
    print(f"Theme: {current()}")
