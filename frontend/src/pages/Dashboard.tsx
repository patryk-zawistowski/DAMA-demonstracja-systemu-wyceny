import { useEffect, useState, type CSSProperties } from "react";
import { LuArrowUpRight, LuCalculator, LuFileUp, LuHistory, LuPlus } from "react-icons/lu";
import { api, currentUser } from "../api/client";
import type { Catalog, Dashboard } from "../api/types";
import { ProductGlyph, glyphKind } from "../components/ProductGlyph";
import { Alert, Card, Empty, LineStatusBadge, Loading, PriceListStatusBadge, rowLink } from "../components/ui";
import { dateTime, money, plural } from "../lib/format";
import { CountUp } from "../lib/motion";
import { go } from "../lib/router";
import { useStore } from "../lib/store";

function greeting(): string {
  const h = new Date().getHours();
  return h < 5 ? "Dobry wieczór" : h < 18 ? "Dzień dobry" : "Dobry wieczór";
}

export function DashboardPage() {
  const { cart, cartCalc, setCartOpen } = useStore();
  const [data, setData] = useState<Dashboard | null>(null);
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.dashboard().then(setData).catch((e) => setError(e.message));
    api.catalog(false).then(setCatalog).catch(() => setCatalog(null)); // szybki start jest dodatkiem – brak katalogu nie blokuje pulpitu
  }, []);

  const approved = data?.price_lists.zatwierdzony ?? 0;
  const drafts = data?.price_lists.robocza ?? 0;
  const toReview = (data?.price_list_list ?? [])
    .filter((p) => p.status === "robocza")
    .reduce((a, p) => a + (p.cells.wymaga_weryfikacji ?? 0) + (p.cells.blad_odczytu ?? 0) + p.open_issues.blokujace + p.open_issues.ostrzezenie, 0);
  const today = new Date().toLocaleDateString("pl-PL", { weekday: "long", day: "numeric", month: "long" });
  const fmtInt = (n: number) => String(Math.round(n));

  return (
    <div className="stagger">
      <section className="hero" style={{ "--i": 0 } as CSSProperties}>
        <div style={{ position: "relative", zIndex: 1 }}>
          <div className="hero-greet">{today}</div>
          <h1>{greeting()}, {currentUser()}</h1>
          <p>Wybierz, co wyceniamy. Kalkulator otworzy się od razu z produktem, a każda kwota pokaże swoje źródło w cenniku PDF.</p>
          <button className="btn" onClick={() => go("kalkulator")}><LuPlus /> Pusta wycena</button>
        </div>
        <div className="qs-grid">
          {(catalog?.families ?? []).map((f) => (
            <a key={f.key} className="qs-tile" href={`#/kalkulator/produkt/${f.product_ids[0]}`}>
              <ProductGlyph kind={glyphKind(f.name)} size={52} />
              <span className="go" aria-hidden="true"><LuArrowUpRight /></span>
              <div>
                <strong>{f.name}</strong>
                <span>{f.product_ids.length > 1 ? `${f.product_ids.length} ${plural(f.product_ids.length, "wersja", "wersje", "wersji")}` : "1 wersja"}</span>
              </div>
            </a>
          ))}
          {catalog && catalog.families.length === 0 && (
            <a className="qs-tile" href="#/cenniki">
              <LuFileUp size={40} />
              <div><strong>Najpierw cennik</strong><span>zaimportuj i zatwierdź PDF</span></div>
            </a>
          )}
        </div>
      </section>

      {error && <div className="section-gap" style={{ "--i": 1 } as CSSProperties}><Alert tone="danger" title="Nie udało się wczytać danych pulpitu">{error}</Alert></div>}
      {!data ? <Loading /> : (
        <>
          {approved === 0 && (
            <div className="section-gap" style={{ "--i": 1 } as CSSProperties}>
              <Alert tone={drafts ? "review" : "info"} title={drafts ? "Cennik czeka na weryfikację" : "Nie ma jeszcze żadnego cennika"}>
                {drafts
                  ? <>Kalkulator korzysta tylko z zatwierdzonych cenników. Sprawdź odczytane dane i zatwierdź cennik. <a href="#/cenniki">Otwórz cenniki</a></>
                  : <>Zaimportuj cennik PDF, aby zacząć wyceniać. <a href="#/cenniki">Importuj cennik</a></>}
              </Alert>
            </div>
          )}

          <div className="stats" style={{ "--i": 2 } as CSSProperties}>
            <div className="stat">
              <div className="stat-label">Aktywne cenniki</div>
              <div className="stat-value"><CountUp value={approved} format={fmtInt} /></div>
              <div className="stat-hint">{drafts} {plural(drafts, "roboczy", "robocze", "roboczych")}, {data.price_lists.nieaktywny ?? 0} w archiwum</div>
            </div>
            <div className={`stat ${toReview ? "attn" : ""}`}>
              <div className="stat-label">Do sprawdzenia w cennikach</div>
              <div className="stat-value"><CountUp value={toReview} format={fmtInt} /></div>
              <div className="stat-hint">{toReview ? <a href="#/cenniki">komórki i uwagi z importu</a> : "wszystko rozstrzygnięte"}</div>
            </div>
            <div className="stat">
              <div className="stat-label">Produkty do wyceny</div>
              <div className="stat-value"><CountUp value={data.active_products} format={fmtInt} /></div>
              <div className="stat-hint"><a href="#/produkty">przeglądaj produkty</a></div>
            </div>
            <div className="stat">
              <div className="stat-label">Zapisane wyceny</div>
              <div className="stat-value"><CountUp value={data.quotes_count} format={fmtInt} /></div>
              <div className="stat-hint">
                {cart.length
                  ? <a href="#/pulpit" onClick={(e) => { e.preventDefault(); setCartOpen(true); }}>w koszyku {cart.length} {plural(cart.length, "pozycja", "pozycje", "pozycji")}{cartCalc?.totals.total ? `, ${money(cartCalc.totals.total)}` : ""}</a>
                  : "koszyk jest pusty"}
              </div>
            </div>
          </div>

          <div className="grid split-main" style={{ "--i": 3 } as CSSProperties}>
            <Card title="Ostatnie wyceny" bodyClass="" right={<a className="btn sm" href="#/historia"><LuHistory /> Historia</a>}>
              {data.recent_quotes.length === 0 ? (
                <Empty icon={<LuHistory />} title="Nie ma jeszcze zapisanych wycen">
                  <p className="small">Dodaj pozycje do koszyka w kalkulatorze i zapisz je – pojawią się tutaj.</p>
                  <button className="btn primary" onClick={() => go("kalkulator")}><LuCalculator /> Otwórz kalkulator</button>
                </Empty>
              ) : (
                <div className="table-wrap">
                  <table className="table">
                    <thead><tr><th>Numer</th><th>Klient</th><th>Status</th><th className="r">Wartość brutto</th></tr></thead>
                    <tbody>
                      {data.recent_quotes.map((q) => (
                        <tr key={q.id} {...rowLink(() => go(`historia/${q.id}`))}>
                          <td><strong className="num">{q.number}</strong><div className="small muted">{dateTime(q.created_at)}</div></td>
                          <td>{q.customer || <span className="muted">bez klienta</span>}</td>
                          <td><LineStatusBadge status={q.status} /></td>
                          <td className="r money"><strong>{money(q.total)}</strong></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>

            <Card title="Cenniki" bodyClass="" right={<a className="btn sm" href="#/cenniki">Zarządzaj</a>}>
              {data.price_list_list.length === 0 ? <Empty icon={<LuFileUp />} title="Brak cenników"><p className="small">Pierwszy cennik zaimportujesz w module Cenniki.</p></Empty> : (
                <table className="table">
                  <tbody>
                    {data.price_list_list.map((p) => {
                      const review = (p.cells.wymaga_weryfikacji ?? 0) + (p.cells.blad_odczytu ?? 0);
                      const open = p.open_issues.blokujace + p.open_issues.ostrzezenie;
                      return (
                        <tr key={p.id} {...rowLink(() => go(`cenniki/${p.id}`))}>
                          <td>
                            <strong>{p.name}</strong> <span className="muted small">v{p.version}</span>
                            <div className="small muted">
                              {p.status === "robocza"
                                ? (open || review ? `${review} komórek i ${open} uwag do sprawdzenia` : "gotowy do zatwierdzenia")
                                : `${p.products} produktów, ${p.cells_total} cen`}
                            </div>
                          </td>
                          <td className="r"><PriceListStatusBadge status={p.status} /></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
