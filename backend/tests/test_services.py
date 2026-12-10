"""Testy procesu: import -> weryfikacja -> zatwierdzenie -> wycena -> historia -> nowa wersja cennika."""
from __future__ import annotations

import json

import pytest

from app.services import catalog_service, pricelist_service as pls, quote_service
from app.services.errors import ServiceError


@pytest.fixture
def imported(db, uploads, sample_pdf):
    pl_id = pls.import_file(db, uploads, sample_pdf, "2026-MOSKITIERY.pdf", "test")
    return pl_id


def _product_id(db, pl_id, code):
    with db.read() as c:
        return c.execute("SELECT id FROM product WHERE price_list_id=? AND code=?", (pl_id, code)).fetchone()[0]


def _make_approvable(db, pl_id):
    with db.read() as c:
        review = [r[0] for r in c.execute(
            """SELECT c.id FROM price_cell c JOIN price_variant v ON v.id=c.variant_id JOIN product p ON p.id=v.product_id
               WHERE p.price_list_id=? AND c.status IN ('wymaga_weryfikacji','blad_odczytu')""", (pl_id,))]
        issues = [dict(r) for r in c.execute("SELECT id, severity FROM import_issue WHERE price_list_id=? AND status='otwarte' AND severity!='info'", (pl_id,))]
    for cid in review:
        pls.update_cell(db, cid, {"confirm": True}, "test")
    for i in issues:
        pls.update_issue(db, i["id"], "zaakceptowane", "test" if i["severity"] == "blokujace" else None, "test")


def _req(pid, **kw):
    r = {"product_id": pid, "color": "Biały", "width_mm": 1000, "height_mm": 1000, "quantity": 1}
    r.update(kw)
    return r


def test_import_creates_draft_with_review_status(db, imported):
    pl = pls.get_price_list(db, imported)
    assert pl["status"] == "robocza" and pl["analysis_status"] == "wymaga_weryfikacji"
    assert pl["products"] == 9 and pl["cells_total"] == 1420
    assert pl["cells"]["wymaga_weryfikacji"] == 2


def test_draft_not_in_calculator_catalog(db, imported):
    assert catalog_service.catalog(db)["products"] == []
    assert len(catalog_service.catalog(db, include_drafts=True)["products"]) == 9


def test_cannot_approve_with_open_problems(db, imported):
    with pytest.raises(ServiceError) as e:
        pls.approve(db, imported, "test")
    assert "weryfikacji" in e.value.message


def test_blocking_issue_requires_comment(db, imported):
    with db.read() as c:
        iid = c.execute("SELECT id FROM import_issue WHERE price_list_id=? AND severity='blokujace'", (imported,)).fetchone()[0]
    with pytest.raises(ServiceError):
        pls.update_issue(db, iid, "zaakceptowane", "", "test")
    pls.update_issue(db, iid, "zaakceptowane", "Plisy tylko w wymiarach z siatki", "test")


def test_manual_rule_resolves_blocking_issue(db, imported):
    pid = _product_id(db, imported, "moskitiera_plisowana_pionowa_dachowa")
    pls.set_rule(db, pid, "zaokraglenie_w_gore", True, None, "test")
    d = pls.get_product_detail(db, pid)
    assert any(r["code"] == "zaokraglenie_w_gore" and r["origin"] == "recznie" for r in d["rules"])
    assert all(i["status"] != "otwarte" for i in d["issues"] if i["severity"] == "blokujace")


def test_cell_correction_keeps_original(db, imported):
    pid = _product_id(db, imported, "drzwi_moskitierowe")
    d = pls.get_product_detail(db, pid)
    cell = next(c for c in d["variants"][0]["cells"] if c["status"] == "wymaga_weryfikacji")
    out = pls.update_cell(db, cell["id"], {"amount": "440,00"}, "test")
    assert out["amount"] == "440.00" and out["status"] == "zatwierdzono" and out["original_amount"] == cell["amount"]
    assert "Skorygowano" in out["note"]
    with pytest.raises(ServiceError):
        pls.update_cell(db, cell["id"], {"amount": "-1"}, "test")
    with pytest.raises(ServiceError):
        pls.update_cell(db, cell["id"], {"amount": "1.234"}, "test")


def test_swap_axes_transposes(db, imported):
    pid = _product_id(db, imported, "moskitiera_plisowana_pionowa_dachowa")
    before = pls.get_product_detail(db, pid)
    pls.swap_axes(db, pid, "test")
    after = pls.get_product_detail(db, pid)
    assert after["width_axis"] == before["height_axis"] and after["height_axis"] == before["width_axis"]
    b = {(c["row_idx"], c["col_idx"]): c["amount"] for c in before["variants"][0]["cells"]}
    a = {(c["row_idx"], c["col_idx"]): c["amount"] for c in after["variants"][0]["cells"]}
    assert all(a[(col, row)] == amt for (row, col), amt in b.items())
    pls.swap_axes(db, pid, "test")
    assert pls.get_product_detail(db, pid)["width_axis"] == before["width_axis"]


def test_full_lifecycle_and_history_immutability(db, imported):
    _make_approvable(db, imported)
    pl = pls.approve(db, imported, "kierownik")
    assert pl["status"] == "zatwierdzony" and pl["cells"] == {"zatwierdzono": 1420}

    pid = _product_id(db, imported, "moskitiery_ramkowe")
    calc = quote_service.calculate(db, [_req(pid, width_mm=1250, height_mm=1500, quantity=2,
                                             surcharges=[{"code": "koszt_przykrecenia_haczykow", "quantity": "1"}])])
    item = calc["items"][0]
    assert item["base_price"] == "174.00" and item["unit_price"] == "184.00" and item["line_total"] == "368.00"
    q = quote_service.save_quote(db, {"customer": "Jan Kowalski", "items": [_req(pid, width_mm=1250, height_mm=1500, quantity=2)]}, "handlowiec")
    assert q["number"].startswith("WYC/") and q["total"] == "348.00" and q["items"][0]["price_list_id"] == imported

    # zatwierdzony cennik jest niezmienny
    d = pls.get_product_detail(db, pid)
    with pytest.raises(ServiceError) as e:
        pls.update_cell(db, d["variants"][0]["cells"][0]["id"], {"amount": "1"}, "test")
    assert e.value.status == 409

    # nowa wersja -> korekta -> zatwierdzenie
    new_id = pls.new_version(db, imported, "kierownik")
    new_pid = _product_id(db, new_id, "moskitiery_ramkowe")
    nd = pls.get_product_detail(db, new_pid)
    target = next(c for c in nd["variants"][0]["cells"] if (c["row_idx"], c["col_idx"]) == (6, 9))
    assert target["amount"] == "174"
    pls.update_cell(db, target["id"], {"amount": "199"}, "kierownik")
    _make_approvable(db, new_id)
    pls.approve(db, new_id, "kierownik")
    assert pls.get_price_list(db, imported)["status"] == "nieaktywny"
    assert pls.get_price_list(db, new_id)["version"] == 2

    # historia bez zmian; stary cennik nadal zawiera stare dane
    old = quote_service.get_quote(db, q["id"])
    assert old["total"] == "348.00" and old["items"][0]["result"]["base_price"] == "174.00"
    assert old["snapshot"]["result"]["totals"]["total"] == "348.00"
    assert catalog_service.load_pricing_product(db, pid).variants[0].cells[6][9].amount == 174

    # kalkulator korzysta z nowej wersji, stara jest nieaktywna
    new_calc = quote_service.calculate(db, [_req(new_pid, width_mm=1250, height_mm=1500)])
    assert new_calc["items"][0]["base_price"] == "199.00"
    old_calc = quote_service.calculate(db, [_req(pid, width_mm=1250, height_mm=1500)])
    assert old_calc["items"][0]["status"] == "blad"
    assert [p["price_list"]["id"] for p in catalog_service.catalog(db)["products"]] == [new_id] * 9


def test_quote_with_draft_price_list_refused(db, imported):
    pid = _product_id(db, imported, "moskitiery_ramkowe")
    with pytest.raises(ServiceError) as e:
        quote_service.save_quote(db, {"items": [_req(pid)]})
    assert "niezatwierdzonego" in e.value.message


def test_quote_with_error_refused(db, imported):
    _make_approvable(db, imported)
    pls.approve(db, imported, "test")
    pid = _product_id(db, imported, "moskitiery_ramkowe")
    with pytest.raises(ServiceError):
        quote_service.save_quote(db, {"items": [_req(pid), _req(pid, width_mm=9000)]})
    with pytest.raises(ServiceError):
        quote_service.save_quote(db, {"items": []})


def test_cart_total_matches_sum_of_lines(db, imported):
    _make_approvable(db, imported)
    pls.approve(db, imported, "test")
    frame = _product_id(db, imported, "moskitiery_ramkowe")
    door = _product_id(db, imported, "drzwi_moskitierowe")
    velia = _product_id(db, imported, "velia_pozioma")
    res = quote_service.calculate(db, [
        _req(frame, width_mm=800, height_mm=1000, quantity=3),                                   # 108 x3
        _req(door, color="Złoty dąb", width_mm=900, height_mm=2000, discount_pct="10",
             surcharges=[{"code": "dodatkowa_poprzeczka", "quantity": "0.9"}]),                  # 822-82.20+57.60
        _req(velia, color="Antracyt", width_mm=1000, height_mm=1600),                            # 748 + 149.60
    ])
    lines = [i["line_total"] for i in res["items"]]
    assert lines == ["324.00", "797.40", "897.60"]
    assert res["totals"]["total"] == "2019.00"


def test_invalid_request_values(db, imported):
    res = quote_service.calculate(db, [{"product_id": 1, "color": "Biały", "width_mm": "abc", "height_mm": 1000}])
    assert res["items"][0]["status"] == "blad"
    res = quote_service.calculate(db, [{"product_id": 999999, "color": "Biały", "width_mm": 1000, "height_mm": 1000}])
    assert res["items"][0]["status"] == "blad" and res["totals"]["total"] is None


def test_delete_only_drafts(db, imported):
    _make_approvable(db, imported)
    pls.approve(db, imported, "test")
    with pytest.raises(ServiceError):
        pls.delete_draft(db, imported, "test")


def test_audit_log_written(db, imported):
    with db.read() as c:
        rows = c.execute("SELECT action, details FROM audit_log").fetchall()
    assert rows[0]["action"] == "import" and json.loads(rows[0]["details"])["products"] == 9
