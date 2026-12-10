import { useEffect, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { LuCircleAlert, LuCircleCheck, LuInfo, LuTriangleAlert, LuX } from "react-icons/lu";
import type { CellStatus, LineStatus, PriceListStatus, Severity } from "../api/types";

type Tone = "ok" | "warn" | "review" | "danger" | "info" | "accent" | "dark" | "";

export function Badge({ tone = "", children, dot }: { tone?: Tone; children: ReactNode; dot?: boolean }) {
  return <span className={`badge ${tone}`}>{dot && <span className="dot" />}{children}</span>;
}

const LINE: Record<LineStatus, [Tone, string]> = {
  ok: ["ok", "Poprawna"],
  ostrzezenie: ["warn", "Z ostrzeżeniem"],
  do_weryfikacji: ["review", "Wymaga weryfikacji"],
  blad: ["danger", "Błąd wyceny"],
};
export function LineStatusBadge({ status }: { status: LineStatus }) {
  const [t, l] = LINE[status] ?? ["", status];
  return <Badge tone={t} dot>{l}</Badge>;
}

const CELL: Record<CellStatus, [Tone, string]> = {
  odczytano: ["info", "Odczytano"],
  wymaga_weryfikacji: ["review", "Wymaga weryfikacji"],
  zatwierdzono: ["ok", "Zatwierdzono"],
  blad_odczytu: ["danger", "Błąd odczytu"],
};
export function CellStatusBadge({ status }: { status: CellStatus }) {
  const [t, l] = CELL[status] ?? ["", status];
  return <Badge tone={t} dot>{l}</Badge>;
}

const PL: Record<PriceListStatus, [Tone, string]> = {
  robocza: ["review", "Roboczy"],
  zatwierdzony: ["ok", "Zatwierdzony, aktywny"],
  nieaktywny: ["", "Nieaktywny"],
};
export function PriceListStatusBadge({ status }: { status: PriceListStatus }) {
  const [t, l] = PL[status] ?? ["", status];
  return <Badge tone={t} dot>{l}</Badge>;
}

const SEV: Record<Severity, [Tone, string]> = {
  blokujace: ["danger", "Blokujące"],
  ostrzezenie: ["warn", "Ostrzeżenie"],
  info: ["info", "Informacja"],
};
export function SeverityBadge({ severity }: { severity: Severity }) {
  const [t, l] = SEV[severity] ?? ["", severity];
  return <Badge tone={t}>{l}</Badge>;
}

export function Alert({ tone, title, children }: { tone: "ok" | "warn" | "review" | "danger" | "info"; title?: ReactNode; children?: ReactNode }) {
  const Icon = tone === "ok" ? LuCircleCheck : tone === "danger" ? LuCircleAlert : tone === "info" ? LuInfo : LuTriangleAlert;
  return (
    <div className={`alert ${tone}`} role={tone === "danger" ? "alert" : undefined}>
      <Icon />
      <div>
        {title && <strong>{title}</strong>}
        {children && <div>{children}</div>}
      </div>
    </div>
  );
}

export function Card({ title, sub, right, children, className = "", bodyClass = "card-body", footer }: {
  title?: ReactNode; sub?: ReactNode; right?: ReactNode; children?: ReactNode; className?: string; bodyClass?: string; footer?: ReactNode;
}) {
  return (
    <section className={`card ${className}`}>
      {(title || right) && (
        <div className="card-head">
          <div>
            {title && <h2>{title}</h2>}
            {sub && <div className="sub">{sub}</div>}
          </div>
          {right && <div className="right">{right}</div>}
        </div>
      )}
      {bodyClass ? <div className={bodyClass}>{children}</div> : children}
      {footer && <div className="card-foot">{footer}</div>}
    </section>
  );
}

export function Empty({ icon, title, children }: { icon: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="empty-state">
      <div className="kpi-icon">{icon}</div>
      <strong>{title}</strong>
      {children}
    </div>
  );
}

export function Spinner() {
  return <span className="spinner" aria-label="Ładowanie" />;
}

export function Loading({ rows = 3 }: { rows?: number }) {
  return (
    <div className="stack" aria-busy="true">
      {Array.from({ length: rows }).map((_, i) => <div key={i} className="skeleton" style={{ height: 64 }} />)}
    </div>
  );
}

export function Modal({ title, onClose, children, footer, width, tone }: { title: ReactNode; onClose: () => void; children: ReactNode; footer?: ReactNode; width?: number; tone?: "danger" | "default" }) {
  useEffect(() => {
    const on = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  }, [onClose]);
  // portal do <body>: okno zawsze względem ekranu, niezależnie od animacji i kontenerów strony
  return createPortal(
    <div className="popover-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${tone === "danger" ? "tone-danger" : ""}`} role="dialog" aria-modal="true" aria-label={typeof title === "string" ? title : undefined} style={width ? { width: `min(${width}px, 100%)` } : undefined}>
        <div className="card-head">
          <h3>{title}</h3>
          <div className="right"><button className="btn ghost icon" onClick={onClose} aria-label="Zamknij"><LuX /></button></div>
        </div>
        <div className="card-body">{children}</div>
        {footer && <div className="card-foot row wrap" style={{ justifyContent: "flex-end" }}>{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}

/** Wiersz tabeli działający jak link – dostępny także z klawiatury (Enter / spacja). */
export function rowLink(onOpen: () => void) {
  return {
    className: "clickable",
    tabIndex: 0,
    role: "link",
    onClick: onOpen,
    onKeyDown: (e: ReactKeyboardEvent) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        onOpen();
      }
    },
  };
}

export function PageHead({ title, desc, actions }: { title: ReactNode; desc?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {desc && <p>{desc}</p>}
      </div>
      {actions && <div className="actions">{actions}</div>}
    </div>
  );
}

export function LogoSlot({ url, light }: { url: string | null | undefined; light?: boolean }) {
  if (url) return <img src={url} alt="Logo DAMA Chojnice" />;
  return <div className={`logo-slot ${light ? "light" : ""}`} title="Wgraj logo w Ustawieniach">Miejsce na logo</div>;
}
