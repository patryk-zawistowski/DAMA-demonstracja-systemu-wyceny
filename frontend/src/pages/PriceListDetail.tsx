import { useEffect, useMemo, useState } from "react";
import { LuArchive, LuCircleCheck, LuCopyPlus, LuExternalLink, LuFileText, LuRotateCcw, LuTrash2, LuTriangleAlert } from "react-icons/lu";
import { api } from "../api/client";
import type { Issue, PriceListDetail } from "../api/types";
import { Alert, Badge, Card, Empty, Loading, Modal, PageHead, PriceListStatusBadge, SeverityBadge } from "../components/ui";
import { dateTime, plural } from "../lib/format";
import { go } from "../lib/router";
import { useStore } from "../lib/store";
import { StatusBar } from "./PriceLists";

export function PriceListDetailPage({ id }: { id: number }) {
  const { toast, confirm } = useStore();
  const [pl, setPl] = useState<PriceListDetail | null>(null);
  const [tab, setTab] = useState<"produkty" | "problemy" | "strony">("produkty");
  const [busy, setBusy] = useState(false);
  const [acceptAll, setAcceptAll] = useState(false);

  const load = () => api.priceList(id).then(setPl).catch((e) => toast(e.message, "error"));
  useEffect(() => { load(); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  const act = async (action: "approve" | "deactivate" | "activate" | "new-version") => {
    setBusy(true);
    try {
      const r = await api.priceListAction(id, action);
      const msg = { approve: "Cennik zatwierdzony – dane są dostępne w kalkulatorze.", deactivate: "Cennik oznaczono jako nieaktywny.", activate: "Cennik ponownie aktywny.", "new-version": `Utworzono wersję roboczą v${r.version}.` }[action];
      toast(msg);
      if (action === "new-version") go(`cenniki/${r.id}`);
      else setPl(r);
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!(await confirm({ title: "Usunąć roboczy cennik?", body: "Usunięte zostaną odczytane dane i wprowadzone korekty. Tej operacji nie można cofnąć.", confirmLabel: "Usuń cennik", tone: "danger" }))) return;
    try {
      await api.deletePriceList(id);
      toast("Usunięto cennik roboczy.");
      go("cenniki");
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const issues = pl?.issues ?? [];
  const open = issues.filter((i) => i.status === "otwarte" && i.severity !== "info");
  const review = pl ? (pl.cells.wymaga_weryfikacji ?? 0) + (pl.cells.blad_odczytu ?? 0) : 0;
  const draft = pl?.status === "robocza";

  const families = useMemo(() => {
    const m = new Map<string, PriceListDetail["product_list"]>();
    for (const p of pl?.product_list ?? []) m.set(p.family, [...(m.get(p.family) ?? []), p]);
    return [...m.entries()];
  }, [pl]);

  if (!pl) return <Loading rows={5} />;

  return (
    <>
      <PageHead
        title={<span className="row wrap">{pl.name} <Badge tone="dark">v{pl.version}</Badge> <PriceListStatusBadge status={pl.status} /></span>}
        desc={<>{pl.file_name} · {pl.page_count} stron · zaimportowano {dateTime(pl.imported_at)} ({pl.imported_by}){pl.approved_at && <> · zatwierdzono {dateTime(pl.approved_at)} ({pl.approved_by})</>}</>}
        actions={<>
          <a className="btn" href={`/api/price-lists/${id}/file`} target="_blank" rel="noreferrer"><LuExternalLink /> Otwórz PDF</a>
          {draft && <button className="btn danger" onClick={remove} disabled={busy}><LuTrash2 /> Usuń</button>}
          {pl.status !== "robocza" && <button className="btn" onClick={() => act("new-version")} disabled={busy}><LuCopyPlus /> Nowa wersja do edycji</button>}
          {pl.status === "zatwierdzony" && <button className="btn" onClick={() => act("deactivate")} disabled={busy}><LuArchive /> Oznacz jako nieaktywny</button>}
          {pl.status === "nieaktywny" && pl.approved_at && <button className="btn" onClick={() => act("activate")} disabled={busy}><LuRotateCcw /> Aktywuj</button>}
          {draft && <button className="btn success" onClick={() => act("approve")} disabled={busy || open.length > 0 || review > 0}><LuCircleCheck /> Zatwierdź cennik</button>}
        </>}
      />

      {draft && (open.length > 0 || review > 0) ? (
        <div style={{ marginBottom: 18 }}>
          <Alert tone="review" title="Cennik wymaga weryfikacji przed zatwierdzeniem">
            <ul>
              {review > 0 && <li>{review} {plural(review, "komórka wymaga", "komórki wymagają", "komórek wymaga")} weryfikacji – otwórz produkt i potwierdź lub popraw wartości (oznaczone kolorem).</li>}
              {open.length > 0 && <li>{open.length} {plural(open.length, "nierozstrzygnięty problem", "nierozstrzygnięte problemy", "nierozstrzygniętych problemów")} – przejdź do zakładki „Problemy” i zaakceptuj je świadomie lub rozwiąż.</li>}
            </ul>
          </Alert>
        </div>
      ) : draft ? (
        <div style={{ marginBottom: 18 }}><Alert tone="ok" title="Cennik gotowy do zatwierdzenia.">Po zatwierdzeniu dane staną się niezmienne i trafią do kalkulatora. Poprzednia wersja tego cennika zostanie oznaczona jako nieaktywna.</Alert></div>
      ) : (
        <div style={{ marginBottom: 18 }}><Alert tone="info">Cennik {pl.status === "zatwierdzony" ? "zatwierdzony" : "nieaktywny"} – dane są tylko do odczytu. Aby wprowadzić zmiany, utwórz nową wersję (historyczne wyceny pozostaną bez zmian).</Alert></div>
      )}

      <div className="grid grid-4" style={{ marginBottom: 18 }}>
        <Card bodyClass="card-body"><div><div className="stat-label">Produkty</div><div className="stat-value">{pl.products}</div></div></Card>
        <Card bodyClass="card-body"><div style={{ width: "100%" }}><div className="stat-label">Odczytane ceny</div><div className="stat-value">{pl.cells_total}</div><StatusBar cells={pl.cells} /></div></Card>
        <Card bodyClass="card-body"><div><div className="stat-label">Do weryfikacji</div><div className="stat-value" style={{ color: review ? "var(--review)" : undefined }}>{review}</div><div className="stat-hint">komórek tabel</div></div></Card>
        <Card bodyClass="card-body"><div><div className="stat-label">Otwarte problemy</div><div className="stat-value" style={{ color: open.length ? "var(--warn)" : undefined }}>{open.length}</div><div className="stat-hint">{pl.open_issues.blokujace} blokujących · {pl.open_issues.info} informacji</div></div></Card>
      </div>

      <Card bodyClass="">
        <div className="tabs">
          <button className={tab === "produkty" ? "on" : ""} onClick={() => setTab("produkty")}>Produkty ({pl.products})</button>
          <button className={tab === "problemy" ? "on" : ""} onClick={() => setTab("problemy")}>Problemy i uwagi ({issues.length}){open.length > 0 && <Badge tone="warn">{open.length} otwarte</Badge>}</button>
          <button className={tab === "strony" ? "on" : ""} onClick={() => setTab("strony")}>Raport stron ({pl.page_count})</button>
        </div>
        {tab === "produkty" && (
          <div className="card-body stack">
            {families.map(([fam, prods]) => (
              <div key={fam}>
                <h3 style={{ fontSize: 16, marginBottom: 10 }}>{fam}</h3>
                <div className="grid grid-3">
                  {prods.map((p) => {
                    const rev = (p.cells.wymaga_weryfikacji ?? 0) + (p.cells.blad_odczytu ?? 0);
                    return (
                      <a key={p.id} className="tile" href={`#/cenniki/${id}/produkt/${p.id}`}>
                        <div className="row"><strong style={{ flex: 1 }}>{p.model_label === "wersja podstawowa" ? p.name : p.model_label}</strong><Badge>str. {p.page}</Badge></div>
                        <StatusBar cells={p.cells} />
                        <div className="row wrap small">
                          {rev > 0 ? <Badge tone="review" dot>{rev} do weryfikacji</Badge> : <Badge tone="ok" dot>ceny bez uwag</Badge>}
                          {p.open_issues > 0 && <Badge tone="warn">{p.open_issues} {plural(p.open_issues, "problem", "problemy", "problemów")}</Badge>}
                        </div>
                      </a>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        )}
        {tab === "problemy" && <IssuesList issues={issues} editable={draft} onChange={load} pl={pl} onAcceptAll={() => setAcceptAll(true)} />}
        {tab === "strony" && (
          <table className="table">
            <thead><tr><th>Strona</th><th>Metoda odczytu</th><th>Słowa</th><th>Produkt</th><th>Uwagi</th></tr></thead>
            <tbody>
              {pl.pages.map((p) => (
                <tr key={p.page}>
                  <td>{p.page}</td>
                  <td>{p.method === "ocr" ? <Badge tone="review">OCR</Badge> : p.method === "text" ? <Badge tone="ok">warstwa tekstowa</Badge> : <Badge>{p.method}</Badge>}</td>
                  <td className="num">{p.words}</td>
                  <td>{pl.product_list.find((x) => x.code === p.product_code)?.name ?? <span className="muted">—</span>}</td>
                  <td className="small">{p.message || <span className="muted">—</span>} <a href={`/api/price-lists/${id}/file#page=${p.page}`} target="_blank" rel="noreferrer">podgląd</a></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      {acceptAll && <AcceptAllModal issues={open.filter((i) => i.severity === "ostrzezenie")} onClose={() => setAcceptAll(false)} onDone={() => { setAcceptAll(false); load(); }} />}
    </>
  );
}

function IssuesList({ issues, editable, onChange, pl, onAcceptAll }: { issues: Issue[]; editable: boolean; onChange: () => void; pl: PriceListDetail; onAcceptAll: () => void }) {
  const { toast } = useStore();
  const [accepting, setAccepting] = useState<Issue | null>(null);
  const [comment, setComment] = useState("");
  const [showInfo, setShowInfo] = useState(false);
  const shown = issues.filter((i) => showInfo || i.severity !== "info");
  const prodName = (pid: number | null) => pl.product_list.find((p) => p.id === pid)?.name;
  const warnings = issues.filter((i) => i.status === "otwarte" && i.severity === "ostrzezenie").length;

  const setStatus = async (i: Issue, status: Issue["status"], c?: string) => {
    try {
      await api.patchIssue(i.id, status, c);
      setAccepting(null);
      setComment("");
      onChange();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  return (
    <div className="card-body stack" style={{ gap: 12 }}>
      <div className="row wrap">
        <label className="check small"><input type="checkbox" checked={showInfo} onChange={(e) => setShowInfo(e.target.checked)} /> Pokaż także informacje ({issues.filter((i) => i.severity === "info").length})</label>
        <span className="spacer" />
        {editable && warnings > 0 && <button className="btn sm" onClick={onAcceptAll}>Przejrzyj i zaakceptuj ostrzeżenia ({warnings})</button>}
      </div>
      {shown.length === 0 && <Empty icon={<LuCircleCheck />} title="Brak problemów do rozstrzygnięcia" />}
      {shown.map((i) => (
        <div key={i.id} className="row" style={{ alignItems: "flex-start", gap: 14, padding: "12px 14px", border: "1px solid var(--line)", borderLeft: `4px solid ${i.status !== "otwarte" ? "var(--ok)" : i.severity === "blokujace" ? "var(--danger)" : i.severity === "ostrzezenie" ? "var(--warn)" : "var(--line-strong)"}`, borderRadius: 6, background: i.status === "otwarte" && i.severity !== "info" ? "var(--surface)" : "var(--surface-2)" }}>
          <div style={{ paddingTop: 2 }}>{i.severity === "info" ? <LuFileText className="muted" /> : <LuTriangleAlert style={{ color: i.severity === "blokujace" ? "var(--danger)" : "var(--warn)" }} />}</div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div className="row wrap" style={{ marginBottom: 4 }}>
              <SeverityBadge severity={i.severity} />
              {prodName(i.product_id) && <a className="small" href={`#/cenniki/${pl.id}/produkt/${i.product_id}`}>{prodName(i.product_id)}</a>}
              {i.page && <a className="small muted" href={`/api/price-lists/${pl.id}/file#page=${i.page}`} target="_blank" rel="noreferrer">str. {i.page}</a>}
              {i.status !== "otwarte" && <Badge tone="ok">{i.status === "zaakceptowane" ? "Zaakceptowano" : "Rozwiązano"}{i.resolved_by ? ` · ${i.resolved_by}` : ""}</Badge>}
            </div>
            <div>{i.message}</div>
            {i.comment && <div className="small muted" style={{ marginTop: 4 }}>Komentarz: {i.comment}</div>}
          </div>
          {editable && i.severity !== "info" && (
            i.status === "otwarte"
              ? <button className="btn sm" onClick={() => { setAccepting(i); setComment(""); }}>Akceptuj…</button>
              : <button className="btn sm ghost" onClick={() => setStatus(i, "otwarte")}>Otwórz ponownie</button>
          )}
        </div>
      ))}
      {accepting && (
        <Modal title="Akceptacja problemu" onClose={() => setAccepting(null)}
          footer={<><button className="btn" onClick={() => setAccepting(null)}>Anuluj</button><button className="btn primary" onClick={() => setStatus(accepting, "zaakceptowane", comment)}>Akceptuj</button></>}>
          <div className="stack" style={{ gap: 12 }}>
            <Alert tone={accepting.severity === "blokujace" ? "danger" : "warn"}>{accepting.message}</Alert>
            <p className="small muted" style={{ margin: 0 }}>Akceptacja oznacza, że zapoznałeś(-aś) się z problemem i świadomie dopuszczasz dane do użycia. Problem pozostaje udokumentowany w historii cennika.
              {accepting.severity === "blokujace" && " Dla problemu blokującego komentarz jest wymagany."}</p>
            <div className="field"><label>Komentarz / uzasadnienie</label><textarea className="textarea" value={comment} onChange={(e) => setComment(e.target.value)} placeholder="np. potwierdzono z działem handlowym" /></div>
          </div>
        </Modal>
      )}
    </div>
  );
}

function AcceptAllModal({ issues, onClose, onDone }: { issues: Issue[]; onClose: () => void; onDone: () => void }) {
  const { toast } = useStore();
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      for (const i of issues) await api.patchIssue(i.id, "zaakceptowane", comment || "Zaakceptowano zbiorczo po przeglądzie");
      toast(`Zaakceptowano ${issues.length} ostrzeżeń.`);
      onDone();
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal title={`Akceptacja ostrzeżeń (${issues.length})`} onClose={onClose} width={680}
      footer={<><button className="btn" onClick={onClose}>Anuluj</button><button className="btn primary" disabled={busy} onClick={run}>Akceptuję wszystkie wymienione</button></>}>
      <div className="stack" style={{ gap: 12 }}>
        <p className="small muted" style={{ margin: 0 }}>Przeczytaj każde ostrzeżenie. Problemy blokujące wymagają indywidualnej decyzji z komentarzem.</p>
        <ol className="steps-list" style={{ maxHeight: 320, overflow: "auto" }}>{issues.map((i) => <li key={i.id}>{i.message}</li>)}</ol>
        <div className="field"><label>Wspólny komentarz</label><input className="input" value={comment} onChange={(e) => setComment(e.target.value)} placeholder="np. przejrzano z cennikiem papierowym" /></div>
      </div>
    </Modal>
  );
}
