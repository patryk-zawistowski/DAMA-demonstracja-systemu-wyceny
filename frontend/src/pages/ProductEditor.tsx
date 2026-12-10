import { useEffect, useMemo, useState } from "react";
import { LuArrowLeftRight, LuCircleCheck, LuExternalLink, LuPencil } from "react-icons/lu";
import { api } from "../api/client";
import type { Cell, ProductDetail, Surcharge } from "../api/types";
import { Alert, Badge, Card, CellStatusBadge, Loading, Modal, PageHead, PriceListStatusBadge, SeverityBadge } from "../components/ui";
import { axis, money, swatch, unitLabel } from "../lib/format";
import { useStore } from "../lib/store";

export function ProductEditorPage({ productId }: { productId: number }) {
  const { toast, confirm } = useStore();
  const [p, setP] = useState<ProductDetail | null>(null);
  const [vIdx, setVIdx] = useState(0);
  const [cell, setCell] = useState<Cell | null>(null);
  const [colorsEdit, setColorsEdit] = useState<{ id: number; text: string } | null>(null);
  const [surEdit, setSurEdit] = useState<Surcharge | null>(null);

  const load = () => api.product(productId).then(setP).catch((e) => toast(e.message, "error"));
  useEffect(() => { load(); }, [productId]); // eslint-disable-line react-hooks/exhaustive-deps

  const variant = p?.variants[vIdx];
  const grid = useMemo(() => {
    const g = new Map<string, Cell>();
    variant?.cells.forEach((c) => g.set(`${c.row_idx}:${c.col_idx}`, c));
    return g;
  }, [variant]);

  if (!p || !variant) return <Loading rows={6} />;
  const pdf = `/api/price-lists/${p.price_list.id}/file#page=${p.page}`;
  const counts = p.variants.flatMap((v) => v.cells).reduce<Record<string, number>>((a, c) => ({ ...a, [c.status]: (a[c.status] ?? 0) + 1 }), {});
  const orientSwapped = p.axis_orientation.startsWith("kolumny=wysokosc");

  const action = async (fn: () => Promise<unknown>, msg: string) => {
    try {
      await fn();
      toast(msg);
      await load();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  return (
    <>
      <PageHead
        title={p.name}
        desc={<span className="row wrap">Cennik „{p.price_list.name}” v{p.price_list.version} <PriceListStatusBadge status={p.price_list.status} /> <span>strona {p.page}, wycena z tabeli szerokość × wysokość</span></span>}
        actions={<>
          <a className="btn" href={pdf} target="_blank" rel="noreferrer"><LuExternalLink /> Strona {p.page} w PDF</a>
          {p.editable && <button className="btn" onClick={() => action(() => api.productAction(p.id, "swap-axes"), "Zamieniono osie tabeli")}><LuArrowLeftRight /> Zamień osie</button>}
          {p.editable && (counts.odczytano ?? 0) > 0 && <button className="btn primary" onClick={() => action(() => api.productAction(p.id, "confirm-cells"), "Potwierdzono poprawnie odczytane ceny")}><LuCircleCheck /> Potwierdź odczytane ({counts.odczytano})</button>}
        </>}
      />
      {!p.editable && <div style={{ marginBottom: 16 }}><Alert tone="info">Cennik nie jest roboczy – dane tylko do odczytu.</Alert></div>}
      {p.issues.filter((i) => i.status === "otwarte" && i.severity !== "info").map((i) => (
        <div key={i.id} style={{ marginBottom: 10 }}><Alert tone={i.severity === "blokujace" ? "danger" : "warn"}><SeverityBadge severity={i.severity} /> {i.message}</Alert></div>
      ))}

      <div className="grid split-editor">
        <Card bodyClass="">
          <div className="tabs">
            {p.variants.map((v, i) => (
              <button key={v.id} className={i === vIdx ? "on" : ""} onClick={() => setVIdx(i)}>
                Tabela: {v.label}
                {v.cells.some((c) => c.status === "wymaga_weryfikacji" || c.status === "blad_odczytu") && <Badge tone="review">!</Badge>}
              </button>
            ))}
          </div>
          <div className="card-body stack" style={{ gap: 14 }}>
            <div className="row wrap">
              <span className="small muted">Kolumny: <strong>{orientSwapped ? "wysokość" : "szerokość"}</strong> [m] · Wiersze: <strong>{orientSwapped ? "szerokość" : "wysokość"}</strong> [m]</span>
              <span className="spacer" />
              <div className="legend">
                <span><i style={{ background: "transparent" }} />odczytano</span>
                <span><i style={{ background: "var(--ok-soft)" }} />zatwierdzono</span>
                <span><i style={{ background: "var(--review-soft)", borderColor: "var(--review-line)" }} />do weryfikacji</span>
                <span><i style={{ background: "var(--danger-soft)", borderColor: "var(--danger-line)" }} />błąd</span>
                <span><i style={{ backgroundImage: "repeating-linear-gradient(135deg, rgba(122,130,148,0.3) 0 2px, transparent 2px 6px)" }} />zakreskowane</span>
              </div>
            </div>
            <div className="pgrid-wrap">
              <table className="pgrid">
                <thead>
                  <tr>
                    <th>wys. ↓<br />szer. →</th>
                    {p.width_axis.map((w) => <th key={w}>{axis(w)}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {p.height_axis.map((h, r) => (
                    <tr key={h}>
                      <th>{axis(h)}</th>
                      {p.width_axis.map((w, c) => {
                        const cl = grid.get(`${r}:${c}`);
                        if (!cl) return <td key={w} className="empty" title="Brak ceny w cenniku">·</td>;
                        const cls = [`s-${cl.status}`, cl.hatched ? "hatched" : "", cell?.id === cl.id ? "sel" : ""].join(" ");
                        return (
                          <td key={w} className={cls}>
                            <button onClick={() => setCell(cl)} title={`${axis(w)} × ${axis(h)} m · ${cl.status}${cl.hatched ? " · zakreskowane" : ""}${cl.note ? ` · ${cl.note}` : ""}`}>
                              {cl.amount ?? "?"}
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="small muted">Kliknij komórkę, aby zobaczyć źródło wartości, poprawić ją lub potwierdzić. Ceny brutto w zł.</div>
          </div>
        </Card>

        <div className="stack">
          <Card title="Kolory (warianty)" sub="Kolor wybrany w kalkulatorze wskazuje tabelę">
            <div className="stack" style={{ gap: 12 }}>
              {p.variants.map((v) => (
                <div key={v.id}>
                  <div className="row"><strong className="small" style={{ flex: 1 }}>Tabela „{v.label}”</strong>
                    {p.editable && <button className="btn sm ghost icon" title="Edytuj kolory" onClick={() => setColorsEdit({ id: v.id, text: v.colors.join("\n") })}><LuPencil /></button>}</div>
                  <div className="chips" style={{ marginTop: 6 }}>
                    {v.colors.length ? v.colors.map((c) => <span key={c} className="chip"><span className="swatch" style={{ background: swatch(c) }} />{c}</span>) : <span className="small" style={{ color: "var(--danger)" }}>brak kolorów – uzupełnij</span>}
                  </div>
                </div>
              ))}
            </div>
          </Card>
          <Card title="Dopłaty i usługi" bodyClass="">
            <table className="table">
              <tbody>
                {p.surcharges.length === 0 && <tr><td className="muted small">Brak dopłat w cenniku.</td></tr>}
                {p.surcharges.map((s) => (
                  <tr key={s.id} className={p.editable && s.kind !== "usluga" ? "clickable" : ""} onClick={() => p.editable && s.kind !== "usluga" && setSurEdit(s)}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{s.name}</div>
                      <div className="small muted">{s.kind === "usluga" ? "usługa – wycena indywidualna" : s.kind === "kolor_procent" ? `dopłata za kolor ${s.applies_to_color}` : `rabat: ${s.discountable === null ? "nie określono" : s.discountable ? "tak" : "nie"}`}</div>
                    </td>
                    <td className="r nowrap">
                      <div className="money" style={{ fontWeight: 600 }}>{s.unit === "procent" ? `+${s.amount}%` : `${s.amount_is_minimum ? "od " : ""}${money(s.amount)} / ${unitLabel(s.unit)}`}</div>
                      {s.kind !== "usluga" && <CellStatusBadge status={s.status} />}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
          {p.options.length > 0 && (
            <Card title="Opcje">
              {p.options.map((o) => (
                <div key={o.code} className="stack" style={{ gap: 6 }}>
                  <strong className="small">{o.label}{o.required ? " (wymagane)" : ""}</strong>
                  <div className="chips">{o.choices.map((c) => <span key={c.code} className="chip" title={c.blocked_reason ?? ""} style={c.blocked_reason ? { borderColor: "var(--review-line)", background: "var(--review-soft)" } : undefined}>{c.label}{c.is_default ? " ★" : ""}</span>)}</div>
                </div>
              ))}
            </Card>
          )}
          <Card title="Reguły wyceny" sub="Odczytane z treści cennika">
            <ul className="list-plain">
              {p.rules.map((r) => <li key={r.id}><Badge tone={r.origin === "pdf" ? "info" : "accent"}>{r.origin === "pdf" ? "PDF" : "ręcznie"}</Badge> <span className="small">{r.text}</span></li>)}
              {!p.rules.some((r) => r.code === "zaokraglenie_w_gore") && (
                <li>
                  <Alert tone="warn">Brak zasady dla wymiarów pośrednich.</Alert>
                  {p.editable && <button className="btn sm" style={{ marginTop: 8 }} onClick={async () => {
                    const ok = await confirm({
                      title: "Dodać regułę wymiarów pośrednich?",
                      body: <>Reguła: „przy wymiarach pośrednich obowiązuje cena wymiaru większego”. Cennik PDF jej nie zawiera – dodaj ją tylko wtedy, gdy na pewno obowiązuje dla produktu <strong>{p.name}</strong>. Zmiana zostanie zapisana w dzienniku jako ręczna.</>,
                      confirmLabel: "Dodaj regułę",
                    });
                    if (ok) action(() => api.productAction(p.id, "rule", { code: "zaokraglenie_w_gore", enabled: true }), "Dodano regułę");
                  }}>Dodaj regułę ręcznie…</button>}
                </li>
              )}
            </ul>
          </Card>
          {(p.notes.length > 0 || p.info_lines.length > 0 || p.captions.length > 0) && (
            <Card title="Pełna treść uwag z PDF">
              <ul className="steps-list">
                {p.info_lines.map((t, i) => <li key={"i" + i}>{t}</li>)}
                {p.notes.map((t, i) => <li key={"n" + i}>{t}</li>)}
                {p.captions.map((t, i) => <li key={"c" + i}><em>Rysunek: {t}</em></li>)}
              </ul>
            </Card>
          )}
        </div>
      </div>

      {cell && <CellModal cell={cell} p={p} onClose={() => setCell(null)} onSaved={async () => { setCell(null); await load(); }} />}
      {colorsEdit && (
        <Modal title="Kolory wariantu" onClose={() => setColorsEdit(null)}
          footer={<><button className="btn" onClick={() => setColorsEdit(null)}>Anuluj</button>
            <button className="btn primary" onClick={() => action(() => api.patchVariant(colorsEdit.id, colorsEdit.text.split("\n")), "Zapisano kolory").then(() => setColorsEdit(null))}>Zapisz</button></>}>
          <div className="field"><label>Jeden kolor w wierszu</label><textarea className="textarea" rows={8} value={colorsEdit.text} onChange={(e) => setColorsEdit({ ...colorsEdit, text: e.target.value })} /></div>
        </Modal>
      )}
      {surEdit && <SurchargeModal s={surEdit} onClose={() => setSurEdit(null)} onSaved={async () => { setSurEdit(null); await load(); }} />}
    </>
  );
}

function CellModal({ cell, p, onClose, onSaved }: { cell: Cell; p: ProductDetail; onClose: () => void; onSaved: () => void }) {
  const { toast } = useStore();
  const [amount, setAmount] = useState(cell.amount ?? "");
  const [hatched, setHatched] = useState(cell.hatched);
  const save = async (body: Record<string, unknown>, msg: string) => {
    try {
      await api.patchCell(cell.id, body);
      toast(msg);
      onSaved();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };
  const w = p.width_axis[cell.col_idx], h = p.height_axis[cell.row_idx];
  const changed = amount !== (cell.amount ?? "") || hatched !== cell.hatched;
  return (
    <Modal title={`Komórka ${axis(w)} × ${axis(h)} m`} onClose={onClose}
      footer={p.editable ? <>
        <button className="btn danger" onClick={() => save({ clear: true }, "Potwierdzono brak ceny")}>Brak ceny</button>
        <span className="spacer" />
        {changed
          ? <button className="btn primary" onClick={() => save({ amount, hatched }, "Zapisano korektę")}>Zapisz korektę</button>
          : <button className="btn success" disabled={cell.status === "zatwierdzono" || !cell.amount} onClick={() => save({ confirm: true }, "Potwierdzono wartość")}><LuCircleCheck /> Potwierdź wartość</button>}
      </> : <button className="btn" onClick={onClose}>Zamknij</button>}>
      <div className="stack" style={{ gap: 14 }}>
        <div className="row wrap"><CellStatusBadge status={cell.status} />{cell.hatched && <Badge>zakreskowane</Badge>}{cell.method === "ocr" && <Badge tone="review">OCR</Badge>}</div>
        {cell.note && <Alert tone={cell.status === "zatwierdzono" ? "info" : "review"}>{cell.note}</Alert>}
        <div className="field">
          <label>Cena brutto [zł]</label>
          <input className="input big" value={amount} disabled={!p.editable} inputMode="decimal" onChange={(e) => setAmount(e.target.value.replace(/[^\d,.]/g, ""))} autoFocus />
        </div>
        <label className="check small"><input type="checkbox" checked={hatched} disabled={!p.editable} onChange={(e) => setHatched(e.target.checked)} /> Wymiar zakreskowany (wykonanie na życzenie klienta)</label>
        <dl className="kv small">
          <dt>Odczyt z PDF</dt><dd>{cell.raw ?? "—"}</dd>
          <dt>Wartość pierwotna</dt><dd>{cell.original_amount ?? "—"}</dd>
          <dt>Źródło</dt><dd>strona {cell.page ?? "—"} {cell.bbox && <span className="muted">(x {Math.round(cell.bbox[0])}, y {Math.round(cell.bbox[1])} pt)</span>}</dd>
          <dt>Metoda</dt><dd>{cell.method === "ocr" ? "OCR" : cell.method === "text" ? "warstwa tekstowa PDF" : cell.method ?? "—"}</dd>
        </dl>
        <a className="small" href={`/api/price-lists/${p.price_list.id}/file#page=${cell.page ?? p.page}`} target="_blank" rel="noreferrer"><LuExternalLink style={{ verticalAlign: -2 }} /> Porównaj z dokumentem</a>
      </div>
    </Modal>
  );
}

function SurchargeModal({ s, onClose, onSaved }: { s: Surcharge; onClose: () => void; onSaved: () => void }) {
  const { toast } = useStore();
  const [amount, setAmount] = useState(s.amount ?? "");
  const [disc, setDisc] = useState<string>(s.discountable === null ? "null" : s.discountable ? "1" : "0");
  const save = async () => {
    try {
      await api.patchSurcharge(s.id, { amount, discountable: disc === "null" ? null : disc === "1", confirm: true });
      toast("Zapisano dopłatę");
      onSaved();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };
  return (
    <Modal title={s.name} onClose={onClose} footer={<><button className="btn" onClick={onClose}>Anuluj</button><button className="btn primary" onClick={save}>Zapisz i potwierdź</button></>}>
      <div className="stack" style={{ gap: 12 }}>
        <Alert tone="info">Treść w PDF: „{s.source_text}”</Alert>
        <div className="field"><label>Kwota {s.unit === "procent" ? "[%]" : `[zł / ${unitLabel(s.unit)}]`}</label><input className="input" value={amount} onChange={(e) => setAmount(e.target.value.replace(/[^\d,.]/g, ""))} /></div>
        <div className="field">
          <label>Czy rabat handlowy obejmuje tę dopłatę?</label>
          <select className="select" value={disc} onChange={(e) => setDisc(e.target.value)}>
            <option value="null">Nie określono w cenniku (rabat nie jest naliczany)</option>
            <option value="1">Tak</option>
            <option value="0">Nie</option>
          </select>
        </div>
      </div>
    </Modal>
  );
}
