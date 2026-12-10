"""Punkt wejścia aplikacji DAMA | SYSTEM WYCEN MOSKITIER.

Uruchomienie:  python -m app.main     (z katalogu backend/)
"""
from __future__ import annotations

import logging
import sys
import threading
import webbrowser
from pathlib import Path

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .api.routes import build_routes, service_error_handler
from .core.config import APP_NAME, APP_VERSION, Settings, load_settings
from .db.connection import Database
from .services.errors import ServiceError

log = logging.getLogger("dama")


SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class SameOriginMiddleware(BaseHTTPMiddleware):
    """Review B2: blokada żądań zmieniających dane wysłanych z innych stron (CSRF).

    Aplikacja nie ma logowania, a API przyjmuje m.in. POST bez treści (zatwierdzenie cennika, potwierdzenie komórek)
    oraz JSON bez sprawdzania Content-Type. Dowolna strona otwarta w przeglądarce handlowca mogłaby więc wysłać
    formularz na http://127.0.0.1:8000/api/... Przeglądarki dołączają nagłówek Origin do takich żądań –
    odrzucamy te, których Origin nie zgadza się z adresem serwera. Żądania bez Origin (curl, testy) przechodzą.
    """

    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        if request.method not in SAFE_METHODS and request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            if origin and origin.rstrip("/") != f"{request.url.scheme}://{request.headers.get('host', '')}":
                return JSONResponse({"detail": "Żądanie z innej strony zostało zablokowane."}, status_code=403)
        return await call_next(request)


def create_app(settings: Settings | None = None, db: Database | None = None) -> Starlette:
    settings = settings or load_settings()
    db = db or Database(settings.db_path)
    applied = db.migrate()
    if applied:
        log.info("Zastosowano migracje: %s", ", ".join(applied))

    routes: list = build_routes(db, settings)
    dist = settings.frontend_dist
    index = dist / "index.html"
    if (dist / "assets").exists():
        routes.append(Mount("/assets", app=StaticFiles(directory=dist / "assets"), name="assets"))

    async def spa(request: Request) -> Response:
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": "Nie znaleziono"}, status_code=404)
        candidate = (dist / request.path_params.get("path", "")).resolve()
        # index.html zawsze świeży – wskazuje aktualne wersje app.js / app.css (?v=skrót)
        no_cache = {"Cache-Control": "no-cache"}
        if dist.exists() and candidate.is_file() and dist.resolve() in candidate.parents:
            return FileResponse(candidate, headers=no_cache if candidate.name == "index.html" else None)
        if index.exists():
            return FileResponse(index, headers=no_cache)
        return JSONResponse({"detail": "Brak zbudowanego frontendu (frontend/dist). Zobacz README."}, status_code=503)

    routes.append(Route("/{path:path}", spa))

    async def http_error(request: Request, exc: Exception) -> Response:
        assert isinstance(exc, HTTPException)
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

    async def unhandled(request: Request, exc: Exception) -> Response:
        log.exception("Nieobsłużony błąd: %s", exc)
        return JSONResponse({"detail": "Wystąpił nieoczekiwany błąd serwera. Szczegóły w logu aplikacji."}, status_code=500)

    app = Starlette(
        routes=routes,
        middleware=[Middleware(SameOriginMiddleware), Middleware(GZipMiddleware, minimum_size=1024)],
        exception_handlers={ServiceError: service_error_handler, HTTPException: http_error, Exception: unhandled},
    )
    app.state.db = db
    app.state.settings = settings
    return app


def run() -> None:
    import uvicorn

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # konsola Windows (cp1250)
        except Exception:
            pass
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    url = f"http://{settings.host}:{settings.port}"
    print(f"\n  {APP_NAME}  v{APP_VERSION}\n  Aplikacja działa pod adresem: {url}\n  Zatrzymanie: Ctrl+C\n")
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="warning")


if __name__ == "__main__":
    run()
