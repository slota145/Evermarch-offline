# Evermarch (offline)

Offline'owy „symulator MMO” w świecie fantasy, inspirowany Albion Online: gospodarka napędzana
przez graczy (tutaj: **symulowanych graczy**), crafting, zbieractwo, handel między miastami,
gildie, terytoria, łodzie i okręty. Gra 3D z kamerą z góry, na **Androida** (pion i poziom) i **PC**.

> Status: **M8a – otwarty świat (sektory 160 m z tierami T1–T6, płaskowyże i klify, biomy, minimapa)** gotowe. Następny etap: M8b – tiery T1–T6 i nowe surowce.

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

## Pobieranie

Najnowsza wersja: **[Releases → Latest](https://github.com/slota145/Evermarch-offline/releases/latest)**
(`evermarch.apk` dla Androida, `evermarch-windows.zip`, `evermarch-linux.zip`).
Kolejne wersje na Androidzie instalujesz z gry: menu główne → **Aktualizacje**.

## Jak uruchomić lokalnie

1. Zainstaluj [Godot 4.7.2](https://godotengine.org/download).
2. Otwórz `game/project.godot` w edytorze i naciśnij F5.
3. Testy: `GODOT=/ścieżka/do/godot tools/run_tests.sh`.

Sterowanie: PC – WSAD/strzałki lub LPM (klik/przytrzymanie; klik w drzewo/skałę/budynek = podejdź i użyj), F – akcja, I/B – torba, Q/E lub PPM – obrót kamery, kółko – zoom, Esc – menu.
Telefon – joystick (lewy dół), tap – idź / zbieraj / użyj budynku, przeciąganie – obrót, dwa palce – zoom.

Rynek: złoty budynek na środku miasta (kupno/sprzedaż od ręki, zlecenia, odbiór towarów).
W świecie żyje 36 symulowanych graczy (drwale, górnicy, rzemieślnicy…) – handlują na tym samym rynku; dotknij postaci, by zobaczyć jej kartę i zaprosić ją do drużyny.
Walka: dotknij potwora (wilki, dziki, bandyci w obozach wokół miasta), przyciski 1–6 to umiejętności (przeciągnij przycisk, by wycelować).
Broń i zbroję zakładasz w torbie, a umiejętności wybierasz przyciskiem „Umiejętności”; nowe wytworzysz w zbrojowni ze skór i tkanin z potworów.
Postacie: do 4 w jednym świecie (menu → Postacie). Nieaktywne zbierają surowce do magazynu na rynku.

Tryb deweloperski (buildy debug): przycisk **DEV** otwiera menu z przyciskami (przedmioty, teleporty, czas, rynek, symulowani gracze, postacie i drużyna, walka, zapis); klawisz `~` / `F1` – konsola tekstowa.
