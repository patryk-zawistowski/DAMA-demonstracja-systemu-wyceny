"""Testy silnika wyceny – poprawność obliczeń, walidacja, dopłaty, rabaty, sumowanie."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from app.pricing.engine import ERROR, OK, REVIEW, WARNING, money, order_totals, price_line
from app.pricing.models import PCell, PChoice, POption, PricingProduct, PricingRequest, PRule, PSurcharge, PVariant, SurchargeRequest

A = "zatwierdzono"


def cell(v, status=A, hatched=False):
    return PCell(D(v) if v is not None else None, status, hatched, 1)


def make_product(**kw) -> PricingProduct:
    W = [D("0.4"), D("0.6"), D("0.8")]
    H = [D("1.0"), D("1.2")]
    std = PVariant("standard", "standard", ["Biały", "Antracyt"], [
        [None, cell("100"), cell("110")],
        [cell("105"), cell("115"), cell("125", hatched=True)],
    ])
    wood = PVariant("drewno", "drewno", ["Złoty dąb"], [
        [None, cell("130"), cell("140")],
        [cell("135"), cell("145", status="wymaga_weryfikacji"), cell("155")],
    ])
    base = dict(
        id=1, code="test", name="Moskitiera testowa", page=1, width_axis=W, height_axis=H, variants=[std, wood],
        surcharges={
            "haczyki": PSurcharge("haczyki", "Przykręcenie haczyków", D("10"), "kpl", "doplata", None, None, A),
            "poprzeczka": PSurcharge("poprzeczka", "Poprzeczka", D("64.00"), "mb", "doplata", True, None, A),
            "naprawa": PSurcharge("naprawa", "Naprawa", D("40"), "szt", "usluga", False, None, A, "Od 40 zł"),
            "brak": PSurcharge("brak", "Bez kwoty", None, "szt", "doplata", None, None, A),
            "kolor_antracyt": PSurcharge("kolor_antracyt", "Antracyt +20%", D("20"), "procent", "kolor_procent", True, "Antracyt", A),
        },
        options={"prowadnica": POption("prowadnica", "Typ prowadnicy", True, [
            PChoice("f", "F (standard)", True), PChoice("z", "Z", False, None, "Brak ceny w cenniku"),
        ])},
        rules={"zaokraglenie_w_gore": PRule("zaokraglenie_w_gore", "Przy wymiarach pośrednich cena wymiaru większego"),
               "ostrzezenie_od_wymiaru": PRule("ostrzezenie_od_wymiaru", "Od 140 cm słabsze naciągnięcie", {"prog_mm": 1400}),
               "wymiary_zakreskowane": PRule("wymiary_zakreskowane", "Na życzenie klienta")},
        price_list_id=7, price_list_name="Cennik", price_list_version=3, price_list_status="zatwierdzony",
    )
    base.update(kw)
    return PricingProduct(**base)


def req(**kw) -> PricingRequest:
    base = dict(product_id=1, color="Biały", width_mm=600, height_mm=1000, quantity=1)
    base.update(kw)
    return PricingRequest(**base)


# ------------------------------------------------------------------ wyszukiwanie w tabeli

def test_exact_dimension():
    r = price_line(make_product(), req())
    assert r.status == OK
    assert r.base_price == "100.00" and r.unit_price == "100.00" and r.line_total == "100.00"
    assert (r.matched_width_m, r.matched_height_m) == ("0.6", "1.0")


def test_intermediate_dimension_rounds_up_to_larger():
    r = price_line(make_product(), req(width_mm=601, height_mm=1001))
    assert r.matched_width_m == "0.8" and r.matched_height_m == "1.2"
    assert r.base_price == "125.00"


def test_boundaries_on_axis_value_are_not_rounded():
    r = price_line(make_product(), req(width_mm=800, height_mm=1200))
    assert r.base_price == "125.00"
    r = price_line(make_product(), req(width_mm=401, height_mm=1000))
    assert r.matched_width_m == "0.6"


def test_axes_are_not_confused():
    # szerokość 400 istnieje tylko w wierszu 1,2 – wiersz 1,0 ma pustą komórkę
    r = price_line(make_product(), req(width_mm=400, height_mm=1200))
    assert r.base_price == "105.00"


def test_empty_cell_is_error_not_price():
    r = price_line(make_product(), req(width_mm=400, height_mm=1000))
    assert r.status == ERROR
    assert r.unit_price is None and r.line_total is None
    assert "nie zawiera ceny" in r.messages[0].text


def test_dimension_above_range_is_error():
    r = price_line(make_product(), req(width_mm=801))
    assert r.status == ERROR and r.line_total is None


def test_dimension_below_range_requires_review():
    r = price_line(make_product(), req(width_mm=300, height_mm=1200))
    assert r.status == REVIEW
    assert r.matched_width_m == "0.4"
    assert any("mniejsza niż najmniejszy" in m.text for m in r.messages)


def test_no_rounding_rule_blocks_intermediate_dims():
    p = make_product(rules={})
    assert price_line(p, req(width_mm=600)).status == OK
    r = price_line(p, req(width_mm=650))
    assert r.status == ERROR and "nie określa zasady" in r.messages[0].text


@pytest.mark.parametrize("w,h,msg", [(0, 1000, "większe od zera"), (-5, 1000, "większe od zera"), (600, 20000, "przekracza")])
def test_invalid_dimensions(w, h, msg):
    r = price_line(make_product(), req(width_mm=w, height_mm=h))
    assert r.status == ERROR and msg in r.messages[0].text


def test_non_integer_dimension_rejected():
    r = price_line(make_product(), req(width_mm=600.5))  # type: ignore[arg-type]
    assert r.status == ERROR


def test_quantity_validation():
    assert price_line(make_product(), req(quantity=0)).status == ERROR
    assert price_line(make_product(), req(quantity=3)).line_total == "300.00"


# ------------------------------------------------------------------ statusy danych

def test_unverified_cell_is_marked_for_review():
    r = price_line(make_product(), req(color="Złoty dąb", width_mm=600, height_mm=1200))
    assert r.status == REVIEW and r.unit_price == "145.00"


def test_error_cell_status_blocks():
    p = make_product()
    p.variants[0].cells[0][1] = cell("100", status="blad_odczytu")
    assert price_line(p, req()).status == ERROR


def test_draft_price_list_is_review_and_inactive_is_error():
    assert price_line(make_product(price_list_status="robocza"), req()).status == REVIEW
    assert price_line(make_product(price_list_status="nieaktywny"), req()).status == ERROR


def test_hatched_cell_gives_warning():
    r = price_line(make_product(), req(width_mm=800, height_mm=1200))
    assert r.status == WARNING and r.hatched


def test_size_threshold_warning():
    p = make_product(height_axis=[D("1.0"), D("1.4")])
    r = price_line(p, req(height_mm=1400))
    assert any("140 cm" in m.text for m in r.messages)


def test_unknown_color():
    r = price_line(make_product(), req(color="Różowy"))
    assert r.status == ERROR and "Kolor" in r.messages[0].text


def test_color_selects_variant_table():
    r = price_line(make_product(), req(color="Złoty dąb", width_mm=800, height_mm=1000))
    assert r.variant_label == "drewno" and r.base_price == "140.00"


# ------------------------------------------------------------------ dopłaty i rabaty

def test_percent_color_surcharge():
    r = price_line(make_product(), req(color="Antracyt", width_mm=800, height_mm=1000))
    assert r.base_price == "110.00" and r.color_surcharge == "22.00" and r.unit_price == "132.00"


def test_unit_and_meter_surcharges():
    r = price_line(make_product(), req(surcharges=[SurchargeRequest("haczyki", D("1")), SurchargeRequest("poprzeczka", D("0.75"))], quantity=2))
    # 100 + 10 + 64*0.75=48
    assert r.unit_price == "158.00" and r.line_total == "316.00"


def test_meter_surcharge_rounding_half_up():
    r = price_line(make_product(), req(surcharges=[SurchargeRequest("poprzeczka", D("0.333"))]))
    # 64 * 0.333 = 21.312 -> 21.31
    assert r.surcharges[0].total == "21.31"


def test_service_cannot_be_priced_automatically():
    r = price_line(make_product(), req(surcharges=[SurchargeRequest("naprawa", D("1"))]))
    assert r.status == ERROR


def test_surcharge_without_amount_is_error():
    r = price_line(make_product(), req(surcharges=[SurchargeRequest("brak", D("1"))]))
    assert r.status == ERROR and r.unit_price is None


def test_fractional_piece_surcharge_rejected():
    r = price_line(make_product(), req(surcharges=[SurchargeRequest("haczyki", D("1.5"))]))
    assert r.status == ERROR


def test_duplicate_surcharge_rejected():
    r = price_line(make_product(), req(surcharges=[SurchargeRequest("haczyki", D("1")), SurchargeRequest("haczyki", D("1"))]))
    assert r.status == ERROR


def test_discount_applies_to_product_and_discountable_surcharges_only():
    r = price_line(make_product(), req(color="Antracyt", width_mm=800, height_mm=1000, discount_pct=D("10"),
                                       surcharges=[SurchargeRequest("haczyki", D("1")), SurchargeRequest("poprzeczka", D("1"))]))
    # podstawa rabatu: 110 + 22 + 64 (poprzeczka discountable) = 196 -> rabat 19.60; haczyki (nieokreślone) bez rabatu
    assert r.discount_amount == "19.60"
    assert r.unit_price == str(money(D("196") - D("19.60") + D("10")))
    assert any("nie określa, czy rabat" in m.text for m in r.messages)


def test_discount_range():
    assert price_line(make_product(), req(discount_pct=D("101"))).status == ERROR
    assert price_line(make_product(), req(discount_pct=D("-1"))).status == ERROR


def test_discount_rounding():
    r = price_line(make_product(), req(discount_pct=D("12.5"), quantity=3))
    # 100 * 12.5% = 12.50 -> 87.50 * 3
    assert r.unit_price == "87.50" and r.line_total == "262.50"


# ------------------------------------------------------------------ opcje

def test_default_option_applied_and_blocked_choice_rejected():
    r = price_line(make_product(), req())
    assert r.options["prowadnica"] == "f"
    r = price_line(make_product(), req(options={"prowadnica": "z"}))
    assert r.status == ERROR and "Brak ceny" in r.messages[0].text


def test_unknown_option_rejected():
    assert price_line(make_product(), req(options={"xyz": "1"})).status == ERROR


# ------------------------------------------------------------------ odtwarzalność i sumy

def test_result_contains_source_and_steps():
    r = price_line(make_product(), req(width_mm=601))
    assert r.source["price_list_id"] == 7 and r.source["price_list_version"] == 3
    assert any("cena wymiaru większego" in s for s in r.steps)
    assert r.engine_version


def test_order_totals_sum_and_vat():
    p = make_product()
    lines = [price_line(p, req(quantity=2)), price_line(p, req(color="Antracyt", width_mm=800, height_mm=1000))]
    t = order_totals(lines)
    assert t.total == "332.00"  # 200 + 132
    assert t.net == "269.92" and t.vat == "62.08"
    assert D(t.net) + D(t.vat) == D(t.total)
    assert t.pieces == 3


def test_order_totals_not_shown_when_any_line_has_error():
    p = make_product()
    t = order_totals([price_line(p, req()), price_line(p, req(width_mm=5000))])
    assert t.status == ERROR and t.total is None


def test_order_totals_review_status_propagates():
    p = make_product()
    t = order_totals([price_line(p, req()), price_line(p, req(color="Złoty dąb", width_mm=600, height_mm=1200))])
    assert t.status == REVIEW and t.total == "245.00"


def test_no_float_artifacts_in_large_sum():
    p = make_product(variants=[PVariant("v", "v", ["Biały"], [[cell("0.10")] * 3, [cell("0.20")] * 3])])
    lines = [price_line(p, req(width_mm=400, height_mm=1000)) for _ in range(30)]
    assert order_totals(lines).total == "3.00"
