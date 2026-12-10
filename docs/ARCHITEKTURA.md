# Etap 2 – Architektura systemu

## Wybór technologii

| Warstwa | Technologia | Uzasadnienie |
|---|---|---|
| Backend | **Python 3.11+, Starlette + Uvicorn** | Starlette to rdzeń FastAPI (ten sam serwer ASGI, routing i obsługa plików). Warstwa HTTP jest celowo cienka, a logika leży w `services/` i `pricing/`. Przejście na FastAPI (automatyczna dokumentacja OpenAPI) wymaga tylko zamiany modułu `api/routes.py`. |
| Przetwarzanie PDF | **pdfplumber** (tekst, pozycje, grafika), **Tesseract** (OCR, język polski), **OpenCV** (przygotowanie skanu) | pdfplumber podaje współrzędne każdego słowa i linii, co jest potrzebne do mapowania tabel i wykrywania kreskowania. |
| Baza | **SQLite** (WAL) z migracjami SQL | Zero konfiguracji na stanowisku. Schemat jest zgodny z PostgreSQL. Kwoty są zapisane jako tekst dziesiętny (bez typu float). |
| Frontend | **React 19 + TypeScript**, budowany **esbuild** | Bez ciężkiej konfiguracji. Zbudowany frontend to statyczne pliki serwowane przez backend, więc stanowisko potrzebuje tylko Pythona. |
| Obliczenia | `decimal.Decimal`, ROUND_HALF_UP do 0,01 zł | Wymóg precyzji finansowej. |
| EXE | PyInstaller (`scripts/build_exe.bat`) | Ścieżki danych obsługują tryb „frozen”. |

## Moduły

```
backend/app/
├── core/config.py          konfiguracja (.env), ścieżki, tryb EXE
├── db/                     połączenie, transakcje, migracje (migrations/*.sql)
├── importer/               ► MODUŁ IMPORTU PDF (niezależny od bazy i HTTP)
│   ├── page_reader.py        słowa + pozycje (tekst lub OCR), ukośne linie
│   ├── grid_parser.py        rozpoznanie siatki szer.×wys., warianty, kreskowanie, naprawa OCR
│   ├── text_sections.py      tytuł, uwagi (*), linie informacyjne, DOPŁATY
│   ├── rules.py              kolory → warianty, opcje, reguły wyceny (z tekstem źródłowym)
│   ├── validation.py         monotoniczność cen, luki, braki
│   └── pdf_importer.py       orkiestracja → ImportResult
├── pricing/                ► SILNIK KALKULACYJNY (czysty Python, bez I/O)
│   ├── models.py             PricingProduct, PricingRequest
│   └── engine.py             price_line(), order_totals()
├── services/               logika biznesowa: cenniki (cykl życia), katalog, wyceny
├── api/routes.py           REST/JSON
├── cli.py                  import/analiza z wiersza poleceń
└── main.py                 aplikacja ASGI + serwowanie frontendu
frontend/src/
├── api/                    typy i klient HTTP
├── components/             Layout, komponenty UI
├── lib/                    store (koszyk, toasty), router, formatowanie
└── pages/                  Pulpit, Kalkulator, Produkty, Cenniki, Edytor produktu, Historia, Wycena, Ustawienia
```

## Przepływ danych i statusy

```
PDF ─► importer ─► cennik ROBOCZY (status komórek: odczytano / wymaga_weryfikacji / blad_odczytu)
                     │  korekty, potwierdzenia, akceptacja problemów (z komentarzem) – zapis w audit_log
                     ▼
               ZATWIERDZONY (niezmienny) ─► kalkulator ─► koszyk ─► wycena w historii (migawka JSON)
                     │
                     ├─ „Nowa wersja do edycji” ─► kopia robocza v+1 ─► zatwierdzenie ─► poprzednia wersja NIEAKTYWNA
                     └─ historyczne wyceny wskazują na swoją wersję cennika i przechowują pełny wynik obliczeń
```

Zasady bezpieczeństwa danych:

- Zatwierdzić cennik można dopiero, gdy żadna komórka nie ma statusu „wymaga weryfikacji” lub „błąd odczytu”,
  a każdy problem blokujący i ostrzeżenie zostały rozstrzygnięte.
- Silnik nie podaje kwoty przy błędzie. Wycenę na danych niezatwierdzonych oznacza jako „do weryfikacji”.
  Takiej wyceny nie da się zapisać w historii.
- Przy zapisie wycena jest przeliczana po stronie serwera. Dane z przeglądarki nie są przyjmowane bez sprawdzenia.

## Schemat bazy danych (001_init.sql)

| Tabela | Rola |
|---|---|
| `price_list` | dokument, wersja, status (robocza / zatwierdzony / nieaktywny), hash pliku, raport stron |
| `product` | produkt z cennika: rodzina, model, strona, osie (JSON), uwagi |
| `price_variant` | wiersz-wariant tabeli (np. standard / drewno) z listą kolorów |
| `price_cell` | cena: wiersz, kolumna, kwota, **wartość pierwotna z PDF**, kreskowanie, status, strona, bbox |
| `surcharge` | dopłaty i usługi: kwota, jednostka, rodzaj, rabatowanie (tak / nie / nie określono) |
| `product_option` | opcje wyboru (haczyki, prowadnice) wraz z blokadami |
| `pricing_rule` | reguły wyceny z tekstem źródłowym; pochodzenie: `pdf` lub `recznie` |
| `import_issue` | problemy z importu i ich rozstrzygnięcia (kto, kiedy, komentarz) |
| `quote`, `quote_item` | wyceny: dane wejściowe, wynik silnika, wersja silnika, migawka |
| `audit_log` | dziennik zmian (aktor, encja, akcja, szczegóły) |

## Rozszerzalność (plan etapów)

| Etap | Co dodać | Gdzie |
|---|---|---|
| Kolejne rodzaje produktów i metody wyceny | nowe `pricing_method` (np. cena za m², cena stała) | `pricing/engine.py` – rozgałęzienie wg metody; kolumna `product.pricing_method` już istnieje |
| Inne układy PDF | kolejne parsery (np. tabele z ramkami, wielostronicowe) | `importer/` – wspólny wynik `ImportResult` |
| Oferty PDF z logo | generator dokumentów (reportlab / HTML→PDF) z danych `quote.snapshot` | nowy moduł `documents/` |
| Baza klientów, zamówienia | tabele `customer`, `order`; `quote.customer` → FK | migracja `002_*.sql` |
| Konta i uprawnienia | logowanie, role (handlowiec / kierownik / administrator) | middleware w `main.py`; identyfikator użytkownika już trafia do `audit_log` (nagłówek `X-User`) |
| Wiele stanowisk | `DAMA_HOST=0.0.0.0` (dostęp z sieci firmowej) lub PostgreSQL | `db/connection.py` – wymiana sterownika |
| Rabaty | tabela zasad rabatowych (klient / grupa / produkt) | `pricing/` – nowy etap kalkulacji przed sumą |
| Raporty, eksport Excel | zapytania na `quote_item`; eksport openpyxl | `services/reports.py` |
| Integracja ERP | REST API już istnieje; webhooki / eksport | `api/` |
