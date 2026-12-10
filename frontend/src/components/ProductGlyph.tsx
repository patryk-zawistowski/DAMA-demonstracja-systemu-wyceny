/**
 * Piktogramy typów moskitier (rysunek liniowy). Typ rozpoznawany po nazwie rodziny z cennika,
 * więc działa także dla cenników importowanych w przyszłości – nieznany typ dostaje ramkę okienną.
 */
export type GlyphKind = "ramka" | "drzwi" | "plisa" | "rolowana" | "przesuwna";

export function glyphKind(name: string): GlyphKind {
  const n = name.toLowerCase();
  if (/drzwi/.test(n)) return "drzwi";
  if (/plis/.test(n)) return "plisa";
  if (/rol|velia/.test(n)) return "rolowana"; // VELIA = moskitiera rolowana (wg cennika)
  if (/przesuw/.test(n)) return "przesuwna";
  return "ramka";
}

export function ProductGlyph({ kind, size = 44 }: { kind: GlyphKind; size?: number }) {
  const mesh = (x: number, y: number, w: number, h: number) => {
    const lines = [];
    for (let i = x + 4; i < x + w; i += 4) lines.push(<line key={`v${i}`} x1={i} x2={i} y1={y} y2={y + h} />);
    for (let j = y + 4; j < y + h; j += 4) lines.push(<line key={`h${j}`} x1={x} x2={x + w} y1={j} y2={j} />);
    return <g strokeWidth="0.5" opacity="0.35">{lines}</g>;
  };
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true" className="glyph">
      {kind === "ramka" && <>
        <rect x="9" y="6" width="30" height="36" rx="1" />
        {mesh(11, 8, 26, 32)}
        <path d="M14 4v4M34 4v4M14 40v4M34 40v4" strokeWidth="1.6" />
      </>}
      {kind === "drzwi" && <>
        <rect x="12" y="3" width="24" height="42" rx="1" />
        {mesh(14, 5, 20, 38)}
        <path d="M12 26h24" />
        <path d="M31 22v8" strokeWidth="2.4" strokeLinecap="round" />
      </>}
      {kind === "plisa" && <>
        <rect x="6" y="6" width="36" height="36" rx="1" />
        <path d="M10 9l3 4-3 4 3 4-3 4 3 4-3 4 3 4M17 9l3 4-3 4 3 4-3 4 3 4-3 4 3 4M24 9l3 4-3 4 3 4-3 4 3 4-3 4 3 4" strokeWidth="1.2" />
        {mesh(29, 8, 11, 32)}
        <path d="M28 8v32" strokeWidth="2.2" />
      </>}
      {kind === "rolowana" && <>
        <rect x="8" y="4" width="32" height="8" rx="2" />
        <path d="M10 12v32M38 12v32M10 44h28" />
        {mesh(12, 12, 24, 30)}
      </>}
      {kind === "przesuwna" && <>
        <rect x="5" y="8" width="22" height="32" rx="1" />
        <rect x="21" y="8" width="22" height="32" rx="1" />
        {mesh(7, 10, 18, 28)}
        <path d="M30 24h8M34 20l4 4-4 4" strokeWidth="1.6" />
      </>}
    </svg>
  );
}
