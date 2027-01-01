"""The pages and their files: scripts, styles, fonts and pictures.

The browser must never mix an old file with a new one. In the pages, the link of every script and style holds the version
of the whole site (?v=...), so the browser keeps such a file for good and asks for nothing when somebody returns. After an
update the version changes, and with it every link. Any other address is checked at the server each time (usually 304).
A demo runs while its files are edited, so there everything is checked each time."""
import hashlib
import re

from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.core import config

ASK = "no-cache"
KEEP = "public, max-age=31536000, immutable"
LINK = re.compile(r"""(/static/[\w./-]+\.(?:js|css))(?:\?v=\d+)?(?=["'])""")


def page_version() -> str:
    """Changes with every change of the pages, so a page that stayed open knows that it is old."""
    digest = hashlib.sha256()
    for file in sorted(path for path in config.FRONTEND.rglob("*") if path.suffix in (".html", ".js", ".css")):
        digest.update(file.read_bytes())
    return digest.hexdigest()[:12]


VERSION = page_version()


def versioned(text: str) -> str:
    """A page or a style with the version of the site in its links."""
    return text if config.demo() else LINK.sub(rf"\1?v={VERSION}", text)


def page(name: str) -> str:
    return (config.FRONTEND / name).read_text(encoding="utf-8")


def show(html: str) -> Response:
    return HTMLResponse(versioned(html), headers={"Cache-Control": ASK})


class Files(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        # a font never changes under its name
        fixed = scope.get("query_string") == f"v={VERSION}".encode() or path.endswith(".woff2")
        kept = not config.demo() and fixed and response.status_code in (200, 304)
        response.headers["Cache-Control"] = KEEP if kept else ASK
        return response
