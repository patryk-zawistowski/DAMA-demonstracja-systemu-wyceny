# Przykładowe cenniki

Cennik producenta użyty przy tworzeniu projektu (`2026-MOSKITIERY.pdf`) **nie jest publikowany**
w repozytorium – to dokument firmy, a nie część kodu.

- Aby zaimportować cennik w aplikacji, użyj modułu **Cenniki** (przeciągnij plik PDF).
- Testy, które korzystają z tego pliku, są automatycznie pomijane, gdy go tu nie ma.
  Pozostałe testy (silnik wyceny, syntetyczne PDF-y, API) działają bez niego.
- Jeśli masz plik cennika, umieść go tutaj jako `2026-MOSKITIERY.pdf`. Jest on ignorowany przez git
  (`.gitignore`), więc nie trafi przypadkiem do repozytorium.
