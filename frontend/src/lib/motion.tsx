import { useEffect, useRef, useState } from "react";

export const reducedMotion = () =>
  typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/**
 * Licznik „przewijający” liczby od poprzedniej do nowej wartości (easeOutExpo).
 * Używany dla kwot i wskaźników – kwota wyraźnie reaguje na zmianę parametrów.
 */
export function CountUp({ value, format, duration = 700 }: { value: number | null; format: (n: number) => string; duration?: number }) {
  const [shown, setShown] = useState<number | null>(value);
  const from = useRef<number>(value ?? 0);
  useEffect(() => {
    if (value === null) { setShown(null); return; }
    if (reducedMotion()) { setShown(value); from.current = value; return; }
    const start = performance.now();
    const a = shown ?? 0;
    from.current = a;
    let raf = 0;
    const tick = (t: number) => {
      const p = Math.min(1, (t - start) / duration);
      const e = p === 1 ? 1 : 1 - Math.pow(2, -10 * p);
      setShown(a + (value - a) * e);
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value]); // eslint-disable-line react-hooks/exhaustive-deps
  return <>{shown === null ? "—" : format(shown)}</>;
}

/** Lot żółtej kropki z przycisku do ikony koszyka w nawigacji. */
export function flyToCart(from: HTMLElement | null): void {
  const target = document.getElementById("rail-cart");
  if (!from || !target) return;
  const bump = () => {
    target.classList.remove("bump");
    void target.offsetWidth; // restart animacji
    target.classList.add("bump");
  };
  if (reducedMotion()) { bump(); return; }
  const a = from.getBoundingClientRect();
  const b = target.getBoundingClientRect();
  const x0 = a.left + a.width / 2, y0 = a.top + a.height / 2;
  const x1 = b.left + b.width / 2, y1 = b.top + b.height / 2;
  const dot = document.createElement("div");
  dot.className = "fly-dot";
  dot.style.left = `${x0}px`;
  dot.style.top = `${y0}px`;
  document.body.appendChild(dot);
  const dx = x1 - x0, dy = y1 - y0;
  const anim = dot.animate([
    { transform: "translate(0, 0) scale(1)", opacity: 1 },
    { transform: `translate(${dx * 0.45}px, ${dy * 0.45 - 140}px) scale(1.4)`, opacity: 1, offset: 0.45 },
    { transform: `translate(${dx}px, ${dy}px) scale(0.4)`, opacity: 0.6 },
  ], { duration: 750, easing: "cubic-bezier(0.5, 0, 0.3, 1)" });
  anim.onfinish = () => { dot.remove(); bump(); };
}
