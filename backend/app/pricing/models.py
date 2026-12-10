"""Model danych silnika wyceny – niezależny od bazy danych i interfejsu."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional


@dataclass(frozen=True)
class PCell:
    amount: Optional[Decimal]
    status: str  # odczytano | wymaga_weryfikacji | zatwierdzono | blad_odczytu
    hatched: bool = False
    page: Optional[int] = None


@dataclass
class PVariant:
    code: str
    label: str
    colors: list[str]
    cells: list[list[Optional[PCell]]]


@dataclass
class PSurcharge:
    code: str
    name: str
    amount: Optional[Decimal]
    unit: str  # szt | kpl | mb | procent
    kind: str  # doplata | usluga | kolor_procent
    discountable: Optional[bool] = None
    applies_to_color: Optional[str] = None
    status: str = "odczytano"
    source_text: str = ""


@dataclass
class PChoice:
    code: str
    label: str
    is_default: bool = False
    surcharge_code: Optional[str] = None
    blocked_reason: Optional[str] = None


@dataclass
class POption:
    code: str
    label: str
    required: bool
    choices: list[PChoice]


@dataclass
class PRule:
    code: str
    text: str
    params: dict = field(default_factory=dict)


@dataclass
class PricingProduct:
    id: int
    code: str
    name: str
    page: int
    width_axis: list[Decimal]   # metry
    height_axis: list[Decimal]  # metry
    variants: list[PVariant]
    surcharges: dict[str, PSurcharge]
    options: dict[str, POption]
    rules: dict[str, PRule]
    price_list_id: int
    price_list_name: str
    price_list_version: int
    price_list_status: str  # robocza | zatwierdzony | nieaktywny
    price_list_hash: str = ""

    def variant_for_color(self, color: str) -> Optional[PVariant]:
        for v in self.variants:
            if any(c.lower() == color.lower() for c in v.colors):
                return v
        return None


@dataclass
class SurchargeRequest:
    code: str
    quantity: Decimal  # szt/kpl: liczba; mb: metry


@dataclass
class PricingRequest:
    product_id: int
    color: str
    width_mm: int
    height_mm: int
    quantity: int = 1
    options: dict[str, str] = field(default_factory=dict)
    surcharges: list[SurchargeRequest] = field(default_factory=list)
    discount_pct: Decimal = Decimal("0")
