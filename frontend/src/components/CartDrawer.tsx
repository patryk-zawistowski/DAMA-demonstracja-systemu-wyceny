import { useEffect, useState, type CSSProperties } from "react";
import { LuPencil, LuSave, LuShoppingCart, LuTrash2, LuX } from "react-icons/lu";
import { api } from "../api/client";
import type { Catalog } from "../api/types";
import { money, plural, swatch } from "../lib/format";
import { CountUp } from "../lib/motion";
import { go } from "../lib/router";
import { useStore } from "../lib/store";
import { ProductGlyph, glyphKind } from "./ProductGlyph";
import { Alert, LineStatusBadge, Spinner } from "./ui";

/** Koszyk wysuwany z prawej strony – dostępny z każdego widoku. */
export function CartDrawer() {
  const store = useStore();
  const [closing, setClosing] = useState(false);
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [customer, setCustomer] = useState("");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const t = store.cartCalc?.totals;

  useEffect(() => {
    // nazwy opcji i dopłat; drafts=1, bo pozycja może pochodzić z podglądu cennika roboczego
    api.catalog(true).then(setCatalog).catch(() => setCatalog(null));
  }, []);

  const close = () => {
    setClosing(true);
    setTimeout(() => { setClosing(false); store.setCartOpen(false); }, 260);
  };

  useEffect(() => {
    const on = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const save = async () => {
    setSaving(true);
    try {
      const q = await api.saveQuote({ customer, note, items: store.cart.map((c) => c.request) });
      store.toast(`Zapisano wycenę ${q.number}`);
      store.clearCart();
      setCustomer("");
      setNote("");
      close();
      go(`historia/${q.id}`);
    } catch (e) {
      store.toast((e as Error).message, "error");
    } finally {
      setSaving(false);
    }
  };

  const setQty = (key: string, q: number) => {
    const item = store.cart.find((c) => c.key === key);
    if (item) store.updateCartItem(key, { ...item.request, quantity: Math.max(1, Math.min(10000, q)) });
  };

  const edit = (key: string) => {
    store.setEditingKey(key);
    close();
    go("kalkulator");
  };

  return (
    <>
      <div className={`drawer-backdrop ${closing ? "closing" : ""}`} onClick={close} />
      <aside className={`drawer ${closing ? "closing" : ""}`} role="dialog" aria-modal="true" aria-label="Koszyk wyceny">
        <div className="drawer-head">
          <div>
            <h2>Koszyk</h2>
            <div className="small muted">
              {store.cart.length ? `${store.cart.length} ${plural(store.cart.length, "pozycja", "pozycje", "pozycji")}, ${t?.pieces ?? "…"} szt.` : "nie ma jeszcze pozycji"}
            </div>
          </div>
          <span className="spacer" />
          {store.cartBusy && <Spinner />}
          {store.cart.length > 0 && (
            <button className="btn sm ghost danger" onClick={async () => {
              if (await store.confirm({ title: "Wyczyścić koszyk?", body: `Usuniesz ${store.cart.length} ${plural(store.cart.length, "pozycję", "pozycje", "pozycji")}. Zapisane wyceny w historii zostaną bez zmian.`, confirmLabel: "Wyczyść koszyk", tone: "danger" })) store.clearCart();
            }}><LuTrash2 /> Wyczyść</button>
          )}
          <button className="btn icon ghost" onClick={close} aria-label="Zamknij koszyk"><LuX /></button>
        </div>

        <div className="drawer-body">
          {store.cart.length === 0 ? (
            <div className="cart-empty">
              <div className="kpi-icon"><LuShoppingCart /></div>
              <strong>Koszyk jest pusty</strong>
              <div>Skonfiguruj moskitierę w kalkulatorze i dodaj ją tutaj. Wiele pozycji zapiszesz jako jedną wycenę.</div>
              <button className="btn primary" onClick={() => { close(); go("kalkulator"); }}>Otwórz kalkulator</button>
            </div>
          ) : store.cart.map((c, i) => {
            const r = store.cartLines[c.key];
            const p = catalog?.products.find((x) => x.id === c.request.product_id);
            const opts = p?.options.map((o) => o.choices.find((x) => x.code === c.request.options[o.code])?.label).filter(Boolean).join(", ");
            const surch = c.request.surcharges.map((s) => p?.surcharges.find((x) => x.code === s.code)?.name ?? s.code).join(", ");
            return (
              <div key={c.key} className={`cart-item ${store.editingKey === c.key ? "editing" : ""} ${r?.status === "blad" ? "has-error" : ""}`} style={{ "--i": i } as CSSProperties}>
                <div className="cart-thumb">
                  <ProductGlyph kind={glyphKind(p?.family || r?.product_name || "")} size={30} />
                  <span className="swatch" style={{ background: swatch(c.request.color) }} />
                </div>
                <div style={{ minWidth: 0 }}>
                  <div className="cart-name">{r?.product_name || p?.name || `Produkt #${c.request.product_id}`}</div>
                  <div className="cart-meta">
                    <span className="num">{c.request.width_mm} × {c.request.height_mm} mm</span>
                    <span>{c.request.color}</span>
                    {opts && <span>{opts}</span>}
                    {surch && <span>{surch}</span>}
                    {Number(c.request.discount_pct) ? <span>rabat {c.request.discount_pct}%</span> : null}
                  </div>
                  {r && r.status !== "ok" && (
                    <div style={{ marginTop: 6 }}>
                      <LineStatusBadge status={r.status} /> {r.status === "blad" && <span className="small" style={{ color: "var(--danger)" }}>{r.messages.find((m) => m.level === "blad")?.text}</span>}
                    </div>
                  )}
                  <div className="cart-ctrl">
                    <div className="qty">
                      <button onClick={() => setQty(c.key, c.request.quantity - 1)} aria-label="Mniej">−</button>
                      <input value={c.request.quantity} aria-label={`Ilość, pozycja ${i + 1}`} onChange={(e) => setQty(c.key, parseInt(e.target.value.replace(/\D/g, "") || "1", 10))} />
                      <button onClick={() => setQty(c.key, c.request.quantity + 1)} aria-label="Więcej">+</button>
                    </div>
                    <button className="btn sm icon ghost" title="Edytuj w kalkulatorze" aria-label={`Edytuj pozycję ${i + 1}`} onClick={() => edit(c.key)}><LuPencil /></button>
                    <button className="btn sm icon ghost danger" title="Usuń pozycję" aria-label={`Usuń pozycję ${i + 1}`} onClick={() => store.removeCartItem(c.key)}><LuTrash2 /></button>
                  </div>
                </div>
                <div className="cart-price">
                  <span className="money">{money(r?.line_total)}</span>
                  <span className="muted">{money(r?.unit_price)} / szt.</span>
                </div>
              </div>
            );
          })}
        </div>

        {store.cart.length > 0 && (
          <div className="drawer-foot">
            <div className="grid grid-2" style={{ gap: 10 }}>
              <div className="field"><label htmlFor="klient">Klient</label><input id="klient" className="input" value={customer} onChange={(e) => setCustomer(e.target.value)} placeholder="opcjonalnie" /></div>
              <div className="field"><label htmlFor="uwagi">Uwagi</label><input id="uwagi" className="input" value={note} onChange={(e) => setNote(e.target.value)} placeholder="np. termin montażu" /></div>
            </div>
            {t?.messages.map((m, i) => <Alert key={i} tone={t.status === "blad" ? "danger" : "review"}>{m}</Alert>)}
            <div className={`total-box ${t?.status === "blad" ? "muted-box" : t?.status === "do_weryfikacji" ? "review-box" : ""}`}>
              <div>
                <div className="lbl">Razem brutto</div>
                <div className="val"><CountUp value={t?.total ? Number(t.total) : null} format={(n) => money(n)} /></div>
              </div>
              <div className="sub">netto {money(t?.net)}<br />VAT {t?.vat_rate ?? 23}% {money(t?.vat)}</div>
            </div>
            <button className="btn dark lg block" disabled={saving || store.cartBusy || !t || t.status === "blad"} onClick={save}>
              {saving ? <Spinner /> : <LuSave />} Zapisz wycenę
            </button>
          </div>
        )}
      </aside>
    </>
  );
}
