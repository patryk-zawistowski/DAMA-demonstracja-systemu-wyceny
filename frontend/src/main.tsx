import { StrictMode, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import "./styles/app.css";
import { Layout } from "./components/Layout";
import { StoreProvider } from "./lib/store";
import { useRoute } from "./lib/router";
import { DashboardPage } from "./pages/Dashboard";
import { CalculatorPage } from "./pages/Calculator";
import { ProductsPage } from "./pages/Products";
import { PriceListsPage } from "./pages/PriceLists";
import { PriceListDetailPage } from "./pages/PriceListDetail";
import { ProductEditorPage } from "./pages/ProductEditor";
import { HistoryPage } from "./pages/History";
import { QuotePage } from "./pages/Quote";
import { SettingsPage } from "./pages/Settings";

function App() {
  const route = useRoute();
  const [section, id, sub, subId] = route;
  let crumbs: ReactNode = null;
  let page: ReactNode;
  switch (section) {
    case "kalkulator":
      crumbs = null;
      page = <CalculatorPage focusCart={id === "koszyk"} initialProductId={id === "produkt" && sub ? Number(sub) : null} />;
      break;
    case "produkty":
      crumbs = null;
      page = <ProductsPage />;
      break;
    case "cenniki":
      if (id && sub === "produkt" && subId) {
        crumbs = <><a href="#/cenniki">Cenniki PDF</a> <span className="sep">/</span> <a href={`#/cenniki/${id}`}>Cennik #{id}</a> <span className="sep">/</span> <span>Produkt</span></>;
        page = <ProductEditorPage productId={Number(subId)} />;
      } else if (id) {
        crumbs = <><a href="#/cenniki">Cenniki PDF</a> <span className="sep">/</span> <span>Cennik #{id}</span></>;
        page = <PriceListDetailPage id={Number(id)} />;
      } else {
        crumbs = null;
        page = <PriceListsPage />;
      }
      break;
    case "historia":
      if (id) {
        crumbs = <><a href="#/historia">Historia wycen</a> <span className="sep">/</span> <span>Wycena</span></>;
        page = <QuotePage id={Number(id)} />;
      } else {
        crumbs = null;
        page = <HistoryPage />;
      }
      break;
    case "ustawienia":
      crumbs = null;
      page = <SettingsPage />;
      break;
    default:
      crumbs = null;
      page = <DashboardPage />;
  }
  return <Layout route={route} crumbs={crumbs}>{page}</Layout>;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <StoreProvider>
      <App />
    </StoreProvider>
  </StrictMode>,
);
