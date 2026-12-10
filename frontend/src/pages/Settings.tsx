import { useRef, useState } from "react";
import { LuImageUp, LuTrash2 } from "react-icons/lu";
import { api, currentUser } from "../api/client";
import { Alert, Card, LogoSlot, PageHead } from "../components/ui";
import { useStore } from "../lib/store";

export function SettingsPage() {
  const { meta, refreshMeta, toast } = useStore();
  const input = useRef<HTMLInputElement>(null);
  const [user, setUser] = useState(currentUser());

  const upload = async (f?: File) => {
    if (!f) return;
    try {
      await api.uploadLogo(f);
      await refreshMeta();
      toast("Zapisano logo");
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  return (
    <>
      <PageHead title="Ustawienia" desc="Identyfikacja wizualna i ustawienia stanowiska." />
      <div className="grid grid-2" style={{ alignItems: "start" }}>
        <Card title="Logo firmy" sub="Wyświetlane w menu, na pulpicie i na wydrukach wycen">
          <div className="stack" style={{ gap: 14 }}>
            <div style={{ height: 96, border: "1px solid var(--line)", borderRadius: 6, display: "grid", placeItems: "center", background: "var(--surface-2)" }}>
              <div style={{ maxHeight: 64, display: "flex" }}><LogoSlot url={meta?.logo_url} light /></div>
            </div>
            {!meta?.logo_url && <Alert tone="info">Logo DAMA Chojnice nie zostało jeszcze dodane. Wgraj oficjalny plik (najlepiej SVG lub PNG z przezroczystym tłem).</Alert>}
            <div className="row">
              <button className="btn primary" onClick={() => input.current?.click()}><LuImageUp /> Wgraj logo</button>
              {meta?.logo_url && <button className="btn danger" onClick={async () => {
                try { await api.deleteLogo(); await refreshMeta(); toast("Usunięto logo"); } catch (e) { toast((e as Error).message, "error"); }
              }}><LuTrash2 /> Usuń</button>}
              <input ref={input} type="file" hidden accept=".svg,.png,.jpg,.jpeg,.webp" onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
            </div>
          </div>
        </Card>
        <Card title="Stanowisko" sub="Fundament pod konta pracowników">
          <div className="stack" style={{ gap: 12 }}>
            <div className="field">
              <label>Identyfikator użytkownika</label>
              <input className="input" value={user} onChange={(e) => setUser(e.target.value.slice(0, 64))} />
              <span className="hint">Zapisywany przy wycenach i zmianach w cennikach (dziennik zmian). W kolejnym etapie zostanie zastąpiony logowaniem i uprawnieniami.</span>
            </div>
            <div><button className="btn" onClick={() => { try { localStorage.setItem("dama.user", user || "demo"); } catch { /* */ } toast("Zapisano – odśwież stronę"); }}>Zapisz</button></div>
          </div>
        </Card>
        <Card title="Informacje o systemie">
          <dl className="kv">
            <dt>Aplikacja</dt><dd>{meta?.app_name}</dd>
            <dt>Wersja</dt><dd>{meta?.version}</dd>
            <dt>Silnik wyceny</dt><dd>{meta?.engine_version}</dd>
            <dt>Precyzja obliczeń</dt><dd>dziesiętna, zaokrąglenie do 0,01 zł</dd>
          </dl>
        </Card>
      </div>
    </>
  );
}
