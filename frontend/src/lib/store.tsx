import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api } from "../api/client";
import type { CalcResponse, LineResult, Meta, PricingRequest } from "../api/types";

export interface CartItem {
  key: string;
  request: PricingRequest;
}

interface Toast {
  id: number;
  kind: "ok" | "error" | "info";
  text: string;
}

export interface ConfirmOptions {
  title: string;
  body: ReactNode;
  confirmLabel: string;
  cancelLabel?: string;
  tone?: "danger" | "default";
}

interface Store {
  meta: Meta | null;
  refreshMeta: () => Promise<void>;
  cart: CartItem[];
  cartCalc: CalcResponse | null;
  /** Wynik przeliczenia przypisany do klucza pozycji (a nie do indeksu – patrz review, pkt F1). */
  cartLines: Record<string, LineResult>;
  cartBusy: boolean;
  addToCart: (r: PricingRequest) => void;
  updateCartItem: (key: string, r: PricingRequest) => void;
  removeCartItem: (key: string) => void;
  clearCart: () => void;
  setCart: (items: PricingRequest[]) => void;
  editingKey: string | null;
  setEditingKey: (k: string | null) => void;
  toast: (text: string, kind?: Toast["kind"]) => void;
  toasts: Toast[];
  /** Okno potwierdzenia w stylu aplikacji zamiast systemowego window.confirm(). */
  confirm: (o: ConfirmOptions) => Promise<boolean>;
  confirmState: ConfirmOptions | null;
  resolveConfirm: (v: boolean) => void;
  /** szuflada koszyka */
  cartOpen: boolean;
  setCartOpen: (v: boolean) => void;
}

const Ctx = createContext<Store | null>(null);
const CART_KEY = "dama.cart.v1";

function loadCart(): CartItem[] {
  try {
    const raw = localStorage.getItem(CART_KEY);
    const data = raw ? JSON.parse(raw) : [];
    return Array.isArray(data) ? data.filter((x) => x && typeof x.key === "string" && x.request) : [];
  } catch {
    return [];
  }
}

const newKey = () => Math.random().toString(36).slice(2, 10);

export function StoreProvider({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [cart, setCartState] = useState<CartItem[]>(loadCart);
  const [calcState, setCalcState] = useState<{ keys: string[]; calc: CalcResponse } | null>(null);
  const [cartBusy, setCartBusy] = useState(false);
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [confirmState, setConfirmState] = useState<ConfirmOptions | null>(null);
  const [cartOpen, setCartOpen] = useState(false);
  const confirmResolver = useRef<((v: boolean) => void) | null>(null);
  const seq = useRef(0);

  const toast = useCallback((text: string, kind: Toast["kind"] = "ok") => {
    const id = ++seq.current;
    setToasts((t) => [...t, { id, kind, text }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), kind === "error" ? 6500 : 3500);
  }, []);

  const confirm = useCallback((o: ConfirmOptions) => {
    confirmResolver.current?.(false);
    setConfirmState(o);
    return new Promise<boolean>((resolve) => { confirmResolver.current = resolve; });
  }, []);

  const resolveConfirm = useCallback((v: boolean) => {
    confirmResolver.current?.(v);
    confirmResolver.current = null;
    setConfirmState(null);
  }, []);

  const refreshMeta = useCallback(async () => {
    try {
      setMeta(await api.meta());
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }, [toast]);

  useEffect(() => {
    refreshMeta();
  }, [refreshMeta]);

  useEffect(() => {
    try {
      localStorage.setItem(CART_KEY, JSON.stringify(cart));
    } catch {
      /* pamięć przeglądarki niedostępna – koszyk działa w sesji */
    }
    if (!cart.length) {
      setCalcState(null);
      setCartBusy(false); // poprawka: wcześniej flaga zostawała ustawiona po wyczyszczeniu koszyka w trakcie liczenia
      return;
    }
    let cancelled = false;
    const keys = cart.map((c) => c.key);
    setCartBusy(true);
    api.calculate(cart.map((c) => c.request))
      .then((r) => { if (!cancelled) setCalcState({ keys, calc: r }); })
      .catch((e) => { if (!cancelled) toast((e as Error).message, "error"); })
      .finally(() => { if (!cancelled) setCartBusy(false); });
    return () => {
      cancelled = true;
    };
  }, [cart, toast]);

  const cartLines = useMemo(() => {
    const out: Record<string, LineResult> = {};
    calcState?.keys.forEach((k, i) => { if (calcState.calc.items[i]) out[k] = calcState.calc.items[i]; });
    return out;
  }, [calcState]);

  const value = useMemo<Store>(() => ({
    meta, refreshMeta, cart, cartCalc: calcState?.calc ?? null, cartLines, cartBusy, toast, toasts, editingKey, setEditingKey,
    confirm, confirmState, resolveConfirm, cartOpen, setCartOpen,
    addToCart: (r) => setCartState((c) => [...c, { key: newKey(), request: r }]),
    updateCartItem: (key, r) => setCartState((c) => c.map((x) => (x.key === key ? { ...x, request: r } : x))),
    removeCartItem: (key) => {
      setCartState((c) => c.filter((x) => x.key !== key));
      setEditingKey((k) => (k === key ? null : k));
    },
    clearCart: () => {
      setCartState([]);
      setEditingKey(null);
    },
    setCart: (items) => setCartState(items.map((r) => ({ key: newKey(), request: r }))),
  }), [meta, refreshMeta, cart, calcState, cartLines, cartBusy, toast, toasts, editingKey, confirm, confirmState, resolveConfirm, cartOpen]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useStore(): Store {
  const s = useContext(Ctx);
  if (!s) throw new Error("StoreProvider missing");
  return s;
}
