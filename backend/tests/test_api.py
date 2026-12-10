"""Testy warstwy HTTP – prawdziwy serwer uvicorn na losowym porcie."""
from __future__ import annotations

import json
import socket
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import replace

import pytest

from app.core.config import load_settings
from app.db.connection import Database
from app.main import create_app


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    import uvicorn

    tmp = tmp_path_factory.mktemp("api")
    base = load_settings()
    settings = replace(base, data_dir=tmp, db_path=tmp / "api.sqlite3", uploads_dir=tmp / "uploads", branding_dir=tmp / "branding")
    settings.uploads_dir.mkdir()
    settings.branding_dir.mkdir()
    app = create_app(settings, Database(settings.db_path))
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    t.join(timeout=5)


def call(base, method, path, body=None, raw=None, headers=None):
    data = json.dumps(body).encode() if body is not None else raw
    h = {"Content-Type": "application/json"} if body is not None else {}
    h.update(headers or {})
    req = urllib.request.Request(base + path, method=method, data=data, headers=h)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def multipart(field: str, filename: str, content: bytes, extra: dict | None = None):
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in (extra or {}).items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\nContent-Type: application/pdf\r\n\r\n'.encode() + content + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), {"Content-Type": f"multipart/form-data; boundary={boundary}"}


def test_meta_and_health(server):
    assert call(server, "GET", "/api/health") == (200, {"status": "ok"})
    s, m = call(server, "GET", "/api/meta")
    assert s == 200 and m["app_name"] == "DAMA | SYSTEM WYCEN MOSKITIER" and m["logo_url"] is None


def test_import_flow_over_http(server, sample_pdf):
    body, h = multipart("file", "2026-MOSKITIERY.pdf", sample_pdf.read_bytes())
    s, pl = call(server, "POST", "/api/price-lists/import", raw=body, headers={**h, "X-User": "jan"})
    assert s == 201 and pl["products"] == 9 and pl["imported_by"] == "jan"
    s, cat = call(server, "GET", "/api/catalog?drafts=1")
    assert s == 200 and len(cat["products"]) == 9
    pid = cat["products"][0]["id"]
    s, res = call(server, "POST", "/api/calculate", {"items": [{"product_id": pid, "color": "Biały", "width_mm": 800, "height_mm": 1000}]})
    assert s == 200 and res["items"][0]["unit_price"] == "108.00" and res["items"][0]["status"] == "do_weryfikacji"
    s, err = call(server, "POST", f"/api/price-lists/{pl['id']}/approve")
    assert s == 422 and "Nie można zatwierdzić" in err["detail"]
    s, _ = call(server, "GET", f"/api/products/{pid}")
    assert s == 200


def test_rejects_non_pdf(server):
    body, h = multipart("file", "cennik.pdf", b"to nie jest pdf")
    s, e = call(server, "POST", "/api/price-lists/import", raw=body, headers=h)
    assert s == 400 and "PDF" in e["detail"]
    body, h = multipart("file", "cennik.xlsx", b"%PDF-1.4")
    s, _ = call(server, "POST", "/api/price-lists/import", raw=body, headers=h)
    assert s == 400


def test_errors_are_json(server):
    assert call(server, "GET", "/api/price-lists/999")[0] == 404
    assert call(server, "GET", "/api/api-nie-istnieje")[0] == 404
    s, e = call(server, "POST", "/api/calculate", raw=b"{zly json", headers={"Content-Type": "application/json"})
    assert s == 400 and "JSON" in e["detail"]
    s, e = call(server, "POST", "/api/quotes", {"items": []})
    assert s == 400 and "pusty" in e["detail"]


def test_logo_upload(server):
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>'
    boundary = uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="logo.svg"\r\nContent-Type: image/svg+xml\r\n\r\n'.encode() + svg + f"\r\n--{boundary}--\r\n".encode())
    s, m = call(server, "POST", "/api/branding/logo", raw=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    assert s == 200 and m["logo_url"].startswith("/api/branding/logo")
    s, m = call(server, "DELETE", "/api/branding/logo")
    assert m["logo_url"] is None


def test_cross_origin_writes_are_blocked(server):
    # review B2: żądanie zmieniające dane z obcej strony (CSRF) jest odrzucane, z własnego originu – przechodzi
    s, d = call(server, "POST", "/api/calculate", body={"items": []}, headers={"Origin": "https://evil.example"})
    assert s == 403 and "zablokowane" in d["detail"]
    s, _ = call(server, "POST", "/api/calculate", body={"items": []}, headers={"Origin": server})
    assert s == 200
    # odczyt z obcego originu nie jest blokowany przez middleware (chroni go polityka CORS przeglądarki)
    s, _ = call(server, "GET", "/api/health", headers={"Origin": "https://evil.example"})
    assert s == 200


def test_svg_logo_served_with_csp(server):
    # review B1: SVG z <script> nie może wykonać kodu w originie aplikacji
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    body, h = multipart("file", "logo.svg", svg)
    s, _ = call(server, "POST", "/api/branding/logo", raw=body, headers=h)
    assert s == 200
    with urllib.request.urlopen(server + "/api/branding/logo") as r:
        assert "default-src 'none'" in r.headers["Content-Security-Policy"]
        assert r.headers["X-Content-Type-Options"] == "nosniff"
    call(server, "DELETE", "/api/branding/logo")
