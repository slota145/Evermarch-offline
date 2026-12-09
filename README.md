# Evermarch (offline)

Offline'owy „symulator MMO” w świecie fantasy, inspirowany Albion Online: gospodarka napędzana
przez graczy (tutaj: **symulowanych graczy**), crafting, zbieractwo, handel między miastami,
gildie, terytoria, łodzie i okręty. Gra 3D z kamerą z góry, na **Androida** (pion i poziom) i **PC**.

> Status: **M2 – pierwsza pętla** gotowa (zbieranie, przetwórstwo, crafting, torba, zapis). Następny etap: M3 – auto-aktualizacja.

## Dokumenty

- [`CLAUDE.md`](CLAUDE.md): zasady pracy w repo (dla Claude i ludzi)
- [`docs/GAME_DESIGN.md`](docs/GAME_DESIGN.md): wizja i projekt gry
- [`docs/ROADMAP.md`](docs/ROADMAP.md): plan etapów, od greyboxa do pełnej gry
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): architektura techniczna
- [`docs/DECISIONS.md`](docs/DECISIONS.md): dziennik podjętych decyzji
- [`docs/OPEN_QUESTIONS.md`](docs/OPEN_QUESTIONS.md): pytania czekające na decyzję
- [`concept-art/`](concept-art/): grafiki koncepcyjne (kierunek artystyczny)

## Technologia

- Silnik: **Godot 4.7.x** (renderer Mobile), GDScript ze statycznym typowaniem
- Platformy: Android (APK, auto-aktualizacja z menu gry), Windows, Linux

## Jak pobrać testowy build

Każdy push buduje grę w GitHub Actions: zakładka **Actions** → ostatni udany przebieg „CI” →
sekcja **Artifacts** (`evermarch-android-N` = APK, `evermarch-windows-N`, `evermarch-linux-N`).
Artefakty są spakowane w ZIP; APK instaluje się po rozpakowaniu (wymaga zgody na instalację z nieznanych źródeł).

## Jak uruchomić lokalnie

1. Zainstaluj [Godot 4.7.2](https://godotengine.org/download).
2. Otwórz `game/project.godot` w edytorze i naciśnij F5.
3. Testy: `GODOT=/ścieżka/do/godot tools/run_tests.sh`.

Sterowanie: PC – WSAD/strzałki lub LPM (klik/przytrzymanie; klik w drzewo/skałę/budynek = podejdź i użyj), F – akcja, I/B – torba, Q/E lub PPM – obrót kamery, kółko – zoom, Esc – menu.
Telefon – joystick (lewy dół), tap – idź / zbieraj / użyj budynku, przeciąganie – obrót, dwa palce – zoom.

Tryb deweloperski (buildy debug): przycisk **DEV** otwiera menu z przyciskami (przedmioty, teleporty, czas, zapis); klawisz `~` / `F1` – konsola tekstowa.
