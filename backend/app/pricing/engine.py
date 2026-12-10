"""Silnik kalkulacyjny DAMA.

Zasady:
- wyłącznie arytmetyka Decimal (bez float), zaokrąglenie do grosza ROUND_HALF_UP,
- korzysta tylko z danych przekazanych w PricingProduct (cennik + reguły),
- nigdy nie zwraca ceny jako prawidłowej, gdy brakuje danych lub dane nie są zatwierdzone,
- każdy krok obliczeń jest opisany (pole `steps`) – wycenę można odtworzyć.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from .models import PCell, PricingProduct, PricingRequest

ENGINE_VERSION = "1.0.0"
CENT = Decimal("0.01")

OK = "ok"
WARNING = "ostrzezenie"
REVIEW = "do_weryfikacji"
ERROR = "blad"
_RANK = {OK: 0, WARNING: 1, REVIEW: 2, ERROR: 3}

MAX_DIMENSION_MM = 10_000
MAX_QUANTITY = 10_000


def money(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def fmt_money(x: Optional[Decimal]) -> str:
    if x is None:
        return "—"
    s = f"{money(x):,.2f}".replace(",", " ").replace(".", ",")
    return f"{s} zł"


def fmt_m(x: Decimal) -> str:
    return f"{x.normalize():f}".replace(".", ",")


@dataclass
class Message:
    level: str  # ok | ostrzezenie | do_weryfikacji | blad
    text: str


@dataclass
class SurchargeLine:
    code: str
    name: str
    unit: str
    quantity: str
    unit_amount: str
    total: str
    discountable: bool


@dataclass
class LineResult:
    status: str
    messages: list[Message] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    product_id: Optional[int] = None
    product_name: str = ""
    variant_label: str = ""
    color: str = ""
    width_mm: int = 0
    height_mm: int = 0
    quantity: int = 1
    options: dict[str, str] = field(default_factory=dict)
    matched_width_m: Optional[str] = None
    matched_height_m: Optional[str] = None
    hatched: bool = False
    base_price: Optional[str] = None
    color_surcharge: Optional[str] = None
    surcharges: list[SurchargeLine] = field(default_factory=list)
    discount_pct: str = "0"
    discount_amount: Optional[str] = None  # na sztukę
    unit_price: Optional[str] = None  # brutto po rabacie
    line_total: Optional[str] = None
    source: dict[str, Any] = field(default_factory=dict)
    engine_version: str = ENGINE_VERSION

    def add(self, level: str, text: str) -> None:
        self.messages.append(Message(level, text))
        if _RANK[level] > _RANK[self.status]:
            self.status = level

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class _Abort(Exception):
    pass


def _locate(axis: list[Decimal], value_m: Decimal, round_up: bool, label: str, res: LineResult) -> int:
    if value_m > axis[-1]:
        res.add(ERROR, f"{label} {fmt_m(value_m)} m przekracza maksymalny wymiar w cenniku ({fmt_m(axis[-1])} m).")
        raise _Abort
    if value_m < axis[0]:
        res.add(REVIEW, f"{label} {fmt_m(value_m)} m jest mniejsza niż najmniejszy wymiar w cenniku ({fmt_m(axis[0])} m). "
                        f"Cennik nie określa zasad dla takich wymiarów – przyjęto pozycję {fmt_m(axis[0])} m. Wymaga potwierdzenia.")
        return 0
    for i, a in enumerate(axis):
        if value_m == a:
            return i
        if value_m < a:
            if not round_up:
                res.add(ERROR, f"{label} {fmt_m(value_m)} m nie występuje w cenniku, a cennik tego produktu nie określa zasady wyceny wymiarów pośrednich.")
                raise _Abort
            return i
    raise _Abort  # pragma: no cover


def price_line(product: PricingProduct, req: PricingRequest) -> LineResult:
    res = LineResult(status=OK, product_id=product.id, product_name=product.name, color=req.color,
                     width_mm=req.width_mm, height_mm=req.height_mm, quantity=req.quantity,
                     options=dict(req.options), discount_pct=str(req.discount_pct))
    res.source = {
        "price_list_id": product.price_list_id,
        "price_list_name": product.price_list_name,
        "price_list_version": product.price_list_version,
        "price_list_status": product.price_list_status,
        "price_list_hash": product.price_list_hash,
        "page": product.page,
    }
    try:
        _compute(product, req, res)
    except _Abort:
        res.base_price = res.unit_price = res.line_total = None
    if res.status == ERROR:
        res.unit_price = res.line_total = None
    return res


def _compute(p: PricingProduct, req: PricingRequest, res: LineResult) -> None:
    # ----------------------------------------------------------- cennik
    if p.price_list_status == "nieaktywny":
        res.add(ERROR, "Cennik jest nieaktywny – nie może być użyty do wyceny.")
        raise _Abort
    if p.price_list_status != "zatwierdzony":
        res.add(REVIEW, "Cennik nie został zatwierdzony – wycena ma charakter roboczy.")

    # ----------------------------------------------------------- dane wejściowe
    if not isinstance(req.width_mm, int) or not isinstance(req.height_mm, int):
        res.add(ERROR, "Wymiary muszą być liczbami całkowitymi w milimetrach.")
        raise _Abort
    if req.width_mm <= 0 or req.height_mm <= 0:
        res.add(ERROR, "Szerokość i wysokość muszą być większe od zera.")
        raise _Abort
    if req.width_mm > MAX_DIMENSION_MM or req.height_mm > MAX_DIMENSION_MM:
        res.add(ERROR, f"Wymiar przekracza {MAX_DIMENSION_MM} mm – sprawdź jednostki (wymiary podajemy w mm).")
        raise _Abort
    if not isinstance(req.quantity, int) or not (1 <= req.quantity <= MAX_QUANTITY):
        res.add(ERROR, "Ilość sztuk musi być liczbą całkowitą od 1.")
        raise _Abort
    if req.discount_pct < 0 or req.discount_pct > 100:
        res.add(ERROR, "Rabat musi mieścić się w zakresie 0–100%.")
        raise _Abort

    variant = p.variant_for_color(req.color) if req.color else None
    if variant is None:
        res.add(ERROR, f"Kolor „{req.color or '—'}” nie jest dostępny dla produktu {p.name}.")
        raise _Abort
    res.variant_label = variant.label

    # ----------------------------------------------------------- opcje
    for code, opt in p.options.items():
        chosen = req.options.get(code)
        if not chosen:
            default = next((c for c in opt.choices if c.is_default), None)
            if opt.required and default is None:
                res.add(ERROR, f"Wybierz: {opt.label.lower()}.")
                raise _Abort
            if default:
                res.options[code] = default.code
                chosen = default.code
        if chosen:
            choice = next((c for c in opt.choices if c.code == chosen), None)
            if choice is None:
                res.add(ERROR, f"Nieznana wartość opcji „{opt.label}”.")
                raise _Abort
            if choice.blocked_reason:
                res.add(ERROR, f"{choice.label}: {choice.blocked_reason}")
                raise _Abort
    unknown = set(req.options) - set(p.options)
    if unknown:
        res.add(ERROR, f"Opcje niedostępne dla produktu: {', '.join(sorted(unknown))}.")
        raise _Abort

    # ----------------------------------------------------------- pozycja w tabeli
    round_up = "zaokraglenie_w_gore" in p.rules
    w_m = Decimal(req.width_mm) / Decimal(1000)
    h_m = Decimal(req.height_mm) / Decimal(1000)
    ci = _locate(p.width_axis, w_m, round_up, "Szerokość", res)
    ri = _locate(p.height_axis, h_m, round_up, "Wysokość", res)
    res.matched_width_m = str(p.width_axis[ci])
    res.matched_height_m = str(p.height_axis[ri])
    rule_txt = " (zasada cennika: przy wymiarach pośrednich cena wymiaru większego)" if (w_m != p.width_axis[ci] or h_m != p.height_axis[ri]) and round_up else ""
    res.steps.append(f"Wymiar {req.width_mm} × {req.height_mm} mm → pozycja cennika {fmt_m(p.width_axis[ci])} × {fmt_m(p.height_axis[ri])} m{rule_txt}.")

    cell: Optional[PCell] = variant.cells[ri][ci]
    if cell is None or cell.amount is None:
        state = "błąd odczytu" if cell is not None else "brak ceny"
        res.add(ERROR, f"Cennik nie zawiera ceny dla wymiaru {fmt_m(p.width_axis[ci])} × {fmt_m(p.height_axis[ri])} m (wariant „{variant.label}”: {state}). Wymiar niedostępny.")
        raise _Abort
    if cell.status == "blad_odczytu":
        res.add(ERROR, "Komórka cennika ma status „błąd odczytu” – popraw dane w module cenników.")
        raise _Abort
    if cell.status == "wymaga_weryfikacji":
        res.add(REVIEW, "Cena w tej komórce cennika wymaga weryfikacji (oznaczona podczas importu).")
    if cell.hatched:
        res.hatched = True
        txt = p.rules["wymiary_zakreskowane"].text if "wymiary_zakreskowane" in p.rules else "Wymiar zakreskowany w cenniku."
        res.add(WARNING, f"Wymiar zakreskowany w cenniku: {txt}")
    if "ostrzezenie_od_wymiaru" in p.rules:
        prog = int(p.rules["ostrzezenie_od_wymiaru"].params.get("prog_mm", 0) or 0)
        if prog and (req.width_mm >= prog or req.height_mm >= prog):
            res.add(WARNING, p.rules["ostrzezenie_od_wymiaru"].text)

    base = money(cell.amount)
    res.base_price = str(base)
    res.steps.append(f"Cena z tabeli „{variant.label}” (str. {cell.page or p.page}): {fmt_money(base)}.")

    # ----------------------------------------------------------- dopłata procentowa za kolor
    color_add = Decimal("0")
    for s in p.surcharges.values():
        if s.kind == "kolor_procent" and s.applies_to_color and s.applies_to_color.lower() == req.color.lower():
            if s.amount is None:
                res.add(ERROR, f"Brak wartości dopłaty „{s.name}”.")
                raise _Abort
            color_add = money(base * s.amount / Decimal(100))
            res.color_surcharge = str(color_add)
            res.steps.append(f"Dopłata za kolor {s.applies_to_color.lower()} +{fmt_m(s.amount)}% od {fmt_money(base)}: {fmt_money(color_add)}.")
            if s.status != "zatwierdzono":
                res.add(REVIEW, f"Dopłata „{s.name}” nie jest zatwierdzona.")

    # ----------------------------------------------------------- dopłaty
    sur_total_disc = Decimal("0")
    sur_total_nodisc = Decimal("0")
    seen: set[str] = set()
    for sreq in req.surcharges:
        if sreq.code in seen:
            res.add(ERROR, "Ta sama dopłata została dodana wielokrotnie.")
            raise _Abort
        seen.add(sreq.code)
        s = p.surcharges.get(sreq.code)
        if s is None:
            res.add(ERROR, f"Dopłata „{sreq.code}” nie istnieje w cenniku tego produktu.")
            raise _Abort
        if s.kind != "doplata":
            res.add(ERROR, f"„{s.name}” nie jest wyceniana automatycznie ({s.source_text}).")
            raise _Abort
        if s.amount is None:
            res.add(ERROR, f"Dopłata „{s.name}” nie ma kwoty w cenniku – wymaga uzupełnienia.")
            raise _Abort
        if sreq.quantity <= 0:
            res.add(ERROR, f"Ilość dla dopłaty „{s.name}” musi być większa od zera.")
            raise _Abort
        if s.unit in ("szt", "kpl") and sreq.quantity != sreq.quantity.to_integral_value():
            res.add(ERROR, f"Dopłata „{s.name}” liczona jest w {s.unit} – podaj liczbę całkowitą.")
            raise _Abort
        if s.status != "zatwierdzono":
            res.add(REVIEW, f"Dopłata „{s.name}” nie jest zatwierdzona.")
        total = money(s.amount * sreq.quantity)
        disc = bool(s.discountable)
        if disc:
            sur_total_disc += total
        else:
            sur_total_nodisc += total
        res.surcharges.append(SurchargeLine(s.code, s.name, s.unit, str(sreq.quantity), str(money(s.amount)), str(total), disc))
        unit_txt = "m" if s.unit == "mb" else s.unit
        res.steps.append(f"Dopłata „{s.name}”: {fmt_m(sreq.quantity)} {unit_txt} × {fmt_money(s.amount)} = {fmt_money(total)}"
                         f"{'' if disc else ' (bez rabatu)'}.")

    # ----------------------------------------------------------- rabat i sumy
    discount_base = base + color_add + sur_total_disc
    discount = money(discount_base * req.discount_pct / Decimal(100)) if req.discount_pct else Decimal("0")
    if req.discount_pct:
        res.steps.append(f"Rabat {fmt_m(req.discount_pct)}% od {fmt_money(discount_base)}: −{fmt_money(discount)}.")
        if any(s.discountable is None for s in (p.surcharges.get(x.code) for x in req.surcharges) if s):
            res.add(WARNING, "Cennik nie określa, czy rabat obejmuje dopłaty – rabat naliczono tylko od ceny produktu.")
    unit = money(discount_base - discount + sur_total_nodisc)
    res.discount_amount = str(discount)
    res.unit_price = str(unit)
    res.line_total = str(money(unit * req.quantity))
    res.steps.append(f"Cena jednostkowa brutto: {fmt_money(unit)} × {req.quantity} szt. = {fmt_money(Decimal(res.line_total))}.")
    if "cena_brutto" in p.rules:
        res.steps.append(f"Ceny zawierają VAT {p.rules['cena_brutto'].params.get('vat', '')}% (wg cennika).")


@dataclass
class OrderTotals:
    status: str
    total: Optional[str]
    net: Optional[str]
    vat: Optional[str]
    vat_rate: Optional[str]
    items: int
    pieces: int
    messages: list[str]


def order_totals(lines: list[LineResult], vat_rate: Optional[Decimal] = Decimal("23")) -> OrderTotals:
    """Suma zamówienia. Jeśli którakolwiek pozycja ma błąd – suma nie jest wyliczana."""
    status = OK
    msgs: list[str] = []
    for i, ln in enumerate(lines, start=1):
        if _RANK[ln.status] > _RANK[status]:
            status = ln.status
        if ln.status == ERROR:
            msgs.append(f"Pozycja {i}: błąd wyceny – suma zamówienia niedostępna.")
    pieces = sum(ln.quantity for ln in lines)
    if status == ERROR or not lines:
        return OrderTotals(status if lines else OK, None, None, None, str(vat_rate) if vat_rate else None, len(lines), pieces, msgs)
    total = money(sum((Decimal(ln.line_total) for ln in lines), Decimal("0")))  # type: ignore[arg-type]
    net = vat = None
    if vat_rate is not None:
        net_d = money(total / (Decimal(1) + vat_rate / Decimal(100)))
        net, vat = str(net_d), str(money(total - net_d))
    if status == REVIEW:
        msgs.append("Zamówienie zawiera pozycje wymagające weryfikacji – kwota nie jest ostateczna.")
    return OrderTotals(status, str(total), net, vat, str(vat_rate) if vat_rate else None, len(lines), pieces, msgs)
