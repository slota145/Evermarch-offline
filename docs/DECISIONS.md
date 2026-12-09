# Dziennik decyzji

Każda istotna decyzja projektowa lub techniczna: data, decyzja, uzasadnienie, kto zdecydował.
Najnowsze na górze.

## 2026-12-09: M0, fundament

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-015 | Wersja silnika przypięta: **Godot 4.7.2-stable** (zmienna `GODOT_VERSION` w CI) | Najnowsza stabilna w dniu startu | Claude |
| D-016 | **Własny, lekki runner testów** (`game/tests/run_tests.gd`, klasa `TestCase`) zamiast GUT/gdUnit4 | Zero zależności, brak ryzyka niezgodności addonu z 4.7, prosty w CI; migracja możliwa później | Claude (Q-003) |
| D-017 | Skalowanie UI: `canvas_items` + `expand`, bazowy rozmiar 1280×720 (poziom) / 720×1280 (pion) przełączany przez `ScreenLayout` | Ten sam rozmiar elementów UI w obu orientacjach | Claude |
| D-018 | Pakiet Androida: `com.evermarch.offline`; tylko arm64-v8a; eksport bez Gradle (do M3) | Nazwa pakietu jest trwała dla aktualizacji; arm64 = wszystkie telefony docelowe | Claude |
| D-019 | Debug APK w CI podpisywany kluczem generowanym w każdym buildzie | Tylko do testów; stały klucz release dojdzie w M3 (sekrety CI) | Claude |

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
| D-012 | Hosting aktualizacji: **repo jest publiczne** (od 2026-12-09); APK + `latest.json` w GitHub Releases | Najprostsza ścieżka; kod gry jawny | Autor (ankieta) |
| D-013 | Minimalny sprzęt: **średnia półka z ostatnich 3–4 lat** (Android 10+, Vulkan, np. Snapdragon 7xx / Dimensity 7xxx) | Kompromis grafika/zasięg; renderer Mobile | Autor (ankieta) |
| D-014 | Czas świata offline: **opcja w ustawieniach świata** (świat stoi albo nadrabia czas przy starcie, z limitem) | Wybór gracza przy tworzeniu świata | Autor (ankieta) |
| D-011 | Claude może pushować do `main` bez pytania (bez przepisywania historii) | Ogólna zgoda autora | Autor |
