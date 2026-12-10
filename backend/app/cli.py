"""Narzędzia wiersza poleceń.

  python -m app.cli migrate
  python -m app.cli import ŚCIEŻKA.pdf [--ocr]
  python -m app.cli analyze ŚCIEŻKA.pdf      (raport z analizy bez zapisu do bazy)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core.config import load_settings
from .db.connection import Database
from .importer.pdf_importer import import_pdf
from .services import pricelist_service


def main() -> None:
    ap = argparse.ArgumentParser(prog="dama")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate")
    p_imp = sub.add_parser("import")
    p_imp.add_argument("pdf")
    p_imp.add_argument("--ocr", action="store_true", help="wymuś OCR (dla skanów)")
    p_an = sub.add_parser("analyze")
    p_an.add_argument("pdf")
    p_an.add_argument("--json", action="store_true")
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # konsola Windows (cp1250)
        except Exception:
            pass

    s = load_settings()
    db = Database(s.db_path)
    db.migrate()
    if args.cmd == "migrate":
        print("Baza danych aktualna:", s.db_path)
    elif args.cmd == "import":
        src = Path(args.pdf)
        pl_id = pricelist_service.import_file(db, s.uploads_dir, src, src.name, "cli", args.ocr, s.ocr_lang)
        info = pricelist_service.get_price_list(db, pl_id)
        print(f"Zaimportowano cennik #{pl_id}: {info['name']} (wersja {info['version']}), produkty: {info['products']}, "
              f"komórki: {info['cells_total']}, problemy otwarte: {info['open_issues']}")
    elif args.cmd == "analyze":
        r = import_pdf(args.pdf, ocr_lang=s.ocr_lang)
        if args.json:
            print(json.dumps(r.to_dict(), ensure_ascii=False, indent=1, default=str))
            return
        print(f"Plik: {r.file_name}  stron: {r.page_count}  produktów: {len(r.products)}")
        for p in r.products:
            cells = sum(1 for v in p.variants for row in v.cells for c in row if c)
            print(f"  str. {p.page}: {p.name}  [{', '.join(v.label for v in p.variants)}]  osie: {len(p.width_axis)}×{len(p.height_axis)}  ceny: {cells}")
        for i in r.issues:
            if i.severity != "info":
                print(f"  [{i.severity}] str. {i.page}: {i.message}")


if __name__ == "__main__":
    main()
