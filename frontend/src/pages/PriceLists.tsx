import { useEffect, useRef, useState } from "react";
import { LuFileUp, LuScanText } from "react-icons/lu";
import { api } from "../api/client";
import type { PriceListSummary } from "../api/types";
import { Alert, Card, Empty, Loading, PageHead, PriceListStatusBadge, Spinner, rowLink } from "../components/ui";
import { dateTime } from "../lib/format";
import { go } from "../lib/router";
import { useStore } from "../lib/store";

export function StatusBar({ cells }: { cells: PriceListSummary["cells"] }) {
  const total = Object.values(cells).reduce((a, b) => a + (b ?? 0), 0) || 1;
  const seg = (n: number | undefined, color: string) => n ? <span style={{ width: `${(n / total) * 100}%`, background: color }} /> : null;
  return (
    <div className="progress" title={`zatwierdzono: ${cells.zatwierdzono ?? 0}, odczytano: ${cells.odczytano ?? 0}, do weryfikacji: ${cells.wymaga_weryfikacji ?? 0}, błędy: ${cells.blad_odczytu ?? 0}`}>
      {seg(cells.zatwierdzono, "var(--ok)")}{seg(cells.odczytano, "#8a9599")}{seg(cells.wymaga_weryfikacji, "var(--review)")}{seg(cells.blad_odczytu, "var(--danger)")}
    </div>
  );
}

export function PriceListsPage() {
  const { toast } = useStore();
  const [lists, setLists] = useState<PriceListSummary[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const [forceOcr, setForceOcr] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const load = () => api.priceLists().then(setLists).catch((e) => toast(e.message, "error"));
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const upload = async (file: File | undefined) => {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      toast("Wybierz plik w formacie PDF.", "error");
      return;
    }
    setBusy(true);
    try {
      const pl = await api.importPdf(file, forceOcr);
      toast(`Zaimportowano „${pl.name}” – ${pl.products} produktów. Zweryfikuj dane przed zatwierdzeniem.`);
      go(`cenniki/${pl.id}`);
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHead title="Cenniki PDF" desc="Import, analiza i zatwierdzanie cenników. Do wyceny trafiają wyłącznie dane zatwierdzone." />
      <div className="grid split-side">
        <Card title="Importuj cennik">
          <div className={`dropzone ${over ? "over" : ""}`} role="button" tabIndex={0}
            onClick={() => !busy && input.current?.click()}
            onKeyDown={(e) => e.key === "Enter" && input.current?.click()}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); upload(e.dataTransfer.files[0]); }}>
            <div className="kpi-icon">{busy ? <Spinner /> : <LuFileUp />}</div>
            <strong>{busy ? "Analiza dokumentu…" : "Upuść plik PDF lub kliknij, aby wybrać"}</strong>
            <div className="small muted" style={{ marginTop: 4 }}>{busy ? "Odczyt tabel, kreskowania, dopłat i reguł" : "Maks. 50 MB · tekst lub skan (OCR)"}</div>
            <input ref={input} type="file" accept="application/pdf,.pdf" hidden onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
          </div>
          <label className="check small" style={{ marginTop: 14 }}>
            <input type="checkbox" checked={forceOcr} onChange={(e) => setForceOcr(e.target.checked)} />
            <span><LuScanText style={{ verticalAlign: -2 }} /> Wymuś OCR (dla skanów lub PDF z uszkodzoną warstwą tekstową). Skany są wykrywane automatycznie.</span>
          </label>
          <div style={{ marginTop: 14 }}>
            <Alert tone="info">Po imporcie cennik ma status <strong>roboczy</strong>. System oznacza wartości niepewne, a zatwierdzenie jest możliwe dopiero po ich weryfikacji.</Alert>
          </div>
        </Card>

        <Card title="Zaimportowane cenniki" bodyClass="">
          {!lists ? <div className="card-body"><Loading /></div> : lists.length === 0 ? (
            <Empty icon={<LuFileUp />} title="Brak cenników"><p className="small">Zaimportuj pierwszy cennik PDF.</p></Empty>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>Dokument</th><th>Import</th><th>Analiza</th><th>Problemy</th><th>Status</th></tr></thead>
                <tbody>
                  {lists.map((p) => (
                    <tr key={p.id} {...rowLink(() => go(`cenniki/${p.id}`))}>
                      <td><strong>{p.name}</strong> <span className="muted small">v{p.version}</span><div className="small muted">{p.file_name} · {p.page_count} str. · {p.products} produktów{p.ocr_pages ? ` · OCR: ${p.ocr_pages} str.` : ""}</div></td>
                      <td className="small nowrap">{dateTime(p.imported_at)}<div className="muted">{p.imported_by}</div></td>
                      <td style={{ minWidth: 140 }}><StatusBar cells={p.cells} /><div className="small muted" style={{ marginTop: 4 }}>{p.cells_total} cen</div></td>
                      <td className="small nowrap">
                        {p.open_issues.blokujace > 0 && <div style={{ color: "var(--danger)" }}>{p.open_issues.blokujace} blokujące</div>}
                        {p.open_issues.ostrzezenie > 0 && <div style={{ color: "var(--warn)" }}>{p.open_issues.ostrzezenie} ostrzeżeń</div>}
                        {p.open_issues.blokujace + p.open_issues.ostrzezenie === 0 && <span className="muted">brak otwartych</span>}
                      </td>
                      <td><PriceListStatusBadge status={p.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
