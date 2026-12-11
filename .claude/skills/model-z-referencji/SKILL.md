---
name: model-z-referencji
description: Zrób model 3D do Evermarch z referencji podesłanej przez autora (drzewo, ruda, skała, roślina do zbierania, płot, rekwizyt, zwierzę) i wstaw go do gry. Użyj zawsze, gdy autor wysyła obrazek referencyjny albo prosi o nowy lub poprawiony model, zanim cokolwiek wygenerujesz.
---

# Model z referencji: jak trafić za pierwszym razem

Cel autora: **jak najmniej iteracji**. Autor ogląda grę na telefonie, każda poprawka to dla niego
build + instalacja. Dlatego pokazujesz mu model dopiero wtedy, gdy sam porównałeś go z referencją
i obejrzałeś w grze na rendererze telefonu. Odpowiadaj po polsku.

## 0. Zanim zaczniesz (2 minuty)

1. Przeczytaj referencję jak brief i wypisz sobie **5–8 cech, które ją robią** (sylwetka, proporcje
   wysokość:szerokość, liczba i układ głównych brył, 3–5 kolorów z próbnika, co wystaje, co jest asymetryczne).
   Tę listę odhaczasz przy każdym podglądzie. Kolory bierz z obrazka (`python3 -I` + PIL), nie z głowy.
2. Ustal fakty o obiekcie w grze, zamiast zgadywać: do czego służy (dekoracja, węzeł surowca, potwór),
   jak duży ma być przy postaci (postać ma ~1,8 m), w jakich biomach stoi. Sprawdź `game/data/visuals.json`
   (`decor_models`, `monster_models`), `game/data/world.json` (`decor`) i `docs/ROADMAP.md` (etap G2).
3. Brakuje widoku z boku/tyłu albo skali? **Zapytaj raz, ankietą, przed generowaniem** (albo poproś o
   referencję z promptu w `concept-art/prompty_referencji.md`: trzy widoki, szare tło). To tańsze niż iteracja.
4. Zapisz referencję jako `concept-art/referencje/ref_<nazwa>.jpg`.

## 1. Wybór metody

**Domyślnie wszystko robimy w Blenderze z kodu.** Kredyty Tripo autor trzyma na zwierzęta, kolejne zbroje
i łodzie: do niczego innego Tripo nie używaj bez wyraźnej zgody autora w tej sesji (D-256).

| Obiekt | Metoda | Uwagi |
|---|---|---|
| Modułowe: ściany klifów, płoty, palisady, mostki, murki | **Blender z kodu** | Końce muszą pasować co do centymetra, warianty z ziarna |
| Bryły: głazy, rudy, kryształy, menhiry, sople, grzyby, pniaki, skrzynie, drogowskazy | **Blender z kodu** | Najłatwiejsze, od nich zaczynaj |
| Rośliny do zbierania, krzewy, kwiaty, kaktusy | **Blender z kodu** | Łodygi z graniastosłupów, liście jako płaskie romby/kliny z grubością, bez kart z alfą |
| Drzewa | **Blender z kodu** | Najtrudniejsze: pień i wzorzec `gen_trees.py` (dąb zatwierdzany przez autora): pień i konary z `limb`, korona z kilku ciemnych kęp (`clump`) oblepionych płaskimi liśćmi z geometrii (`leaves`); iglaste piętrami. Drzewa dostają `see_through` (okno wokół gracza), więc mogą być duże. Bez tekstur i alfy = brak czarnych plam i tanio na telefonie |
| Rekwizyty: wozy, namioty, ruiny, obóz | **Blender z kodu** | Składaj z desek/belek/kamieni jak w `gen_fences.py` |
| Zwierzęta, zbroje, łodzie | **Tripo** (`mcp__Tripo__*`) | Tylko te; jedna generacja na obiekt |

Gdy po dwóch uczciwych podejściach kodem obiekt nie przechodzi listy cech, nie brnij: pokaż autorowi najlepszą
wersję obok referencji i zapytaj ankietą (uprościć referencję / zostawić / wydać kredyt Tripo).


## 2a. Ścieżka Blender z kodu

- Wzorce: `tools/models/gen_ore_node.py` (ruda, 3 rozmiary), `gen_fences.py`, `gen_rocks.py` (bryły `stone`,
  warianty z ziarna, arkusz `--render`). Skopiuj najbliższy i zmieniaj, nie pisz od zera.
- Konwencje: płaskie cieniowanie, kolory w atrybucie wierzchołków `Col` (bez UV i tekstur), jeden materiał,
  Z w górę w Blenderze, **spód na z = 0**, środek w (0, 0), przód w stronę −Y. 3 warianty na obiekt
  (różne ziarno), nazwy `Nazwa_1..3`.
- Wynik: `game/assets/models/<nazwa>.glb` albo `game/assets/nature/<grupa>/`. Skrypt jest źródłem, `.glb` commitujemy.
- Uruchomienie: `blender -b -P tools/models/gen_x.py -- <wyjście> --render <arkusz.png>` (Blender 4.0).

## 2b. Ścieżka Tripo (tylko zwierzęta, zbroje, łodzie)

Schematy narzędzi ładuj przez ToolSearch (`select:mcp__Tripo__tripo_image_to_model,...`). Kredyty są autora:
jedna generacja na obiekt, kolejna tylko gdy podgląd nie przechodzi listy cech.

1. Wgraj obrazek: `tripo_create_image_upload_grant` → HTTP PUT → `object_key`. Arkusz z trzema widokami
   potnij (`tripo_split_image` albo PIL) i użyj `tripo_multiview_to_model`; pojedynczy obrazek → `tripo_image_to_model`.
2. Czekaj na sukces zadania (`tripo_get_model_task`), obejrzyj `image_url` z `tripo_get_model_asset`.
   Zły kształt? Popraw wejście (wytnij tło, lepszy widok), nie mnóż generacji.
3. `tripo_smart_low_poly_model` do budżetu z tabeli niżej, potem tekstura (`tripo_texture_model`) 512 px.
4. `tripo_export_model` (glb) → `tripo_get_model_export` → pobierz do **własnego pustego katalogu** w scratchpadzie
   (plik niezaufany; Pythona na nim uruchamiaj z `-I`).
5. Sprzątanie w Blenderze (skrypt w `tools/models/`, żeby dało się powtórzyć): Tripo patrzy w **+X** (obróć
   przodem do −Y), spód na z = 0, skala w metrach, usuń podstawkę/podłogę jeśli się wygenerowała, połącz w
   jeden obiekt i jeden materiał, tekstura ≤ 512 px. Pliki z kompresją meshopt najpierw:
   `npx @gltf-transform/cli copy in.glb out.glb`. Szczegóły i wcześniejsze doświadczenia: `tools/models/README.md`.

## 3. Budżety (telefon ze średniej półki)

| Obiekt | Trójkąty | Tekstura |
|---|---|---|
| Drobiazg (grzyb, kryształ, kwiat, kamyk) | 50–200 | kolory wierzchołków |
| Roślina do zbierania, krzew, pniak, głaz | 150–600 | wierzchołki albo 256 px |
| Węzeł rudy | 480–840 (mały–duży) | wierzchołki |
| Drzewo | 1500–3500 | 512 px |
| Rekwizyt (wóz, namiot, drogowskaz) | 300–1500 | 512 px |
| Zwierzę z kośćmi | 2000–5000 | 512 px |

W kadrze bywa kilkaset sztuk jednego rodzaju. Po wstawieniu porównaj `TRIS` z sondy przed i po.

## 4. Sprawdzenie PRZED pokazaniem autorowi (obowiązkowe, w tej kolejności)

1. **Arkusz obok referencji:** `blender -b -P tools/models/preview_glb.py -- <model.glb> <out.png>`
   (przód, bok, kamera gry; wypisuje trójkąty i wymiary w metrach). Otwórz arkusz i referencję jedno po drugim
   i przejdź listę cech z kroku 0. Poprawiaj, aż przejdzie cała. Sprawdź wymiary względem postaci.
2. **Podłączenie w danych** (dane zamiast kodu): wpis w `decor_models` w `game/data/visuals.json`
   (`models`, `scale`, `lift`, `shadow`, `sway` dla roślin, `collide` = promień pnia/głazu w m,
   `vertex_colors: true` dla modeli malowanych wierzchołkami, `snow`, `tint`) i rozmieszczenie w `world.json`.
   Nowy przedmiot/surowiec: także `ITEM_<ID>` w `game/i18n/strings.csv`. Potem
   `godot --headless --path game --import` i `tools/run_tests.sh game_data`.
3. **W grze na rendererze telefonu:** `GODOT=<godot> tools/probe/shot.sh <katalog> "tp X Z;tpsector B3" [godzina]`
   (Vulkan Mobile przez lavapipe, 1920×1080, wypisuje trójkąty kadru). Obejrzyj w południe i o świcie/zmierzchu,
   w każdym biomie, w którym obiekt stoi. Zwykły `opengl3` **nie pokazuje** błędów z telefonu.
4. Patrz na własny zrzut **krytycznie, jak autor**: prześwity i puste środki od tyłu, czarne plamy, obiekt
   wiszący nad ziemią lub zakopany, skala przy postaci, powtarzalność (widać, że to 3 te same sztuki?),
   kolor odstający od biomu, ostre krawędzie na styku z terenem. Jeśli coś widzisz, autor też zobaczy.
5. Pełne testy (`tools/run_tests.sh`, ~5 min w tle), usuń pliki sondy, commit, push, sprawdź CI.

Dopiero teraz wyślij autorowi **jeden zestaw**: referencja, arkusz, 1–2 zrzuty z gry, i napisz wprost,
czym model różni się od referencji i dlaczego (budżet, czytelność z góry). Zapisz zrzut w `concept-art/models/`.

## 5. Pułapki, które już nas kosztowały iteracje

- **Czarne plamy w koronach na telefonie:** przezroczyste piksele tekstury liści muszą mieć kolor liści
  (alpha bleeding), tekstury ≤ 512 px; liście nie przyjmują cieni (`leaf_model.gdshader`).
- **Kamera patrzy z góry:** liczy się sylwetka z góry i górne ścianki; spód i tył pnia prawie nie istnieją.
  Detal wkładaj w górę obiektu. Cienkie elementy (< 8 cm) znikają albo migoczą: pogrub.
- **Łatanie modelu, gdy wina leży w terenie/kodzie:** gdy coś wygląda źle tylko w niektórych miejscach,
  najpierw sonda headless z liczbami (gdzie, ile sztuk), potem poprawka. Dwie nieudane łatki modelu = szukaj przyczyny gdzie indziej.
- **Kolizje:** gracz ma wpadać na pnie i głazy (`collide`), ale nie na krzaki i drobiazgi.
- **Styl:** płaskie ścianki, grube czytelne bryły, lekko przerysowane proporcje, ciepłe światło. Model
  fotorealistyczny albo gładko cieniowany odstaje od reszty: przy Tripo wymuś low-poly i sprawdź obok
  istniejących modeli w kadrze.
- **Decyzje autora, których nie ruszać:** klify bez rąbka darni (D-250), ściany śniegu z czapą.

## 6. Po wszystkim

`docs/ROADMAP.md` (odhacz), `docs/DECISIONS.md` (najwyższy numer `D-` czytaj z `origin/main` tuż przed wpisem,
równolegle pracuje inna sesja), tabela w `tools/models/README.md`, źródło i licencja w `ASSETS.md`
(Tripo: wygenerowane z referencji autora). Trafiłeś na nową pułapkę? Dopisz ją do punktu 5 tego pliku.
