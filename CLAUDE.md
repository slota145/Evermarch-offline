# CLAUDE.md: zasady pracy nad Evermarch

Ten plik czyta Claude na początku każdej sesji. Opisuje projekt, uprawnienia i sposób pracy.

## O projekcie (w skrócie)

Evermarch to **offline'owe MMO z symulowanymi graczami**: symulator życia w świecie fantasy
z naciskiem na gospodarkę (styl Albion Online). 3D, kamera z góry, Android (pion + poziom) i PC.
Pełna wizja: `docs/GAME_DESIGN.md`. Plan: `docs/ROADMAP.md`. Technika: `docs/ARCHITECTURE.md`.

## Uprawnienia od autora projektu

- **Claude ma ogólną zgodę autora na commitowanie i pushowanie bezpośrednio do `main` bez pytania.**
  Dotyczy to zwykłej pracy nad projektem (kod, dokumenty, assety, konfiguracja CI).
  Nie wolno przy tym przepisywać historii `main` (żadnego `push --force`, `rebase` opublikowanych commitów).
- Gałęzie robocze (np. `claude/...`) są dozwolone; po skończonej pracy zmiany trafiają do `main`.
- Pull requesty tylko wtedy, gdy autor o nie poprosi.
- Pytania projektowe (o konstrukcję gry) zadawaj **w formie ankiety** (narzędzie AskUserQuestion,
  2–4 opcje, rekomendowana opcja pierwsza z dopiskiem „(Recommended)”). Gdy decyzja ma rozsądny
  domyślny wybór i łatwo ją zmienić, nie pytaj: wybierz, zapisz w `docs/DECISIONS.md` i poinformuj.

## Język

- Komunikacja z autorem, dokumenty projektowe i commity: **po polsku**.
- Kod, nazwy plików w kodzie, identyfikatory, komentarze w kodzie: **po angielsku**.
- Teksty w grze: przez system lokalizacji (klucze), na start PL + EN.

## Zasady pracy

1. **Etapami, nigdy całej gry naraz.** Każda sesja realizuje jeden mały, zamknięty krok z
   `docs/ROADMAP.md`. Najpierw greybox (szare bryły), grafika i szlif później.
2. **Zawsze grywalnie.** Po każdym kroku gra ma się uruchamiać i dać się przetestować.
3. **Po każdym kroku aktualizuj dokumenty:** odhacz zadania w `ROADMAP.md`, dopisz decyzje do
   `DECISIONS.md`, przenieś rozstrzygnięte pytania z `OPEN_QUESTIONS.md`.
4. **Symulacja oddzielona od wyglądu.** Logika gospodarki, symulowanych graczy, walki i świata
   nie może zależeć od węzłów renderujących. Musi dać się uruchomić headless (testy, przyspieszony czas).
5. **Dane zamiast kodu.** Przedmioty, receptury, surowce, potwory, budynki to pliki danych
   (`game/data/`), nie stałe w skryptach. Balans zmienia się bez ruszania kodu.
6. **Mobile first.** Każdy ekran UI musi działać w pionie i poziomie oraz dotykiem. Budżet wydajności
   to telefon ze średniej półki, nie PC.
7. **Testy** dla logiki symulacji (ekonomia, crafting, ekwipunek, zapis/odczyt) w `game/tests/`.
8. **Tryb deweloperski** rozwijamy razem z grą: każda nowa mechanika dostaje komendy/przełączniki
   w panelu deweloperskim (spawn przedmiotów, teleport, przyspieszenie czasu, podgląd rynku itd.).
9. Nie dodawaj zależności (pluginów, addonów) bez wpisu w `DECISIONS.md` z uzasadnieniem.

## Konwencje kodu (Godot 4.7, GDScript)

- Statyczne typowanie wszędzie (`var hp: int = 10`, `func f(x: float) -> void`).
- Pliki i foldery: `snake_case`. Klasy (`class_name`): `PascalCase`. Stałe: `UPPER_SNAKE_CASE`.
- Jedna odpowiedzialność na skrypt; autoloady tylko dla prawdziwie globalnych usług.
- Sygnały zamiast twardych referencji między systemami.
- Struktura (docelowa, tworzona w M0):

```
game/                 # projekt Godot (project.godot)
  autoload/           # globalne usługi (Log, EventBus, BuildInfo, GameClock, ScreenLayout...)
  core/               # ogólne narzędzia bez węzłów (SemVer, FixedStepper...)
  sim/                # czysta logika symulacji, bez węzłów 3D (ekonomia, agenci, świat)
  world/              # sceny i skrypty świata 3D (sektory, kamera, gracz, obiekty)
  ui/                 # interfejs (responsywny, pion/poziom)
  data/               # dane gry (.tres / .json): przedmioty, receptury, surowce...
  dev/                # tryb deweloperski (DevConsole jest autoloadem)
  tests/              # testy jednostkowe
  addons/             # zewnętrzne addony (tylko zatwierdzone)
docs/                 # dokumentacja projektowa
concept-art/          # grafiki koncepcyjne
tools/                # skrypty pomocnicze (build, eksport, generatory danych)
.github/workflows/    # CI: testy, buildy APK / PC, wydania
```

## Uruchamianie i testy

- Godot 4.7.2 (wersja przypięta w `.github/workflows/ci.yml`). Lokalnie w sesji Claude:
  `tools/ci/install_godot.sh 4.7.2 <katalog>` pobiera edytor (z `--templates` także szablony eksportu).
- Testy: `GODOT=<ścieżka> tools/run_tests.sh [filtr]`. Nowe testy: `game/tests/unit/test_*.gd`,
  klasa dziedziczy po `TestCase`, metody `test_*`.
- Runner testów działa przez `-s`, gdzie **autoloady nie istnieją**: testy jednostkowe tylko dla
  czystych klas (`core/`, `sim/`). Logikę wymagającą autoloadów/scen sprawdzaj tymczasową sceną-sondą
  (np. `game/zz_probe.tscn` uruchamianą `godot --headless --path game res://zz_probe.tscn`), którą potem usuwasz.
- Raport ekonomii (ceny miast, srebro agentów, wykup/zrzut gracza vs kopia kontrolna): `GODOT=<ścieżka>
  tools/econ_report.sh [days=30] [cache=<plik>]`, ok. 7 min; wyniki opisuje `docs/ECONOMY_REPORT.md`.
- Dane gry: `game/data/*.json` (przedmioty, receptury, węzły, zasady i rynek w `rules.json`, miasta). Test `test_game_data` waliduje
  odwołania – po edycji danych uruchom testy. Nowe nazwy przedmiotów dodaj do `game/i18n/strings.csv`
  (klucz `ITEM_<ID>`). Eksport obejmuje `data/*.json` (`include_filter` w `export_presets.cfg`).
- Kontrolki tworzone w kodzie: używaj `set_anchors_and_offsets_preset(...)`, nie samego `set_anchors_preset`
  (to drugie zostawia rozmiar 0).
- Po dodaniu skryptów z `class_name` uruchom `godot --headless --path game --import` (cache klas).
- Podgląd wizualny bez ekranu: `xvfb-run godot --path game --rendering-driver opengl3
  --write-movie out.png --fixed-fps 30 --quit-after N` (rozdzielczość przez tymczasowy `override.cfg`).
- CI przy każdym pushu: import + testy; poza PR także buildy APK/Windows/Linux jako artefakty.
  Po pushu sprawdź wynik: `gh api repos/slota145/Evermarch-offline/actions/runs?per_page=3`.
- Modele 3D z referencji autora: najpierw skill `model-z-referencji` (`.claude/skills/`). Podgląd modelu:
  `tools/models/preview_glb.py`; zrzuty z gry na rendererze telefonu: `tools/probe/shot.sh` (drukuje trójkąty
  i czas renderu; `PROBE_PRE="gfx quality medium"` ustawia jakość przed każdym zrzutem, `|` łączy komendy jednego zrzutu,
  `PROBE_SIZE=1080x1920` robi zrzut w pionie).
- Budynki miast: plan `tools/models/buildings/<nazwa>.json` → `blender -b -P tools/models/gen_buildings.py -- <nazwa>`
  (wynik w `game/assets/models/buildings/`), porównanie z arkuszami: `tools/models/building_check.py`. Po każdej zmianie
  światła, tonemappingu lub korekcji kolorów gry: `GODOT=<ścieżka> tools/models/building_colours.sh` i eksport budynków
  od nowa (inaczej kolory w grze rozjadą się z arkuszami). Opis: `tools/models/README.md` → „Budynki miast”.
- Każdy push do `main` publikuje GitHub Release `b<N>` (`tools/ci/publish_release.sh`); notatki wydania
  to tematy commitów – pisz je zrozumiale dla gracza. Link do najnowszego APK:
  `https://github.com/slota145/Evermarch-offline/releases/latest/download/evermarch.apk`.
- Pliki `*.uid` i `*.import` commitujemy (Godot 4 ich wymaga). `.godot/` i `build/` nie.

## Commity

- Krótki opis po polsku w trybie rozkazującym, np. `Dodaj greybox sektora startowego`.
- Jeden logiczny krok = jeden commit (lub kilka małych).
- Nie commituj: `.godot/`, buildów (`build/`, `*.apk`), kluczy podpisu (`*.keystore`), sekretów.
