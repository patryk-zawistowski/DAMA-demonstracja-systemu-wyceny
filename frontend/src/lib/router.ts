import { useEffect, useState } from "react";

/** Prosty router oparty o hash (#/kalkulator) – działa bez konfiguracji serwera i w wersji EXE. */
export function useRoute(): string[] {
  const read = () => (window.location.hash.replace(/^#\/?/, "") || "pulpit").split("/").filter(Boolean);
  const [route, setRoute] = useState<string[]>(read);
  useEffect(() => {
    const on = () => {
      setRoute(read());
      window.scrollTo({ top: 0 });
    };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return route;
}

export function go(path: string): void {
  window.location.hash = `#/${path.replace(/^\/+/, "")}`;
}
