export function money(v: string | number | null | undefined, withCurrency = true): string {
  if (v === null || v === undefined || v === "") return "—";
  const n = typeof v === "number" ? v : Number(v);
  if (!Number.isFinite(n)) return "—";
  const s = new Intl.NumberFormat("pl-PL", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(n);
  return withCurrency ? `${s} zł` : s;
}

/** Wartość osi w metrach ("1.3") -> "1,3 m" */
export function meters(v: string | null | undefined): string {
  if (!v) return "—";
  return `${v.replace(".", ",")} m`;
}

export function axis(v: string): string {
  return v.replace(".", ",");
}

export function mm(v: number | string | null | undefined): string {
  if (v === null || v === undefined || v === "") return "—";
  return `${new Intl.NumberFormat("pl-PL").format(Number(v))} mm`;
}

export function dateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("pl-PL", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function plural(n: number, one: string, few: string, many: string): string {
  if (n === 1) return one;
  const d = n % 10, t = n % 100;
  if (d >= 2 && d <= 4 && (t < 12 || t > 14)) return few;
  return many;
}

export function unitLabel(unit: string): string {
  return ({ szt: "szt.", kpl: "kpl", mb: "mb", procent: "%" } as Record<string, string>)[unit] ?? unit;
}

const SWATCHES: [RegExp, string][] = [
  [/biał/i, "#ffffff"], [/brąz/i, "#5b3a29"], [/czarn/i, "#3a2a22"], [/antracyt/i, "#383e42"],
  [/złoty dąb/i, "#b5803d"], [/dąb/i, "#8a5a2b"], [/orzech/i, "#6b4226"], [/mahoń/i, "#6a2c1f"],
  [/winchester/i, "#a0673a"], [/bazalt/i, "#4e5754"], [/kwarc/i, "#8c8a85"], [/srebr/i, "#a5a8a6"], [/turner/i, "#9c7a54"],
];

export function swatch(color: string): string {
  for (const [re, hex] of SWATCHES) if (re.test(color)) return hex;
  return "#d0d4da";
}
