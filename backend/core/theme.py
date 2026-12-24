"""Visual theme: "future" (default) or "classic", the look of the Ex2 website.

    python manage.py theme classic     go back to the classic look
    python manage.py theme future      the futuristic look again
    python manage.py theme             show which one is on

Only one word is saved, in theme.txt in the data folder. The futuristic look is a single extra stylesheet
(frontend/css/themes/future.css) on top of the classic ones, so code, features and data are the same in both.
The running server uses the new choice from the next page load; no restart is needed."""
import sys

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

from backend.core.config import FRONTEND, ROOT_DIR

THEMES = ("future", "classic")
FUTURE = FRONTEND / "css" / "themes" / "future.css"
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
    if current() == "classic":
        return Response("/* classic look: nothing to add */\n", media_type="text/css", headers=headers)
    return FileResponse(FUTURE, media_type="text/css", headers=headers)


if __name__ == "__main__":
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1] not in THEMES):
        sys.exit("Usage: python manage.py theme [future|classic]")
    if len(sys.argv) == 2:
        ROOT_DIR.mkdir(parents=True, exist_ok=True)
        CHOICE.write_text(sys.argv[1] + "\n", encoding="utf-8")
    print(f"Theme: {current()}")
