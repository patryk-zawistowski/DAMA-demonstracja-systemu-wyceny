import { useEffect, useMemo, useRef, useState } from "react";
import {
  LuArrowRight, LuCheck, LuChevronDown, LuCircleDashed, LuFileText, LuInfo, LuPlus, LuRotateCcw, LuSave,
} from "react-icons/lu";
import { api } from "../api/client";
import type { Catalog, CatalogProduct, LineResult, PricingRequest } from "../api/types";
import { ProductGlyph, glyphKind } from "../components/ProductGlyph";
import { StageDrawing } from "../components/StageDrawing";
import { Alert, Card, Empty, LineStatusBadge, Loading, PageHead, Spinner } from "../components/ui";
import { axis, meters, mm, money, plural, swatch, unitLabel } from "../lib/format";
import { CountUp, flyToCart } from "../lib/motion";
import { go } from "../lib/router";
import { useStore } from "../lib/store";

interface FormState {
  productId: number | null;
  color: string;
  width: string;
  height: string;
  quantity: number;
  options: Record<string, string>;
  surcharges: Record<string, { on: boolean; qty: string }>;
  discount: string;
}

const EMPTY: FormState = { productId: null, color: "", width: "", height: "", quantity: 1, options: {}, surcharges: {}, discount: "0" };

function toRequest(f: FormState, product: CatalogProduct | undefined): PricingRequest | null {
  if (!f.productId || !product) return null;
  const surcharges = Object.entries(f.surcharges)
    .filter(([, s]) => s.on)
    .map(([code, s]) => {
      const def = product.surcharges.find((x) => x.code === code);
      // dopłaty w mb wprowadzamy w mm – do silnika przekazujemy metry
      const raw = (s.qty || "0").replace(",", ".");
      const q = def?.unit === "mb" ? String(Number(raw) / 1000) : raw;
      return { code, quantity: q };
    });
  return {
    product_id: f.productId,
    color: f.color,
    width_mm: f.width.trim(),
    height_mm: f.height.trim(),
    quantity: f.quantity,
    options: f.options,
    surcharges,
    discount_pct: f.discount.trim() || "0",
  };
}

function fromRequest(r: PricingRequest, product: CatalogProduct | undefined): FormState {
  const surcharges: FormState["surcharges"] = {};
  for (const s of r.surcharges) {
    const def = product?.surcharges.find((x) => x.code === s.code);
    surcharges[s.code] = { on: true, qty: def?.unit === "mb" ? String(Math.round(Number(s.quantity) * 1000)) : s.quantity };
  }
  return {
    productId: r.product_id, color: r.color, width: String(r.width_mm), height: String(r.height_mm), quantity: r.quantity,
    options: { ...r.options }, surcharges, discount: r.discount_pct,
  };
}

/** Czego jeszcze brakuje do wyceny. */
function missingFields(f: FormState, product: CatalogProduct | undefined): string[] {
  const m: string[] = [];
  if (!product) return ["rodzaj moskitiery", "wymiary", "kolor"];
  if (!f.width || !f.height) m.push("wymiary");
  if (!f.color) m.push("kolor");
  for (const o of product.options) if (o.required && !f.options[o.code]) m.push(o.label.toLowerCase());
  return m;
}

const STEP = { product: 0, dims: 1, color: 2, extras: 3, qty: 4 } as const;

export function CalculatorPage({ focusCart = false, initialProductId = null }: { focusCart?: boolean; initialProductId?: number | null }) {
  const store = useStore();
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [drafts, setDrafts] = useState(false);
  const [form, setForm] = useState<FormState>(EMPTY);
  const [result, setResult] = useState<LineResult | null>(null);
  const [calcBusy, setCalcBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<number>(STEP.product);
  const addBtn = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    let cancelled = false; // odpowiedź dla poprzedniego przełącznika nie nadpisze nowszej
    setCatalog(null);
    api.catalog(drafts).then((c) => !cancelled && setCatalog(c)).catch((e) => !cancelled && setError(e.message));
    return () => { cancelled = true; };
  }, [drafts]);

  const product = useMemo(() => catalog?.products.find((p) => p.id === form.productId), [catalog, form.productId]);
  const family = useMemo(() => catalog?.families.find((f) => form.productId && f.product_ids.includes(form.productId)), [catalog, form.productId]);
  const familyProducts = family && catalog ? catalog.products.filter((p) => family.product_ids.includes(p.id)) : [];

  const selectProduct = (p: CatalogProduct, advance = true) => {
    const keepColor = p.variants.some((v) => v.colors.includes(form.color)) ? form.color : "";
    const options: Record<string, string> = {};
    for (const o of p.options) {
      const def = o.choices.find((c) => c.is_default);
      if (def) options[o.code] = def.code;
    }
    setForm((f) => ({ ...f, productId: p.id, color: keepColor, options, surcharges: {} }));
    const fam = catalog?.families.find((f) => f.product_ids.includes(p.id));
    if (advance && (fam?.product_ids.length ?? 1) <= 1) setOpen(STEP.dims);
  };

  // wejście z „Wyceń ten produkt” / pulpitu (#/kalkulator/produkt/ID)
  const preselected = useRef(false);
  useEffect(() => {
    if (!catalog || preselected.current || !initialProductId || store.editingKey) return;
    const p = catalog.products.find((x) => x.id === initialProductId);
    if (p) {
      preselected.current = true;
      selectProduct(p, false);
      setOpen(STEP.dims);
    } else if (!drafts) {
      setDrafts(true); // produkt z cennika roboczego
    }
  }, [catalog, initialProductId]); // eslint-disable-line react-hooks/exhaustive-deps

  // #/kalkulator/koszyk – otwórz szufladę koszyka
  useEffect(() => { if (focusCart) store.setCartOpen(true); }, [focusCart]); // eslint-disable-line react-hooks/exhaustive-deps

  // edycja pozycji z koszyka
  useEffect(() => {
    if (!store.editingKey || !catalog) return;
    const item = store.cart.find((c) => c.key === store.editingKey);
    if (item) {
      const p = catalog.products.find((x) => x.id === item.request.product_id);
      if (!p && !drafts && item.request.product_id) setDrafts(true);
      setForm(fromRequest(item.request, p));
      setOpen(STEP.dims);
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  }, [store.editingKey, catalog]); // eslint-disable-line react-hooks/exhaustive-deps

  // kalkulacja na żywo
  const missing = missingFields(form, product);
  const reqKey = useRef("");
  useEffect(() => {
    const req = toRequest(form, product);
    if (!req || missingFields(form, product).length) {
      reqKey.current = "";
      setResult(null);
      setCalcBusy(false);
      return;
    }
    const key = JSON.stringify(req);
    reqKey.current = key;
    const t = setTimeout(() => {
      setCalcBusy(true);
      api.calculate([req])
        .then((r) => reqKey.current === key && setResult(r.items[0]))
        .catch((e) => store.toast(e.message, "error"))
        .finally(() => reqKey.current === key && setCalcBusy(false)); // starsze żądanie nie gasi wskaźnika nowszego
    }, 220);
    return () => clearTimeout(t);
  }, [form, product]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = <K extends keyof FormState>(k: K, v: FormState[K]) => setForm((f) => ({ ...f, [k]: v }));
  const editing = store.editingKey ? store.cart.find((c) => c.key === store.editingKey) : null;

  const submit = () => {
    const req = toRequest(form, product);
    if (!req || !result || result.status === "blad") return;
    flyToCart(addBtn.current);
    if (editing) {
      store.updateCartItem(editing.key, req);
      store.setEditingKey(null);
      store.toast("Zapisano zmiany pozycji w koszyku");
    } else {
      store.addToCart(req);
      store.toast(`Dodano do koszyka: ${result.product_name}, ${form.width} × ${form.height} mm`);
    }
    // produkt, kolor i opcje zostają – kolejne okno tego samego typu to najczęstszy przypadek
    setForm((f) => ({ ...EMPTY, productId: f.productId, color: f.color, options: f.options }));
    setResult(null);
    setOpen(STEP.dims);
    setTimeout(() => document.getElementById("wymiar-szerokosc")?.focus(), 450);
  };

  const reset = () => {
    if (editing) store.setEditingKey(null);
    setForm(EMPTY);
    setResult(null);
    setOpen(STEP.product);
  };

  if (error) return <Alert tone="danger" title="Nie udało się wczytać katalogu produktów">{error}</Alert>;

  const r = result;
  const err = r?.status === "blad";
  const review = r?.status === "do_weryfikacji";
  const dimsOut = !!product && (
    (form.width !== "" && !!product.width_range_mm && (Number(form.width) < product.width_range_mm[0] || Number(form.width) > product.width_range_mm[1])) ||
    (form.height !== "" && !!product.height_range_mm && (Number(form.height) < product.height_range_mm[0] || Number(form.height) > product.height_range_mm[1])));
  const done = [!!product, !!(form.width && form.height) && !dimsOut, !!form.color];
  const progress = (done.filter(Boolean).length / 3) * 100;
  const optionRows = r ? (product?.options ?? []).flatMap((o) => {
    const c = o.choices.find((x) => x.code === r.options[o.code]);
    return c ? [{ code: o.code, label: o.label, value: c.label }] : [];
  }) : [];
  const activeSurcharges = Object.entries(form.surcharges).filter(([, s]) => s.on).length;
  const optSummary = product ? [
    ...product.options.map((o) => o.choices.find((c) => c.code === form.options[o.code])?.label).filter(Boolean),
    activeSurcharges ? `${activeSurcharges} ${plural(activeSurcharges, "dopłata", "dopłaty", "dopłat")}` : "",
  ].filter(Boolean).join(", ") || "bez dopłat" : "";
  const W = form.width ? Number(form.width) : null, H = form.height ? Number(form.height) : null;

  const steps = [
    { title: "Rodzaj moskitiery", summary: product ? `${family?.name ?? product.name}${familyProducts.length > 1 ? `, ${product.model_label}` : ""}` : "wybierz typ produktu" },
    { title: "Wymiary", summary: form.width && form.height ? `${form.width} × ${form.height} mm${dimsOut ? " – poza zakresem" : ""}` : "szerokość i wysokość w mm" },
    { title: "Kolor profilu", summary: form.color || "wybierz kolor" },
    { title: "Wyposażenie i dopłaty", summary: optSummary },
    { title: "Ilość i rabat", summary: `${form.quantity} szt.${Number(form.discount.replace(",", ".")) ? `, rabat ${form.discount}%` : ", bez rabatu"}` },
  ];

  const body = (i: number) => {
    if (!catalog) return null;
    switch (i) {
      case STEP.product: return (
        <>
          <div className="product-picker" role="radiogroup" aria-label="Rodzaj moskitiery">
            {catalog.families.map((f) => {
              const first = catalog.products.find((p) => p.id === f.product_ids[0])!;
              const on = family?.key === f.key;
              return (
                <button key={f.key} className={`product-card ${on ? "on" : ""}`} onClick={() => (on ? setOpen(f.product_ids.length > 1 ? STEP.product : STEP.dims) : selectProduct(first))} role="radio" aria-checked={on}>
                  <ProductGlyph kind={glyphKind(f.name)} size={40} />
                  <span className="pc-name">{f.name}</span>
                  <span className="pc-sub">{f.product_ids.length > 1 ? `${f.product_ids.length} ${plural(f.product_ids.length, "wersja", "wersje", "wersji")}` : `str. ${first.page} cennika`}{first.price_list.status !== "zatwierdzony" ? ", roboczy" : ""}</span>
                </button>
              );
            })}
          </div>
          {familyProducts.length > 1 && (
            <div className="field">
              <label>Wersja</label>
              <div className="seg">
                {familyProducts.map((p) => (
                  <button key={p.id} className={p.id === form.productId ? "on" : ""} aria-pressed={p.id === form.productId}
                    onClick={() => { selectProduct(p, false); setOpen(STEP.dims); }}>
                    {p.model_label}<small>str. {p.page}</small>
                  </button>
                ))}
              </div>
            </div>
          )}
        </>
      );
      case STEP.dims: return product && (
        <>
          <div className="dims">
            <DimField id="wymiar-szerokosc" label="Szerokość" placeholder="np. 1000" value={form.width} onChange={(v) => set("width", v)} range={product.width_range_mm}
              onEnter={() => document.getElementById("wymiar-wysokosc")?.focus()} />
            <DimField id="wymiar-wysokosc" label="Wysokość" placeholder="np. 1500" value={form.height} onChange={(v) => set("height", v)} range={product.height_range_mm}
              onEnter={() => done[1] && setOpen(form.color ? STEP.extras : STEP.color)} />
          </div>
          {product.rules.wymiar_zamowienia && <div className="hint-line"><LuInfo /> {product.rules.wymiar_zamowienia.text}</div>}
          {product.rules.dodatek_do_wneki && product.rules.dodatek_do_wneki.text !== product.rules.wymiar_zamowienia?.text && <div className="hint-line"><LuInfo /> {product.rules.dodatek_do_wneki.text}</div>}
          {!product.rules.zaokraglenie_w_gore && (
            <Alert tone="warn">Cennik nie określa ceny dla wymiarów pośrednich. Wycenisz tylko wymiary z siatki: szer. {product.width_axis.map(axis).join(" / ")} m; wys. {product.height_axis.map(axis).join(" / ")} m.</Alert>
          )}
          <button className="btn sm acc-next" disabled={!done[1]} onClick={() => setOpen(form.color ? STEP.extras : STEP.color)}>Dalej <LuArrowRight /></button>
        </>
      );
      case STEP.color: return product && product.variants.map((v) => (
        <div key={v.code} className="color-group">
          <div className="color-group-label">Tabela cen „{v.label}”</div>
          <div className="color-grid" role="radiogroup" aria-label={`Kolory: ${v.label}`}>
            {v.colors.map((c) => {
              const pct = product.color_surcharges.find((s) => s.applies_to_color?.toLowerCase() === c.toLowerCase());
              const on = form.color === c;
              return (
                <button key={c} className={`color-chip ${on ? "on" : ""}`} role="radio" aria-checked={on}
                  onClick={() => { set("color", c); setTimeout(() => setOpen(product.options.length || product.surcharges.length ? STEP.extras : STEP.qty), 280); }}>
                  <span className="swatch-lg" style={{ background: swatch(c) }}>{on && <LuCheck />}</span>
                  <span><span className="cc-name">{c}</span>{pct && <span className="cc-extra">+{pct.amount}%</span>}</span>
                </button>
              );
            })}
          </div>
        </div>
      ));
      case STEP.extras: return product && (
        <>
          {product.options.map((o) => (
            <div className="field" key={o.code}>
              <label>{o.label}{o.required ? <span className="muted"> (wymagane)</span> : null}</label>
              <div className="seg">
                {o.choices.map((c) => {
                  const on = form.options[o.code] === c.code;
                  return (
                    <button key={c.code} className={on ? "on" : ""} disabled={!!c.blocked_reason} aria-pressed={on} title={c.blocked_reason ?? undefined}
                      onClick={() => set("options", { ...form.options, [o.code]: c.code })}>
                      {c.label}{c.blocked_reason && <small>brak ceny w cenniku</small>}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
          {product.surcharges.length > 0 && (
            <div className="toggle-list">
              {product.surcharges.map((s) => {
                const st = form.surcharges[s.code] ?? { on: false, qty: "" };
                const isMb = s.unit === "mb";
                return (
                  <div key={s.code} className={`toggle-row ${st.on ? "on" : ""}`}>
                    <label className="check">
                      <input type="checkbox" checked={st.on} onChange={(e) => set("surcharges", {
                        ...form.surcharges,
                        [s.code]: { on: e.target.checked, qty: st.qty || (isMb ? (form.width || "") : "1") },
                      })} />
                      <span><strong>{s.name}</strong><br /><span className="small muted">{money(s.amount)} / {unitLabel(s.unit)}{s.discountable === false ? ", bez rabatu" : ""}</span></span>
                    </label>
                    {st.on && (
                      <div className="input-group" style={{ width: 130 }}>
                        <input className="input" inputMode="numeric" value={st.qty} aria-label={`Ilość: ${s.name}`}
                          onChange={(e) => set("surcharges", { ...form.surcharges, [s.code]: { on: true, qty: e.target.value.replace(/[^\d,.]/g, "") } })} />
                        <span className="suffix">{isMb ? "mm" : unitLabel(s.unit)}</span>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
          {product.options.length === 0 && product.surcharges.length === 0 && <div className="muted small">Cennik nie przewiduje dopłat dla tego produktu.</div>}
          {product.services.length > 0 && (
            <details className="explain">
              <summary>Usługi wyceniane indywidualnie ({product.services.length})</summary>
              <ul className="steps-list">{product.services.map((s) => <li key={s.code}>{s.source_text}</li>)}</ul>
            </details>
          )}
          <button className="btn sm acc-next" onClick={() => setOpen(STEP.qty)}>Dalej <LuArrowRight /></button>
        </>
      );
      case STEP.qty: return (
        <div className="grid grid-2">
          <div className="field">
            <label htmlFor="ilosc">Ilość sztuk</label>
            <div className="qty qty-lg">
              <button onClick={() => set("quantity", Math.max(1, form.quantity - 1))} aria-label="Mniej">−</button>
              <input id="ilosc" value={form.quantity} inputMode="numeric"
                onChange={(e) => set("quantity", Math.max(1, Math.min(10000, parseInt(e.target.value.replace(/\D/g, "") || "1", 10))))} />
              <button onClick={() => set("quantity", Math.min(10000, form.quantity + 1))} aria-label="Więcej">+</button>
            </div>
          </div>
          <div className="field">
            <label htmlFor="rabat">Rabat handlowy</label>
            <div className="input-group">
              <input id="rabat" className="input" inputMode="decimal" value={form.discount} onChange={(e) => set("discount", e.target.value.replace(/[^\d,.]/g, ""))} />
              <span className="suffix">%</span>
            </div>
            <span className="hint">Ustala handlowiec.</span>
          </div>
        </div>
      );
    }
    return null;
  };

  return (
    <>
      <PageHead
        title={editing ? "Edycja pozycji" : "Wycena"}
        actions={<>
          <label className="check small" title="Podgląd danych z cenników, które nie zostały jeszcze zatwierdzone">
            <input type="checkbox" checked={drafts} onChange={(e) => setDrafts(e.target.checked)} />
            <span>Cenniki robocze</span>
          </label>
          <button className="btn sm" onClick={reset}><LuRotateCcw /> {editing ? "Anuluj edycję" : "Od nowa"}</button>
        </>}
      />
      {drafts && <div className="section-gap"><Alert tone="review" title="Podgląd cenników roboczych">Wyceny z niezatwierdzonych danych mają status „Wymaga weryfikacji” i nie można ich zapisać w historii.</Alert></div>}

      {!catalog ? <Loading rows={4} /> : catalog.products.length === 0 ? (
        <Card>
          <Empty icon={<LuFileText />} title="Nie ma zatwierdzonych cenników">
            <p>Kalkulator liczy tylko z zatwierdzonych danych. Zaimportuj cennik PDF i zatwierdź go po sprawdzeniu.</p>
            <div className="row" style={{ justifyContent: "center" }}>
              <button className="btn primary" onClick={() => go("cenniki")}>Przejdź do cenników</button>
              <button className="btn" onClick={() => setDrafts(true)}>Pokaż cenniki robocze</button>
            </div>
          </Empty>
        </Card>
      ) : (
        <div className="cfg">
          <div className="cfg-left">
            {/* SCENA */}
            <section className="stage" aria-label="Podgląd i cena">
              <div className="stage-head">
                <div style={{ minWidth: 0 }}>
                  <div className="stage-title">{product ? (family?.name ?? product.name) : "Nowa moskitiera"}</div>
                  <div className="stage-sub">
                    {product && familyProducts.length > 1 && <span>{product.model_label}</span>}
                    {form.color && <span><span className="swatch" style={{ background: swatch(form.color) }} />{form.color}</span>}
                    {r?.variant_label && <span>tabela „{r.variant_label}”</span>}
                    {product && <span>cennik „{product.price_list.name}” v{product.price_list.version}, str. {product.page}</span>}
                  </div>
                </div>
                <div className="right">{calcBusy ? <Spinner /> : r && <LineStatusBadge status={r.status} />}</div>
              </div>
              <div className="stage-canvas">
                <StageDrawing hasProduct={!!product} width={W} height={H}
                  widthRange={product?.width_range_mm} heightRange={product?.height_range_mm}
                  frameColor={form.color ? swatch(form.color) : null}
                  matchedW={r && !err ? r.matched_width_m : null} matchedH={r && !err ? r.matched_height_m : null} />
              </div>
              <div className="stage-foot">
                <div className="price-hero">
                  <div className="lbl">{review ? "Kwota wymaga weryfikacji" : err ? "Nie można wycenić" : "Wartość pozycji brutto"}</div>
                  <div className={`val ${!r || err ? "placeholder" : review ? "review" : ""}`} aria-live="polite">
                    {r && !err ? <CountUp value={Number(r.line_total)} format={(n) => money(n)} /> : "0,00 zł"}
                  </div>
                  {r && !err ? <div className="per">{r.quantity} × {money(r.unit_price)}, VAT 23% w cenie</div> : (
                    <div className="stage-missing">{missing.map((m, i) => <span key={m} style={{ animationDelay: `${i * 60}ms` }}><LuCircleDashed /> {m}</span>)}</div>
                  )}
                </div>
                {W && H ? (
                  <div className="stage-stats">
                    <div className="chip-glass"><span>Powierzchnia</span><b>{((W * H) / 1e6).toLocaleString("pl-PL", { maximumFractionDigits: 2 })} m²</b></div>
                    <div className="chip-glass"><span>Obwód</span><b>{((2 * (W + H)) / 1000).toLocaleString("pl-PL", { maximumFractionDigits: 2 })} m</b></div>
                    {r && !err && <div className="chip-glass"><span>Z cennika</span><b>{meters(r.matched_width_m)} × {meters(r.matched_height_m)}</b></div>}
                  </div>
                ) : null}
              </div>
            </section>

            {err && r?.messages.filter((m) => m.level === "blad").map((m, i) => <Alert key={i} tone="danger">{m.text}</Alert>)}

            {r && !err && (
              <section className="card" aria-label="Rozbicie ceny">
                <div className="breakdown">
                  <div>
                    <h3>Parametry</h3>
                    <dl className="kv">
                      <dt>Wymiar zamówienia</dt><dd>{r.width_mm} × {r.height_mm} mm</dd>
                      <dt>Przyjęto z cennika</dt><dd>{meters(r.matched_width_m)} × {meters(r.matched_height_m)}</dd>
                      {optionRows.map((o) => [<dt key={o.code}>{o.label}</dt>, <dd key={o.code + "v"}>{o.value}</dd>])}
                      <dt>Ilość</dt><dd>{r.quantity} szt.</dd>
                    </dl>
                  </div>
                  <div>
                    <h3>Cena</h3>
                    <div className="price-lines">
                      <div className="price-line"><span>Cena z cennika</span><span>{money(r.base_price)}</span></div>
                      {r.color_surcharge && <div className="price-line"><span>Dopłata za kolor</span><span>+ {money(r.color_surcharge)}</span></div>}
                      {r.surcharges.map((s) => (
                        <div className="price-line" key={s.code}><span>{s.name} <span className="muted small">({axis(s.quantity)} {s.unit === "mb" ? "m" : unitLabel(s.unit)})</span></span><span>+ {money(s.total)}</span></div>
                      ))}
                      {r.discount_amount && Number(r.discount_amount) > 0 && <div className="price-line minus"><span>Rabat {axis(r.discount_pct)}%</span><span>− {money(r.discount_amount)}</span></div>}
                      <div className="price-line strong"><span>Cena za sztukę</span><span>{money(r.unit_price)}</span></div>
                    </div>
                  </div>
                </div>
                <div className="breakdown-foot">
                  {r.messages.filter((m) => m.level !== "blad").map((m, i) => <Alert key={i} tone={m.level === "do_weryfikacji" ? "review" : "warn"}>{m.text}</Alert>)}
                  {r.steps.length > 0 && (
                    <details className="explain">
                      <summary>Jak policzono ({r.steps.length} {plural(r.steps.length, "krok", "kroki", "kroków")})</summary>
                      <ol className="steps-list">{r.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
                    </details>
                  )}
                  {r.source.price_list_id && (
                    <div className="source-line"><LuFileText /> Źródło: cennik „{r.source.price_list_name}” v{r.source.price_list_version}, str. {r.source.page}
                      <a href={`/api/price-lists/${r.source.price_list_id}/file#page=${r.source.page}`} target="_blank" rel="noreferrer">otwórz stronę PDF</a></div>
                  )}
                </div>
              </section>
            )}
          </div>

          {/* PANEL KROKÓW */}
          <aside className="cfg-panel" aria-label="Konfiguracja">
            <div className="cfg-panel-head">
              <h2>Konfiguracja</h2>
              <span className="spacer" />
              <span className="small muted">{done.filter(Boolean).length} z 3 wymaganych</span>
            </div>
            <div className="cfg-progress"><span style={{ width: `${progress}%` }} /></div>
            <div className="cfg-steps">
              {steps.map((s, i) => {
                const locked = i > 0 && !product;
                const isOpen = open === i && !locked;
                const isDone = i < 3 && done[i];
                return (
                  <section key={i} className={`acc ${isOpen ? "open" : ""} ${isDone ? "done" : ""} ${locked ? "locked" : ""}`}>
                    <button className="acc-head" disabled={locked} aria-expanded={isOpen} onClick={() => setOpen(isOpen ? -1 : i)}>
                      <span className="acc-no">{isDone ? <LuCheck /> : i + 1}</span>
                      <span className="acc-label">
                        <span className="acc-title">{s.title}{i >= 3 && <span className="step-opt">opcjonalnie</span>}</span>
                        <span className="acc-summary">{s.summary}</span>
                      </span>
                      <LuChevronDown className="acc-chev" />
                    </button>
                    <div className="acc-body"><div className="acc-inner"><div className="acc-content">{isOpen && body(i)}</div></div></div>
                  </section>
                );
              })}
            </div>
            <div className="cfg-panel-foot">
              <button ref={addBtn} className="btn primary lg block" disabled={!r || err || calcBusy} onClick={submit}>
                {editing ? <><LuSave /> Zapisz zmiany pozycji</> : <><LuPlus /> Dodaj do koszyka{r && !err ? ` · ${money(r.line_total)}` : ""}</>}
              </button>
            </div>
          </aside>

          {r && !err && (
            <div className="mobile-bar" role="region" aria-label="Szybkie dodawanie">
              <div><div className="mb-lbl">{r.quantity} szt., brutto</div><div className="mb-val">{money(r.line_total)}</div></div>
              <button className="btn primary" disabled={calcBusy} onClick={submit}>{editing ? <><LuSave /> Zapisz</> : <><LuPlus /> Dodaj</>}</button>
            </div>
          )}
        </div>
      )}
    </>
  );
}

function DimField({ id, label, placeholder, value, onChange, range, onEnter }: {
  id: string; label: string; placeholder: string; value: string; onChange: (v: string) => void; range?: [number, number] | null; onEnter?: () => void;
}) {
  const n = Number(value);
  const out = value !== "" && range && (n < range[0] || n > range[1]);
  const pct = range && value ? Math.max(0, Math.min(100, ((n - range[0]) / (range[1] - range[0])) * 100)) : null;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="input-group">
        <input id={id} className={`input big ${out ? "invalid" : ""}`} inputMode="numeric" placeholder={placeholder} value={value}
          onKeyDown={(e) => e.key === "Enter" && onEnter?.()}
          onChange={(e) => onChange(e.target.value.replace(/[^\d]/g, "").slice(0, 5))} aria-label={`${label} w mm`} />
        <span className="suffix">mm</span>
      </div>
      {range && (
        <div className={`range-rule ${out ? "out" : ""}`} aria-hidden="true">
          <span className="rr-track">{pct !== null && <span className="rr-mark" style={{ left: `${pct}%` }} />}</span>
          <span className="rr-labels"><span>{range[0]}</span><span>{range[1]} mm</span></span>
        </div>
      )}
      {out && <span className="err">Poza zakresem cennika ({mm(range![0])} – {mm(range![1])})</span>}
    </div>
  );
}
