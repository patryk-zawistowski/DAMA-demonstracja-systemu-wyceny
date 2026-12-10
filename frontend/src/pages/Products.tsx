import { useEffect, useMemo, useState } from "react";
import { LuCalculator, LuExternalLink, LuPackage, LuSearch } from "react-icons/lu";
import { api } from "../api/client";
import type { Catalog } from "../api/types";
import { Badge, Card, Empty, Loading, PageHead, PriceListStatusBadge } from "../components/ui";
import { axis, mm, money, swatch, unitLabel } from "../lib/format";
import { useStore } from "../lib/store";
import { ProductGlyph, glyphKind } from "../components/ProductGlyph";

export function ProductsPage() {
  const { toast } = useStore();
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [drafts, setDrafts] = useState(false);
  const [q, setQ] = useState("");
  useEffect(() => {
    let cancelled = false; // poprawka: odpowiedź dla poprzedniego przełącznika nie nadpisze nowszej
    setCatalog(null);
    api.catalog(drafts).then((c) => !cancelled && setCatalog(c)).catch((e) => !cancelled && toast(e.message, "error"));
    return () => { cancelled = true; };
  }, [drafts]); // eslint-disable-line react-hooks/exhaustive-deps

  const products = useMemo(() => {
    const term = q.trim().toLowerCase();
    return (catalog?.products ?? []).filter((p) => !term || `${p.name} ${p.variants.flatMap((v) => v.colors).join(" ")}`.toLowerCase().includes(term));
  }, [catalog, q]);

  return (
    <>
      <PageHead title="Baza produktów" desc="Produkty, warianty kolorystyczne, zakresy wymiarów i dopłaty – zgodnie z treścią cenników."
        actions={<>
          <div className="input-group" style={{ width: 260 }}><input className="input" placeholder="Szukaj produktu lub koloru…" value={q} onChange={(e) => setQ(e.target.value)} /><span className="suffix"><LuSearch /></span></div>
          <label className="check small"><input type="checkbox" checked={drafts} onChange={(e) => setDrafts(e.target.checked)} /> Cenniki robocze</label>
        </>} />
      {!catalog ? <Loading rows={4} /> : products.length === 0 ? (
        <Card><Empty icon={<LuPackage />} title={catalog.products.length ? "Brak wyników" : "Brak produktów w zatwierdzonych cennikach"}>
          {!catalog.products.length && <p className="small">Zatwierdź cennik w module <a href="#/cenniki">Cenniki PDF</a> lub zaznacz „Cenniki robocze”.</p>}
        </Empty></Card>
      ) : (
        <div className="grid grid-2">
          {products.map((p) => (
            <Card key={p.id} title={<span className="row" style={{ gap: 12 }}><span style={{ color: "var(--ink-3)", display: "flex" }}><ProductGlyph kind={glyphKind(p.family || p.name)} size={36} /></span>{p.name}</span>} sub={<span className="row wrap">„{p.price_list.name}” v{p.price_list.version} · str. {p.page} <PriceListStatusBadge status={p.price_list.status} /></span>}
              right={<a className="btn sm" href={`/api/price-lists/${p.price_list.id}/file#page=${p.page}`} target="_blank" rel="noreferrer" title="Strona w PDF"><LuExternalLink /></a>}>
              <div className="stack" style={{ gap: 14 }}>
                <dl className="kv">
                  <dt>Szerokość</dt><dd>{p.width_range_mm ? `${mm(p.width_range_mm[0])} – ${mm(p.width_range_mm[1])}` : "—"} <span className="muted small">({p.width_axis.length} kolumn)</span></dd>
                  <dt>Wysokość</dt><dd>{p.height_range_mm ? `${mm(p.height_range_mm[0])} – ${mm(p.height_range_mm[1])}` : "—"} <span className="muted small">({p.height_axis.length} wierszy)</span></dd>
                  <dt>Wymiary pośrednie</dt><dd>{p.rules.zaokraglenie_w_gore ? "cena wymiaru większego" : <Badge tone="warn">nie określono</Badge>}</dd>
                </dl>
                {p.variants.map((v) => (
                  <div key={v.code}>
                    <div className="label" style={{ marginBottom: 6 }}>Tabela „{v.label}”</div>
                    <div className="chips">{v.colors.map((c) => {
                      const pct = p.color_surcharges.find((s) => s.applies_to_color === c);
                      return <span key={c} className="chip"><span className="swatch" style={{ background: swatch(c) }} />{c}{pct ? ` +${pct.amount}%` : ""}</span>;
                    })}</div>
                  </div>
                ))}
                {p.options.map((o) => (
                  <div key={o.code}><div className="label" style={{ marginBottom: 6 }}>{o.label}</div><div className="chips">{o.choices.map((c) => <span key={c.code} className="chip" title={c.blocked_reason ?? ""}>{c.label}{c.blocked_reason ? " ⚠" : ""}</span>)}</div></div>
                ))}
                {(p.surcharges.length > 0 || p.services.length > 0) && (
                  <div>
                    <div className="label" style={{ marginBottom: 6 }}>Dopłaty i usługi</div>
                    <ul className="list-plain">
                      {p.surcharges.map((s) => <li key={s.code} className="row"><span style={{ flex: 1 }}>{s.name}</span><strong className="money">{money(s.amount)} / {unitLabel(s.unit)}</strong></li>)}
                      {p.services.map((s) => <li key={s.code} className="row muted"><span style={{ flex: 1 }}>{s.name}</span><span className="small">{s.source_text.replace(s.name, "").replace(/\(BEZ RABATU\)/i, "").trim()}</span></li>)}
                    </ul>
                  </div>
                )}
                <details className="explain"><summary>Uwagi z cennika ({p.notes.length})</summary><ul className="steps-list">{p.notes.map((n, i) => <li key={i}>{n}</li>)}</ul></details>
                <div className="row"><span className="small muted">Siatka cen: szer. {p.width_axis.map(axis).join(" · ")} m</span><span className="spacer" />
                  <a className="btn sm primary" href={`#/kalkulator/produkt/${p.id}`}><LuCalculator /> Wyceń ten produkt</a></div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
