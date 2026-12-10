"""Testy modułu importu PDF: rzeczywisty cennik DAMA + syntetyczne dokumenty (tekst i skan)."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.importer.grid_parser import parse_number
from app.importer.pdf_importer import import_pdf
from app.importer.schema import CellStatus, Severity


def prod(result, code):
    return next(p for p in result.products if p.code == code)


def value(p, variant, w, h):
    v = next(v for v in p.variants if v.code == variant)
    c = v.cells[p.height_axis.index(h)][p.width_axis.index(w)]
    return c


# ------------------------------------------------------------------ liczby

@pytest.mark.parametrize("txt,exp", [("0,4", "0.4"), ("1", "1"), ("1 302", "1302"), ("98,40", "98.40"), ("2.022", "2022")])
def test_parse_number(txt, exp):
    assert str(parse_number(txt)) == exp


@pytest.mark.parametrize("txt", ["drzwi", "1,2,3", "", "12a"])
def test_parse_number_rejects(txt):
    assert parse_number(txt) is None


# ------------------------------------------------------------------ rzeczywisty cennik DAMA 2026

def test_all_products_detected(sample_import):
    codes = [p.code for p in sample_import.products]
    assert len(codes) == 9
    assert sample_import.page_count == 9
    assert {"moskitiery_ramkowe", "moskitiery_ramkowe_siatka_alu", "moskitiery_ramkowe_siatka_pylek",
            "moskitiera_plisowana_pionowa_dachowa", "drzwi_moskitierowe", "drzwi_moskitierowe_suwanka_solid",
            "drzwi_moskitierowe_suwanka_slim", "velia_pionowa", "velia_pozioma"} == set(codes)


def test_total_cell_count(sample_import):
    total = sum(1 for p in sample_import.products for v in p.variants for r in v.cells for c in r if c)
    assert total == 1420


def test_frame_axes_and_values(sample_import):
    p = prod(sample_import, "moskitiery_ramkowe")
    assert p.width_axis == ["0.4", "0.5", "0.6", "0.7", "0.8", "0.9", "1", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6"]
    assert p.height_axis == ["0.4", "0.6", "0.8", "1", "1.2", "1.4", "1.6", "1.8", "2", "2.2"]
    assert value(p, "standard", "0.8", "1").value == "108"
    assert value(p, "drewno", "1.6", "2.2").value == "289"


def test_missing_cells_mapped_by_position_not_order(sample_import):
    """Wiersz 0,4 ma 9 wartości zaczynających się od kolumny 0,8 – nie od 0,4."""
    p = prod(sample_import, "moskitiery_ramkowe")
    assert value(p, "standard", "0.4", "0.4") is None
    assert value(p, "standard", "0.7", "0.4") is None
    assert value(p, "standard", "0.8", "0.4").value == "72"
    assert value(p, "standard", "1.6", "0.4").value == "120"


def test_hatching_detected(sample_import):
    p = prod(sample_import, "moskitiery_ramkowe")
    assert value(p, "standard", "1.3", "0.4").hatched
    assert not value(p, "standard", "1.2", "0.4").hatched
    assert value(p, "standard", "0.4", "1.8").hatched  # cały wiersz 1,8 zakreskowany
    slim = prod(sample_import, "drzwi_moskitierowe_suwanka_slim")
    assert not any(c.hatched for v in slim.variants for r in v.cells for c in r if c)
    vp = prod(sample_import, "velia_pionowa")
    assert value(vp, "biala_braz", "1.6", "2").hatched and not value(vp, "biala_braz", "1.4", "2").hatched


def test_colors_assigned_to_variants(sample_import):
    p = prod(sample_import, "moskitiery_ramkowe")
    std = next(v for v in p.variants if v.code == "standard")
    wood = next(v for v in p.variants if v.code == "drewno")
    assert "Czarny (RAL 8022)" in std.colors and "Antracyt" in std.colors
    assert "Woodec turner oak" in wood.colors and len(wood.colors) == 8
    door = prod(sample_import, "drzwi_moskitierowe")
    assert "Mahoń" in next(v for v in door.variants if v.code == "drzwi_struktura").colors
    solid = prod(sample_import, "drzwi_moskitierowe_suwanka_solid")
    assert "Mahoń" not in next(v for v in solid.variants if v.code == "drzwi_struktura").colors


def test_surcharges(sample_import):
    door = prod(sample_import, "drzwi_moskitierowe")
    s = {x.code: x for x in door.surcharges}
    assert s["dodatkowa_poprzeczka"].amount == "64.00" and s["dodatkowa_poprzeczka"].unit == "mb"
    assert s["wzmocnienie_plexi"].amount == "200.00" and s["wzmocnienie_plexi"].unit == "szt"
    assert s["naprawa_przerobka_drzwi"].kind == "usluga" and s["naprawa_przerobka_drzwi"].discountable is False
    frame = prod(sample_import, "moskitiery_ramkowe")
    hooks = next(x for x in frame.surcharges if x.code == "koszt_przykrecenia_haczykow")
    assert (hooks.amount, hooks.unit, hooks.kind) == ("10", "kpl", "doplata")
    slim = prod(sample_import, "drzwi_moskitierowe_suwanka_slim")
    names = [x.name for x in slim.surcharges]
    assert "Dodatkowa rama – Narożniki ramy (4 szt)" in names
    assert not any(n.startswith("Dodatkowa rama – Naprawa") for n in names)


def test_color_percent_surcharge(sample_import):
    p = prod(sample_import, "velia_pozioma")
    s = next(x for x in p.surcharges if x.kind == "kolor_procent")
    assert s.amount == "20" and s.applies_to_color == "Antracyt"


def test_options_and_rules(sample_import):
    frame = prod(sample_import, "moskitiery_ramkowe")
    hooks = next(o for o in frame.options if o.code == "haczyki")
    assert [c.label for c in hooks.choices][:2] == ["Haczyk 0 mm", "Haczyk 5 mm"]
    assert next(c for c in hooks.choices if c.is_default).label.startswith("Sprężynki")
    rules = {r.code for r in frame.rules}
    assert {"zaokraglenie_w_gore", "cena_brutto", "wymiary_zakreskowane", "ostrzezenie_od_wymiaru"} <= rules
    slim = prod(sample_import, "drzwi_moskitierowe_suwanka_slim")
    guide = next(o for o in slim.options if o.code == "prowadnica")
    z = next(c for c in guide.choices if c.code == "prowadnica_z")
    assert z.blocked_reason  # brak ceny w PDF -> zablokowane, nie wymyślone


def test_pleated_has_no_rounding_rule_and_is_flagged(sample_import):
    p = prod(sample_import, "moskitiera_plisowana_pionowa_dachowa")
    assert "zaokraglenie_w_gore" not in {r.code for r in p.rules}
    assert any(i.severity == Severity.BLOCKING and i.product_code == p.code for i in sample_import.issues)


def test_price_anomaly_flagged_for_review(sample_import):
    """Drzwi, wys. 0,8: 431, 449, 431 – cena spada przy rosnącej szerokości."""
    door = prod(sample_import, "drzwi_moskitierowe")
    assert value(door, "drzwi", "0.7", "0.8").status == CellStatus.NEEDS_REVIEW
    assert value(door, "drzwi", "0.8", "0.8").status == CellStatus.NEEDS_REVIEW
    assert value(door, "drzwi", "1", "1").status == CellStatus.READ


def test_velia_antracyt_inconsistency_flagged(sample_import):
    assert any("ANTRACYT" in i.message and i.product_code == "velia_pionowa" for i in sample_import.issues)


def test_every_cell_has_source(sample_import):
    for p in sample_import.products:
        for v in p.variants:
            for row in v.cells:
                for c in row:
                    if c:
                        assert c.source and c.source.page == p.page and c.source.bbox


# ------------------------------------------------------------------ dokument syntetyczny (inny układ, błędy)

def _make_synthetic_pdf(path: Path) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    font_dir = Path("/usr/share/fonts/truetype/dejavu")
    if not (font_dir / "DejaVuSans.ttf").exists():
        pytest.skip("Brak czcionki DejaVuSans do wygenerowania polskiego PDF")
    pdfmetrics.registerFont(TTFont("DV", str(font_dir / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DVB", str(font_dir / "DejaVuSans-Bold.ttf")))
    c = canvas.Canvas(str(path), pagesize=A4)
    W, H = A4
    c.setFont("DVB", 16)
    c.drawString(150, H - 80, "MOSKITIERA TESTOWA - MODEL X")
    cols = ["0,5", "0,7", "1"]
    xs = [200, 260, 320]
    c.setFont("DVB", 9)
    top = H - 130
    for x, t in zip(xs, cols):
        c.drawCentredString(x, top, t)
    rows = [("1", [("A", ["", "150", "170"]), ("B", ["160", "180", "200"])]),
            ("1,5", [("A", ["150", "140", "190"]), ("B", ["190", "210", "x7"])])]
    y = top - 16
    for label, subs in rows:
        c.setFont("DVB", 9)
        c.drawString(70, y - 6, label)
        for name, vals in subs:
            c.setFont("DV", 9)
            c.drawString(110, y, name)
            for x, v in zip(xs, vals):
                if v:
                    c.drawCentredString(x, y, v)
            y -= 14
    # kreskowanie komórki (B, 1,5, kolumna 0,7)
    c.line(285, y + 14 - 3, 235, y + 14 + 10)
    c.setFont("DV", 9)
    y -= 30
    c.drawString(60, y, "A: BIALY, BRAZ")
    y -= 14
    c.drawString(60, y, "B: ZLOTY DAB")
    y -= 20
    c.drawString(60, y, "* Przy wymiarach pośrednich obowiązuje cena wymiaru większego")
    y -= 14
    c.drawString(60, y, "* Cena zawiera podatek VAT 23%")
    y -= 24
    c.drawString(60, y, "DOPŁATY:")
    y -= 14
    c.drawString(60, y, "Uchwyt dodatkowy")
    c.drawString(300, y, "12,50 zł / szt")
    y -= 14
    c.drawString(60, y, "Profil specjalny")
    c.showPage()
    c.save()


@pytest.fixture(scope="module")
def synthetic(tmp_path_factory):
    p = tmp_path_factory.mktemp("syn") / "syntetyczny.pdf"
    _make_synthetic_pdf(p)
    return p


def test_synthetic_layout(synthetic):
    r = import_pdf(synthetic)
    assert len(r.products) == 1
    p = r.products[0]
    assert p.name.startswith("Moskitiera testowa")
    assert p.width_axis == ["0.5", "0.7", "1"] and p.height_axis == ["1", "1.5"]
    a = next(v for v in p.variants if v.code == "a")
    b = next(v for v in p.variants if v.code == "b")
    assert a.cells[0][0] is None and a.cells[0][1].value == "150"
    assert b.cells[1][1].hatched and not b.cells[1][0].hatched
    assert a.colors == ["Bialy", "Braz"]


def test_synthetic_errors_detected(synthetic):
    r = import_pdf(synthetic)
    p = r.products[0]
    a = next(v for v in p.variants if v.code == "a")
    b = next(v for v in p.variants if v.code == "b")
    assert a.cells[1][1].status == CellStatus.NEEDS_REVIEW  # 150 -> 140 spadek
    assert b.cells[1][2].status == CellStatus.ERROR and b.cells[1][2].value is None  # "x7"
    assert any(i.severity == Severity.BLOCKING for i in r.issues)


def test_synthetic_surcharges(synthetic):
    r = import_pdf(synthetic)
    s = r.products[0].surcharges
    assert s[0].name == "Uchwyt dodatkowy" and s[0].amount == "12.50" and s[0].unit == "szt"
    assert any("Profil specjalny" in i.message for i in r.issues)  # pozycja bez kwoty -> zgłoszona


def test_not_a_price_list(tmp_path):
    from reportlab.pdfgen import canvas
    p = tmp_path / "list.pdf"
    c = canvas.Canvas(str(p))
    c.drawString(100, 700, "Szanowni Państwo, w załączeniu przesyłamy ofertę.")
    c.save()
    r = import_pdf(p)
    assert not r.products and any(i.severity == Severity.BLOCKING for i in r.issues)


def test_corrupted_file(tmp_path):
    p = tmp_path / "zly.pdf"
    p.write_bytes(b"%PDF-1.4 to nie jest pdf")
    r = import_pdf(p)
    assert not r.products and r.issues[0].severity == Severity.BLOCKING


# ------------------------------------------------------------------ skan (OCR)

def _tesseract_available() -> bool:
    try:
        import pytesseract
        return "pol" in pytesseract.get_languages()
    except Exception:
        return False


@pytest.mark.skipif(not _tesseract_available(), reason="Tesseract z językiem polskim niedostępny")
def test_ocr_on_scanned_page(sample_pdf, tmp_path):
    import pdfplumber
    with pdfplumber.open(str(sample_pdf)) as pdf:
        img = pdf.pages[3].to_image(resolution=200).original.convert("RGB")  # plisowana
    scan = tmp_path / "skan.pdf"
    img.save(scan, "PDF", resolution=200)
    r = import_pdf(scan)
    assert r.pages[0].method == "ocr"
    p = r.products[0]
    assert p.width_axis == ["0.8", "1", "1.2", "1.4", "1.6"] and p.height_axis == ["2", "2.4"]
    cells = [c for v in p.variants for row in v.cells for c in row if c]
    assert all(c.status != CellStatus.READ for c in cells)  # OCR nigdy nie jest „pewny”
    expected = ["827", "933", "1039", "1145", "1251", "933", "1039", "1145", "1251", "1357"]
    hits = sum(c.value == e for c, e in zip(cells, expected))
    assert hits >= 8, [c.value for c in cells]
