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
  autoload/           # globalne usługi (GameClock, SaveService, EventBus, DevConsole...)
  sim/                # czysta logika symulacji, bez węzłów 3D (ekonomia, agenci, świat)
  world/              # sceny i skrypty świata 3D (sektory, kamera, gracz, obiekty)
  ui/                 # interfejs (responsywny, pion/poziom)
  data/               # dane gry (.tres / .json): przedmioty, receptury, surowce...
  dev/                # tryb deweloperski
  tests/              # testy jednostkowe
  addons/             # zewnętrzne addony (tylko zatwierdzone)
docs/                 # dokumentacja projektowa
concept-art/          # grafiki koncepcyjne
tools/                # skrypty pomocnicze (build, eksport, generatory danych)
.github/workflows/    # CI: testy, buildy APK / PC, wydania
```

## Commity

- Krótki opis po polsku w trybie rozkazującym, np. `Dodaj greybox sektora startowego`.
- Jeden logiczny krok = jeden commit (lub kilka małych).
- Nie commituj: `.godot/`, buildów (`build/`, `*.apk`), kluczy podpisu (`*.keystore`), sekretów.
