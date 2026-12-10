"""Zarządzanie cennikami: import, korekty, walidacja, zatwierdzanie, wersjonowanie.

Zasada niezmienności: zatwierdzony cennik nie jest edytowany. Zmiany wymagają utworzenia
nowej wersji (kopii roboczej). Dzięki temu historyczne wyceny zawsze wskazują na dane,
z których zostały policzone.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Optional

from ..db.connection import Database, now_iso
from ..importer.pdf_importer import import_pdf
from ..importer.schema import CellStatus, ImportResult, Severity
from .errors import NotFound, ServiceError

DRAFT, APPROVED, INACTIVE = "robocza", "zatwierdzony", "nieaktywny"


def _audit(conn: sqlite3.Connection, actor: str, entity: str, entity_id: Optional[int], action: str, details: dict | None = None) -> None:
    conn.execute(
        "INSERT INTO audit_log(at, actor, entity, entity_id, action, details) VALUES (?,?,?,?,?,?)",
        (now_iso(), actor, entity, entity_id, action, json.dumps(details or {}, ensure_ascii=False)),
    )


def _dec(value: Any, field: str) -> Decimal:
    try:
        d = Decimal(str(value).replace(",", ".").strip())
    except (InvalidOperation, ValueError):
        raise ServiceError(f"Niepoprawna wartość liczbowa: {field}")
    if d < 0 or d != d:
        raise ServiceError(f"Wartość nie może być ujemna: {field}")
    if d.as_tuple().exponent < -2:  # type: ignore[operator]
        raise ServiceError(f"Kwota może mieć najwyżej 2 miejsca po przecinku: {field}")
    return d


# =================================================================== import

def import_file(db: Database, uploads_dir: Path, src: Path, original_name: str, actor: str = "demo",
                force_ocr: bool = False, ocr_lang: str = "pol") -> int:
    result = import_pdf(src, ocr_lang=ocr_lang, force_ocr=force_ocr)
    safe = re.sub(r"[^\w.\-]+", "_", original_name)[:120] or "cennik.pdf"
    stored = uploads_dir / f"{result.file_hash[:12]}_{safe}"
    if src.resolve() != stored.resolve():
        shutil.copyfile(src, stored)
    return save_import(db, result, stored, original_name, actor)


def save_import(db: Database, result: ImportResult, stored: Path, original_name: str, actor: str) -> int:
    name = Path(original_name).stem
    with db.tx() as conn:
        prev = conn.execute("SELECT id, version FROM price_list WHERE name=? ORDER BY version DESC LIMIT 1", (name,)).fetchone()
        dup = conn.execute("SELECT id FROM price_list WHERE file_hash=? ORDER BY id LIMIT 1", (result.file_hash,)).fetchone()
        version = (prev["version"] + 1) if prev else 1
        review_needed = any(i.severity != Severity.INFO for i in result.issues) or any(
            c is not None and c.status != CellStatus.READ for p in result.products for v in p.variants for r in v.cells for c in r
        )
        analysis = CellStatus.ERROR if not result.products else (CellStatus.NEEDS_REVIEW if review_needed else CellStatus.READ)
        report = {"pages": [p.__dict__ for p in result.pages]}
        cur = conn.execute(
            """INSERT INTO price_list(name, file_name, file_path, file_hash, page_count, version, parent_id, status,
                   analysis_status, import_report, imported_at, imported_by)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (name, original_name, str(stored), result.file_hash, result.page_count, version,
             prev["id"] if prev else None, DRAFT, analysis, json.dumps(report, ensure_ascii=False), now_iso(), actor),
        )
        pl_id = int(cur.lastrowid)
        product_ids: dict[str, int] = {}
        for order, p in enumerate(result.products):
            pid = int(conn.execute(
                """INSERT INTO product(price_list_id, code, name, family, model_label, page, unit, width_axis, height_axis,
                       axis_orientation, notes, info_lines, captions, sort_order) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (pl_id, p.code, p.name, p.family, p.model_label, p.page, p.unit, json.dumps(p.width_axis), json.dumps(p.height_axis),
                 p.axis_orientation, json.dumps(p.notes, ensure_ascii=False), json.dumps(p.info_lines, ensure_ascii=False),
                 json.dumps(p.captions, ensure_ascii=False), order),
            ).lastrowid)
            product_ids[p.code] = pid
            for vo, v in enumerate(p.variants):
                vid = int(conn.execute(
                    "INSERT INTO price_variant(product_id, code, label, colors, sort_order) VALUES (?,?,?,?,?)",
                    (pid, v.code, v.label, json.dumps(v.colors, ensure_ascii=False), vo),
                ).lastrowid)
                rows = []
                for ri, row in enumerate(v.cells):
                    for ci, c in enumerate(row):
                        if c is None:
                            continue
                        src = c.source
                        rows.append((vid, ri, ci, c.value, c.value, c.raw, int(c.hatched), c.status, c.note,
                                     src.page if src else None, json.dumps(src.bbox) if src and src.bbox else None,
                                     src.method if src else None))
                conn.executemany(
                    """INSERT INTO price_cell(variant_id, row_idx, col_idx, amount, original_amount, raw, hatched, status, note,
                           page, bbox, method) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", rows)
            for s in p.surcharges:
                conn.execute(
                    """INSERT OR IGNORE INTO surcharge(product_id, code, name, amount, original_amount, unit, kind, discountable,
                           applies_to_color, amount_is_minimum, status, source_text, page) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (pid, s.code, s.name, s.amount, s.amount, s.unit, s.kind,
                     None if s.discountable is None else int(s.discountable), s.applies_to_color, int(s.amount_is_minimum),
                     s.status, s.source_text, s.source.page if s.source else p.page),
                )
            for o in p.options:
                conn.execute(
                    "INSERT INTO product_option(product_id, code, label, required, choices, page) VALUES (?,?,?,?,?,?)",
                    (pid, o.code, o.label, int(o.required), json.dumps([c.__dict__ for c in o.choices], ensure_ascii=False),
                     o.source.page if o.source else p.page),
                )
            for r in p.rules:
                conn.execute(
                    "INSERT OR IGNORE INTO pricing_rule(product_id, code, text, params, origin, page) VALUES (?,?,?,?,?,?)",
                    (pid, r.code, r.text, json.dumps(r.params, ensure_ascii=False), "pdf", r.source.page if r.source else p.page),
                )
        if dup:
            conn.execute(
                "INSERT INTO import_issue(price_list_id, severity, message) VALUES (?,?,?)",
                (pl_id, Severity.INFO, f"Ten sam plik (identyczna suma kontrolna) był już importowany jako cennik #{dup['id']}."),
            )
        for i in result.issues:
            conn.execute(
                "INSERT INTO import_issue(price_list_id, product_id, severity, message, page, ref) VALUES (?,?,?,?,?,?)",
                (pl_id, product_ids.get(i.product_code or ""), i.severity, i.message, i.page, i.ref),
            )
        _audit(conn, actor, "price_list", pl_id, "import", {"file": original_name, "products": len(result.products), "ocr_pages": sum(1 for p in result.pages if p.method == "ocr")})
    return pl_id


# =================================================================== odczyt

def _pl_row(conn: sqlite3.Connection, pl_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM price_list WHERE id=?", (pl_id,)).fetchone()
    if not row:
        raise NotFound(f"cennik #{pl_id}")
    return row


def _pl_summary(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    pl_id = row["id"]
    cells = conn.execute(
        """SELECT c.status, COUNT(*) n FROM price_cell c JOIN price_variant v ON v.id=c.variant_id
           JOIN product p ON p.id=v.product_id WHERE p.price_list_id=? GROUP BY c.status""", (pl_id,)).fetchall()
    issues = conn.execute(
        "SELECT severity, status, COUNT(*) n FROM import_issue WHERE price_list_id=? GROUP BY severity, status", (pl_id,)).fetchall()
    products = conn.execute("SELECT COUNT(*) FROM product WHERE price_list_id=?", (pl_id,)).fetchone()[0]
    cell_counts = {r["status"]: r["n"] for r in cells}
    open_issues = {"blokujace": 0, "ostrzezenie": 0, "info": 0}
    for r in issues:
        if r["status"] == "otwarte":
            open_issues[r["severity"]] = open_issues.get(r["severity"], 0) + r["n"]
    report = json.loads(row["import_report"] or "{}")
    return {
        "id": pl_id, "name": row["name"], "file_name": row["file_name"], "version": row["version"],
        "status": row["status"], "analysis_status": row["analysis_status"], "imported_at": row["imported_at"],
        "imported_by": row["imported_by"], "approved_at": row["approved_at"], "approved_by": row["approved_by"],
        "page_count": row["page_count"], "file_hash": row["file_hash"], "parent_id": row["parent_id"],
        "products": products, "cells": cell_counts, "cells_total": sum(cell_counts.values()),
        "open_issues": open_issues,
        "ocr_pages": sum(1 for p in report.get("pages", []) if p.get("method") == "ocr"),
        "pages": report.get("pages", []),
    }


def list_price_lists(db: Database) -> list[dict[str, Any]]:
    with db.read() as conn:
        rows = conn.execute("SELECT * FROM price_list ORDER BY imported_at DESC, id DESC").fetchall()
        return [_pl_summary(conn, r) for r in rows]


def get_price_list(db: Database, pl_id: int) -> dict[str, Any]:
    with db.read() as conn:
        row = _pl_row(conn, pl_id)
        data = _pl_summary(conn, row)
        prods = conn.execute("SELECT id, code, name, family, model_label, page FROM product WHERE price_list_id=? ORDER BY sort_order", (pl_id,)).fetchall()
        data["product_list"] = []
        for p in prods:
            st = conn.execute(
                """SELECT c.status, COUNT(*) n FROM price_cell c JOIN price_variant v ON v.id=c.variant_id WHERE v.product_id=? GROUP BY c.status""",
                (p["id"],)).fetchall()
            iss = conn.execute("SELECT COUNT(*) FROM import_issue WHERE product_id=? AND status='otwarte' AND severity!='info'", (p["id"],)).fetchone()[0]
            data["product_list"].append({**dict(p), "cells": {r["status"]: r["n"] for r in st}, "open_issues": iss})
        data["issues"] = [dict(r) for r in conn.execute(
            "SELECT * FROM import_issue WHERE price_list_id=? ORDER BY CASE severity WHEN 'blokujace' THEN 0 WHEN 'ostrzezenie' THEN 1 ELSE 2 END, id", (pl_id,))]
        return data


def get_product_detail(db: Database, product_id: int) -> dict[str, Any]:
    with db.read() as conn:
        p = conn.execute("SELECT * FROM product WHERE id=?", (product_id,)).fetchone()
        if not p:
            raise NotFound(f"produkt #{product_id}")
        pl = _pl_row(conn, p["price_list_id"])
        variants = []
        for v in conn.execute("SELECT * FROM price_variant WHERE product_id=? ORDER BY sort_order", (product_id,)):
            cells = [dict(c) for c in conn.execute("SELECT id, row_idx, col_idx, amount, original_amount, raw, hatched, status, note, page, bbox, method FROM price_cell WHERE variant_id=?", (v["id"],))]
            for c in cells:
                c["hatched"] = bool(c["hatched"])
                c["bbox"] = json.loads(c["bbox"]) if c["bbox"] else None
            variants.append({"id": v["id"], "code": v["code"], "label": v["label"], "colors": json.loads(v["colors"]), "cells": cells})
        surcharges = []
        for s in conn.execute("SELECT * FROM surcharge WHERE product_id=? ORDER BY id", (product_id,)):
            d = dict(s)
            d["discountable"] = None if d["discountable"] is None else bool(d["discountable"])
            d["amount_is_minimum"] = bool(d["amount_is_minimum"])
            surcharges.append(d)
        options = [{**dict(o), "required": bool(o["required"]), "choices": json.loads(o["choices"])}
                   for o in conn.execute("SELECT * FROM product_option WHERE product_id=?", (product_id,))]
        rules = [{**dict(r), "params": json.loads(r["params"])} for r in conn.execute("SELECT * FROM pricing_rule WHERE product_id=? ORDER BY id", (product_id,))]
        issues = [dict(r) for r in conn.execute("SELECT * FROM import_issue WHERE product_id=? ORDER BY id", (product_id,))]
        return {
            "id": p["id"], "code": p["code"], "name": p["name"], "family": p["family"], "model_label": p["model_label"],
            "page": p["page"], "unit": p["unit"], "pricing_method": p["pricing_method"],
            "width_axis": json.loads(p["width_axis"]), "height_axis": json.loads(p["height_axis"]),
            "axis_orientation": p["axis_orientation"], "notes": json.loads(p["notes"]), "info_lines": json.loads(p["info_lines"]),
            "captions": json.loads(p["captions"]), "variants": variants, "surcharges": surcharges, "options": options,
            "rules": rules, "issues": issues,
            "price_list": {"id": pl["id"], "name": pl["name"], "version": pl["version"], "status": pl["status"]},
            "editable": pl["status"] == DRAFT,
        }


# =================================================================== korekty (tylko w cenniku roboczym)

def _editable_by_product(conn: sqlite3.Connection, product_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT pl.* FROM product p JOIN price_list pl ON pl.id=p.price_list_id WHERE p.id=?", (product_id,)).fetchone()
    if not row:
        raise NotFound(f"produkt #{product_id}")
    if row["status"] != DRAFT:
        raise ServiceError("Zatwierdzony cennik nie może być edytowany. Utwórz nową wersję cennika, aby wprowadzić zmiany.", 409)
    return row


def update_cell(db: Database, cell_id: int, payload: dict[str, Any], actor: str) -> dict[str, Any]:
    with db.tx() as conn:
        c = conn.execute("SELECT c.*, v.product_id FROM price_cell c JOIN price_variant v ON v.id=c.variant_id WHERE c.id=?", (cell_id,)).fetchone()
        if not c:
            raise NotFound(f"komórka #{cell_id}")
        _editable_by_product(conn, c["product_id"])
        amount, status, note = c["amount"], c["status"], c["note"]
        changes: dict[str, Any] = {}
        if payload.get("clear"):
            amount, status, note = None, CellStatus.APPROVED, "Potwierdzono brak ceny dla tego wymiaru"
            changes["clear"] = True
        elif "amount" in payload and payload["amount"] not in (None, ""):
            new = _dec(payload["amount"], "cena")
            if str(new) != (amount or ""):
                changes["amount"] = {"z": amount, "na": str(new)}
                note = f"Skorygowano ręcznie (odczyt z PDF: {c['original_amount'] or c['raw'] or 'brak'})"
            amount, status = str(new), CellStatus.APPROVED
        if payload.get("confirm"):
            if amount is None:
                raise ServiceError("Nie można potwierdzić komórki bez wartości – wpisz cenę lub potwierdź brak ceny.")
            status = CellStatus.APPROVED
            changes["confirm"] = True
        if "hatched" in payload:
            changes["hatched"] = bool(payload["hatched"])
            conn.execute("UPDATE price_cell SET hatched=? WHERE id=?", (int(bool(payload["hatched"])), cell_id))
        conn.execute("UPDATE price_cell SET amount=?, status=?, note=? WHERE id=?", (amount, status, note, cell_id))
        _audit(conn, actor, "price_cell", cell_id, "update", changes)
        row = conn.execute("SELECT * FROM price_cell WHERE id=?", (cell_id,)).fetchone()
        out = dict(row)
        out["hatched"] = bool(out["hatched"])
        return out


def confirm_all_cells(db: Database, product_id: int, actor: str) -> int:
    """Potwierdza wszystkie poprawnie odczytane komórki produktu (status 'odczytano')."""
    with db.tx() as conn:
        _editable_by_product(conn, product_id)
        cur = conn.execute(
            """UPDATE price_cell SET status=? WHERE status=? AND variant_id IN (SELECT id FROM price_variant WHERE product_id=?)""",
            (CellStatus.APPROVED, CellStatus.READ, product_id))
        _audit(conn, actor, "product", product_id, "confirm_cells", {"count": cur.rowcount})
        return cur.rowcount


def update_surcharge(db: Database, sid: int, payload: dict[str, Any], actor: str) -> dict[str, Any]:
    with db.tx() as conn:
        s = conn.execute("SELECT * FROM surcharge WHERE id=?", (sid,)).fetchone()
        if not s:
            raise NotFound(f"dopłata #{sid}")
        _editable_by_product(conn, s["product_id"])
        amount, status = s["amount"], s["status"]
        if "amount" in payload and payload["amount"] not in (None, ""):
            amount = str(_dec(payload["amount"], "kwota dopłaty"))
            status = CellStatus.APPROVED
        if payload.get("confirm"):
            if amount is None and s["kind"] == "doplata":
                raise ServiceError("Dopłata nie ma kwoty – wpisz kwotę przed potwierdzeniem.")
            status = CellStatus.APPROVED
        disc = s["discountable"]
        if "discountable" in payload:
            disc = None if payload["discountable"] is None else int(bool(payload["discountable"]))
        conn.execute("UPDATE surcharge SET amount=?, status=?, discountable=? WHERE id=?", (amount, status, disc, sid))
        _audit(conn, actor, "surcharge", sid, "update", {k: payload[k] for k in payload})
        return dict(conn.execute("SELECT * FROM surcharge WHERE id=?", (sid,)).fetchone())


def update_variant_colors(db: Database, variant_id: int, colors: list[str], actor: str) -> None:
    clean = [c.strip() for c in colors if c and c.strip()]
    with db.tx() as conn:
        v = conn.execute("SELECT * FROM price_variant WHERE id=?", (variant_id,)).fetchone()
        if not v:
            raise NotFound(f"wariant #{variant_id}")
        _editable_by_product(conn, v["product_id"])
        conn.execute("UPDATE price_variant SET colors=? WHERE id=?", (json.dumps(clean, ensure_ascii=False), variant_id))
        _audit(conn, actor, "price_variant", variant_id, "colors", {"z": json.loads(v["colors"]), "na": clean})


def swap_axes(db: Database, product_id: int, actor: str) -> None:
    with db.tx() as conn:
        _editable_by_product(conn, product_id)
        p = conn.execute("SELECT width_axis, height_axis, axis_orientation FROM product WHERE id=?", (product_id,)).fetchone()
        orient = "kolumny=wysokosc;wiersze=szerokosc" if p["axis_orientation"].startswith("kolumny=szerokosc") else "kolumny=szerokosc;wiersze=wysokosc"
        conn.execute("UPDATE product SET width_axis=?, height_axis=?, axis_orientation=? WHERE id=?",
                     (p["height_axis"], p["width_axis"], orient, product_id))
        conn.execute("""UPDATE price_cell SET row_idx=-1-col_idx, col_idx=row_idx
                        WHERE variant_id IN (SELECT id FROM price_variant WHERE product_id=?)""", (product_id,))
        conn.execute("""UPDATE price_cell SET row_idx=-1-row_idx
                        WHERE row_idx<0 AND variant_id IN (SELECT id FROM price_variant WHERE product_id=?)""", (product_id,))
        _audit(conn, actor, "product", product_id, "swap_axes", {"orientacja": orient})


RULE_TEXTS = {
    "zaokraglenie_w_gore": "Przy wymiarach pośrednich obowiązuje cena wymiaru większego (reguła dodana ręcznie).",
}


def set_rule(db: Database, product_id: int, code: str, enabled: bool, text: Optional[str], actor: str) -> None:
    if code not in RULE_TEXTS:
        raise ServiceError("Tej reguły nie można zmieniać ręcznie.")
    with db.tx() as conn:
        _editable_by_product(conn, product_id)
        if enabled:
            conn.execute("INSERT OR REPLACE INTO pricing_rule(product_id, code, text, params, origin) VALUES (?,?,?,?,?)",
                         (product_id, code, text or RULE_TEXTS[code], "{}", "recznie"))
            if code == "zaokraglenie_w_gore":
                conn.execute("""UPDATE import_issue SET status='rozwiazane', comment=?, resolved_by=?, resolved_at=?
                                WHERE product_id=? AND status='otwarte' AND message LIKE 'Brak zasady wyceny wymiarów pośrednich%'""",
                             ("Dodano regułę ręcznie", actor, now_iso(), product_id))
        else:
            conn.execute("DELETE FROM pricing_rule WHERE product_id=? AND code=?", (product_id, code))
        _audit(conn, actor, "product", product_id, "rule", {"code": code, "enabled": enabled, "text": text})


def update_issue(db: Database, issue_id: int, status: str, comment: Optional[str], actor: str) -> dict[str, Any]:
    if status not in ("otwarte", "zaakceptowane", "rozwiazane"):
        raise ServiceError("Niepoprawny status problemu.")
    with db.tx() as conn:
        i = conn.execute("SELECT * FROM import_issue WHERE id=?", (issue_id,)).fetchone()
        if not i:
            raise NotFound(f"problem #{issue_id}")
        pl = _pl_row(conn, i["price_list_id"])
        if pl["status"] != DRAFT:
            raise ServiceError("Problemy można rozstrzygać tylko w cenniku roboczym.", 409)
        if status != "otwarte" and i["severity"] == Severity.BLOCKING and not (comment or "").strip():
            raise ServiceError("Akceptacja problemu blokującego wymaga komentarza (uzasadnienia).")
        conn.execute("UPDATE import_issue SET status=?, comment=?, resolved_by=?, resolved_at=? WHERE id=?",
                     (status, comment, actor if status != "otwarte" else None, now_iso() if status != "otwarte" else None, issue_id))
        _audit(conn, actor, "import_issue", issue_id, "status", {"status": status, "comment": comment})
        return dict(conn.execute("SELECT * FROM import_issue WHERE id=?", (issue_id,)).fetchone())


# =================================================================== cykl życia cennika

def _pl(n: int, one: str, few: str, many: str) -> str:
    d, t = n % 10, n % 100
    form = one if n == 1 else few if 2 <= d <= 4 and not 12 <= t <= 14 else many
    return f"{n} {form}"


def approval_blockers(conn: sqlite3.Connection, pl_id: int) -> list[str]:
    out = []
    n = conn.execute(
        """SELECT COUNT(*) FROM price_cell c JOIN price_variant v ON v.id=c.variant_id JOIN product p ON p.id=v.product_id
           WHERE p.price_list_id=? AND c.status IN (?,?)""", (pl_id, CellStatus.NEEDS_REVIEW, CellStatus.ERROR)).fetchone()[0]
    if n:
        out.append(f"{_pl(n, 'komórka', 'komórki', 'komórek')} cennika do weryfikacji lub z błędem odczytu.")
    n = conn.execute(
        """SELECT COUNT(*) FROM surcharge s JOIN product p ON p.id=s.product_id
           WHERE p.price_list_id=? AND s.kind!='usluga' AND (s.status IN (?,?) OR s.amount IS NULL)""",
        (pl_id, CellStatus.NEEDS_REVIEW, CellStatus.ERROR)).fetchone()[0]
    if n:
        out.append(f"{_pl(n, 'dopłata', 'dopłaty', 'dopłat')} do uzupełnienia lub weryfikacji.")
    rows = conn.execute("SELECT severity, COUNT(*) n FROM import_issue WHERE price_list_id=? AND status='otwarte' AND severity!='info' GROUP BY severity", (pl_id,)).fetchall()
    for r in rows:
        noun = _pl(r["n"], "problem blokujący", "problemy blokujące", "problemów blokujących") if r["severity"] == Severity.BLOCKING \
            else _pl(r["n"], "ostrzeżenie", "ostrzeżenia", "ostrzeżeń")
        out.append(f"Nierozstrzygnięte: {noun} – zaakceptuj lub rozwiąż w zakładce „Problemy”.")
    if not conn.execute("SELECT COUNT(*) FROM product WHERE price_list_id=?", (pl_id,)).fetchone()[0]:
        out.append("Cennik nie zawiera żadnych produktów.")
    return out


def approve(db: Database, pl_id: int, actor: str) -> dict[str, Any]:
    with db.tx() as conn:
        pl = _pl_row(conn, pl_id)
        if pl["status"] != DRAFT:
            raise ServiceError("Zatwierdzić można tylko cennik roboczy.", 409)
        blockers = approval_blockers(conn, pl_id)
        if blockers:
            raise ServiceError("Nie można zatwierdzić cennika: " + " ".join(blockers), 422)
        ts = now_iso()
        conn.execute("""UPDATE price_cell SET status=? WHERE status=? AND variant_id IN
                        (SELECT v.id FROM price_variant v JOIN product p ON p.id=v.product_id WHERE p.price_list_id=?)""",
                     (CellStatus.APPROVED, CellStatus.READ, pl_id))
        conn.execute("UPDATE surcharge SET status=? WHERE product_id IN (SELECT id FROM product WHERE price_list_id=?)",
                     (CellStatus.APPROVED, pl_id))
        superseded = conn.execute("SELECT id FROM price_list WHERE name=? AND status=? AND id!=?", (pl["name"], APPROVED, pl_id)).fetchall()
        for r in superseded:
            conn.execute("UPDATE price_list SET status=? WHERE id=?", (INACTIVE, r["id"]))
            _audit(conn, actor, "price_list", r["id"], "deactivate", {"powod": f"zastąpiony wersją #{pl_id}"})
        conn.execute("UPDATE price_list SET status=?, analysis_status=?, approved_at=?, approved_by=? WHERE id=?",
                     (APPROVED, CellStatus.APPROVED, ts, actor, pl_id))
        _audit(conn, actor, "price_list", pl_id, "approve", {"zastapione": [r["id"] for r in superseded]})
    return get_price_list(db, pl_id)


def set_active(db: Database, pl_id: int, active: bool, actor: str) -> dict[str, Any]:
    with db.tx() as conn:
        pl = _pl_row(conn, pl_id)
        if active:
            if pl["status"] != INACTIVE or not pl["approved_at"]:
                raise ServiceError("Aktywować można tylko wcześniej zatwierdzony, nieaktywny cennik.", 409)
            conn.execute("UPDATE price_list SET status=? WHERE id=?", (APPROVED, pl_id))
        else:
            if pl["status"] == INACTIVE:
                raise ServiceError("Cennik jest już nieaktywny.", 409)
            conn.execute("UPDATE price_list SET status=? WHERE id=?", (INACTIVE, pl_id))
        _audit(conn, actor, "price_list", pl_id, "activate" if active else "deactivate", {})
    return get_price_list(db, pl_id)


def new_version(db: Database, pl_id: int, actor: str) -> int:
    """Kopia robocza cennika (wersja +1) do wprowadzania zmian w zatwierdzonych danych."""
    with db.tx() as conn:
        pl = _pl_row(conn, pl_id)
        maxv = conn.execute("SELECT MAX(version) FROM price_list WHERE name=?", (pl["name"],)).fetchone()[0]
        new_id = int(conn.execute(
            """INSERT INTO price_list(name, file_name, file_path, file_hash, page_count, version, parent_id, status, analysis_status,
                   import_report, imported_at, imported_by) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (pl["name"], pl["file_name"], pl["file_path"], pl["file_hash"], pl["page_count"], maxv + 1, pl_id, DRAFT,
             CellStatus.READ, pl["import_report"], now_iso(), actor)).lastrowid)
        for p in conn.execute("SELECT * FROM product WHERE price_list_id=?", (pl_id,)).fetchall():
            cols = [k for k in p.keys() if k not in ("id", "price_list_id")]
            npid = int(conn.execute(
                f"INSERT INTO product(price_list_id, {', '.join(cols)}) VALUES (?, {', '.join('?' for _ in cols)})",
                (new_id, *[p[k] for k in cols])).lastrowid)
            for v in conn.execute("SELECT * FROM price_variant WHERE product_id=?", (p["id"],)).fetchall():
                nvid = int(conn.execute("INSERT INTO price_variant(product_id, code, label, colors, sort_order) VALUES (?,?,?,?,?)",
                                        (npid, v["code"], v["label"], v["colors"], v["sort_order"])).lastrowid)
                conn.execute("""INSERT INTO price_cell(variant_id, row_idx, col_idx, amount, original_amount, raw, hatched, status, note, page, bbox, method)
                                SELECT ?, row_idx, col_idx, amount, original_amount, raw, hatched, status, note, page, bbox, method
                                FROM price_cell WHERE variant_id=?""", (nvid, v["id"]))
            for table, cols2 in (("surcharge", "code, name, amount, original_amount, unit, kind, discountable, applies_to_color, amount_is_minimum, status, source_text, page"),
                                 ("product_option", "code, label, required, choices, page"),
                                 ("pricing_rule", "code, text, params, origin, page")):
                conn.execute(f"INSERT INTO {table}(product_id, {cols2}) SELECT ?, {cols2} FROM {table} WHERE product_id=?", (npid, p["id"]))
        conn.execute("INSERT INTO import_issue(price_list_id, severity, message, status) VALUES (?,?,?,?)",
                     (new_id, Severity.INFO, f"Wersja robocza utworzona na podstawie cennika #{pl_id} (wersja {pl['version']}).", "otwarte"))
        _audit(conn, actor, "price_list", new_id, "new_version", {"z": pl_id})
    return new_id


def delete_draft(db: Database, pl_id: int, actor: str) -> None:
    with db.tx() as conn:
        pl = _pl_row(conn, pl_id)
        if pl["status"] != DRAFT:
            raise ServiceError("Usunąć można tylko cennik roboczy. Zatwierdzone cenniki są archiwizowane (dezaktywacja).", 409)
        used = conn.execute("SELECT COUNT(*) FROM quote_item WHERE price_list_id=?", (pl_id,)).fetchone()[0]
        if used:
            raise ServiceError("Cennik jest użyty w zapisanych wycenach.", 409)
        conn.execute("DELETE FROM price_list WHERE id=?", (pl_id,))
        _audit(conn, actor, "price_list", pl_id, "delete", {"name": pl["name"]})


def price_list_file(db: Database, pl_id: int) -> Path:
    with db.read() as conn:
        pl = _pl_row(conn, pl_id)
    path = Path(pl["file_path"])
    if not path.exists():
        raise NotFound("plik źródłowy cennika")
    return path
