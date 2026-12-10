"""Warstwa HTTP (REST/JSON). Cienka – cała logika znajduje się w services/ i pricing/."""
from __future__ import annotations

import json
import tempfile
from decimal import Decimal
from pathlib import Path
from typing import Any

from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from ..core.config import APP_NAME, APP_VERSION, Settings
from ..db.connection import Database
from ..pricing.engine import ENGINE_VERSION
from ..services import catalog_service, pricelist_service as pls, quote_service
from ..services.errors import ServiceError

LOGO_NAMES = ("logo.svg", "logo.png", "logo.jpg", "logo.jpeg", "logo.webp")


class _Enc(json.JSONEncoder):
    def default(self, o: Any) -> Any:
        if isinstance(o, Decimal):
            return str(o)
        if isinstance(o, Path):
            return str(o)
        return super().default(o)


def ok(data: Any, status: int = 200) -> Response:
    return Response(json.dumps(data, cls=_Enc, ensure_ascii=False), status_code=status, media_type="application/json")


def build_routes(db: Database, settings: Settings) -> list[Route]:
    def actor(request: Request) -> str:
        # Fundament pod konta użytkowników: identyfikator przekazywany nagłówkiem.
        return (request.headers.get("x-user") or "demo")[:64]

    async def body(request: Request) -> dict[str, Any]:
        try:
            data = await request.json()
        except Exception:
            raise ServiceError("Niepoprawne dane żądania (oczekiwano JSON).")
        if not isinstance(data, dict):
            raise ServiceError("Niepoprawne dane żądania.")
        return data

    def find_logo() -> Path | None:
        for n in LOGO_NAMES:
            p = settings.branding_dir / n
            if p.exists():
                return p
        return None

    # ------------------------------------------------------------- meta
    async def meta(request: Request) -> Response:
        logo = find_logo()
        return ok({"app_name": APP_NAME, "version": APP_VERSION, "engine_version": ENGINE_VERSION,
                   "logo_url": f"/api/branding/logo?v={int(logo.stat().st_mtime)}" if logo else None})

    async def health(request: Request) -> Response:
        return ok({"status": "ok"})

    async def dashboard(request: Request) -> Response:
        data = quote_service.dashboard(db)
        data["price_list_list"] = pls.list_price_lists(db)[:6]
        return ok(data)

    # ------------------------------------------------------------- branding
    async def logo_get(request: Request) -> Response:
        logo = find_logo()
        if not logo:
            return ok({"detail": "Brak logo"}, 404)
        # Review B1: wgrany SVG może zawierać <script>. Otwarty bezpośrednio (/api/branding/logo) wykonałby się
        # w originie aplikacji. CSP blokuje skrypty, nosniff wyłącza zgadywanie typu przez przeglądarkę.
        return FileResponse(logo, headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; sandbox",
            "X-Content-Type-Options": "nosniff",
        })

    async def logo_upload(request: Request) -> Response:
        form = await request.form()
        f = form.get("file")
        if f is None or not hasattr(f, "filename"):
            raise ServiceError("Nie przesłano pliku.")
        ext = Path(f.filename or "").suffix.lower()
        if f"logo{ext}" not in LOGO_NAMES:
            raise ServiceError("Dozwolone formaty logo: SVG, PNG, JPG, WEBP.")
        data = await f.read()
        if len(data) > 5 * 1024 * 1024:
            raise ServiceError("Plik logo jest zbyt duży (maks. 5 MB).")
        for n in LOGO_NAMES:
            (settings.branding_dir / n).unlink(missing_ok=True)
        (settings.branding_dir / f"logo{ext}").write_bytes(data)
        return await meta(request)

    async def logo_delete(request: Request) -> Response:
        for n in LOGO_NAMES:
            (settings.branding_dir / n).unlink(missing_ok=True)
        return await meta(request)

    # ------------------------------------------------------------- cenniki
    async def price_lists(request: Request) -> Response:
        return ok(pls.list_price_lists(db))

    async def price_list_import(request: Request) -> Response:
        form = await request.form()
        f = form.get("file")
        if f is None or not hasattr(f, "filename"):
            raise ServiceError("Nie przesłano pliku PDF.")
        if not (f.filename or "").lower().endswith(".pdf"):
            raise ServiceError("Dozwolone są wyłącznie pliki PDF.")
        data = await f.read()
        if len(data) > settings.max_upload_mb * 1024 * 1024:
            raise ServiceError(f"Plik przekracza {settings.max_upload_mb} MB.")
        if not data.startswith(b"%PDF"):
            raise ServiceError("Plik nie jest poprawnym dokumentem PDF.")
        force_ocr = str(form.get("force_ocr", "")).lower() in ("1", "true", "on")
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False, dir=settings.uploads_dir) as tmp:
            tmp.write(data)
            tmp_path = Path(tmp.name)
        try:
            pl_id = pls.import_file(db, settings.uploads_dir, tmp_path, f.filename, actor(request), force_ocr, settings.ocr_lang)
        finally:
            tmp_path.unlink(missing_ok=True)
        return ok(pls.get_price_list(db, pl_id), 201)

    async def price_list_get(request: Request) -> Response:
        return ok(pls.get_price_list(db, int(request.path_params["id"])))

    async def price_list_delete(request: Request) -> Response:
        pls.delete_draft(db, int(request.path_params["id"]), actor(request))
        return ok({"deleted": True})

    async def price_list_file(request: Request) -> Response:
        path = pls.price_list_file(db, int(request.path_params["id"]))
        return FileResponse(path, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{path.name}"'})

    async def price_list_action(request: Request) -> Response:
        pl_id = int(request.path_params["id"])
        action = request.path_params["action"]
        who = actor(request)
        if action == "approve":
            return ok(pls.approve(db, pl_id, who))
        if action == "deactivate":
            return ok(pls.set_active(db, pl_id, False, who))
        if action == "activate":
            return ok(pls.set_active(db, pl_id, True, who))
        if action == "new-version":
            return ok(pls.get_price_list(db, pls.new_version(db, pl_id, who)), 201)
        raise ServiceError("Nieznana operacja", 404)

    async def product_get(request: Request) -> Response:
        return ok(pls.get_product_detail(db, int(request.path_params["id"])))

    async def product_action(request: Request) -> Response:
        pid = int(request.path_params["id"])
        action = request.path_params["action"]
        who = actor(request)
        if action == "swap-axes":
            pls.swap_axes(db, pid, who)
        elif action == "confirm-cells":
            pls.confirm_all_cells(db, pid, who)
        elif action == "rule":
            b = await body(request)
            pls.set_rule(db, pid, str(b.get("code")), bool(b.get("enabled")), b.get("text"), who)
        else:
            raise ServiceError("Nieznana operacja", 404)
        return ok(pls.get_product_detail(db, pid))

    async def cell_patch(request: Request) -> Response:
        return ok(pls.update_cell(db, int(request.path_params["id"]), await body(request), actor(request)))

    async def surcharge_patch(request: Request) -> Response:
        return ok(pls.update_surcharge(db, int(request.path_params["id"]), await body(request), actor(request)))

    async def variant_patch(request: Request) -> Response:
        b = await body(request)
        colors = b.get("colors")
        if not isinstance(colors, list):
            raise ServiceError("Oczekiwano listy kolorów.")
        pls.update_variant_colors(db, int(request.path_params["id"]), [str(c) for c in colors], actor(request))
        return ok({"updated": True})

    async def issue_patch(request: Request) -> Response:
        b = await body(request)
        return ok(pls.update_issue(db, int(request.path_params["id"]), str(b.get("status")), b.get("comment"), actor(request)))

    # ------------------------------------------------------------- katalog i wyceny
    async def catalog(request: Request) -> Response:
        return ok(catalog_service.catalog(db, request.query_params.get("drafts") in ("1", "true")))

    async def calculate(request: Request) -> Response:
        b = await body(request)
        items = b.get("items")
        if not isinstance(items, list):
            raise ServiceError("Oczekiwano listy pozycji.")
        return ok(quote_service.calculate(db, items))

    async def quotes(request: Request) -> Response:
        return ok(quote_service.list_quotes(db, request.query_params.get("q", "")))

    async def quote_create(request: Request) -> Response:
        return ok(quote_service.save_quote(db, await body(request), actor(request)), 201)

    async def quote_get(request: Request) -> Response:
        return ok(quote_service.get_quote(db, int(request.path_params["id"])))

    return [
        Route("/api/health", health),
        Route("/api/meta", meta),
        Route("/api/dashboard", dashboard),
        Route("/api/branding/logo", logo_get, methods=["GET"]),
        Route("/api/branding/logo", logo_upload, methods=["POST"]),
        Route("/api/branding/logo", logo_delete, methods=["DELETE"]),
        Route("/api/price-lists", price_lists, methods=["GET"]),
        Route("/api/price-lists/import", price_list_import, methods=["POST"]),
        Route("/api/price-lists/{id:int}", price_list_get, methods=["GET"]),
        Route("/api/price-lists/{id:int}", price_list_delete, methods=["DELETE"]),
        Route("/api/price-lists/{id:int}/file", price_list_file, methods=["GET"]),
        Route("/api/price-lists/{id:int}/{action:str}", price_list_action, methods=["POST"]),
        Route("/api/products/{id:int}", product_get, methods=["GET"]),
        Route("/api/products/{id:int}/{action:str}", product_action, methods=["POST"]),
        Route("/api/cells/{id:int}", cell_patch, methods=["PATCH"]),
        Route("/api/surcharges/{id:int}", surcharge_patch, methods=["PATCH"]),
        Route("/api/variants/{id:int}", variant_patch, methods=["PATCH"]),
        Route("/api/issues/{id:int}", issue_patch, methods=["PATCH"]),
        Route("/api/catalog", catalog, methods=["GET"]),
        Route("/api/calculate", calculate, methods=["POST"]),
        Route("/api/quotes", quotes, methods=["GET"]),
        Route("/api/quotes", quote_create, methods=["POST"]),
        Route("/api/quotes/{id:int}", quote_get, methods=["GET"]),
    ]


async def service_error_handler(request: Request, exc: Exception) -> Response:
    assert isinstance(exc, ServiceError)
    return JSONResponse({"detail": exc.message}, status_code=exc.status)
