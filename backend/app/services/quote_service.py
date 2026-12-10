"""Wyceny: obliczanie koszyka i zapis historii (z pełną migawką obliczeń)."""
from __future__ import annotations

import json
from dataclasses import asdict
from decimal import Decimal, InvalidOperation
from typing import Any

from ..db.connection import Database, now_iso
from ..pricing.engine import ENGINE_VERSION, ERROR, LineResult, order_totals, price_line
from ..pricing.models import PricingRequest, SurchargeRequest
from .catalog_service import load_pricing_product
from .errors import NotFound, ServiceError
from .pricelist_service import _audit


def parse_request(raw: dict[str, Any]) -> PricingRequest:
    def as_int(v: Any, field: str) -> int:
        if isinstance(v, bool):
            raise ServiceError(f"Niepoprawna wartość: {field}")
        try:
            d = Decimal(str(v).strip().replace(",", "."))
        except (InvalidOperation, ValueError):
            raise ServiceError(f"Niepoprawna wartość: {field}")
        if d != d.to_integral_value():
            raise ServiceError(f"{field} musi być liczbą całkowitą")
        return int(d)

    try:
        discount = Decimal(str(raw.get("discount_pct", "0") or "0").replace(",", "."))
    except InvalidOperation:
        raise ServiceError("Niepoprawna wartość rabatu")
    surcharges = []
    for s in raw.get("surcharges", []) or []:
        try:
            q = Decimal(str(s.get("quantity", "1")).replace(",", "."))
        except InvalidOperation:
            raise ServiceError("Niepoprawna ilość dopłaty")
        surcharges.append(SurchargeRequest(str(s.get("code")), q))
    if "product_id" not in raw:
        raise ServiceError("Wybierz produkt")
    return PricingRequest(
        product_id=as_int(raw["product_id"], "produkt"),
        color=str(raw.get("color") or ""),
        width_mm=as_int(raw.get("width_mm"), "Szerokość"),
        height_mm=as_int(raw.get("height_mm"), "Wysokość"),
        quantity=as_int(raw.get("quantity", 1), "Ilość"),
        options={str(k): str(v) for k, v in (raw.get("options") or {}).items() if v},
        surcharges=surcharges,
        discount_pct=discount,
    )


def calculate(db: Database, items: list[dict[str, Any]]) -> dict[str, Any]:
    lines: list[LineResult] = []
    out_items = []
    for raw in items:
        try:
            req = parse_request(raw)
            product = load_pricing_product(db, req.product_id)
            res = price_line(product, req)
        except ServiceError as e:
            res = LineResult(status=ERROR)
            res.add(ERROR, e.message)
        lines.append(res)
        out_items.append(res.to_dict())
    totals = order_totals(lines)
    return {"items": out_items, "totals": asdict(totals)}


def _next_number(conn) -> str:
    # Review B3: MAX zamiast COUNT – numer nie powtórzy się, nawet gdy w przyszłości pojawi się usuwanie wycen.
    ym = now_iso()[:7].replace("-", "/")
    prefix = f"WYC/{ym}/"
    last = conn.execute(
        "SELECT MAX(CAST(SUBSTR(number, ?) AS INTEGER)) FROM quote WHERE number LIKE ?", (len(prefix) + 1, prefix + "%")
    ).fetchone()[0]
    return f"{prefix}{(last or 0) + 1:04d}"


def save_quote(db: Database, payload: dict[str, Any], actor: str = "demo") -> dict[str, Any]:
    items = payload.get("items") or []
    if not items:
        raise ServiceError("Koszyk jest pusty.")
    calc = calculate(db, items)  # zawsze przeliczamy po stronie serwera
    for i, it in enumerate(calc["items"], start=1):
        if it["status"] == ERROR:
            raise ServiceError(f"Pozycja {i} zawiera błąd wyceny – popraw ją przed zapisem.", 422)
        if it["source"].get("price_list_status") != "zatwierdzony":
            raise ServiceError(f"Pozycja {i} korzysta z niezatwierdzonego cennika – zapis do historii jest niemożliwy.", 422)
    totals = calc["totals"]
    snapshot = {"engine_version": ENGINE_VERSION, "request": payload, "result": calc}
    with db.tx() as conn:
        number = _next_number(conn)
        qid = int(conn.execute(
            """INSERT INTO quote(number, created_at, created_by, customer, note, status, total, net, vat, engine_version, snapshot)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (number, now_iso(), actor, (payload.get("customer") or "").strip() or None, (payload.get("note") or "").strip() or None,
             totals["status"], totals["total"], totals["net"], totals["vat"], ENGINE_VERSION, json.dumps(snapshot, ensure_ascii=False))).lastrowid)
        for pos, (raw, res) in enumerate(zip(items, calc["items"]), start=1):
            conn.execute(
                "INSERT INTO quote_item(quote_id, position, product_id, price_list_id, request, result, line_total) VALUES (?,?,?,?,?,?,?)",
                (qid, pos, res["product_id"], res["source"]["price_list_id"], json.dumps(raw, ensure_ascii=False),
                 json.dumps(res, ensure_ascii=False), res["line_total"]))
        _audit(conn, actor, "quote", qid, "create", {"number": number, "total": totals["total"]})
    return get_quote(db, qid)


def list_quotes(db: Database, q: str = "", limit: int = 200) -> list[dict[str, Any]]:
    with db.read() as conn:
        like = f"%{q.strip()}%"
        rows = conn.execute(
            """SELECT q.id, q.number, q.created_at, q.created_by, q.customer, q.status, q.total, q.note,
                      (SELECT COUNT(*) FROM quote_item i WHERE i.quote_id=q.id) items
               FROM quote q WHERE (?='' OR q.number LIKE ? OR IFNULL(q.customer,'') LIKE ? OR IFNULL(q.note,'') LIKE ?)
               ORDER BY q.created_at DESC, q.id DESC LIMIT ?""", (q.strip(), like, like, like, limit)).fetchall()
        return [dict(r) for r in rows]


def get_quote(db: Database, qid: int) -> dict[str, Any]:
    with db.read() as conn:
        q = conn.execute("SELECT * FROM quote WHERE id=?", (qid,)).fetchone()
        if not q:
            raise NotFound(f"wycena #{qid}")
        d = dict(q)
        d["snapshot"] = json.loads(d["snapshot"])
        d["items"] = [{**dict(i), "request": json.loads(i["request"]), "result": json.loads(i["result"])}
                      for i in conn.execute("SELECT * FROM quote_item WHERE quote_id=? ORDER BY position", (qid,))]
        return d


def dashboard(db: Database) -> dict[str, Any]:
    with db.read() as conn:
        pls = conn.execute("SELECT status, COUNT(*) n FROM price_list GROUP BY status").fetchall()
        quotes = conn.execute("SELECT COUNT(*) n, IFNULL(SUM(CAST(total AS REAL)),0) s FROM quote").fetchone()
        recent = [dict(r) for r in conn.execute("SELECT id, number, created_at, customer, total, status FROM quote ORDER BY created_at DESC, id DESC LIMIT 5")]
        products = conn.execute("SELECT COUNT(*) FROM product p JOIN price_list pl ON pl.id=p.price_list_id WHERE pl.status='zatwierdzony'").fetchone()[0]
    return {
        "price_lists": {r["status"]: r["n"] for r in pls},
        "quotes_count": quotes["n"],
        "active_products": products,
        "recent_quotes": recent,
    }
