"""Rozpoznawanie tabel cenowych typu siatka (szerokość × wysokość).

Parser nie polega na liniach tabeli, tylko na geometrii tekstu:
- wiersz nagłówka = linia złożona wyłącznie z rosnących liczb (oś kolumn),
- etykiety wierszy = liczby po lewej stronie tabeli (oś wierszy),
- etykiety wariantów = tekst pomiędzy etykietą wiersza a pierwszą kolumną,
- wartości przypisywane są do kolumn po położeniu X (nie po kolejności!),
  dzięki czemu wiersze z pustymi komórkami są odwzorowane poprawnie,
- kreskowanie komórek wykrywane jest z ukośnych elementów graficznych.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Optional

from .page_reader import Line, PageContent, Word, group_lines
from .schema import Cell, CellStatus, Issue, Severity, SourceRef, Variant

_NUM_RE = re.compile(r"^\d{1,3}(?:[ . ]?\d{3})*(?:,\d+)?$|^\d+(?:,\d+)?$")


def parse_number(text: str) -> Optional[Decimal]:
    t = (text or "").strip().replace(" ", " ")
    if not _NUM_RE.match(t):
        return None
    t = t.replace(" ", "").replace(".", "").replace(",", ".")
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


def slugify(text: str) -> str:
    table = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")
    t = text.translate(table).lower()
    t = re.sub(r"[^a-z0-9]+", "_", t).strip("_")
    return t or "x"


@dataclass
class SubRow:
    cy: float
    top: float
    bottom: float
    label: str
    values: dict[int, list[Word]] = field(default_factory=dict)
    row_index: Optional[int] = None


@dataclass
class GridResult:
    width_axis: list[Decimal]
    height_axis: list[Decimal]
    variants: list[Variant]
    header_line: Line
    table_top: float
    table_bottom: float
    table_right: float
    issues: list[Issue] = field(default_factory=list)


def _is_axis_line(line: Line) -> Optional[list[Decimal]]:
    nums = [parse_number(w.text) for w in line.words]
    if len(nums) < 2 or any(n is None for n in nums):
        return None
    if any(b <= a for a, b in zip(nums, nums[1:])):
        return None
    if max(nums) > 20:  # oś wymiarów w metrach – ceny nie są osią
        return None
    return nums  # type: ignore[return-value]


def find_header(lines: list[Line]) -> Optional[tuple[int, list[Decimal]]]:
    for i, line in enumerate(lines):
        nums = _is_axis_line(line)
        if nums:
            return i, nums
    return None


def _fits(prev: Optional[Decimal], val: Optional[Decimal], nxt: Optional[Decimal]) -> bool:
    if val is None:
        return False
    return (prev is None or val > prev) and (nxt is None or val < nxt)


def repair_ocr_axes(page: PageContent) -> list[Issue]:
    """Naprawa typowych błędów OCR na osiach tabeli przez celowany, ponowny odczyt.

    - brakujące jednocyfrowe etykiety ("1", "2") – ponowny OCR w miejscu luki,
    - zgubiony przecinek ("15" zamiast "1,5") – ponowny OCR; jeśli nadal niejednoznaczne,
      wstawiamy przecinek tylko gdy wynik mieści się między sąsiadami (oznaczone do weryfikacji).
    Żadna wartość nie jest „wymyślana” – każda naprawiona pozycja dostaje niską pewność.
    """
    reocr = page.reocr
    issues: list[Issue] = []
    if not callable(reocr):
        return issues
    lines = group_lines(page.words)
    header = None
    for line in lines:
        nums = [parse_number(w.text) for w in line.words]
        ok = [n for n in nums if n is not None and n <= 99]
        if len(line.words) >= 4 and len(ok) >= 0.7 * len(line.words) and sum("," in w.text for w in line.words) >= 2:
            header = line
            break
    if header is None:
        return issues

    words = header.words
    # 1. wartości niemonotoniczne
    for i, w in enumerate(words):
        prev = parse_number(words[i - 1].text) if i > 0 else None
        nxt = parse_number(words[i + 1].text) if i + 1 < len(words) else None
        val = parse_number(w.text)
        suspicious = val is not None and prev is not None and "," not in w.text and val > prev * 3
        if _fits(prev, val, nxt) and val is not None and val <= 20 and not suspicious:
            continue
        again = parse_number(reocr(w.x0, w.top, w.x1, w.bottom))
        if _fits(prev, again, nxt):
            w.text, w.conf = str(again).replace(".", ","), 60
            continue
        if re.fullmatch(r"\d\d", w.text):
            cand = Decimal(f"{w.text[0]}.{w.text[1]}")
            if _fits(prev, cand, nxt if nxt is None or nxt <= 20 else None):
                issues.append(Issue(Severity.WARNING, f"OCR: odczytano '{w.text}' na osi tabeli, przyjęto {w.text[0]},{w.text[1]} (brak przecinka) – zweryfikuj.", page=page.number))
                w.text, w.conf = f"{w.text[0]},{w.text[1]}", 40
    # 2. luki w nagłówku
    centers = [w.cx for w in words]
    if len(centers) >= 3:
        s = statistics.median([b - a for a, b in zip(centers, centers[1:])])
        new_words = []
        for a, b in zip(words, words[1:]):
            gap = b.cx - a.cx
            missing = int(round(gap / s)) - 1
            for k in range(1, missing + 1):
                x = a.cx + k * s
                txt = reocr(x - s / 2 + 2, header.top, x + s / 2 - 2, header.bottom)
                val = parse_number(txt)
                if _fits(parse_number(a.text), val, parse_number(b.text)):
                    new_words.append(Word(txt, x - 4, x + 4, header.top, header.bottom, conf=60))
                else:
                    issues.append(Issue(Severity.BLOCKING, f"OCR: brak wartości osi tabeli między {a.text} a {b.text}.", page=page.number))
        page.words.extend(new_words)

    # 3. brakujące etykiety wierszy – grupy zaczynają się od pierwszej etykiety wariantu
    lines = group_lines(page.words)
    first_col_x = min(w.x0 for w in words)
    label_lines = []
    for line in lines:
        if line.top <= header.bottom:
            continue
        texts = [w for w in line.words if w.x1 < first_col_x and parse_number(w.text) is None]
        vals = [w for w in line.words if w.x0 >= first_col_x - 5 and parse_number(w.text) is not None]
        if texts and len(vals) >= 2:
            label_lines.append((line, " ".join(w.text for w in texts), min(w.x0 for w in texts)))
        elif label_lines and not vals and line.words[0].text.startswith(("*", "STANDARD", "NOWO")):
            break
    if not label_lines:
        return issues
    first_label = label_lines[0][1]
    text_x0 = min(x for _, _, x in label_lines)
    axis_words = [w for w in page.words if w.x1 < text_x0 - 2 and parse_number(w.text) is not None and w.top > header.bottom]
    starts = [l for l, t, _ in label_lines if t == first_label]
    if axis_words:
        ax0, ax1 = min(w.x0 for w in axis_words) - 4, max(w.x1 for w in axis_words) + 4
    else:
        ax0, ax1 = max(0, text_x0 - 40), text_x0 - 4
    for i, start in enumerate(starts):
        end = starts[i + 1].top - 1 if i + 1 < len(starts) else label_lines[-1][0].bottom + (start.bottom - start.top) * 2
        if any(start.top - 3 <= w.cy <= end for w in axis_words):
            continue
        txt = reocr(ax0, start.top - 2, ax1, end)
        val = parse_number(txt)
        if val is not None:
            cy = (start.top + end) / 2
            page.words.append(Word(txt, ax0 + 4, ax1 - 4, cy - 4, cy + 4, conf=60))
        else:
            issues.append(Issue(Severity.BLOCKING, f"OCR: nie odczytano etykiety wiersza tabeli (okolice y={start.top:.0f} pt).", page=page.number))
    return issues


def parse_grid(page: PageContent) -> Optional[GridResult]:
    pre_issues = repair_ocr_axes(page) if page.method == "ocr" else []
    lines = group_lines(page.words)
    found = find_header(lines)
    if not found:
        return None
    h_idx, col_values = found
    header = lines[h_idx]
    centers = [w.cx for w in header.words]
    spacing = min(b - a for a, b in zip(centers, centers[1:])) if len(centers) > 1 else 30.0
    col_left = centers[0] - spacing / 2
    col_right = centers[-1] + spacing / 2
    issues: list[Issue] = list(pre_issues)
    ocr = page.method == "ocr"

    row_labels: list[tuple[Decimal, float, Word]] = []
    subrows: list[SubRow] = []
    table_bottom = header.bottom

    for line in lines[h_idx + 1:]:
        words = [w for w in line.words if w.x0 < col_right + 2]
        if not words:
            continue
        if words[0].text.startswith("*"):
            break
        label_words = [w for w in words if w.x1 <= col_left + 2]
        value_words = [w for w in words if col_left <= w.cx <= col_right and w.x1 > col_left + 2]

        text_labels = [w for w in label_words if parse_number(w.text) is None]
        first_text_x = min((w.x0 for w in text_labels), default=col_left)
        axis_labels = [w for w in label_words if parse_number(w.text) is not None and w.x1 <= first_text_x]

        # koniec tabeli: duża przerwa pionowa lub linia z przewagą tekstu w kolumnach wartości
        if subrows and line.top - table_bottom > max(18.0, 2.5 * (header.bottom - header.top) + 10):
            break
        if value_words and sum(parse_number(w.text) is not None for w in value_words) < len(value_words) / 2:
            break
        if not value_words and not text_labels:
            if len(axis_labels) == 1:
                row_labels.append((parse_number(axis_labels[0].text), axis_labels[0].cy, axis_labels[0]))  # type: ignore[arg-type]
                table_bottom = max(table_bottom, line.bottom)
                continue
            break
        if not value_words and text_labels and not axis_labels:
            # linia tekstu bez wartości (np. "NOWOŚĆ - KOLOR ...") kończy tabelę,
            # o ile nie wygląda jak pusty wiersz wariantu z etykietą znaną wcześniej
            known = {s.label for s in subrows}
            if " ".join(w.text for w in text_labels) not in known:
                break
        for w in axis_labels:
            row_labels.append((parse_number(w.text), w.cy, w))  # type: ignore[arg-type]

        sr = SubRow(cy=line.cy, top=line.top, bottom=line.bottom, label=" ".join(w.text for w in text_labels).strip())
        for w in value_words:
            col = min(range(len(centers)), key=lambda i: abs(centers[i] - w.cx))
            if abs(centers[col] - w.cx) > spacing * 0.6:
                issues.append(Issue(Severity.WARNING, f"Wartość '{w.text}' poza siatką kolumn", page=page.number))
                continue
            sr.values.setdefault(col, []).append(w)
        subrows.append(sr)
        table_bottom = max(table_bottom, line.bottom)

    if not row_labels or not subrows:
        return None

    # przypisanie pod-wierszy do najbliższej etykiety osi wierszy
    for sr in subrows:
        sr.row_index = min(range(len(row_labels)), key=lambda i: abs(row_labels[i][1] - sr.cy))

    height_values = [rl[0] for rl in row_labels]
    if any(b <= a for a, b in zip(height_values, height_values[1:])):
        issues.append(Issue(Severity.BLOCKING, "Oś wierszy nie jest rosnąca – możliwy błąd odczytu tabeli", page=page.number))

    # warianty w kolejności pojawienia się
    variants: dict[str, Variant] = {}
    for sr in subrows:
        label = sr.label or "cena"
        code = slugify(label)
        if code not in variants:
            variants[code] = Variant(
                code=code,
                label=label,
                cells=[[None for _ in col_values] for _ in height_values],
            )
        v = variants[code]
        for col, ws in sr.values.items():
            raw = " ".join(w.text for w in ws)
            bbox = (min(w.x0 for w in ws), min(w.top for w in ws), max(w.x1 for w in ws), max(w.bottom for w in ws))
            src = SourceRef(page.number, tuple(round(b, 1) for b in bbox), page.method)  # type: ignore[arg-type]
            num = parse_number(raw)
            if num is None and ocr and callable(page.reocr):
                again = page.reocr(centers[col] - spacing / 2 + 1, sr.top - 1, centers[col] + spacing / 2 - 1, sr.bottom + 1)
                num = parse_number(again)
                if num is not None:
                    raw = f"{raw} → {again}"
            if v.cells[sr.row_index][col] is not None:  # type: ignore[index]
                issues.append(Issue(Severity.BLOCKING, f"Zdublowana wartość w komórce ({label}, wiersz {height_values[sr.row_index]}, kolumna {col_values[col]})", page=page.number))
            if num is None:
                cell = Cell(None, raw=raw, status=CellStatus.ERROR, source=src, note="Nie rozpoznano liczby")
                issues.append(Issue(Severity.BLOCKING, f"Nie rozpoznano wartości '{raw}' ({label}, {height_values[sr.row_index]} × {col_values[col]})", page=page.number))
            else:
                status = CellStatus.READ
                note = None
                if ocr:
                    status = CellStatus.NEEDS_REVIEW
                    note = "Odczyt OCR"
                    if min(w.conf for w in ws) < 70:
                        note = f"Odczyt OCR o niskiej pewności ({min(w.conf for w in ws):.0f}%)"
                cell = Cell(str(num), raw=raw, status=status, source=src, note=note)
            v.cells[sr.row_index][col] = cell  # type: ignore[index]

    # kreskowanie
    pitch = statistics.median([b.cy - a.cy for a, b in zip(subrows, subrows[1:])]) if len(subrows) > 1 else 13.0
    for shape in page.diagonals:
        if not (col_left - 2 <= shape.cx <= col_right + 2):
            continue
        if shape.width > spacing * 1.4 or shape.height > pitch * 1.6:
            continue
        col = min(range(len(centers)), key=lambda i: abs(centers[i] - shape.cx))
        if abs(centers[col] - shape.cx) > spacing / 2:
            continue
        sr = min(subrows, key=lambda s: abs(s.cy - shape.cy))
        if abs(sr.cy - shape.cy) > pitch / 2:
            continue  # kreskowanie pustego pod-wiersza
        cell = variants[slugify(sr.label or "cena")].cells[sr.row_index][col]  # type: ignore[index]
        if cell is not None:
            cell.hatched = True

    return GridResult(
        width_axis=col_values,
        height_axis=height_values,
        variants=list(variants.values()),
        header_line=header,
        table_top=header.top,
        table_bottom=table_bottom,
        table_right=col_right,
        issues=issues,
    )
