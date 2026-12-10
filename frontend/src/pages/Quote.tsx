import { useEffect, useState } from "react";
import { LuCopy, LuPrinter } from "react-icons/lu";
import { api } from "../api/client";
import type { QuoteDetail } from "../api/types";
import { Alert, LineStatusBadge, Loading, LogoSlot } from "../components/ui";
import { axis, dateTime, meters, money } from "../lib/format";
import { go } from "../lib/router";
import { useStore } from "../lib/store";

export function QuotePage({ id }: { id: number }) {
  const { meta, toast, setCart, cart, confirm } = useStore();
  const [q, setQ] = useState<QuoteDetail | null>(null);
  useEffect(() => {
    api.quote(id).then(setQ).catch((e) => toast(e.message, "error"));
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!q) return <Loading rows={5} />;
  const totals = q.snapshot.result.totals;
  const sources = [...new Map(q.items.map((i) => [i.result.source.price_list_id, i.result.source])).values()];

  const copyToCart = async () => {
    if (cart.length && !(await confirm({ title: "Zastąpić zawartość koszyka?", body: `W koszyku jest ${cart.length} poz. Zostaną zastąpione pozycjami z wyceny ${q.number} i przeliczone według aktualnych cenników.`, confirmLabel: "Zastąp koszyk" }))) return;
    setCart(q.items.map((i) => i.request));
    toast("Pozycje skopiowano do koszyka – zostaną przeliczone według aktualnych cenników.");
    go("kalkulator");
  };

  return (
    <>
      <div className="row no-print" style={{ marginBottom: 16 }}>
        <a className="btn" href="#/historia">Wróć do historii</a>
        <span className="spacer" />
        <button className="btn" onClick={copyToCart}><LuCopy /> Kopiuj do koszyka</button>
        <button className="btn dark" onClick={() => window.print()}><LuPrinter /> Drukuj / zapisz PDF</button>
      </div>
      {q.status !== "ok" && <div className="no-print" style={{ marginBottom: 14 }}><Alert tone={q.status === "do_weryfikacji" ? "review" : "warn"}>Wycena zapisana ze statusem „{q.status === "do_weryfikacji" ? "wymaga weryfikacji" : "z ostrzeżeniem"}” – szczegóły przy pozycjach.</Alert></div>}
      <article className="doc">
        <header className="doc-head">
          <div><LogoSlot url={meta?.logo_url} light /><div className="small muted" style={{ marginTop: 8 }}>DAMA Chojnice</div></div>
          <div style={{ textAlign: "right" }}>
            <h1>Wycena {q.number}</h1>
            <div className="small muted">Data: {dateTime(q.created_at)} · Sporządził: {q.created_by}</div>
            {q.customer && <div style={{ marginTop: 6 }}>Klient: <strong>{q.customer}</strong></div>}
            <div style={{ marginTop: 6 }} className="no-print"><LineStatusBadge status={q.status} /></div>
          </div>
        </header>
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>#</th><th>Produkt i parametry</th><th className="r">Ilość</th><th className="r">Cena jedn.</th><th className="r">Wartość</th></tr></thead>
            <tbody>
              {q.items.map((i) => {
                const r = i.result;
                return (
                  <tr key={i.id}>
                    <td>{i.position}</td>
                    <td>
                      <strong>{r.product_name}</strong>
                      <div className="small muted">
                        {r.width_mm} × {r.height_mm} mm (cennik: {meters(r.matched_width_m)} × {meters(r.matched_height_m)}) · {r.color}
                        {r.surcharges.map((s) => ` · ${s.name}: ${money(s.total)}`).join("")}
                        {r.color_surcharge && ` · dopłata za kolor: ${money(r.color_surcharge)}`}
                        {Number(r.discount_pct) > 0 && ` · rabat ${axis(r.discount_pct)}%`}
                      </div>
                      {r.messages.filter((m) => m.level !== "ok").map((m, k) => <div key={k} className="small" style={{ color: m.level === "do_weryfikacji" ? "var(--review)" : "var(--warn)" }}>• {m.text}</div>)}
                    </td>
                    <td className="r num">{r.quantity}</td>
                    <td className="r money nowrap">{money(r.unit_price)}</td>
                    <td className="r money nowrap"><strong>{money(r.line_total)}</strong></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="doc-total">
          <div className="price-line"><span>Wartość netto</span><span>{money(q.net)}</span></div>
          <div className="price-line"><span>VAT {totals.vat_rate}%</span><span>{money(q.vat)}</span></div>
          <div className="price-line grand"><span>Razem brutto</span><span>{money(q.total)}</span></div>
        </div>
        {q.note && <p style={{ marginTop: 20 }}><strong>Uwagi:</strong> {q.note}</p>}
        <footer className="doc-foot">
          Ceny brutto zawierają VAT 23% zgodnie z cennikiem. Podstawa wyceny: {sources.map((s) => `cennik „${s.price_list_name}” v${s.price_list_version}`).join(", ")}.
          Silnik wyceny {q.engine_version}. Dokument wygenerowany w systemie DAMA | System wycen moskitier.
        </footer>
      </article>
    </>
  );
}
