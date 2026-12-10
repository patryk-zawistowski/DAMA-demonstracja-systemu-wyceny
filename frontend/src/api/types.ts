export type CellStatus = "odczytano" | "wymaga_weryfikacji" | "zatwierdzono" | "blad_odczytu";
export type LineStatus = "ok" | "ostrzezenie" | "do_weryfikacji" | "blad";
export type PriceListStatus = "robocza" | "zatwierdzony" | "nieaktywny";
export type Severity = "info" | "ostrzezenie" | "blokujace";

export interface Meta {
  app_name: string;
  version: string;
  engine_version: string;
  logo_url: string | null;
}

export interface PriceListSummary {
  id: number;
  name: string;
  file_name: string;
  version: number;
  status: PriceListStatus;
  analysis_status: CellStatus;
  imported_at: string;
  imported_by: string;
  approved_at: string | null;
  approved_by: string | null;
  page_count: number;
  file_hash: string;
  parent_id: number | null;
  products: number;
  cells: Partial<Record<CellStatus, number>>;
  cells_total: number;
  open_issues: Record<Severity, number>;
  ocr_pages: number;
  pages: { page: number; method: string; product_code: string | null; words: number; message: string }[];
}

export interface Issue {
  id: number;
  price_list_id: number;
  product_id: number | null;
  severity: Severity;
  message: string;
  page: number | null;
  ref: string | null;
  status: "otwarte" | "zaakceptowane" | "rozwiazane";
  comment: string | null;
  resolved_by: string | null;
  resolved_at: string | null;
}

export interface PriceListDetail extends PriceListSummary {
  product_list: {
    id: number; code: string; name: string; family: string; model_label: string; page: number;
    cells: Partial<Record<CellStatus, number>>; open_issues: number;
  }[];
  issues: Issue[];
}

export interface Cell {
  id: number;
  row_idx: number;
  col_idx: number;
  amount: string | null;
  original_amount: string | null;
  raw: string | null;
  hatched: boolean;
  status: CellStatus;
  note: string | null;
  page: number | null;
  bbox: number[] | null;
  method: string | null;
}

export interface Surcharge {
  id: number;
  code: string;
  name: string;
  amount: string | null;
  original_amount?: string | null;
  unit: "szt" | "kpl" | "mb" | "procent" | string;
  kind: "doplata" | "usluga" | "kolor_procent";
  discountable: boolean | null;
  applies_to_color: string | null;
  amount_is_minimum: boolean | number;
  status: CellStatus;
  source_text: string;
  page?: number | null;
}

export interface Choice {
  code: string;
  label: string;
  is_default: boolean;
  surcharge_code: string | null;
  blocked_reason: string | null;
}

export interface ProductOption {
  code: string;
  label: string;
  required: boolean;
  choices: Choice[];
}

export interface Rule {
  code: string;
  text: string;
  params: Record<string, unknown>;
  origin: "pdf" | "recznie";
}

export interface ProductDetail {
  id: number;
  code: string;
  name: string;
  family: string;
  model_label: string;
  page: number;
  unit: string;
  pricing_method: string;
  width_axis: string[];
  height_axis: string[];
  axis_orientation: string;
  notes: string[];
  info_lines: string[];
  captions: string[];
  variants: { id: number; code: string; label: string; colors: string[]; cells: Cell[] }[];
  surcharges: Surcharge[];
  options: ProductOption[];
  rules: (Rule & { id: number })[];
  issues: Issue[];
  price_list: { id: number; name: string; version: number; status: PriceListStatus };
  editable: boolean;
}

export interface CatalogProduct {
  id: number;
  code: string;
  name: string;
  family: string;
  model_label: string;
  page: number;
  price_list: { id: number; name: string; version: number; status: PriceListStatus };
  width_range_mm: [number, number] | null;
  height_range_mm: [number, number] | null;
  width_axis: string[];
  height_axis: string[];
  variants: { code: string; label: string; colors: string[] }[];
  options: ProductOption[];
  surcharges: Surcharge[];
  color_surcharges: Surcharge[];
  services: Surcharge[];
  rules: Record<string, { text: string; params: Record<string, unknown>; origin: string }>;
  notes: string[];
  captions: string[];
}

export interface Catalog {
  products: CatalogProduct[];
  families: { key: string; name: string; price_list_id: number; product_ids: number[] }[];
}

export interface PricingRequest {
  product_id: number;
  color: string;
  width_mm: number | string;
  height_mm: number | string;
  quantity: number;
  options: Record<string, string>;
  surcharges: { code: string; quantity: string }[];
  discount_pct: string;
}

export interface LineResult {
  status: LineStatus;
  messages: { level: LineStatus; text: string }[];
  steps: string[];
  product_id: number | null;
  product_name: string;
  variant_label: string;
  color: string;
  width_mm: number;
  height_mm: number;
  quantity: number;
  options: Record<string, string>;
  matched_width_m: string | null;
  matched_height_m: string | null;
  hatched: boolean;
  base_price: string | null;
  color_surcharge: string | null;
  surcharges: { code: string; name: string; unit: string; quantity: string; unit_amount: string; total: string; discountable: boolean }[];
  discount_pct: string;
  discount_amount: string | null;
  unit_price: string | null;
  line_total: string | null;
  source: { price_list_id?: number; price_list_name?: string; price_list_version?: number; price_list_status?: string; page?: number };
  engine_version: string;
}

export interface Totals {
  status: LineStatus;
  total: string | null;
  net: string | null;
  vat: string | null;
  vat_rate: string | null;
  items: number;
  pieces: number;
  messages: string[];
}

export interface CalcResponse {
  items: LineResult[];
  totals: Totals;
}

export interface QuoteSummary {
  id: number;
  number: string;
  created_at: string;
  created_by: string;
  customer: string | null;
  status: LineStatus;
  total: string | null;
  note: string | null;
  items: number;
}

export interface QuoteDetail extends Omit<QuoteSummary, "items"> {
  net: string | null;
  vat: string | null;
  engine_version: string;
  snapshot: { engine_version: string; request: { items: PricingRequest[] }; result: CalcResponse };
  items: { id: number; position: number; product_id: number; price_list_id: number; request: PricingRequest; result: LineResult; line_total: string | null }[];
}

export interface Dashboard {
  price_lists: Partial<Record<PriceListStatus, number>>;
  quotes_count: number;
  active_products: number;
  recent_quotes: { id: number; number: string; created_at: string; customer: string | null; total: string | null; status: LineStatus }[];
  price_list_list: PriceListSummary[];
}
