# System wycen moskitier – konfigurator i import cenników PDF

Aplikacja do wyceny moskitier na podstawie firmowych cenników PDF. Odczytuje tabele cen z dokumentu,
prowadzi pracownika przez weryfikację danych, a potem wycenia pojedyncze produkty i całe zamówienia
w konfiguratorze z podglądem produktu. Przy każdej kwocie pokazuje, z której strony i tabeli cennika pochodzi.

> **Projekt demonstracyjny (v0.3.2)** przygotowany dla producenta moskitier DAMA Chojnice na podstawie
> jego cennika 2026. Kod udostępniony do wglądu jako portfolio – zobacz [Licencja](#licencja).
> Autor: **Patryk Zawistowski – NetForge**.

![Konfigurator wyceny](docs/screenshots/06-konfigurator-wynik.jpg)

---

## Najważniejsze funkcje

- **Import cenników PDF** – tabele „szerokość × wysokość”, warianty kolorystyczne, dopłaty (szt. / kpl / mb / %),
  opcje i zasady zapisane w treści cennika. Skany obsługuje OCR (Tesseract, język polski).
- **Weryfikacja przed użyciem** – wątpliwe wartości trafiają do weryfikacji; cennika nie da się zatwierdzić,
  dopóki problemy nie są rozstrzygnięte. Korekta ceny zachowuje oryginalną wartość z PDF.
- **Konfigurator wyceny** – scena z podglądem produktu, który płynnie zmienia proporcje i kolor, kroki
  konfiguracji, animowana kwota, rozbicie ceny i opis „jak policzono”.
- **Koszyk i historia** – wiele pozycji, suma netto / VAT / brutto, numerowane wyceny, dokument do druku.
  Zapisana wycena jest niezmienna – przechowuje migawkę danych i wersję silnika.
- **Wersjonowanie cenników** – zatwierdzony cennik jest tylko do odczytu; zmiany powstają w nowej wersji.
- **Działa lokalnie** – jeden plik bazy SQLite, uruchomienie jednym plikiem `start.bat`, bez internetu.

Weryfikacja na prawdziwym dokumencie: cennik 2026 (9 stron, 9 produktów) odczytany w całości – 1420 cen.

---

## Zrzuty ekranu

| | |
|---|---|
| ![Pulpit](docs/screenshots/01-pulpit.jpg) **Pulpit** – szybki start wyceny, wskaźniki, ostatnie wyceny | ![Start konfiguratora](docs/screenshots/02-konfigurator-start.jpg) **Konfigurator** – scena produktu i kroki; program podpowiada, czego brakuje |
| ![Wymiary](docs/screenshots/03-konfigurator-wymiary.jpg) **Wymiary** – miarka zakresu z cennika, obrys maksymalnego wymiaru | ![Kolory](docs/screenshots/04-konfigurator-kolory.jpg) **Kolor profilu** – próbki pogrupowane według tabel cen |
| ![Rozbicie ceny](docs/screenshots/07-konfigurator-rozbicie-ceny.jpg) **Rozbicie ceny** – kroki obliczenia i źródło w PDF | ![Poza zakresem](docs/screenshots/08-konfigurator-poza-zakresem.jpg) **Walidacja** – wymiar spoza cennika blokuje wycenę |
| ![Koszyk](docs/screenshots/10-koszyk.jpg) **Koszyk** – wysuwany panel, suma netto / VAT / brutto | ![Dokument wyceny](docs/screenshots/12-dokument-wyceny.jpg) **Dokument wyceny** – wydruk / PDF z podstawą wyceny |
| ![Szczegóły cennika](docs/screenshots/15-cennik-szczegoly.jpg) **Cennik PDF** – produkty, stan odczytu, wersje | ![Problemy i uwagi](docs/screenshots/16-cennik-problemy-i-uwagi.jpg) **Problemy z importu** – np. spadek ceny przy większym wymiarze |
| ![Edytor tabeli cen](docs/screenshots/18-edytor-tabeli-cen.jpg) **Edytor tabeli cen** – statusy komórek, kreskowanie, reguły | ![Komórka ceny](docs/screenshots/19-szczegoly-komorki-ceny.jpg) **Komórka ceny** – wartość z PDF, korekta, porównanie z dokumentem |

Wersja mobilna:

<p>
  <img src="docs/screenshots/21-telefon-pulpit.jpg" width="260" alt="Pulpit na telefonie">
  <img src="docs/screenshots/22-telefon-konfigurator.jpg" width="260" alt="Konfigurator na telefonie">
</p>

Pozostałe zrzuty: [`docs/screenshots`](docs/screenshots).

---

## Rozwiązania techniczne

- **Parser tabel z pozycji słów**, nie z wykrywania linii – puste komórki na początku wiersza nie przesuwają cen
  do złych kolumn. Kreskowanie komórek („wykonujemy na życzenie klienta”) wykrywane z grafiki wektorowej PDF.
- **Wspólny format wyniku importu** – kolejne układy cenników dodaje się jako nowe parsery bez zmian w reszcie systemu.
- **Silnik wyceny oddzielony od bazy i interfejsu**, obliczenia na `Decimal` z zaokrągleniem do grosza;
  każdy wynik zawiera kroki obliczenia i źródło (cennik, wersja, strona).
- **Serwer przelicza wycenę przy zapisie** – nie ufa kwotom z przeglądarki; wyceny z niezatwierdzonych danych
  nie mogą trafić do historii.
- **Bezpieczeństwo**: blokada żądań z obcych stron (CSRF) w middleware, nagłówki CSP i `nosniff` dla logo SVG,
  transakcje `BEGIN IMMEDIATE` przy numeracji wycen.
- **Interfejs bez zewnętrznych bibliotek UI** – animacje (interpolacja wymiarów rysunku SVG, liczniki kwot,
  lot pozycji do koszyka) na `requestAnimationFrame` i Web Animations API, z obsługą `prefers-reduced-motion`.
- **Wersjonowanie zasobów** – build dopisuje skrót zawartości do adresów plików, więc aktualizacja jest widoczna
  od razu, bez czyszczenia pamięci podręcznej.

Szczegóły: [`docs/ARCHITEKTURA.md`](docs/ARCHITEKTURA.md), analiza dokumentu źródłowego:
[`docs/ANALIZA_CENNIKA.md`](docs/ANALIZA_CENNIKA.md), przegląd kodu i zmiany: [`docs/REVIEW_v0.2.md`](docs/REVIEW_v0.2.md).

---

## Technologie

| Warstwa | Technologie |
|---|---|
| Serwer | Python 3.11+, Starlette, Uvicorn |
| Import PDF | pdfplumber, Tesseract OCR (pytesseract), OpenCV, Pillow |
| Baza danych | SQLite z migracjami (schemat zgodny z PostgreSQL) |
| Interfejs | React 19, TypeScript, esbuild, react-icons |
| Testy | pytest – 86 przypadków |

---

## Uruchomienie (Windows)

Wymagania: **Python 3.11+** (przy instalacji zaznacz „Add python.exe to PATH”).
Opcjonalnie **Tesseract OCR** z językiem polskim – tylko dla zeskanowanych cenników.
Node.js nie jest potrzebny – interfejs jest zbudowany w `frontend/dist`.

1. Sklonuj repozytorium albo pobierz ZIP.
2. Uruchom **`start.bat`**. Przy pierwszym uruchomieniu powstanie środowisko `.venv`
   i zainstalują się zależności (ok. 1–2 min).
3. Aplikacja otworzy się pod adresem <http://127.0.0.1:8000>.
4. W module **Cenniki** zaimportuj cennik PDF, sprawdź zgłoszone uwagi i zatwierdź cennik.

> Cennik producenta nie jest dołączony do repozytorium. Testy, które go wymagają, są wtedy pomijane –
> zobacz [`data/samples/README.md`](data/samples/README.md).

Konfiguracja (opcjonalnie): skopiuj `.env.example` jako `.env`.

| Zmienna | Domyślnie | Opis |
|---|---|---|
| `DAMA_HOST` | `127.0.0.1` | `0.0.0.0` udostępnia aplikację w sieci lokalnej |
| `DAMA_PORT` | `8000` | port serwera |
| `DAMA_DATA_DIR` | `data` | baza, pliki PDF, logo |
| `TESSERACT_CMD` | wykrywany | ścieżka do `tesseract.exe` |
| `DAMA_OCR_LANG` | `pol` | język OCR |

### Praca z kodem

```bat
:: testy backendu
scripts\run_tests.bat

:: frontend (Node.js 20+)
cd frontend
npm install
npm run build       :: wynik w frontend\dist
npm run watch       :: przebudowa przy zmianach
npm run typecheck   :: kontrola typów

:: analiza cennika z wiersza poleceń (bez zapisu do bazy)
cd backend
..\.venv\Scripts\python -m app.cli analyze sciezka\do\cennika.pdf
```

---

## Struktura projektu

```
├── start.bat                 uruchomienie (Windows)
├── backend/
│   ├── app/
│   │   ├── api/              trasy HTTP
│   │   ├── core/             konfiguracja
│   │   ├── importer/         odczyt PDF (tekst + OCR), wykrywanie tabel i reguł
│   │   ├── pricing/          silnik wyceny
│   │   ├── services/         cenniki, katalog, wyceny
│   │   └── db/               połączenie i migracje SQLite
│   └── tests/                pytest
├── frontend/
│   ├── src/                  React + TypeScript (strony, komponenty, animacje)
│   └── dist/                 zbudowany interfejs
├── data/                     baza, zaimportowane PDF-y, logo (tworzone przy starcie)
├── docs/                     architektura, analiza cennika, przegląd kodu, zrzuty ekranu
└── scripts/                  testy, build frontendu, build EXE (PyInstaller)
```

---

## Plan rozwoju

- konta użytkowników i uprawnienia,
- program dla klientów producenta: samodzielne wyceny i składanie zamówień,
- ewidencja zamówień z danymi firmy, dokumenty PDF, zestawienia,
- połączenie z produkcją: automatyczne przekazywanie zleceń i obliczenia produkcyjne.

---

## Licencja

Copyright © 2026 Patryk Zawistowski – NetForge. Wszelkie prawa zastrzeżone.
Kod jest udostępniony wyłącznie do wglądu w celach prezentacji portfolio – zobacz [`LICENSE`](LICENSE).
> **Projekt demonstracyjny (v0.3.2), wersja poglądowa.** Przygotowany z własnej inicjatywy
> autora na podstawie cennika producenta moskitier DAMA Chojnice, aby pokazać działanie systemu
> na prawdziwych danych. Autor nie współpracuje z firmą DAMA, a projekt nie jest jej oficjalnym
> oprogramowaniem. Nazwa firmy i dane z cennika zostały użyte wyłącznie w celach prezentacji.
> Autor: **Patryk Zawistowski – NetForge**.

---

## English summary

A quoting system for insect-screen manufacturers. It imports PDF price lists (text layer or OCR scans),
lets staff review and approve the extracted data, and then prices single items and whole orders in an
animated product configurator, showing for every amount the exact page and table of the price list it came from.
Backend: Python (Starlette, pdfplumber, Tesseract, SQLite). Frontend: React 19 + TypeScript.
86 automated tests. Demo project prepared for a real manufacturer's 2026 price list (1420 prices, 9 products).
