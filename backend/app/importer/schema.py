"""Struktury danych wyniku importu PDF.

Wynik importu jest *surowym, ale ustrukturyzowanym* odwzorowaniem dokumentu.
Każda wartość niesie informację o źródle (strona, położenie) i status walidacji.
Dopiero zatwierdzenie cennika przez użytkownika czyni dane wiążącymi dla wyceny.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional


class CellStatus:
    READ = "odczytano"
    NEEDS_REVIEW = "wymaga_weryfikacji"
    APPROVED = "zatwierdzono"
    ERROR = "blad_odczytu"

    ALL = (READ, NEEDS_REVIEW, APPROVED, ERROR)


class Severity:
    INFO = "info"
    WARNING = "ostrzezenie"
    BLOCKING = "blokujace"


@dataclass
class SourceRef:
    page: int
    bbox: Optional[tuple[float, float, float, float]] = None  # x0, top, x1, bottom (pt)
    method: str = "text"  # "text" | "ocr" | "manual"


@dataclass
class Cell:
    value: Optional[str]  # kwota jako string dziesiętny (np. "72"), None = brak ceny
    hatched: bool = False  # wymiar "zakreskowany" w cenniku
    status: str = CellStatus.READ
    raw: Optional[str] = None
    source: Optional[SourceRef] = None
    note: Optional[str] = None


@dataclass
class Variant:
    """Wiersz-wariant tabeli, np. 'standard' / 'drewno' / 'drzwi struktura'."""
    code: str
    label: str
    colors: list[str] = field(default_factory=list)
    cells: list[list[Optional[Cell]]] = field(default_factory=list)  # [wiersz][kolumna]


@dataclass
class Choice:
    code: str
    label: str
    is_default: bool = False
    surcharge_code: Optional[str] = None
    blocked_reason: Optional[str] = None  # np. brak ceny w cenniku


@dataclass
class Option:
    code: str
    label: str
    choices: list[Choice] = field(default_factory=list)
    required: bool = False
    source: Optional[SourceRef] = None


@dataclass
class Surcharge:
    code: str
    name: str
    amount: Optional[str]  # string dziesiętny lub None (brak kwoty w PDF)
    unit: str  # "szt" | "kpl" | "mb" | "procent"
    kind: str = "doplata"  # "doplata" | "usluga" (informacyjna, niewyceniana automatycznie) | "kolor_procent"
    discountable: Optional[bool] = None  # None = PDF nie określa
    applies_to_color: Optional[str] = None
    amount_is_minimum: bool = False  # "Od 40 zł"
    status: str = CellStatus.READ
    source_text: str = ""
    source: Optional[SourceRef] = None


@dataclass
class Rule:
    code: str
    text: str
    params: dict[str, Any] = field(default_factory=dict)
    source: Optional[SourceRef] = None


@dataclass
class Issue:
    severity: str
    message: str
    product_code: Optional[str] = None
    page: Optional[int] = None
    ref: Optional[str] = None  # np. "variant=drzwi;row=0;col=2"


@dataclass
class Product:
    code: str
    name: str
    family: str
    model_label: str
    page: int
    unit: str = "m"
    width_axis: list[str] = field(default_factory=list)   # wartości osi w metrach (string dziesiętny)
    height_axis: list[str] = field(default_factory=list)
    axis_orientation: str = "kolumny=szerokosc;wiersze=wysokosc"
    variants: list[Variant] = field(default_factory=list)
    options: list[Option] = field(default_factory=list)
    surcharges: list[Surcharge] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    captions: list[str] = field(default_factory=list)
    info_lines: list[str] = field(default_factory=list)


@dataclass
class PageReport:
    page: int
    method: str  # "text" | "ocr" | "pusta"
    product_code: Optional[str] = None
    words: int = 0
    message: str = ""


@dataclass
class ImportResult:
    file_name: str
    file_hash: str
    page_count: int
    products: list[Product] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    pages: list[PageReport] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
