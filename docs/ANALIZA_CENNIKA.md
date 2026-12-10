# Etap 1 – Analiza dokumentu „2026-MOSKITIERY.pdf”

Dokument ma 9 stron i ma warstwę tekstową (nie jest skanem). Każda strona to jeden produkt: tabela cen
„szerokość × wysokość” oraz uwagi i dopłaty pod tabelą. Wszystkie wartości poniżej odczytał moduł importu.
Ręcznie sprawdzono je z obrazem stron.

**Logo:** nie zostało dostarczone. Aplikacja ma przygotowane miejsce na logo, a samo logo wgrywa się
w *Ustawienia → Logo firmy*.

## 1. Produkty w dokumencie

| Str. | Produkt | Warianty tabeli (wiersze) | Szerokość [m] | Wysokość [m] | Liczba cen |
|---|---|---|---|---|---|
| 1 | Moskitiery ramkowe | standard, drewno | 0,4–1,6 (13 kolumn) | 0,4–2,2 (10 wierszy) | 244 |
| 2 | Moskitiery ramkowe – siatka ALU | standard, drewno | 0,4–1,6 | 0,4–2,2 | 244 |
| 3 | Moskitiery ramkowe – siatka PYŁEK | standard, drewno | 0,4–1,6 | 0,4–2,2 | 244 |
| 4 | Moskitiera plisowana pionowa / dachowa | mosk | 0,8–1,6 (5) | 2; 2,4 | 10 |
| 5 | Drzwi moskitierowe | drzwi, drzwi struktura | 0,6–1,4 (8) | 0,8–2,4 (9) | 144 |
| 6 | Drzwi moskitierowe – suwanka SOLID | drzwi, drzwi struktura | 0,6–2 (11) | 0,8–2,4 (9) | 198 |
| 7 | Drzwi moskitierowe – suwanka SLIM | drzwi, drzwi struktura | 1–2 (7) | 1,4–2,5 (6) | 84 |
| 8 | VELIA pionowa | BIAŁA / BRĄZ, ANTRACYT | 0,6–1,6 (9) | 0,8–2,4 (9) | 162 |
| 9 | VELIA pozioma | BIAŁA / BRĄZ | 0,6–1,5 (10) | 0,8–2,4 (9) | 90 |

**Razem: 1420 cen.** Ceny są brutto (każda strona: „Cena zawiera podatek VAT 23%”).

## 2. Struktura tabel cenowych

- Pierwszy wiersz tabeli to oś kolumn (wartości w metrach, np. 0,4 … 1,6).
- Etykieta osi wierszy (np. „0,8”) jest wycentrowana pionowo względem 1–2 pod-wierszy wariantów
  (np. *standard* / *drewno*).
- **Puste komórki:** w moskitierach ramkowych wiersze 0,4 i 0,6 mają ceny dopiero od kolumny 0,8.
  Parser przypisuje wartości do kolumn według położenia na stronie, nie według kolejności. Dzięki temu
  pierwsza cena w wierszu 0,4 (72 zł) trafia do kolumny 0,8, a nie 0,4.
- **Komórki zakreskowane** (ukośna kreska): „wykonujemy na życzenie klienta, nie ponosząc odpowiedzialności
  za funkcjonowanie”. Wykryto je z grafiki PDF (641 komórek). Kalkulator wycenia je z ostrzeżeniem.
- VELIA pozioma i plisy mają w tabeli puste pod-wiersze. Nie zawierają cen i zostały pominięte.

## 3. Zasady wyceny odczytane z dokumentu

| Zasada | Gdzie | Zastosowanie w systemie |
|---|---|---|
| „Przy wymiarach pośrednich obowiązuje cena wymiaru większego” | str. 1–3, 5–9 | zaokrąglenie wymiaru w górę do najbliższej pozycji siatki |
| „Cena zawiera podatek VAT 23%” | wszystkie | ceny brutto; netto i VAT liczone informacyjnie |
| Wymiary zakreskowane – na życzenie klienta | 1–3, 5, 6, 8, 9 | ostrzeżenie w wycenie |
| „Przy szerokości i/lub wysokości 140 cm i powyżej … falowanie siatki” | 1–3 | ostrzeżenie od 1400 mm |
| „NOWOŚĆ – KOLOR ANTRACYT +20%” | 9 | dopłata 20% od ceny z tabeli BIAŁA / BRĄZ |
| Kolor wybiera tabelę: STANDARD / DREWNO, drzwi / drzwi struktura | 1–3, 5–7 | kolor → wariant tabeli |
| Rodzaj haczyka: 0, 5, 9, 12, 15, 18, 25 mm lub sprężynki (standard) | 1–3 | wymagana opcja (bez ceny) |
| W standardzie prowadnice typu F | 7 | opcja domyślna |

### Dopłaty

| Produkt | Dopłata | Kwota | Jednostka |
|---|---|---|---|
| Ramkowe (1–3) | Koszt przykręcenia haczyków | 10 zł | kpl |
| Drzwi (5) | Dodatkowa poprzeczka | 64,00 zł | mb |
| Drzwi (5) | Wzmocnienie (plexi) | 200,00 zł | szt |
| Suwanka SOLID (6) | Dodatkowa poprzeczka | 64,00 zł | mb |
| Suwanka SLIM (7) | Dodatkowa rama – narożniki ramy (4 szt) | 95 zł | kpl |
| Suwanka SLIM (7) | Dodatkowa rama – profil pionowy, kolor standard (prowadnica F) | 48 zł | mb |
| Suwanka SLIM (7) | Dodatkowa rama – profil pionowy, kolor struktura (prowadnica F) | 84 zł | mb |

**Usługi z ceną orientacyjną** („od … zł + koszt elementów”) nie są wyceniane automatycznie, bo cennik nie
podaje ich pełnej ceny. Są to: naprawa moskitiery (od 40 zł, bez rabatu), naprawa/przeróbka (od 98,40 zł,
bez rabatu) i naprawa drzwi SOLID (50 zł + koszt elementów).

## 4. Informacje niejednoznaczne – wymagają potwierdzenia

1. **Osie tabel nie są opisane.** Dokument nie mówi, czy kolumny to szerokość, czy wysokość. Przyjęto:
   *kolumny = szerokość, wiersze = wysokość*. To pasuje do typowych wymiarów: drzwi mają szerokość 0,6–1,4 m
   i wysokość do 2,4 m. W module cenników jest przycisk „Zamień osie”.
2. **Drzwi moskitierowe, wysokość 0,8 m, wariant „drzwi”:** wartości 431, 449, **431, 449**, 467…
   Cena spada przy rosnącej szerokości, więc to prawdopodobnie błąd w cenniku. System oznaczył te komórki
   jako „wymaga weryfikacji”.
3. **VELIA pionowa:** w tabeli jest wiersz ANTRACYT, ale opis mówi „dostępna w kolorach: biały, brąz”.
   Trzeba potwierdzić dostępność antracytu.
4. **Moskitiera plisowana:** strona nie zawiera zasady „wymiarów pośrednich”. Bez potwierdzenia kalkulator
   wycenia tylko wymiary z siatki (np. 1200 × 2000 mm). Regułę można dodać ręcznie, a zmiana jest odnotowana.
5. **Plisy, „do wymiaru wnęki standardowo dodajemy 70 mm”:** nie wiadomo, czy dotyczy to szerokości, wysokości
   czy obu wymiarów. System pokazuje to zdanie jako podpowiedź, ale go nie stosuje.
6. **Rabat handlowy.** Plisy mają zapis „Od cen obowiązuje rabat handlowy jak od zwykłych moskitier”, ale
   wysokość rabatu nie jest podana. Rabat wprowadza handlowiec. Dokument nie określa też, czy rabat obejmuje
   dopłaty. Domyślnie nie obejmuje, a ustawienie można zmienić przy każdej dopłacie.
7. **Prowadnica typu Z (SLIM):** jest na rysunku i w opisie kolorów, ale bez ceny. W kalkulatorze jest
   zablokowana z komunikatem „brak ceny w cenniku”.
8. **Wymiary mniejsze niż pierwsza pozycja siatki** (np. moskitiera 300 mm): cennik ich nie opisuje.
   Kalkulator przyjmuje najmniejszą pozycję i oznacza wycenę jako „wymaga weryfikacji”.
9. **Dodatkowa poprzeczka (mb):** długość wpisuje handlowiec. Domyślnie podpowiadana jest szerokość drzwi.

## 5. Czego brakuje w dokumentacji

- Logo firmy DAMA Chojnice.
- Wysokości rabatów handlowych i zasad ich naliczania.
- Ceny prowadnicy typu Z.
- Pełnych cen usług naprawy (podane są tylko kwoty „od”).
- Ograniczeń technologicznych poza siatką cennika (np. minimalne wymiary, proporcje).
- Cen akcesoriów i części zamiennych („koszt elementów”).
