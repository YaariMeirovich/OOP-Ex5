"""SmartClass Live: application setup. Each feature lives in its own module."""
import asyncio
import hashlib
import logging
import re
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.accounts import auth, sync
from backend.admin import institutions, portal, transfer, users
from backend.core import backup, config, database, hub, invites, theme
from backend.classroom import attendance, attendance_report, count, discussion, drafts, example, exceptions, live, media, polls, unclear
from backend.core import models  # noqa: F401  (registers the tables)
from backend.courses import courses, links, page
from backend.homework import assignments, comparison, deadlines, email_updates, grading, overview, review
from backend.learning import practice, summaries, tutor
from backend.services import ai, mail

database.refuse_older_version()  # here and not at startup, so the terminal shows one clear message


@asynccontextmanager
async def lifespan(_app):
    database.create_tables()
    auth.init()
    if invites.accounts():
        example.fill_if_empty(database.SessionLocal, invites.COURSE)
    sync.check()
    hub.start()
    review.requeue_reviews()
    clocks = [asyncio.create_task(job()) for job in (deadlines.run, backup.run)]
    yield
    for clock in clocks:
        clock.cancel()
    await hub.stop()


app = FastAPI(title="SmartClass Live", version="3.0", lifespan=lifespan,
              max_body_size=1_000_000,  # upload routes raise it: they check the person before they read the file
              openapi_url="/openapi.json" if auth.demo() else None)  # no public API pages outside the demo


class PrivateLog(logging.Filter):
    """The access log keeps the path, without search words, tokens or email addresses."""
    def filter(self, record):
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, path, *rest = record.args
            record.args = (client, method, re.sub(r"[^/]+(@|%40)[^/]+", "[email]", path.split("?")[0]), *rest)
        return True


logging.getLogger("uvicorn.access").addFilter(PrivateLog())


@app.exception_handler(RequestValidationError)
def invalid(_request, error):
    """Says what is wrong without repeating what was sent."""
    return JSONResponse({"detail": [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]}, 422)


@app.exception_handler(OverflowError)
def too_big(_request, _error):
    return JSONResponse({"detail": "The number is too large"}, 422)


def allowed_origin(origin: str, host: str | None) -> bool:
    return urlsplit(origin).netloc in {host, urlsplit(config.public_url()).netloc} - {None, ""}


@app.middleware("http")
async def protect(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and not allowed_origin(
            origin, request.headers.get("host")):
        return JSONResponse({"detail": "Cross-site request blocked"}, 403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    # The pages use inline handlers from Ex2, so inline scripts stay allowed and every user text is escaped. Scripts of other
    # sites are blocked. SmartScan compiles WebAssembly.
    # The quick tour is the only page that stands in a frame, only on this site, and it may not connect to anything.
    tour = request.url.path == "/tour"
    response.headers["X-Frame-Options"] = "SAMEORIGIN" if tour else "DENY"
    api_page = " https://cdn.jsdelivr.net" if app.openapi_url and request.url.path == "/docs" else ""  # only in the demo
    response.headers["Content-Security-Policy"] = f"object-src 'none'; base-uri 'none'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'{api_page}; " + (
        "frame-ancestors 'self'; form-action 'none'; connect-src 'none'" if tour else "frame-ancestors 'none'; form-action 'self'")
    response.headers["Permissions-Policy"] = f"camera=({'' if tour else 'self'}), microphone=(), geolocation=()"
    if config.on_railway():
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


for module in (auth, sync, courses, links, page, attendance, attendance_report, exceptions, count, discussion, polls, drafts, unclear, live, media, summaries,
               assignments, grading, email_updates, overview, comparison, practice, tutor, theme, portal, institutions, users, transfer):
    app.include_router(module.router)


def page_version() -> str:
    """Changes with every change of the pages, so a page that stayed open knows that it is old."""
    digest = hashlib.sha256()
    for file in sorted(path for path in config.FRONTEND.rglob("*") if path.suffix in (".html", ".js", ".css")):
        digest.update(file.read_bytes())
    return digest.hexdigest()[:12]


PAGE_VERSION = page_version()


@app.get("/api/health", tags=["status"])
def health():
    """Which optional services are configured. Never returns a key."""
    return {"ok": True, "demo": auth.demo(), "email": mail.ready(), "invites": bool(invites.accounts()),
            "signup": auth.open_signup(),
            "gemini": ai.ready(), "smartscan": config.smart_scan(), "zoom": media.zoom_ready(), "version": PAGE_VERSION}


@app.get("/tour", include_in_schema=False)
def tour():
    """The app itself for the quick tour: a sample course in the memory of the page takes the place of the server."""
    page = (config.FRONTEND / "index.html").read_text(encoding="utf-8")
    script = '<script src="/static/js/tour/{}.js?v=13"></script>'
    page = page.replace("<head>", "<head>\n  " + script.format("sample"), 1).replace("</body>", script.format("stops") + "\n" + script.format("guide") + "\n</body>", 1)
    return HTMLResponse(page, headers={"Cache-Control": "no-cache"})


def html(name: str):
    def show():
        headers = {"Cache-Control": "no-cache"}
        if config.demo_language() == "en":
            return FileResponse(config.FRONTEND / name, headers=headers)
        # The page starts in the language of the demo (js/i18n/i18n.js). What a visitor chose before wins.
        text = (config.FRONTEND / name).read_text(encoding="utf-8")
        return HTMLResponse(text.replace("<html ", '<html data-first-language="he" ', 1), headers=headers)
    return show


app.add_api_route("/", html("index.html"), include_in_schema=False)
for admin_page in ("/admin", "/admin/institutions", "/admin/institutions/{institution_id}", "/admin/users", "/admin/activity"):
    app.add_api_route(admin_page, html("admin.html"), include_in_schema=False)  # an empty page: the server checks every request for data
app.add_api_route("/projector", html("projector.html"), include_in_schema=False)
app.add_api_route("/mobile-photo", html("mobile-photo.html"), include_in_schema=False)


class Assets(StaticFiles):
    """The browser asks every time whether a file changed (usually 304), so a new version is never mixed with an old one."""
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/static", Assets(directory=config.FRONTEND), name="static")
