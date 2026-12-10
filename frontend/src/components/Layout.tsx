import { type ReactNode } from "react";
import {
  LuCalculator, LuCircleAlert, LuCircleCheck, LuFileUp, LuHistory, LuInfo, LuLayoutDashboard, LuPackage, LuSettings, LuShoppingCart,
} from "react-icons/lu";
import { currentUser } from "../api/client";
import { money } from "../lib/format";
import { useStore } from "../lib/store";
import { CartDrawer } from "./CartDrawer";
import { Modal } from "./ui";

const NAV = [
  { path: "pulpit", label: "Pulpit", icon: <LuLayoutDashboard /> },
  { path: "kalkulator", label: "Wycena", icon: <LuCalculator /> },
  { path: "produkty", label: "Produkty", icon: <LuPackage /> },
  { path: "cenniki", label: "Cenniki", icon: <LuFileUp /> },
  { path: "historia", label: "Historia", icon: <LuHistory /> },
  { path: "ustawienia", label: "Ustawienia", icon: <LuSettings /> },
];
const ITEM_STEP = 66; // wysokość pozycji + odstęp – wskaźnik przesuwa się o tę wartość

export function Layout({ route, crumbs, children }: { route: string[]; crumbs: ReactNode; children: ReactNode }) {
  const { meta, cart, cartCalc, toasts, confirmState, resolveConfirm, cartOpen, setCartOpen } = useStore();
  const user = currentUser();
  const total = cartCalc?.totals.total;
  const activeIdx = NAV.findIndex((n) => n.path === route[0]);

  return (
    <div className="shell">
      <aside className="rail" aria-label="Nawigacja">
        <a className="rail-brand" href="#/pulpit" aria-label="DAMA – pulpit">
          <span className="rail-mark">{meta?.logo_url ? <img src={meta.logo_url} alt="DAMA Chojnice" /> : "D"}</span>
          <span className="rail-name">DAMA</span>
        </a>
        <nav className="rail-nav">
          <span className="rail-ind" aria-hidden="true"
            style={{ transform: `translateY(${Math.max(0, activeIdx) * ITEM_STEP}px)`, opacity: activeIdx < 0 ? 0 : 1 }} />
          {NAV.map((n) => (
            <a key={n.path} href={`#/${n.path}`} className={`rail-item ${route[0] === n.path ? "active" : ""}`}
              aria-current={route[0] === n.path ? "page" : undefined} title={n.label}>
              {n.icon}<span>{n.label}</span>
            </a>
          ))}
        </nav>
        <div className="rail-foot">
          <button id="rail-cart" className="rail-item rail-cart" onClick={() => setCartOpen(true)} title="Koszyk wyceny"
            onAnimationEnd={(e) => e.currentTarget.classList.remove("bump")}>
            <LuShoppingCart />
            {cart.length > 0 ? <span className="rail-sum">{total ? money(total).replace(",00", "") : "…"}</span> : <span>Koszyk</span>}
            {cart.length > 0 && <span className="badge-count" aria-label={`${cart.length} pozycji`}>{cart.length}</span>}
          </button>
          <div className="rail-user" title={`Użytkownik stanowiska: ${user}`}>
            <span className="avatar">{user.slice(0, 2).toUpperCase()}</span>
          </div>
        </div>
      </aside>

      <div className="main">
        <main className="content page-enter" key={route.join("/")}>
          {crumbs && <div className="crumbs">{crumbs}</div>}
          {children}
        </main>
        <footer className="app-foot">
          <span>DAMA Chojnice · system wycen moskitier</span>
          <span className="spacer" />
          <span>Wersja {meta?.version ?? "…"}</span>
          <span>Silnik wyceny {meta?.engine_version ?? "…"}</span>
        </footer>
      </div>

      {cartOpen && <CartDrawer />}

      <div className="toasts" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.kind}`} role={t.kind === "error" ? "alert" : "status"}>
            {t.kind === "error" ? <LuCircleAlert /> : t.kind === "info" ? <LuInfo /> : <LuCircleCheck />}<span>{t.text}</span>
          </div>
        ))}
      </div>

      {confirmState && (
        <Modal title={confirmState.title} tone={confirmState.tone} onClose={() => resolveConfirm(false)}
          footer={<>
            <button className="btn" onClick={() => resolveConfirm(false)}>{confirmState.cancelLabel ?? "Anuluj"}</button>
            <button className={`btn ${confirmState.tone === "danger" ? "danger-solid" : "primary"}`} onClick={() => resolveConfirm(true)} autoFocus>
              {confirmState.confirmLabel}
            </button>
          </>}>
          <div style={{ color: "var(--ink-2)" }}>{confirmState.body}</div>
        </Modal>
      )}
    </div>
  );
}
