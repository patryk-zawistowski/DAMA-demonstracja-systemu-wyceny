"""Walidacja logiczna odczytanych tabel.

Wykrywamy sytuacje podejrzane, których nie da się rozstrzygnąć automatycznie:
- spadek ceny przy rosnącym wymiarze (w wierszu lub kolumnie),
- luki w środku tabeli,
- komórki nieodczytane.
Komórki podejrzane dostają status `wymaga_weryfikacji` i nie mogą trafić do wyceny bez decyzji użytkownika.
"""
from __future__ import annotations

from decimal import Decimal

from .schema import CellStatus, Issue, Product, Severity


def _fmt(v: str) -> str:
    return v.replace(".", ",")


def validate_product(product: Product) -> list[Issue]:
    issues: list[Issue] = []
    W, H = product.width_axis, product.height_axis
    for v in product.variants:
        rows = len(v.cells)
        cols = len(v.cells[0]) if rows else 0
        # monotoniczność w wierszach (rosnąca szerokość)
        for r in range(rows):
            prev = None
            for c in range(cols):
                cell = v.cells[r][c]
                if cell is None or cell.value is None:
                    continue
                if prev is not None and Decimal(cell.value) < Decimal(prev[1].value):
                    for x in (prev[1], cell):
                        x.status = CellStatus.NEEDS_REVIEW
                        x.note = "Cena maleje przy rosnącym wymiarze – sprawdź z dokumentem"
                    issues.append(Issue(
                        Severity.WARNING,
                        f"'{v.label}', wys. {_fmt(H[r])} m: cena spada z {prev[1].value} zł (szer. {_fmt(W[prev[0]])}) "
                        f"do {cell.value} zł (szer. {_fmt(W[c])}). Możliwy błąd w cenniku.",
                        product.code, product.page, f"variant={v.code};row={r};col={c}",
                    ))
                prev = (c, cell)
        # monotoniczność w kolumnach (rosnąca wysokość)
        for c in range(cols):
            prev = None
            for r in range(rows):
                cell = v.cells[r][c]
                if cell is None or cell.value is None:
                    continue
                if prev is not None and Decimal(cell.value) < Decimal(prev[1].value):
                    for x in (prev[1], cell):
                        x.status = CellStatus.NEEDS_REVIEW
                        x.note = "Cena maleje przy rosnącym wymiarze – sprawdź z dokumentem"
                    issues.append(Issue(
                        Severity.WARNING,
                        f"'{v.label}', szer. {_fmt(W[c])} m: cena spada z {prev[1].value} zł (wys. {_fmt(H[prev[0]])}) "
                        f"do {cell.value} zł (wys. {_fmt(H[r])}). Możliwy błąd w cenniku.",
                        product.code, product.page, f"variant={v.code};row={r};col={c}",
                    ))
                prev = (r, cell)
        # luki i braki
        for r in range(rows):
            present = [c for c in range(cols) if v.cells[r][c] is not None]
            if not present:
                issues.append(Issue(Severity.INFO, f"'{v.label}': brak cen dla wysokości {_fmt(H[r])} m.", product.code, product.page, f"variant={v.code};row={r}"))
                continue
            first, last = present[0], present[-1]
            gaps = [c for c in range(first, last) if v.cells[r][c] is None]
            if gaps:
                issues.append(Issue(Severity.WARNING, f"'{v.label}', wys. {_fmt(H[r])} m: luka w tabeli (szer. {', '.join(_fmt(W[g]) for g in gaps)} m).", product.code, product.page, f"variant={v.code};row={r}"))
            if first > 0:
                issues.append(Issue(
                    Severity.INFO,
                    f"'{v.label}', wys. {_fmt(H[r])} m: brak cen dla szerokości {_fmt(W[0]) if first == 1 else _fmt(W[0]) + '–' + _fmt(W[first - 1])} m (wymiar niedostępny w cenniku).",
                    product.code, product.page, f"variant={v.code};row={r}",
                ))
    return issues
