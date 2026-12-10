"""Odczyt sekcji tekstowych strony cennika: tytuł, linie informacyjne, uwagi (*), DOPŁATY."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from .grid_parser import parse_number, slugify
from .page_reader import Line, PageContent, group_lines, split_segments
from .schema import CellStatus, SourceRef, Surcharge

_AMOUNT_RE = re.compile(
    r"^(?P<name>.*?)\s*(?P<od>\bOd\s+)?(?P<amt>\d[\d  .]*(?:,\d{1,2})?)\s*zł(?:\s*brutto)?\s*/\s*(?P<unit>szt|kpl|mb|m2|m²)\.?(?P<rest>.*)$",
    re.I,
)


@dataclass
class TextSections:
    title: str = ""
    info_lines: list[tuple[str, SourceRef]] = field(default_factory=list)
    notes: list[tuple[str, SourceRef]] = field(default_factory=list)
    surcharges: list[Surcharge] = field(default_factory=list)
    unparsed_surcharge_lines: list[tuple[str, SourceRef]] = field(default_factory=list)
    captions: list[str] = field(default_factory=list)


def _src(page: PageContent, line: Line) -> SourceRef:
    return SourceRef(page.number, (round(line.x0, 1), round(line.top, 1), round(max(w.x1 for w in line.words), 1), round(line.bottom, 1)), page.method)


def detect_title(page: PageContent, header_top: float) -> str:
    lines = [l for l in group_lines(page.words) if 45 < l.top < header_top]
    if not lines:
        lines = [l for l in group_lines(page.words) if l.top < header_top]
    if not lines:
        return ""
    best = max(lines, key=lambda l: (round(l.size, 1), -l.top))
    return re.sub(r"\s+", " ", best.text).strip()


def _clean_lines(page: PageContent, below: float) -> tuple[list[Line], list[str]]:
    """Linie pod tabelą, z odfiltrowanymi podpisami rysunków po prawej stronie."""
    out: list[Line] = []
    captions: list[str] = []
    limit = page.width * 0.6
    for line in group_lines([w for w in page.words if w.top > below]):
        kept = []
        for seg in split_segments(line):
            txt = seg.text
            if seg.x0 > limit and "zł" not in txt and not txt.startswith("*"):
                if re.search(r"[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]{3,}", txt):
                    captions.append(txt)
                continue  # podpis / wymiar rysunku technicznego
            kept.extend(seg.words)
        if kept:
            out.append(Line(kept))
    return out, captions


def parse_sections(page: PageContent, header_top: float, table_bottom: float) -> TextSections:
    res = TextSections(title=detect_title(page, header_top))
    lines, res.captions = _clean_lines(page, table_bottom + 1)
    zone = "info"
    group_prefix = ""
    last_bottom: Optional[float] = None
    for line in lines:
        text = re.sub(r"\s+", " ", line.text).strip()
        if not text:
            continue
        if re.match(r"^DOPŁATY\s*:?$", text, re.I):
            zone = "doplaty"
            continue
        if zone != "doplaty" and text.startswith("*"):
            zone = "notes"
            res.notes.append((text.lstrip("* ").strip(), _src(page, line)))
            continue
        if zone == "notes":
            # kontynuacja uwagi (wcięta linia bez gwiazdki) lub linia usługowa po uwagach
            if _AMOUNT_RE.match(text):
                zone = "doplaty"
            else:
                prev, ref = res.notes[-1]
                res.notes[-1] = (prev + " " + text, ref)
                continue
        if zone == "info":
            if res.info_lines and res.info_lines[-1][0].rstrip().endswith(","):
                prev, ref = res.info_lines[-1]
                res.info_lines[-1] = (prev + " " + text, ref)
            else:
                res.info_lines.append((text, _src(page, line)))
            continue
        # strefa dopłat; grupa ("DODATKOWA RAMA:") obowiązuje do pierwszej większej przerwy
        if text.endswith(":") and not _AMOUNT_RE.match(text):
            group_prefix = text.rstrip(":").strip()
            last_bottom = line.bottom
            continue
        if group_prefix and last_bottom is not None and line.top - last_bottom > (line.bottom - line.top) * 2.2:
            group_prefix = ""
        last_bottom = line.bottom
        sc = parse_surcharge_line(text, _src(page, line), group_prefix)
        if sc:
            res.surcharges.append(sc)
        else:
            res.unparsed_surcharge_lines.append((text, _src(page, line)))
    return res


def parse_surcharge_line(text: str, src: SourceRef, group_prefix: str = "") -> Optional[Surcharge]:
    m = _AMOUNT_RE.match(text)
    if not m:
        return None
    name = m.group("name").strip(" -–:")
    amount = parse_number(m.group("amt").strip())
    rest = (m.group("rest") or "").strip()
    no_discount = bool(re.search(r"bez\s+rabatu", name, re.I))
    clean_name = re.sub(r"\(?\s*bez\s+rabatu\s*\)?", "", name, flags=re.I).strip()
    if group_prefix:
        clean_name = f"{group_prefix.capitalize()} – {clean_name}"
    unit = m.group("unit").lower().replace("m²", "m2")
    is_min = bool(m.group("od"))
    plus_parts = "koszt elementów" in rest.lower() or "koszt element" in rest.lower()
    kind = "usluga" if (is_min or plus_parts or re.match(r"^naprawa", clean_name, re.I)) else "doplata"
    status = CellStatus.READ if amount is not None else CellStatus.ERROR
    return Surcharge(
        code=slugify(clean_name)[:60],
        name=clean_name,
        amount=str(amount) if amount is not None else None,
        unit=unit,
        kind=kind,
        discountable=False if no_discount else None,
        amount_is_minimum=is_min,
        status=status,
        source_text=text,
        source=src,
    )


def to_decimal(s: Optional[str]) -> Optional[Decimal]:
    return Decimal(s) if s is not None else None
