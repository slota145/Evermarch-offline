# Dziennik decyzji

Każda istotna decyzja projektowa lub techniczna: data, decyzja, uzasadnienie, kto zdecydował.
Najnowsze na górze.

## 2026-12-09: Start projektu

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-001 | Silnik: **Godot 4.7.x** (najnowsza stabilna gałąź; wersja przypięta w CI) | Darmowy, tekstowe sceny i skrypty (dobra współpraca z Claude), eksport Android + PC z CI | Autor (ankieta) |
| D-002 | Język: **GDScript ze statycznym typowaniem**; C++ (GDExtension) tylko dla zmierzonych wąskich gardeł; bez C# | Prosty eksport na Androida, szybka iteracja | Claude (domyślne) |
| D-003 | Renderer **Mobile** | Główna platforma to telefony | Claude (domyślne) |
| D-004 | Śmierć i loot: **strefy jak w Albionie** (niebieska / żółta / czerwona / czarna) | Realne zużycie przedmiotów napędza popyt na crafting | Autor (ankieta) |
| D-005 | Progresja: **bez klas, jesteś tym, co nosisz; uczysz się przez robienie** | Każda czynność rozwija specjalizację; ekwipunek definiuje rolę | Autor (ankieta) |
| D-006 | Sterowanie: **hybryda**: joystick/WSAD lub klik, by iść + przyciski skilli, telegrafy AoE | Dobrze działa dotykiem i na PC | Autor (ankieta) |
| D-007 | Świat: **otwarty, podzielony na sektory ładowane płynnie**; sektor = jednostka terytorium | Sens dla podboju terytoriów; autor dopuszcza zmianę, jeśli okaże się niepraktyczne | Autor (opis) |
| D-008 | Rynek **osobny dla każdego miasta**, transport fizyczny | Różnice cen między miastami tworzą handel | Claude (z wizji autora) |
| D-009 | Symulacja oddzielona od prezentacji, tickowa, deterministyczna, z LOD agentów | Testy headless, przyspieszanie czasu, wydajność na telefonie | Claude (domyślne) |
| D-010 | Kolejność: greybox najpierw, grafika na końcu każdego obszaru; auto-aktualizacja wcześnie (M3) | Szybkie testy na telefonie od początku | Claude (z prośby autora) |
| D-011 | Claude może pushować do `main` bez pytania (bez przepisywania historii) | Ogólna zgoda autora | Autor |
