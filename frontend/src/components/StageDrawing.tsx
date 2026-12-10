import { useEffect, useId, useRef, useState } from "react";
import { reducedMotion } from "../lib/motion";

/** Płynne przejście liczb (wymiary rysunku) – wszystkie elementy SVG przesuwają się razem. */
function useTween(target: { w: number; h: number; mw: number; mh: number }, duration = 650) {
  const [v, setV] = useState(target);
  const cur = useRef(target);
  const key = `${target.w}|${target.h}|${target.mw}|${target.mh}`;
  useEffect(() => {
    if (reducedMotion()) { cur.current = target; setV(target); return; }
    const from = { ...cur.current };
    const start = performance.now();
    let raf = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - start) / duration);
      const e = 1 - Math.pow(1 - p, 4);
      const next = {
        w: from.w + (target.w - from.w) * e, h: from.h + (target.h - from.h) * e,
        mw: from.mw + (target.mw - from.mw) * e, mh: from.mh + (target.mh - from.mh) * e,
      };
      cur.current = next;
      setV(next);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return v;
}

function shade(hex: string, amt: number): string {
  const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(hex);
  if (!m) return hex;
  const c = [m[1], m[2], m[3]].map((x) => parseInt(x, 16)).map((x) => Math.max(0, Math.min(255, Math.round(amt > 0 ? x + (255 - x) * amt : x * (1 + amt)))));
  return `#${c.map((x) => x.toString(16).padStart(2, "0")).join("")}`;
}

/**
 * Scena konfiguratora: moskitiera „stoi” na podłodze studia, w kolorze profilu, z siatką,
 * cieniem i liniami wymiarowymi. Skala odnosi się do maksymalnego wymiaru z cennika.
 */
export function StageDrawing({
  width, height, widthRange, heightRange, frameColor, matchedW, matchedH, hasProduct,
}: {
  width: number | null;
  height: number | null;
  widthRange?: [number, number] | null;
  heightRange?: [number, number] | null;
  frameColor: string | null;
  matchedW?: string | null;
  matchedH?: string | null;
  hasProduct: boolean;
}) {
  const uid = useId().replace(/:/g, "");
  const VB_W = 680, VB_H = 420;
  const FLOOR = 372;
  const AREA_W = 420, AREA_H = 310;

  const hasDims = !!(width && height);
  const maxW = Math.max(widthRange?.[1] ?? 1500, width ?? 0);
  const maxH = Math.max(heightRange?.[1] ?? 2000, height ?? 0);
  const t = useTween({
    w: hasDims ? width! : maxW * 0.62,
    h: hasDims ? height! : maxH * 0.62,
    mw: maxW, mh: maxH,
  });
  const scale = Math.min(AREA_W / t.mw, AREA_H / t.mh);
  const w = t.w * scale, h = t.h * scale;
  const gw = t.mw * scale, gh = t.mh * scale;
  const cx = VB_W / 2 - 40;              // środek (lekko w lewo – z prawej wymiar wysokości)
  const x = cx - w / 2, y = FLOOR - h;
  const gx = cx - gw / 2;

  const outW = !!(width && widthRange && (width < widthRange[0] || width > widthRange[1]));
  const outH = !!(height && heightRange && (height < heightRange[0] || height > heightRange[1]));
  const base = frameColor ?? "#4b5358";
  const prof = Math.max(7, Math.min(15, Math.min(w, h) * 0.055));
  const dimY = FLOOR + 26;
  const dimX = x + w + 30;
  const ok = hasProduct;

  return (
    <svg viewBox={`0 0 ${VB_W} ${VB_H}`} role="img"
      aria-label={hasDims ? `Moskitiera ${width} na ${height} mm` : "Podgląd moskitiery"}>
      <defs>
        <linearGradient id={`prof-${uid}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={shade(base, 0.35)} />
          <stop offset="0.45" stopColor={base} />
          <stop offset="1" stopColor={shade(base, -0.35)} />
        </linearGradient>
        <linearGradient id={`glass-${uid}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.16" />
          <stop offset="0.5" stopColor="#ffffff" stopOpacity="0.03" />
          <stop offset="1" stopColor="#ffffff" stopOpacity="0.08" />
        </linearGradient>
        <pattern id={`mesh-${uid}`} width="3.2" height="3.2" patternUnits="userSpaceOnUse">
          <path d="M0 0.4H3.2M0.4 0V3.2" stroke="#c9d1d4" strokeWidth="0.35" opacity="0.55" />
        </pattern>
        <radialGradient id={`halo-${uid}`}>
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.16" />
          <stop offset="1" stopColor="#ffffff" stopOpacity="0" />
        </radialGradient>
        <filter id={`blur-${uid}`} x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="9" /></filter>
        <marker id={`tick-${uid}`} viewBox="0 0 10 10" refX="5" refY="5" markerWidth="10" markerHeight="10" orient="auto">
          <path d="M2 8 8 2" stroke="currentColor" strokeWidth="1.6" />
        </marker>
      </defs>

      {/* obrys maksymalnego wymiaru z cennika */}
      {ok && (
        <g opacity="0.9">
          <rect x={gx} y={FLOOR - gh} width={gw} height={gh} fill="none" stroke="rgba(255,255,255,0.16)" strokeDasharray="5 6" rx="2" />
          <text className="grid-snap" x={gx + gw} y={FLOOR - gh - 8} textAnchor="end">maks. {Math.round(t.mw)} × {Math.round(t.mh)} mm</text>
        </g>
      )}

      {/* poświata za produktem – odcina ciemne profile od tła sceny */}
      <ellipse cx={cx} cy={y + h / 2} rx={w * 0.95 + 40} ry={h * 0.75 + 30} fill={`url(#halo-${uid})`} />

      {/* cień na podłodze */}
      <ellipse cx={cx} cy={FLOOR + 4} rx={w * 0.62 + 10} ry={9} fill="#000" opacity="0.55" filter={`url(#blur-${uid})`} />

      {/* moskitiera */}
      <g opacity={hasDims ? 1 : 0.4} style={{ transition: "opacity 0.5s" }}>
        <rect x={x} y={y} width={w} height={h} fill={`url(#mesh-${uid})`} />
        <rect x={x} y={y} width={w} height={h} fill={`url(#glass-${uid})`} />
        <rect x={x + prof / 2} y={y + prof / 2} width={Math.max(0, w - prof)} height={Math.max(0, h - prof)}
          fill="none" stroke={`url(#prof-${uid})`} strokeWidth={prof} />
        <rect x={x} y={y} width={w} height={h} fill="none" stroke="rgba(0,0,0,0.45)" strokeWidth="1" />
        <rect x={x + prof} y={y + prof} width={Math.max(0, w - 2 * prof)} height={Math.max(0, h - 2 * prof)} fill="none" stroke="rgba(0,0,0,0.35)" strokeWidth="1" />
        {/* refleks światła na profilu */}
        <line x1={x + 2} x2={x + w - 2} y1={y + 1.5} y2={y + 1.5} stroke="rgba(255,255,255,0.35)" strokeWidth="1" />
      </g>

      {!ok && (
        <text x={cx} y={y + h / 2} textAnchor="middle" dominantBaseline="middle" className="grid-snap" style={{ fontSize: 15 }}>
          wybierz rodzaj moskitiery
        </text>
      )}

      {/* wymiar szerokości */}
      {hasDims && (
        <g style={{ color: outW ? "var(--danger)" : "var(--tape)" }}>
          <line className={`dim-line ${outW ? "out" : ""}`} x1={x} x2={x} y1={FLOOR + 6} y2={dimY + 7} />
          <line className={`dim-line ${outW ? "out" : ""}`} x1={x + w} x2={x + w} y1={FLOOR + 6} y2={dimY + 7} />
          <line className={`dim-line ${outW ? "out" : ""}`} x1={x} x2={x + w} y1={dimY} y2={dimY} markerStart={`url(#tick-${uid})`} markerEnd={`url(#tick-${uid})`} />
          <rect x={x + w / 2 - 50} y={dimY - 11} width="100" height="22" rx="6" fill="#1a1e21" />
          <text className={`dim-text ${outW ? "out" : ""}`} x={x + w / 2} y={dimY + 1} textAnchor="middle" dominantBaseline="middle">{width} mm</text>
          {matchedW && <text className="grid-snap" x={x + w / 2} y={dimY + 26} textAnchor="middle">cennik: {matchedW.replace(".", ",")} m</text>}
        </g>
      )}
      {/* wymiar wysokości */}
      {hasDims && (
        <g style={{ color: outH ? "var(--danger)" : "var(--tape)" }}>
          <line className={`dim-line ${outH ? "out" : ""}`} x1={x + w + 6} x2={dimX + 7} y1={y} y2={y} />
          <line className={`dim-line ${outH ? "out" : ""}`} x1={x + w + 6} x2={dimX + 7} y1={FLOOR} y2={FLOOR} />
          <line className={`dim-line ${outH ? "out" : ""}`} x1={dimX} x2={dimX} y1={y} y2={FLOOR} markerStart={`url(#tick-${uid})`} markerEnd={`url(#tick-${uid})`} />
          <text className={`dim-text ${outH ? "out" : ""}`} x={dimX + 12} y={y + h / 2 - 2} dominantBaseline="middle">{height} mm</text>
          {matchedH && <text className="grid-snap" x={dimX + 12} y={y + h / 2 + 18} dominantBaseline="middle">cennik: {matchedH.replace(".", ",")} m</text>}
        </g>
      )}
    </svg>
  );
}
