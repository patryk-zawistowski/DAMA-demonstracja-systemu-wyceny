"""Główny punkt wejścia modułu importu cenników PDF."""
from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path

import pdfplumber

from .grid_parser import parse_grid, slugify
from .page_reader import read_page
from .rules import apply_rules, title_case_name
from .schema import CellStatus, ImportResult, Issue, PageReport, Product, Severity
from .text_sections import parse_sections
from .validation import validate_product

log = logging.getLogger(__name__)


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def import_pdf(path: str | Path, ocr_lang: str = "pol", force_ocr: bool = False) -> ImportResult:
    path = Path(path)
    result = ImportResult(file_name=path.name, file_hash=file_sha256(path), page_count=0)
    try:
        pdf = pdfplumber.open(str(path))
    except Exception as exc:
        result.issues.append(Issue(Severity.BLOCKING, f"Nie można otworzyć pliku PDF: {exc}"))
        return result

    with pdf:
        result.page_count = len(pdf.pages)
        used_codes: set[str] = set()
        for idx, pdf_page in enumerate(pdf.pages, start=1):
            page = read_page(pdf_page, idx, ocr_lang=ocr_lang, force_ocr=force_ocr)
            report = PageReport(page=idx, method=page.method, words=len(page.words), message=page.message)
            result.pages.append(report)
            if page.method == "ocr":
                result.issues.append(Issue(Severity.WARNING, page.message or "Strona odczytana przez OCR", page=idx))
            if not page.words:
                report.method = "pusta" if page.method == "text" else page.method
                report.message = report.message or "Brak treści na stronie"
                continue
            grid = parse_grid(page)
            if grid is None:
                report.message = "Nie znaleziono tabeli cenowej na stronie"
                result.issues.append(Issue(Severity.INFO, "Strona bez rozpoznanej tabeli cenowej – sprawdź, czy nie zawiera istotnych informacji.", page=idx))
                continue
            sections = parse_sections(page, grid.table_top, grid.table_bottom)
            title = sections.title or f"Produkt ze strony {idx}"
            parts = re.split(r"\s+[–-]\s+", title, maxsplit=1)
            code = slugify(title)[:60]
            base = code
            n = 2
            while code in used_codes:
                code = f"{base}_{n}"
                n += 1
            used_codes.add(code)

            product = Product(
                code=code,
                name=title_case_name(title),
                family=title_case_name(parts[0]),
                model_label=title_case_name(parts[1]) if len(parts) > 1 else "wersja podstawowa",
                page=idx,
                width_axis=[str(x) for x in grid.width_axis],
                height_axis=[str(x) for x in grid.height_axis],
                variants=grid.variants,
                surcharges=list(sections.surcharges),
                notes=[t for t, _ in sections.notes],
                info_lines=[t for t, _ in sections.info_lines],
                captions=sections.captions,
            )
            report.product_code = code
            issues: list[Issue] = []
            for iss in grid.issues:
                iss.product_code = code
                issues.append(iss)
            for text, src in sections.unparsed_surcharge_lines:
                issues.append(Issue(Severity.WARNING, f"Nie rozpoznano kwoty w pozycji dopłat: „{text}”.", code, idx))
            for sc in product.surcharges:
                if sc.status == CellStatus.ERROR:
                    issues.append(Issue(Severity.WARNING, f"Dopłata „{sc.name}” bez kwoty.", code, idx))
                if sc.kind == "usluga":
                    issues.append(Issue(Severity.INFO, f"„{sc.name}” ({sc.source_text}) – usługa o cenie orientacyjnej, nie jest wyceniana automatycznie.", code, idx))
            apply_rules(product, sections.info_lines, sections.notes, issues)
            issues.extend(validate_product(product))
            issues.append(Issue(
                Severity.WARNING,
                "Osie tabeli nie są opisane w dokumencie. Przyjęto: kolumny = szerokość, wiersze = wysokość, "
                "wartości w metrach. Potwierdź przy zatwierdzaniu (w razie potrzeby zamień osie).",
                code, idx, "axes",
            ))
            if any(s.kind == "doplata" and s.discountable is None for s in product.surcharges):
                issues.append(Issue(Severity.INFO, "Dokument nie określa, czy rabat handlowy obejmuje dopłaty – domyślnie rabat liczony tylko od ceny produktu.", code, idx))
            hatched = sum(1 for v in product.variants for row in v.cells for c in row if c and c.hatched)
            if hatched:
                issues.append(Issue(Severity.INFO, f"Wykryto {hatched} komórek zakreskowanych (wykonanie na życzenie klienta, bez odpowiedzialności za funkcjonowanie).", code, idx))
            result.issues.extend(issues)
            result.products.append(product)

    if not result.products:
        result.issues.append(Issue(Severity.BLOCKING, "W dokumencie nie rozpoznano żadnej tabeli cenowej."))
    return result
