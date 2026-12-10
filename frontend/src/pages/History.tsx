import { useEffect, useState } from "react";
import { LuHistory, LuSearch } from "react-icons/lu";
import { api } from "../api/client";
import type { QuoteSummary } from "../api/types";
import { Card, Empty, LineStatusBadge, Loading, PageHead, rowLink } from "../components/ui";
import { dateTime, money } from "../lib/format";
import { go } from "../lib/router";
import { useStore } from "../lib/store";

export function HistoryPage() {
  const { toast } = useStore();
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<QuoteSummary[] | null>(null);
  useEffect(() => {
    const t = setTimeout(() => api.quotes(q).then(setRows).catch((e) => toast(e.message, "error")), 200);
    return () => clearTimeout(t);
  }, [q]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <>
      <PageHead title="Historia wycen" desc="Zapisane wyceny wraz z pełną migawką obliczeń i wersją cennika – zmiany cenników nie wpływają na historię."
        actions={<div className="input-group" style={{ width: 300 }}><input className="input" placeholder="Numer, klient lub uwagi…" value={q} onChange={(e) => setQ(e.target.value)} /><span className="suffix"><LuSearch /></span></div>} />
      <Card bodyClass="">
        {!rows ? <div className="card-body"><Loading /></div> : rows.length === 0 ? (
          <Empty icon={<LuHistory />} title={q ? "Brak wyników" : "Brak zapisanych wycen"}><p className="small">Wyceny zapisuje się z koszyka w <a href="#/kalkulator">kalkulatorze</a>.</p></Empty>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Numer</th><th>Data</th><th>Klient</th><th className="r">Pozycje</th><th>Status</th><th className="r">Wartość brutto</th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id} {...rowLink(() => go(`historia/${r.id}`))}>
                    <td><strong className="num">{r.number}</strong>{r.note && <div className="small muted">{r.note}</div>}</td>
                    <td className="nowrap">{dateTime(r.created_at)}<div className="small muted">{r.created_by}</div></td>
                    <td>{r.customer || <span className="muted">—</span>}</td>
                    <td className="r num">{r.items}</td>
                    <td><LineStatusBadge status={r.status} /></td>
                    <td className="r money"><strong>{money(r.total)}</strong></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
