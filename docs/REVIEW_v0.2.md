# Code review i zmiany: wersje 0.2–0.3

## 0.3.2 – poprawki

- **Okna dialogowe na podstronach** (szczegóły komórki ceny, akceptacja uwag, edycja kolorów) oraz dolny pasek z kwotą
  na telefonie mogły się pojawiać poza ekranem. Przyczyna: animacja wejścia strony zostawiała na treści `transform`,
  przez co elementy `position: fixed` pozycjonowały się względem treści, a nie ekranu. Poprawka: animacja
  z `fill-mode: backwards`, a okna renderowane portalem bezpośrednio w `<body>`.
- **Pamięć podręczna przeglądarki** (0.3.1): pliki interfejsu mają w adresie skrót zawartości (`app.js?v=…`),
  a `index.html` jest wysyłany z `Cache-Control: no-cache`.
- Piktogram VELIA: moskitiera rolowana (wcześniej ramka).

## 0.3.0 – design v3 „Grafit” (nowy interfejs)

Całkowicie nowy interfejs zamiast typowego panelu administracyjnego.

- **Motyw:** ciemne, studyjne wnętrze w kolorze profili (RAL 7016) z delikatną fakturą siatki moskitiery w tle. Jedynym akcentem jest żółć miarki. Bahnschrift (DIN) dla nagłówków i kwot.
- **Nawigacja:** pływająca szyna po lewej z przesuwanym wskaźnikiem aktywnej sekcji. Koszyk z licznikiem i sumą jest zawsze pod ręką. Na telefonie szyna zamienia się w dolny pasek.
- **Kalkulator jako konfigurator:**
  - **scena:** moskitiera stoi na podłodze studia w kolorze profilu, z siatką, poświatą, cieniem i liniami wymiarowymi; przy zmianie wymiarów płynnie zmienia proporcje;
  - **kwota:** duży licznik, który „przelicza się” animacją; przed wyceną pokazuje, czego brakuje;
  - **kroki:** akordeon z paskiem postępu; ukończony krok zwija się do podsumowania („1180 × 1450 mm”), a następny otwiera się sam po wyborze produktu i koloru; Enter przechodzi między polami wymiarów;
  - **dodawanie:** po kliknięciu „Dodaj do koszyka” żółta kropka leci do ikony koszyka, a ikona „podskakuje”.
- **Koszyk:** szuflada wysuwana z prawej, dostępna z każdego widoku. Ma miniatury typów i kolorów, ilości, edycję pozycji (wraca do kalkulatora) i sumę z animowanym licznikiem.
- **Pulpit:** powitanie z datą, kafle „Co wyceniamy?” z piktogramami (otwierają kalkulator z produktem) i liczniki wskaźników.
- **Animacje:** wejście strony, kolejne pojawianie się sekcji, przesuwany wskaźnik nawigacji, rozwijanie kroków, liczniki, okna i szuflada ze sprężystym ruchem, połysk na przycisku głównym. Wszystkie wyłącza systemowe ustawienie „ogranicz ruch” (`prefers-reduced-motion`).
- **Dokument wyceny** zostaje białą kartką do druku. Na ciemnym tle wygląda jak podgląd wydruku.

Bez zmian w logice wyceny i w API: dotyczy to wyłącznie frontendu (plus numer wersji).

---


## 0.2.1 – dopracowanie v2 (czytelność kalkulatora)

| Obszar | 0.2.0 | 0.2.1 |
|---|---|---|
| Kwota w kalkulatorze | wynik w osobnej karcie pod rysunkiem; na ekranie 1440×900 kwota była niewidoczna bez przewijania | jeden przypięty **panel wyceny**: kwota na górze, rysunek, rozbicie ceny; przycisk „Dodaj do koszyka” zawsze widoczny na dole panelu |
| Pusty stan | „Uzupełnij parametry” | lista **czego brakuje** do wyceny (szerokość, wysokość, kolor, wymagane opcje) |
| Wybór produktu | przyciski z tekstem | kafle z **piktogramami typów** (ramkowa, drzwiowa, plisowana, rolowana, przesuwna – rozpoznawane po nazwie z cennika) |
| Kolor | lista rozwijana | **próbki kolorów** pogrupowane według tabel cen, z dopłatą procentową przy próbce |
| Opcje (np. mocowanie) | lista rozwijana | przyciski; pozycje bez ceny wyłączone z opisem |
| Wymiary | pola + tekst zakresu | duże pola + **miarka zakresu** z pozycją wpisanej wartości |
| Kroki | numer zawsze | numer zmienia się w ✓ po uzupełnieniu; kroki niedostępne przed wyborem produktu są wyszarzone |
| Koszyk | lista kart | tabela z nagłówkami (ilość, za sztukę, wartość), „Dodaj kolejną pozycję”, klient i uwagi pod listą, suma po prawej |
| Telefon / tablet | panel wyceny pod długim formularzem | dolny pasek z kwotą i przyciskiem „Dodaj”; menu zwijane od 1100 px (wcześniej ucinało „Ustawienia” na tablecie) |
| Panel główny | przycisk „Nowa wycena” | sekcja **„Co wyceniamy?”** – kafel typu otwiera kalkulator z wybranym produktem; usunięte „Na skróty” (dublowały menu) |
| Po dodaniu pozycji | formularz czyszczony | produkt, kolor i opcje zostają, kursor wraca do szerokości – szybkie wpisywanie wielu okien |

Poprawka znaleziona przy testach 0.2.1: reguła siatki kalkulatora nadpisywała wersję mobilną (dwie kolumny na telefonie) – reguły dla wąskich ekranów są teraz na końcu arkusza.

---


Zakres: cały frontend (React + TypeScript) oraz warstwa HTTP, baza i serwis wycen w backendzie.
Silnik wyceny (`pricing/engine.py`) i importer PDF przejrzałem pod kątem interfejsu z API. Ich logiki nie zmieniałem.

## 1. Nowy design (v2)

| Obszar | v0.1 | v0.2 |
|---|---|---|
| Kierunek | ogólny panel SaaS: granatowy pasek boczny, niebieski akcent | „warsztat”: antracyt RAL 7016 (kolor profili), żółć miarki jako jedyny akcent, chłodna szarość siatki |
| Nawigacja | ciemny pasek boczny 252 px | górny pasek; koszyk z liczbą pozycji i sumą zawsze widoczny |
| Typografia | Segoe UI | Bahnschrift (DIN, jest w każdym Windows 10/11) dla nagłówków, kwot i wymiarów; Segoe UI dla tekstu. Fonty systemowe, więc działa offline |
| Kalkulator | formularz + karta wyniku | **rysunek wymiarowy na żywo**: proporcjonalna moskitiera w kolorze ramy, faktura siatki, linie wymiarowe, wymiar dopasowany w cenniku, obrys maksymalnego zakresu, czerwone wymiary poza zakresem, powierzchnia i obwód |
| Suma | ciemny gradient | „taśma miarki”: żółte pole z podziałką |
| Panel główny | duży baner + 4 kafelki + 4 karty KPI | jeden pasek wskaźników (z licznikiem rzeczy do sprawdzenia w cennikach), ostatnie wyceny z klientem, lista cenników, skróty |
| Potwierdzenia | systemowe `window.confirm()` | okno w stylu aplikacji z opisem skutków (`store.confirm()`) |
| Edytor cen | jasne nagłówki | nagłówki osi w antracycie, jak w drukowanym cenniku |
| Dostępność | wiersze tabel tylko na kliknięcie myszą | wiersze-linki obsługują Enter i spację; widoczny fokus; `aria-current` w nawigacji; `prefers-reduced-motion` |

Nowe trasy:
- `#/kalkulator/produkt/{id}`: przycisk „Wyceń ten produkt” w bazie produktów otwiera kalkulator z wybranym produktem.
- `#/kalkulator/koszyk`: przycisk koszyka w górnym pasku przewija do koszyka.

## 2. Błędy znalezione i poprawione

### Backend

| # | Waga | Problem | Poprawka |
|---|---|---|---|
| B1 | **wysoka** | **Stored XSS przez logo SVG.** `POST /api/branding/logo` przyjmuje SVG, a `GET /api/branding/logo` serwuje go z originu aplikacji. SVG z `<script>` otwarty bezpośrednio wykonuje kod z pełnym dostępem do API. Przy `DAMA_HOST=0.0.0.0` może go wgrać każdy w sieci. | Odpowiedź logo ma nagłówki `Content-Security-Policy: default-src 'none'; … sandbox` oraz `X-Content-Type-Options: nosniff` (`api/routes.py`). Test: `test_svg_logo_served_with_csp`. |
| B2 | **wysoka** | **CSRF.** API nie ma logowania, `POST /api/price-lists/{id}/approve` i `/products/{id}/confirm-cells` nie wymagają treści, a `body()` czyta JSON bez sprawdzania `Content-Type`. Dowolna strona otwarta u handlowca może wysłać formularz na `http://127.0.0.1:8000/api/...` i np. potwierdzić komórki cennika albo zapisać wycenę. | `SameOriginMiddleware` (`main.py`): żądania zmieniające dane z nagłówkiem `Origin` innym niż adres serwera dostają 403. Żądania bez `Origin` (curl, testy) przechodzą. Test: `test_cross_origin_writes_are_blocked`. |
| B3 | średnia | **Numeracja wycen.** `_next_number` liczył `COUNT(*)+1` w transakcji `BEGIN` (deferred). Dwa równoległe zapisy (kilka stanowisk w sieci) mogły odczytać ten sam numer. Kolumna ma `UNIQUE`, więc kończyło się to błędem 500. Przy przyszłym usuwaniu wycen numery by się powtarzały. | `BEGIN IMMEDIATE` w `Database.tx()` oraz `MAX(numer)+1` zamiast `COUNT` (`db/connection.py`, `services/quote_service.py`). |

### Frontend

| # | Waga | Problem | Poprawka |
|---|---|---|---|
| F1 | średnia | **Koszyk pokazywał ceny przy złych pozycjach.** Wyniki były przypisane po indeksie (`calc.items[i]`). Po usunięciu pozycji, do czasu odpowiedzi serwera, kolejne pozycje pokazywały kwoty sąsiadów. | Wynik jest przypisany do klucza pozycji (`store.cartLines[key]`). |
| F2 | średnia | **Dopłata w mb z przecinkiem dawała `NaN`.** Pole przyjmuje przecinek, a `Number("1200,5")` zwraca `NaN`, więc do serwera trafiało `"NaN"`. | Normalizacja przecinka przed przeliczeniem mm → m. |
| F3 | niska | Wyczyszczenie koszyka w trakcie przeliczania zostawiało `cartBusy = true`. | Flaga jest zerowana przy pustym koszyku. |
| F4 | niska | Starsze żądanie kalkulacji gasiło wskaźnik ładowania nowszego. | `setCalcBusy(false)` tylko dla aktualnego żądania. |
| F5 | niska | Szybkie przełączanie „cenniki robocze” mogło pokazać katalog z poprzedniego ustawienia. | Anulowanie przestarzałych odpowiedzi (kalkulator, produkty). |
| F6 | niska | Opcje w wyniku sklejano w „a: b” i rozcinano `split(": ")`, co psuło się przy dwukropku w nazwie. | Struktura `{label, value}`. |
| F7 | niska | Usunięcie logo bez obsługi błędu (nieobsłużone odrzucenie Promise). | `try/catch` i komunikat. |
| F8 | niska | Usunięcie edytowanej pozycji koszyka zostawiało kalkulator w trybie edycji nieistniejącej pozycji. | `removeCartItem` / `clearCart` czyszczą `editingKey`. |
| F9 | niska | `loadCart()` ufał zawartości `localStorage`, więc uszkodzony wpis wywracał aplikację. | Filtrowanie niepoprawnych elementów. |

## 3. Rekomendacje (niezmienione w tej wersji)

1. **Logowanie i uprawnienia.** `X-User` jest dowolnym tekstem od klienta (to znana decyzja z v0.1). Przed udostępnieniem w sieci firmowej trzeba to zastąpić logowaniem. Wtedy B2 można oprzeć na tokenie CSRF lub ciasteczku `SameSite=Strict`.
2. **Wyszukiwanie w historii.** Znaki `%` i `_` w polu wyszukiwania działają jak symbole wieloznaczne `LIKE`. Warto je escapować (`ESCAPE '\'`).
3. **Import PDF.** Plik jest w całości czytany do pamięci (`await f.read()`) przed sprawdzeniem rozmiaru. Przy limicie 50 MB to akceptowalne, ale lepiej czytać strumieniowo z limitem.
4. **`quote_service.dashboard`** liczy `SUM(CAST(total AS REAL))`, ale wynik nie jest używany. Można usunąć, bo i tak suma na REAL byłaby niezgodna z precyzją Decimal.
5. **Testy frontendu.** Nie ma żadnych. Na start warto dodać Vitest dla `toRequest`/`fromRequest` (konwersja mm/mb) i `store` (koszyk).
6. **Pakiet JS** (~295 kB) w większości tworzy React. Przy pracy lokalnej to bez znaczenia.

## 4. Weryfikacja

- Frontend zbudowany (`node build.mjs`). Wynik jest w `frontend/dist`, więc Node.js nadal nie jest potrzebny do uruchomienia.
- Typy sprawdzone kompilatorem TypeScript (strict, `noUnusedLocals`) bez błędów. W środowisku przeglądu nie było `@types/react`, dlatego użyto przybliżonej deklaracji Reacta: logika i typy aplikacji są sprawdzone, atrybuty JSX nie. **Przed wdrożeniem uruchom `npm install && npm run typecheck`.**
- Interfejs przeklikany w Chromium (1440 px i 390 px) na serwerze z przykładowymi danymi: pulpit, kalkulator (pusty, poprawny, poza zakresem), koszyk, okno potwierdzenia, cenniki, historia, menu mobilne. Bez błędów w konsoli.
- Backend: zmienione pliki się kompilują, a zapytanie numeracji sprawdzone na SQLite. **Testy pytest (84 + 2 nowe) trzeba uruchomić u siebie: `scripts\run_tests.bat`.** W środowisku przeglądu nie było zależności serwera (starlette, uvicorn).
