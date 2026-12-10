import type {
  CalcResponse, Catalog, Dashboard, Issue, Meta, PriceListDetail, PriceListSummary, PricingRequest,
  ProductDetail, QuoteDetail, QuoteSummary,
} from "./types";

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

async function request<T>(method: string, url: string, body?: unknown, form?: FormData): Promise<T> {
  const init: RequestInit = { method, headers: { "X-User": currentUser() } };
  if (form) init.body = form;
  else if (body !== undefined) {
    init.body = JSON.stringify(body);
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
  }
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch {
    throw new ApiError("Brak połączenia z serwerem aplikacji. Sprawdź, czy serwer jest uruchomiony.", 0);
  }
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  if (!res.ok) {
    const detail = (data as { detail?: string } | null)?.detail ?? `Błąd serwera (${res.status})`;
    throw new ApiError(detail, res.status);
  }
  return data as T;
}

export function currentUser(): string {
  try {
    return localStorage.getItem("dama.user") || "demo";
  } catch {
    return "demo";
  }
}

export const api = {
  meta: () => request<Meta>("GET", "/api/meta"),
  dashboard: () => request<Dashboard>("GET", "/api/dashboard"),
  priceLists: () => request<PriceListSummary[]>("GET", "/api/price-lists"),
  priceList: (id: number) => request<PriceListDetail>("GET", `/api/price-lists/${id}`),
  importPdf: (file: File, forceOcr: boolean) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("force_ocr", forceOcr ? "1" : "0");
    return request<PriceListDetail>("POST", "/api/price-lists/import", undefined, fd);
  },
  priceListAction: (id: number, action: "approve" | "deactivate" | "activate" | "new-version") =>
    request<PriceListDetail>("POST", `/api/price-lists/${id}/${action}`),
  deletePriceList: (id: number) => request<{ deleted: boolean }>("DELETE", `/api/price-lists/${id}`),
  product: (id: number) => request<ProductDetail>("GET", `/api/products/${id}`),
  productAction: (id: number, action: "swap-axes" | "confirm-cells" | "rule", body?: unknown) =>
    request<ProductDetail>("POST", `/api/products/${id}/${action}`, body ?? {}),
  patchCell: (id: number, body: Record<string, unknown>) => request("PATCH", `/api/cells/${id}`, body),
  patchSurcharge: (id: number, body: Record<string, unknown>) => request("PATCH", `/api/surcharges/${id}`, body),
  patchVariant: (id: number, colors: string[]) => request("PATCH", `/api/variants/${id}`, { colors }),
  patchIssue: (id: number, status: Issue["status"], comment?: string) => request<Issue>("PATCH", `/api/issues/${id}`, { status, comment }),
  catalog: (drafts: boolean) => request<Catalog>("GET", `/api/catalog${drafts ? "?drafts=1" : ""}`),
  calculate: (items: PricingRequest[]) => request<CalcResponse>("POST", "/api/calculate", { items }),
  quotes: (q = "") => request<QuoteSummary[]>("GET", `/api/quotes?q=${encodeURIComponent(q)}`),
  quote: (id: number) => request<QuoteDetail>("GET", `/api/quotes/${id}`),
  saveQuote: (payload: { customer: string; note: string; items: PricingRequest[] }) => request<QuoteDetail>("POST", "/api/quotes", payload),
  uploadLogo: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<Meta>("POST", "/api/branding/logo", undefined, fd);
  },
  deleteLogo: () => request<Meta>("DELETE", "/api/branding/logo"),
};
