"""Katalog produktów dla kalkulatora + ładowanie danych do silnika wyceny."""
from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from ..db.connection import Database
from ..pricing.models import PCell, PChoice, POption, PricingProduct, PRule, PSurcharge, PVariant
from .errors import NotFound


def load_pricing_product(db: Database, product_id: int) -> PricingProduct:
    with db.read() as conn:
        p = conn.execute(
            "SELECT p.*, pl.name pl_name, pl.version pl_version, pl.status pl_status, pl.file_hash pl_hash "
            "FROM product p JOIN price_list pl ON pl.id=p.price_list_id WHERE p.id=?", (product_id,)).fetchone()
        if not p:
            raise NotFound(f"produkt #{product_id}")
        W = [Decimal(x) for x in json.loads(p["width_axis"])]
        H = [Decimal(x) for x in json.loads(p["height_axis"])]
        variants = []
        for v in conn.execute("SELECT * FROM price_variant WHERE product_id=? ORDER BY sort_order", (product_id,)):
            grid: list[list[PCell | None]] = [[None] * len(W) for _ in H]
            for c in conn.execute("SELECT * FROM price_cell WHERE variant_id=?", (v["id"],)):
                if 0 <= c["row_idx"] < len(H) and 0 <= c["col_idx"] < len(W):
                    grid[c["row_idx"]][c["col_idx"]] = PCell(
                        Decimal(c["amount"]) if c["amount"] is not None else None, c["status"], bool(c["hatched"]), c["page"])
            variants.append(PVariant(v["code"], v["label"], json.loads(v["colors"]), grid))
        surcharges = {
            s["code"]: PSurcharge(s["code"], s["name"], Decimal(s["amount"]) if s["amount"] is not None else None, s["unit"],
                                  s["kind"], None if s["discountable"] is None else bool(s["discountable"]),
                                  s["applies_to_color"], s["status"], s["source_text"])
            for s in conn.execute("SELECT * FROM surcharge WHERE product_id=?", (product_id,))
        }
        options = {
            o["code"]: POption(o["code"], o["label"], bool(o["required"]), [PChoice(**c) for c in json.loads(o["choices"])])
            for o in conn.execute("SELECT * FROM product_option WHERE product_id=?", (product_id,))
        }
        rules = {r["code"]: PRule(r["code"], r["text"], json.loads(r["params"]))
                 for r in conn.execute("SELECT * FROM pricing_rule WHERE product_id=?", (product_id,))}
        return PricingProduct(
            id=p["id"], code=p["code"], name=p["name"], page=p["page"], width_axis=W, height_axis=H,
            variants=variants, surcharges=surcharges, options=options, rules=rules,
            price_list_id=p["price_list_id"], price_list_name=p["pl_name"], price_list_version=p["pl_version"],
            price_list_status=p["pl_status"], price_list_hash=p["pl_hash"],
        )


def catalog(db: Database, include_drafts: bool = False) -> dict[str, Any]:
    statuses = ("zatwierdzony", "robocza") if include_drafts else ("zatwierdzony",)
    with db.read() as conn:
        rows = conn.execute(
            f"""SELECT p.*, pl.name pl_name, pl.version pl_version, pl.status pl_status FROM product p
                JOIN price_list pl ON pl.id=p.price_list_id WHERE pl.status IN ({','.join('?' * len(statuses))})
                ORDER BY pl.status='robocza', pl.id DESC, p.sort_order""", statuses).fetchall()
        products = []
        for p in rows:
            W = json.loads(p["width_axis"])
            H = json.loads(p["height_axis"])
            variants = [{"code": v["code"], "label": v["label"], "colors": json.loads(v["colors"])}
                        for v in conn.execute("SELECT * FROM price_variant WHERE product_id=? ORDER BY sort_order", (p["id"],))]
            surch = [dict(s) for s in conn.execute("SELECT id, code, name, amount, unit, kind, discountable, applies_to_color, amount_is_minimum, status, source_text FROM surcharge WHERE product_id=?", (p["id"],))]
            options = [{"code": o["code"], "label": o["label"], "required": bool(o["required"]), "choices": json.loads(o["choices"])}
                       for o in conn.execute("SELECT * FROM product_option WHERE product_id=?", (p["id"],))]
            rules = {r["code"]: {"text": r["text"], "params": json.loads(r["params"]), "origin": r["origin"]}
                     for r in conn.execute("SELECT * FROM pricing_rule WHERE product_id=?", (p["id"],))}
            products.append({
                "id": p["id"], "code": p["code"], "name": p["name"], "family": p["family"], "model_label": p["model_label"],
                "page": p["page"], "price_list": {"id": p["price_list_id"], "name": p["pl_name"], "version": p["pl_version"], "status": p["pl_status"]},
                "width_range_mm": [int(Decimal(W[0]) * 1000), int(Decimal(W[-1]) * 1000)] if W else None,
                "height_range_mm": [int(Decimal(H[0]) * 1000), int(Decimal(H[-1]) * 1000)] if H else None,
                "width_axis": W, "height_axis": H,
                "variants": variants, "options": options,
                "surcharges": [s for s in surch if s["kind"] == "doplata"],
                "color_surcharges": [s for s in surch if s["kind"] == "kolor_procent"],
                "services": [s for s in surch if s["kind"] == "usluga"],
                "rules": rules, "notes": json.loads(p["notes"]), "captions": json.loads(p["captions"]),
            })
    families: dict[str, list[int]] = {}
    for pr in products:
        key = f"{pr['family']}|{pr['price_list']['id']}"
        families.setdefault(key, []).append(pr["id"])
    return {"products": products, "families": [
        {"key": k, "name": k.split("|")[0], "price_list_id": int(k.split("|")[1]), "product_ids": ids} for k, ids in families.items()]}
