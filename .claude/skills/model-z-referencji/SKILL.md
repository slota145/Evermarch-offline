---
name: model-z-referencji
description: Zrób model 3D do Evermarch z referencji podesłanej przez autora (drzewo, ruda, skała, roślina do zbierania, płot, rekwizyt, zwierzę, budynek miasta) i wstaw go do gry. Użyj zawsze, gdy autor wysyła obrazek referencyjny albo prosi o nowy lub poprawiony model, zanim cokolwiek wygenerujesz.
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
| Budynki miast (kuźnia, rynek, domy, stanowiska) | **Blender z kodu: generator z planu** | `gen_buildings.py` + zestaw części; arkusze do pomiaru (rzuty z manekinem), sędzia z nakładkami. Przepis w p. 5g |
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
| Zwykły dom | do ~6000 | kolory wierzchołków |
| Stanowisko z podwórzem (huta, warsztat) | do ~16 000 | kolory wierzchołków |
| Budynek ważny (kuźnia, rynek) | do ~18 000 (cienie z siatki zastępczej) | kolory wierzchołków |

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
- **Płaskie rzeczy (deski, tabliczki) widziane bokiem:** kamera gry patrzy na północ, więc deska ustawiona
  północ–południe to z góry kreska. Obracaj je przy rozstawianiu do ±45° od linii wschód–zachód (D-292),
  a tył maluj prawie jak przód – często widać właśnie tył.
- **Zrzut z `shot.sh`:** górę kadru zasłania HUD i tekst profilera. Stawiaj gracza ok. 3 m na południe od
  obiektu (`tp x z+3;cam 9 0`), wtedy obiekt jest nad postacią. Pozycje obiektów najpierw wypisz sondą
  (węzeł sondy dopnij do `get_tree().root`, jak w `tools/probe/shot_probe.gd`, inaczej znika ze zmianą sceny).
- **Nazwy obiektów w .glb:** importer Godota czyta końcówki nazw jako polecenia (`-col`, `-rigid`, `-navmesh`,
  `-vehicle`, `-wheel` także z `_`): `Wagon_Wheel` stał się kołem pojazdu, gra go nie znalazła i rysowała pierwszy
  model z pliku. Nie kończ nazw takimi słowami (`Wagon_Spare`).
- **Inny kolor dla biomu:** `tint` w `decor_models` tylko mnoży (przyciemnia); szary kamień nie zrobi się nim
  jasnym piaskowcem. Jasny wariant generuj jako osobny plik z inną paletą (`ruins_sand.glb`, D-300). Gra nasyca
  ciepłe kolory: piaskowiec dawaj odbarwiony, ok. (0,80, 0,74, 0,64).
- **Decyzje autora, których nie ruszać:** klify bez rąbka darni (D-250), ściany śniegu z czapą.

## 5b. Rudy wg tieru: przepis (miedź T1, D-268)

Źródło: `tools/models/gen_node_ores.py`. Referencja: 5 widoków (przód, bok, 55°, wpół wykopana, krater).
Kopiec = 7 kamieni dookoła + 4 wyżej + czapa (`stone`: kadłub spłaszczonej kuli z 12–14 punktów) na
**metalowym rdzeniu**, który prześwituje w szczelinach. **Pęknięcia** (`seams`): punkty Y rzucane promieniem
(BVH) na kamienie i łączone wypukłymi paskami 3,6 cm; autor chciał je widzieć i widać je z kamery gry.
Stany z tego samego ziarna: wpół wykopana = bez czapy i dużych samorodków, górne kamienie jasne („świeża
skała”); krater = niższy pierścień, jasne wnętrze, okruchy. Gra pokazuje dokładnie jeden stan (`_staged`).
Kolory w grze ciemnieją i się nasycają: skała jaśniej niż na referencji, metal mniej nasycony.
**Krater** (wszystkie rudy, prośba autora): `crater_ring` – zamknięty pierścień 8–10 nieregularnych głazów
(kadłub z ustalonych kierunków: osie + narożniki, `roundness` 0 kanciaste .. 1 okrągłe, `flat` płyty) o
różnej wysokości (×0,55–1,35), wzdłuż pierścienia zachodzą na siebie, luki od zewnątrz zatkane mniejszym
kamieniem, czasem kamyk na wierzchu. Żadnych pudełek w kółko ani trójkątnych wcięć.
Lekcje ze srebrzytu (T4, D-271): autor czyta referencję dosłownie co do **budowy** (pęknięty okrągły głaz,
kawałki z mniejszych zaokrąglonych płytek z jasnymi żyłami w rowkach, kryształy z całej szczeliny), ale
kryształy mają być **graniaste** (`prism`), nie płaskie płytki, nawet gdy referencja je tak pokazuje. Okrągłą
bryłę z „kafli” rób jako poduszki dopasowane do krzywizny (`at(a, t, k)`: niskie rogi, wysoki środek) nad
jaśniejszym rdzeniem, nie jako kulki. Skała raczej jaśniejsza niż na referencji.
Lekcje z gwiezdnego żelaza (T5, D-272): gładka bryła z naklejonymi detalami wygląda „płasko”. Głębię dają:
prawdziwe wgłębienia w siatce (krater = wgniecenie + rant + ciemne dno, `pock`), gradient jasności z wysokością
(ciemniej przy ziemi), kryształy ciemne u nasady i jasne na czubkach, drugi rząd kamieni na pierścieniu.
Ciemna skała z referencji w grze robi się czarna: środkowy ton ok. 0,42–0,48.
Świecenie (mythril T6, D-273): ścianom daj `material_index = 1` – generator dopina materiał „Glow”, a gra
świeci tymi powierzchniami wg `glow`/`glow_pulse` węzła. Biały kamień na śniegu znika: przyciemnij do beżu.

### 5c. Rośliny do zbierania wg tieru (`gen_node_plants.py`, D-274)
Te same trzy etapy i listy co rudy (`models` / `half` / `stumps`), klucz `fiber_t<N>` / `herb_t<N>` w
`node_models`, `sway` ok. 0,05. Klocki: `stem` (cienki graniastosłup po krzywej), `blade` (liść = pojedyncza
ściana), `flower` (5 płatków, jasny środek), `pod`, `soil_patch`. Etap połowy = ścięta jedna strona kępy
(pieńki słomkowe), pusty = same pieńki + liście u podstawy + leżące łodygi. Kępa musi być gęsta (18–20 łodyg,
kwiaty ok. 0,1 m), inaczej z kamery gry wygląda biednie; skala w grze 1,5, bo przy 1 m ginie obok postaci.
Każdy tier ma inną sylwetkę i kształt metalu: miedź = okrągły kopiec + kuliste samorodki; żelazo = stożek
kanciastych słupów (`pillar`) + kostki z fazą (`block`). Niebieskawa skała w grze wychodzi za niebieska:
odbarwiaj ją. Metal odróżniaj od skały jasnością (ciemny metal, odblask tylko na górze, `top=0.75`).

## 5a. Drzewa: przepis zatwierdzony przez autora (dąb, 2026-12-11, D-260)

Autor: „naprawdę mi się to podoba”. Kolejne gatunki rób **tym samym sposobem**, żeby las był spójny.
Źródło: `tools/models/gen_trees.py` (`oak`), referencja `concept-art/referencje/ref_drzewo_dab.jpg`.

**Referencja** (prompt w `concept-art/prompty_referencji.md`, rozdz. 4): cztery widoki w rzędzie – przód, bok,
kamera gry 55°, **goły pień z konarami**. Kępy korony mają być osobne i policzalne; do Gemini dołącz koncept biomu.

**Budowa (ok. 2550 trójkątów, zero tekstur i alfy):**
1. Pień + przewodnik: `limb` po krzywej `bezier`, 7 boków, skręt (`twist` 0,42), promień 0,74 → 0,39 m,
   lekkie pochylenie i „brzuch” w przeciwną stronę. Rozwidlenie na 36–40% wysokości.
2. Korzenie: 4–5 × `limb` (6 boków) od pnia łukiem po ziemi, końcówka schowana 4 cm pod ziemię.
3. 3 konary co ~120°; każdy niesie kępę niską (r ≈ 1,9 m od osi, 47–54% wysokości) i wysoką (r ≈ 1,4 m,
   63–70%); przewodnik niesie największą kępę na czubku. Razem 7 kęp o promieniu 1,0–1,5 m.
4. Kępa = **ciemny rdzeń** (`clump`: ikosfera 80 ścian, spłaszczona 0,74 u góry i 0,44 od spodu, wyboje ±20%,
   kolor przesunięty w cień) + **płaskie liście z geometrii** (`leaves`: romb z 2 trójkątów, ok. 100 × promień
   sztuk, długość 0,33–0,5 promienia, ułożone jak gonty czubkiem na zewnątrz i w dół, czubek odstaje od kępy).
   To liście robią sylwetkę, rdzeń tylko wypełnia prześwity.
5. Kolory z referencji, ale **głębsze** (jasna zieleń z obrazka wychodzi w grze blado). Światło jest
   namalowane w wierzchołkach (słońce z lewej-góry + wysokość w kępie + losowo ±0,3 na liść, każda kępa ×0,9–1,06),
   bo południowe słońce w grze oświetla wszystkie górne ścianki jednakowo.
6. 3 warianty z ziarna. W `visuals.json`: `scale` 1,0 (~7 m), `collide` 0,45, `sway`, `shadow`, `vertex_colors`,
   **`see_through`: true**.

**Drzewo = węzeł surowca (D-261):** w świecie nie ma drzew-dekoracji. Nowy gatunek to: model + pniak (`stump=True` w generatorze, te same korzenie), rodzaj w `decor_models` z listami `models` i `stumps`, wpis biomu w `node_models.tree`. Nie dodawaj drzew do `decor` w `world.json`.

**Duże drzewa a widoczność:** `see_through` otwiera wokół gracza okno z ditheringu (shader
`decor_model.gdshaderinc`, D-258), więc korony mogą być szerokie jak na konceptach. Nie zmniejszaj drzew,
żeby nie zasłaniały – autor woli duże.

**Gatunki drewna T1–T6 (D-263)** robisz w `tools/models/gen_node_trees.py` (helpery z `gen_trees.py`, paleta
przez `pal=`): funkcja gatunku zwraca `(drzewo, pniak)`; układ losuj z osobnego `Random`, żeby pniak k miał te
same korzenie co drzewo k. W pniu daj dodatkowe pierścienie na wysokości cięcia (0,25 i 0,5 m), inaczej pniak
to jeden stożek. Podłączenie: rodzaj w `decor_models` (`models` + `stumps`) i `node_models["tree_tN"]`.
Oglądanie w grze: `tpnode tree_tN;deplete 4;tpnode tree_tN` w `shot.sh`. Brzoza (okrągłe kępy z referencji):
liście `round_leaves` leżą płasko (czubek odstaje 6–14%), bo „spódnica” z dębu robiła z kul postrzępione grzyby;
kreski kory to osobne paski 2-trójkątne 1 cm nad korą, malowanie pojedynczych ścian pnia było za grube.
Sosna (iglaste): piętra to `skirt` (wierzchołek przy pniu, pierścień w połowie, brzeg z ząbkami: szpice i wcięcia
blisko siebie, ok. 0,86 promienia, inaczej wychodzi kolczasta gwiazda). Jasny brzeg, ciemna górna część (cień
piętra wyżej), spód najciemniejszy. Autor pilnuje proporcji góry: czubek węższy od piętra pod nim, a to piętro
nie za wąskie (promień ok. 0,55 m przy dolnym 1,85 m).
Cis: pień z kilku zrośniętych `limb` spiralą (żłobienia za darmo); kępy-talerze `clump` flat 0,55 + `round_leaves`.
Pniak z kilku pni: ostatni pierścień pionowo (punkt 12 cm pod cięciem), inaczej przechylone pierścienie przebijają
czoło; korzenie zaczynaj poniżej cięcia. Płaskie czoła i drobne jaskrawe detale (owoce) w grze świecą w słońcu:
dawaj im kolory ciemniejsze niż na referencji i sprawdź zrzut.
Autor chce **płaskie liście na każdej koronie**, także gdy referencja ma gładkie bryły (żelazodrzew): bryła to
ciemny rdzeń, liście kładź po jej analitycznym kształcie (`pod_surface` zwraca punkt i normalną). Akcent koloru
(miedź) dawaj liściom w świetle, nie rdzeniowi. Wysokie drzewa z bliska kamera widzi od spodu: korona wychodzi
ciemniej niż na arkuszu.

**Drzewa wyłączne dla biomów (D-352)** robisz w `tools/models/gen_biome_trees.py` (helpery z `gen_trees.py` i `gen_node_trees.py`), podłączasz jako `node_models["tree_t1"][<biom>]`. Zanim pokażesz drzewo, policz sondą (`world.generate_world()`, potem węzły wg `map.biome_at(pos)`), ile takich węzłów naprawdę rośnie w biomie: wyżyny nie miały ani jednego T1 (tier biomu), stąd `node_t1_share` w `world.json`. Palma: łuski pnia = pierścienie obrócone o pół kroku na zmianę (trójkąty układają się w romby). Pnie z zamkniętym czubkiem (`scaly_trunk`) zakrywają cięcie pniaka – pniak zamykaj płasko. Korzenie startujące ponad wysokością cięcia zasłaniają cięcie z góry. Jasne cięcia pniaków w słońcu gry robią się jaskrawożółte: dawaj je ok. (0,76, 0,68, 0,54).

**Co nie zadziałało po drodze:** same gładkie kępy (wyglądały jak kulki), kolory wprost z referencji (blado),
cieniowanie liczone tylko z normalnej (płasko z góry), zmniejszanie drzewa zamiast okna.

## 5d. Narzędzia i bronie w dłoniach (`gen_held_items.py`, D-277, D-278)
Referencją są ikonki przedmiotów (`game/assets/icons/items/<typ>_t<N>.png`): ten sam kształt typu, metal i
zdobienia wg tieru. Modeluj w przestrzeni narzędzia (trzonek +Y, ostrze −Z, chwyt w 0, metry ÷ 1,8), wtedy
pasują klipy pracy bez ruszania animacji. Postać w grze to `player.glb` z `gen_humanoids.py` (D-359): miejsca
przedmiotów są w `CharacterModel.PLACES` w przestrzeni szkieletu w spoczynku (metry, poza T, +X lewo postaci,
+Z przód); w pięści trzonek biegnie do przodu, a przy opuszczonej ręce „w stronę barku” znaczy „w górę”. Klocki: `tube` (trzonek, owijki z `wobble` = skośne pasy), `loft`
(ostrze z kolumn: grubość maleje do krawędzi, wypukła krawędź przez `dz`), `gem`, `box`, `star` (iskry T5).
Zdobienia muszą wystawać ponad powierzchnię (sprawdź grubość ostrza w tym miejscu), inaczej znikają w środku.
Na telefonie płaskie ostrze w słońcu bieleje: materiał matowy, blade metale ciemniej niż na ikonce, cienki
pasek krawędzi ciemniej niż reszta. Oglądanie: `shot.sh` z `tpnode tree_t1;cam 4 200;pose woodcut 3`.
Bronie: głownia ok. 1/7 długości szerokości (miecz), 1/3,5 (sztylet) – węższe giną z kamery. Broń noszona
(`CharacterModel.PLACES`) ma pozycję w przestrzeni szkieletu (dawniej: przód +X, lewo −Z, 1 = wzrost) i musi wystawać
poza zbroję płytową (sprawdź `gear sword plate 1;cam 4 0` i kilka obrotów kamery).
Ściany budowane ręcznie (`bm.faces.new`) muszą mieć wierzchołki przeciwnie do wskazówek zegara patrząc z zewnątrz:
Blender renderuje obie strony, a Godot ukrywa tylne ściany, więc odwrócona tarcza w grze pokazywała tył zamiast
lica (sprawdzaj normalne: środek ściany minus środek siatki · normalna > 0 dla większości ścian).
Lewa ręka (`PLACES`: `left_forearm`, `left_hand`, `left_hand_flat`, `back`, `belt_back`): kierunki dla dłoni licz
odwrotnym obrotem kości z klatki idle (poza spoczynkowa to A-poza), sprawdzaj w Blenderze na idle/attack/run,
potem `wear shield_t5;pose attack 3;cam 2.5 270`. Kamera z góry skraca pion: pochodnia 50° w górę wygląda na poziomą (oglądaj z boku: `cam 2.5 270 10`).
Pręt biegnący wzdłuż X (łęczysko kuszy, cięciwa) buduj `rod`, nie `tube` (ta trzyma X jako oś boczną).
Długie bronie renderuj w arkuszu po jednym typie (`--only spear`), bo wiersze nachodzą na siebie.
Obrys płaskiego narzędzia (nóż do skórowania, D-350) mierz z ikony, nie na oko: maska bez magenty, oś od głowicy do czubka, w ~40 przekrojach min/max odległości od osi → tabela stacji `(t, strona ostrza, grzbiet)` (`K_BLADE`, `K_HANDLE`). Za pierwszym razem wyszła sylwetka zgodna z arkuszem.
Ogień, dym, iskry: nie modeluj ich w siatce (bryłowy płomień wygląda źle), daj efekt w grze (jak `TorchFire`:
cząsteczki w przestrzeni świata, emiter co klatkę obracany pionowo, bo kierunek cząsteczek jest lokalny).

## 5e. Humanoidy i pancerze (`gen_humanoids.py`, goblin, D-313, D-315, D-316, D-317, D-318, D-319, D-320)
Nowa postać to **tabela** dla `humanoid()` (wzorzec: `goblin_spec`), nie nowy kod. Referencja: trzy arkusze (prompty w
`concept-art/prompty_referencji.md`, 4f): B = gołe ciało, A = ubrany (ten sam układ, T-poza, przód / lewy bok / tył),
C = zbliżenia. W T-pozie dłonie sąsiednich widoków zachodzą na siebie, więc tabela podaje kolumny widoków
(`columns`, `blank`). Widok z góry jest w perspektywie: nie mierz z niego.
- Ciało z B; wiersze głowy na wysokości uszu i nosa bez flag odczytu. Przekrój głowy i klatki `boxy(2.5–2.7)`,
  elipsa daje „jajko”.
- Twarz: oczy, kły, nos szukane po kolorze na C (`rgb`, `tol`, ramki `box_b`, `box_c`); kolor tęczówki to nie całe
  oko (`eye_size` ok. 1,35). Gdy raport mówi „hand numbers”, popraw ramkę albo kolor, nie pozycje.
- Twarz to **jedna siatka** (`face_patch`, D-316), osobno tylko gałki i kły. Ocenia ją `judge` fragment po fragmencie
  (progi `PASS`, obrazek `<nazwa>_face_diff.png`: szary = zgodne, czerwony = tylko arkusz, niebieski = tylko model),
  a `fit_face` poprawia i buduje ponownie, aż przejdzie albo się zapętli. Progu nie obniżaj: napisz autorowi, co nie przeszło.
  Pułapki: wgłębienia pod powierzchnią czaszki znikają (rób wypukłości wokół, nie dołki); maski z arkusza wypełniaj
  wierszami (tęczówka to pierścień, pół nosa bywa w namalowanym cieniu); opadający czubek nosa to nawis, sama mapa
  wysokości go nie zrobi (pomiar `hang`); profilu nie strój mnożnikiem, bo psuje resztę.
- Oko ma leżeć **pod** brwią: linia brwi jest mierzona z C (`brow_dark`), sędzia sprawdza `brow` i `eye_clear`. Gdy oko
  „stoi na półce”, winna jest strefa reliefu (grzbiet nosa rozlany na szerokość twarzy), nie pozycja oka.
- Pancerz ocenia `judge_gear` (tabela `judge`, części z `tag`): obrazek `<nazwa>_gear_diff.png`. Maskę z arkusza buduj od
  plam koloru stykających się z częścią; kontur rysunku dodawaj na końcu, bo łączy całą postać. Barwy skóry hełmu i
  wnętrza ucha są takie same: ogranicz zasięg (`reach`). Tkaniny nie oceniaj w widoku, gdzie stoi krawędzią.
- Twarz bierze kolory z arkusza C (`paint`, `brush`): maski fragmentów mogą przechodzić, a twarz i tak wyglądać źle,
  więc patrz na ocenę `look` i na parę obrazków po prawej stronie `<nazwa>_face_diff.png`. Pułapki: nie skaluj tonu
  arkusza do palety (wychodzi za jasno); uśredniaj z lustrzanym odbiciem; jeden kolor na komórkę, nie na trójkąt;
  wiersze ściśnięte obok nosa muszą dzielić wierzchołki, inaczej robią ciemne kreski.
- Oko to płaski migdał z obrysu na C + ciemna obwódka + źrenica (nie kopułka); brew to klin ze stromą ścianką nad
  okiem. Autor woli **jednolitą skórę i osobny kolor nosa**: kolory z arkusza tylko wokół oczu i ust, bo na całej
  twarzy robią mozaikę. Części twarzy budowane ręcznie muszą być z trójkątów (sędzia czyta same trójkąty).
- Kolory: ramki próbkowania stawiaj na oświetlonej, gładkiej części (ramię, nie cień łydki), inaczej wychodzi brąz.
- Części pancerza: `layer` (pierścienie ciała + grubość z A), `band` (ręka), `drape` (tkanina: `arc`, `point`,
  `ragged`, `wave`, `lean`, `flare`), `plate`, `pauldron`, `rod`. Każda ma `name` = osobny węzeł w `.glb`; zestawy w `sets`.
  Klapę wiszącą na spódnicy zaczynaj niżej i dalej od ciała niż spódnica, inaczej chowa się pod nią.
- Dłoń to rękawiczka (kość `fingers`) i kciuk (`thumb`); przy każdej zmianie kości `joints` dodaje pierścienie pod zgięcie.
Stopy (D-329): `stance={"leg": dict(span, mid, foot)}` w klipach chodu i biegu; kości nóg muszą się nazywać `leg_upper/_lower/_foot`.
Przy budowie czytaj wiersz „toe slides”: ma być poniżej 1 cm. Krótkie nogi = krótki cykl (krok nie dłuższy niż ok. 0,9 długości nogi),
inaczej stopa nie sięga punktu. Gdy przypięta stopa wisi, zwykle noga w powietrzu ryje ziemię i baker podnosi całe ciało.
Trójkąty (D-326): `trim` łączy płaskie sąsiednie ściany tej samej części, kości i koloru po pomalowaniu (10° = ok. 20% mniej bez
zmiany sylwetki i ocen); podgląd głów (`--heads`) po cięciu pokazuje fałszywe kolce przy szyi, bo ucina duże trójkąty po środku.
Ostrze w dłoni (D-324, uwaga autora): w pozie T ma leżeć płasko, krawędzią od barku, wtedy przy opuszczonej ręce patrzy w dół
i od ciała; pionowe w pozie T kładzie się po opuszczeniu ręki bokiem. Film z klipów: `--movie <kat>` + ffmpeg. Jasny model w grze:
`tint` w `visuals.json` zamiast zmiany palety.
Animacje (D-322): `humanoid_clips.py` (tabele jak u zwierząt; roll + na `arm_upper` opuszcza ręce z pozy T, klucz jednej strony
(`arm_upper_r`) nie jest odbijany, więc roll z minusem), podgląd `--game <kat> --anims arkusz.png`. Szkielet zakładaj najpierw
samemu ciału, klipy wypiekaj, dopiero potem dopinaj ubiór (stawianie stóp patrzy na pierwszą siatkę szkieletu).
Do gry (D-321): `--game game/assets/animals` zapisuje kopię ze szkieletem; części losuje `MonsterView._dress`
wg `outfit` w `visuals.json` (nazwy węzłów = nazwy części z wielkiej litery). Jasna skóra w słońcu gry wychodzi jaskrawo.
Warianty ubioru i bronie (D-320): nowy element to wiersze w `gear` z własną nazwą (= węzeł w `.glb`) i wpis w `slots`;
zestaw pokazowy bez arkusza ma klucz `None` w `sets` (tylko rysowany). Opaska `band` musi objąć co najmniej dwa
pierścienie ręki (min. ok. 14 px), inaczej `tube` się wywraca. Kolce i zęby pod futrem/tkaniną giną: wysuń je przed warstwę.
Człowiek i zbroje (gracz, D-331): arkusze zbroi z Gemini wychodzą w pozie A mimo prośby o T, więc mierz tylko arkusz ciała, a zbroje ustawiaj na jego wymiarach.
Na ciele z włosami czaszkę wpisuj ręcznie (obrys minus ok. 4 px), włosy to `cowl`. Twarz człowieka: `by_hand` (oczy za małe na szukanie po kolorze).
Hełm, kaptur, włosy: `cowl` z poziomami `(py, pół łuku, grubość)`; 180 = dookoła, mniej = otwarte z przodu. Skórę pod ubraniem wydziel (`under`), inaczej komplet przekracza budżet.
Arkusz `--render` rób osobnym uruchomieniem, nie razem z `--anims`/`--movie` (zostaje po nich płaszczyzna w kadrze).
Głowa człowieka (uwaga autora, D-332): szerokości bierz z łysej głowy na zbliżeniach jako udział wysokości głowy; stała szerokość do żuchwy daje „kwadratową” głowę. Naramienniki rób `shell` (kopuła nad barkiem, wyraźnie większa niż bark), nie płaskim `pauldron`.

Twarz człowieka malowana ze zbliżenia (D-333): pełne rzutowanie kolorów psuje twarz (kontur szczęki ląduje na brodzie jako ciemne pasy, światło na czole robi biały pas). Maluj tylko cienie od brwi do ust (`paint_below`, `paint_light`, `paint_gain`) i zawsze porównaj głowę przed i po w powiększeniu. Grubość zbroi nad ciałem bierz z pomiaru istniejącego modelu (płyta 6–7 cm, skóra ok. 5 cm, naramiennik 8–12 cm nad barkiem), nie na oko.

Zbroja na arkuszu w innej pozie niż model (D-335): uruchom `gen_humanoids.py ... --posed <katalog>` (wymaga `spec["posed"]`): dostajesz różnice w cm na część ciała, obrazek różnic i render w pozie. Naramiennik sztywno przypięty do ramienia po opuszczeniu ręki sterczy w górę: dawaj mu `ride` ok. 0,45 i sprawdzaj w pozie, nie tylko w T.

Części narysowane osobno (D-336): `--posed` porównuje też hełm, rękawicę i but z arkuszem „same elementy” (tylko kształt, bo każda część ma własną skalę). Opaski na ręce (`band`) obejmują tylko istniejące pierścienie ręki: dwie sąsiednie opaski muszą zachodzić na wspólny pierścień, inaczej zostaje dziura; zbyt krótka opaska wywraca generator.

Kształty zbroi do ponownego użycia (D-338): `visor`, `neck_guard`, `ear_flaps` w `gen_humanoids.py` zwracają części do `pieces`. Nowy kształt głowy oglądaj na `--heads` w osobnym przebiegu (razem z `--posed` render głów się nie robi). Płyta odsunięta od głowy wygląda jak osobna deseczka: nauszniki trzymaj 3–4 px od powierzchni głowy.

Zwarta część z rysunkiem przodu i boku (hełm, kaptur, but; D-339): użyj `carved` zamiast składać ją z poziomów `cowl` – autor widzi stożki i doklejone płytki. Pilnuj `clear` (poniżej tej wysokości skorupa nie ustępuje ciału, inaczej wyciągnięte ręce i barki ją rozdmuchują) i tego, że nos nie jest powodem do poszerzenia. Liczbę trójkątów reguluje `tol` (px) i `cols`.

Części `carved` po bokach ciała (buty, D-342): `lat` + `mirror`; klucz `side` oznacza tu rysunek z boku, a nie stronę ciała. Ubranie pod spodem (spodnie) jest grubsze od ciała, do którego `carved` mierzy luz: `margin` musi być większy niż grubość tej warstwy, inaczej materiał prześwituje przez ścianki. Po każdej zmianie obejrzyj nogi z przodu i z tyłu.

Kolor części `carved` z jej rysunków (D-344): `paint` + `bands` (pierścienie na granicach kolorów, bez nich cienkie paski rozmywają się na dużych ściankach). Próbka przy krawędzi rysunku i przy otworze twarzy łapie kontur i ciemne wnętrze: obszycia zostaw w stałym kolorze (`keep_edge`). Malowane ścianki nie łączą się przy redukcji, więc licz trójkąty po włączeniu.

Kolor z arkusza całej postaci (D-346, `posed.paint`): surowy kolor na trójkąt daje plamy; zawsze wygładzaj między sąsiednimi ściankami i odrzucaj kolory dalekie od własnego (to sąsiednia część, bo sylwetki pokrywają się w ok. 87 %).

Kontur płyt samym kolorem wierzchołków nie działa (D-347): przyciemnianie rogów ścianek jest niewidoczne albo brudzi całe części. Czytelna obwódka to cienki pasek geometrii albo osobna płyta z grubością; zaplanuj na nią trójkąty.

Twarz człowieka ma sędziego (D-348): `--compare <katalog>` wypisuje oko, brew, usta, profil i zapisuje `<nazwa>_face_diff.png`. Uruchom go po każdej zmianie liczb twarzy; oko i brew są sprzężone (brew buduje się względem oka), więc poprawiaj jedno i sprawdzaj drugie.

Klipy postaci na miejscu (D-353, `humanoid_clips.py`): stopy przypinaj `pin`, dłonie prowadź `@reach`; dla ciosów, łuku i czaru daj `carried=True` (punkty względem klatki w spoczynku: barki ±0,16 / 0,02 / 1,40, zasięg nadgarstka 0,45 m – policz odległość każdego klucza od barku, zanim uruchomisz). Punkty w przestrzeni świata tylko dla rzeczy leżących na ziemi (roślina, tusza). Narzędzie oburącz: `hands=0.19` i `_held`. Zginaj postać w biodrach (`root`), nie w plecach: zwijany grzbiet wjeżdża w dłonie. Po każdej zmianie `--check` (z `KEEP_BLEND=plik.blend` budujesz raz, potem `humanoid_rebake.py` przelicza klipy na zapisanym pliku w ok. 2 min) i obejrzyj klatki z patykiem w dłoni – bez narzędzia nie widać, czy ruch ma sens. Miernik wcinania mówi, w którą część kończyna wchodzi i kiedy; widok z góry pokazuje przyczynę szybciej niż liczby.
Obrót narzędzia w pięści (D-355): strona robocza = kierunek knykci (`edge_axis`), `hold` sam obraca pięść wokół trzonka tak, by patrzyła od postaci (ostrze, żeleźce, grzbiet łuku; cięciwa do postaci); `--check` pokazuje `edge off N`. Nowe narzędzie modeluj tą stroną w kierunku knykci, a w podglądzie (`humanoid_rebake.py`, `PROPS`) daj atrapę z wyraźną stroną roboczą, bo na patyku obrotu nie widać.
Postać w grze (D-366): ciemne kolory wierzchołków (skóra, szare spodnie) gra zgniata tonem do bordo i czerni, a odbicie nieba barwi je na fioletowo. Nie przemalowuj modelu: materiał postaci ma mały połysk (`metallic_specular` 0,15) i `DIFFUSE_LAMBERT_WRAP`, a komplety rozjaśnia `character_paint` w `visuals.json`. Kuszę, kostur i włócznię trzymają osobne klipy (`crossbow`, `*_pole`); kierunek celowania dłoni daje kanał `hand_r@edge`, a dwie ręce na jednym przedmiocie bez `hands` oznacz `together=True`.

## 5e. Wierzchowce i rząd (koń, D-374)
Zwierzę z arkusza jak T1–T6, ale **ostatni segment nogi (kopyto) musi mieć co najmniej dwa wiersze**: z jednym
noga kończy się środkiem pierścienia kilka cm nad ziemią, a kopyto nie dostaje własnej kości (porównanie
`--compare` pokazuje wtedy całe kopyto na czerwono, `animal_check` – „nigdy nie dotyka ziemi”). Rząd i pancerz:
`horse_tack.py` – skorupy (`shell`: ściany konia w obszarze odsunięte po normalnych, wagi wierzchołka spod spodu;
lamówka to pasek `lip` wzdłuż brzegu, nie kolor brzegowych ścian – duże trójkąty dawały szachownicę),
zwisające sukno jako prostokątne panele (`_panel`), siodło jako bryła z łukowym przekrojem (skorupa podniesiona
funkcją robiła „rogi”). Maści: ta sama siatka zbudowana drugi raz inną paletą i przepisane kolory (topologia
identyczna, bo losowanie nie zależy od palety). Arkusz rzędu: `--tack <png>`.
Grzywa z góry: samo ostrze `crest` to z kamery cienka kreska, a grzbiet szyi wychodzi „łysy” (autor wypatrzył
w widoku z góry). Grzbiet szyi pod grzywą maluj kolorem grzywy (`_crest_line`), ostrze szerokie (26 px).
Siad jeźdźca (D-377): odchylenie ud (`roll` w `leg_upper`) NIE jest lustrzane jak u rąk – obie nogi szły w tę
samą stronę. Zamiast kątów przypnij kostki (`pin` z `at` i `lift`), kolana znajdą się same. Kołysanie daje
kość grzbietu konia (`MountView.seat_transform`); ruch sprawdzaj sondą jadącą po trasie, nie zrzutem w miejscu.
Wół (D-378): rogi bez flagi `t` na stacjach szyi/głowy pod nimi – cięcie sylwetki łapało róg i robiło płetwę na karku. Skorupy pasków na dużych ścianach (wół) wychodzą poszarpane: pasek, popręg, kantar rób jako taśmę w przekroju ciała (`ox_tack._strap`). Klipy żubra zwijały krótkie nogi woła pod brzuch (przednie kopyta w powietrzu) – kopytne z nogą z trzech części startuj od klipów konia. Nowy wierzchowiec: wpis w `MOUNTS` (`gen_animals.py`), moduł rzędu z `tack()`, `mount_models` w `visuals.json`.

## 5f. Bohater: ciało z arkusza i blachy z promieni (`gen_human.py`, D-382, D-385, D-386, D-387, D-393, D-396, D-397, D-398, D-399, D-401)
W grze jako `player.glb` od D-398 (gracz, symulowani gracze, bandyci): po zmianie zbuduj `gen_human.py -- game/assets/characters/player.glb --game` i zrób zrzuty z gry. Kolejne zestawy (tiery) rób tym samym sposobem:
plik `human_set_<zestaw>.py` na wzór `human_set_plate.py`, kładziony `human_plates.Smith`.
- **Drabinka tierów (D-399, szata):** 3 kształty (`STAGES = (1, 2, 4)`, `build(s, fig, stage)` zwraca
  `{slot: tag}`) + paleta na tier (`TIER_LOOKS`, T4 = `PAL`, zapis `--paint game/data/armor_tiers.json`).
  Sloty, których etap nie zwraca, i tak kładź: reszta ma się do nich dopasować, potem są usuwane.
  `fit` bierze najdalsze trafienie i zakłada promienie **z wnętrza** – nakładki z promieni rzucanych z góry
  nie działają. Kontrola klipów jest wspólna dla wszystkich części (ziemia z wszystkich niemiękkich),
  więc niski dodatek (kołnierz T6, kaptur T2) obniża ziemię całej postaci: daj mu `SOFT` (`"Chest_x6"`, albo
  `(poniżej, powyżej)`), a T1 bez naplecznika i tak „wisi” 4 cm w śmierci. Dodatki na lustrzanych połówkach
  (pelerynka powstaje w `finish`) kładź z `pair=True`, inaczej druga strona zostaje pusta. Gdy kontrola
  zgłasza cięcie, sprawdź je osobno dla każdej części (ukryty wierzchołek rękawa między ciałem a zamkniętą
  peleryną liczy się jako „w środku”); `poke` i `layers` porównane z T4 pokazują, czy to fałszywy alarm.
  Płyty i skóra (D-401): kształty niższych tierów składaj z tych samych funkcji z przełącznikami (`kind`, `plain`,
  `shape`), nie z kopii. Warstwy na sobie (rękaw przeszywanicy pod karwaszem) pogrubiają kończynę: ramię zaczyna
  wchodzić w napierśnik i podnosi ciało w śmierci – pod blachą zostaw jedną warstwę. Która część podnosi postać, sprawdzisz
  `--patch "gh.human_set_<zestaw>.SOFT['<Slot>_t<N>']=9.0" check death` po kolei dla slotów. Kolory tierów: próbka
  arkusza przez krzywą `PAL`, mnożona względem T4 tego samego arkusza (nie dla barw dalekich od T4: czerwony tabard
  z niebieskiego wychodzi przesycony – te ustaw ręcznie), potem korekta po zrzucie z gry.
- **Buduj w pozie z arkusza**, nie w T: obrys nakłada się wtedy wprost na rysunek (`--compare`), a pozę T liczy
  odwrotne skinowanie (`human_mesh.to_rest`). Klipy liczą kąty od T, więc zostają te same.
- **Kolory z arkusza w grze wychodzą za ciemne i zbyt nasycone.** Gra ma krzywą tonalną filmic: ścianka w słońcu
  jest ok. 1,35 × jaśniejsza od koloru wierzchołka, w cieniu ok. 0,7 ×. Paletę (`PAL`) wypalaj pod to (jaśniej
  i szarzej niż na arkuszu), a arkusz w Blenderze renderuj w „Raw” ze światłem jak w grze (`render()`), inaczej
  podgląd kłamie i dowiesz się o tym dopiero ze zrzutu z gry.
- **Zbroja sprawdzona tylko w pozie spoczynkowej przepuszcza ciało w ruchu.** Po każdej zmianie blach i wag:
  `human_probe.py poke "idle:0,walk:0.25,run:0,run:0.25,ride:0,gather:0.3,mine:0.7,attack:0.3"` na scenie z
  `--blend` (sekundy, bez przebudowy), potem zrzuty z gry `pose <klip> 1 <udział>`.
- **Gdy skóra wychodzi przez sztywną blachę, najpierw patrz na wagi skóry, nie na kształt blachy.** Sonda
  wypisuje wagi punktu. Automat Blendera dawał udom połowę skóry bioder aż po pas, a ramionom 20–58% boku i
  pleców tułowia: stąd udo w folgach i „koszula” na całym napleczniku w siodle. Reguły są w `bone_heat`
  (`HIPS`, `ARMPIT`/`ACROMION`); dwie nieudane łatki kształtu = szukaj w wagach.
- **Co wisi na biodrach (tabard, folgi), nie może być sztywne** ani mieć udziału uda ustalonego wysokością:
  bierz wagi od najbliższej skóry (`fig.soft`), goleń i stopę złóż w udo, pod pasem trzymaj z pasem.
- **Kolejność blach: co leży pod spodem, buduj pierwsze** i kładź następną na nie (`grow` do drzewa osłony), np. blacha brzucha, potem napierśnik, którego dolny brzeg (z lamówką) na nią zachodzi (D-386). Tam, gdzie się stykają, blacha spodnia musi iść z kością wierzchniej (góra brzucha z `chest`), inaczej przy pochyleniu wysuwa się przed brzeg. Sprawdzaj `human_probe.py layers "<klip>:<udział>,..."`: wypisuje, co leży na czym, i chwile, w których spodnia wychodzi przez wierzchnią.
- **Naramiennik nie może iść w całości z ramieniem**: przy uniesionej ręce jego część przy szyi nurkuje pod obojczyk. Udział ramienia stopniuj od 0 przy szyi do 0,4 na zewnątrz (`worn` w `shoulders`), kryza zostaje pionowo (D-387). Folgi na zginanym stawie (palce) dawaj na wagi skóry (`fig.soft`) i tylko po stronie grzbietu; sztywne odstają od kostek, a skrzydło od strony dłoni wchodzi w kciuk. Gdy zginany staw wchodzi w sąsiednią część ciała (pięść w kciuk), popraw klip bohatera (`hero_clips`), nie blachę.
- **Blachy na rękawicy albo bucie kładź na nich, nie na skórze**: `s.grow("gloved", "arm", [glove])` i `tree="gloved"`, odstęp mniejszy o grubość rękawicy. Rękawica z `hm.swell` na płaskiej bryle (palce) puchnie na brzegach 2× bardziej niż na płaskim, więc blacha liczona od skóry chowa brzegi w rękawicy. Daj gęste promienie (folgi: 9 kolumn), inaczej płaska ścianka między nimi odsuwa się o 1–2 cm, żeby ominąć wypukłość, i blacha wygląda jak klocek (D-393).
- **Rękawica czyta się jako stal dopiero grzbietem dłoni do kamery**: w postoju i chodzie dłoń obrócona o −40°
  (`hero_clips`), inaczej z przodu widać ciemny spód dłoni.
- **Podgląd w grze bez podmiany na stałe:** `tools/probe/hero_swap.sh on <glb z --game>`, zrzuty, potem `off`
  i `git status` (żadnych zmian w `game/`). Wszyscy w grze dzielą model, więc agenci chodzą wtedy w samych
  koszulach. Do porównania zrób te same ujęcia starego modelu po `off`.
- **Drugi komplet (skóra, D-396):** każdy komplet buduje własny `Smith` na tym samym ciele, a `--show <komplet>` wybiera, co idzie na arkusz, do porównania i do `--check` (kontrola liczy tylko widoczny komplet; sonda: `--set`). Klipy są wspólne: część, która w jednym komplecie schodzi pod ziemię (sztywna cholewa przy klęku), podnosi postać we wszystkich, więc po dodaniu kompletu sprawdź `--check --show` każdego. Skórzane części (cholewa, paski) dawaj na `fig.soft`. Przy skórze nasycenie palety × 0,92, nie × 0,67 jak przy stali (brąz wychodził różowy). Co nosi się na barkach (pelerynka kaptura), wkładaj do `Chest`, nie `Head`: komplety się mieszają, a w `Head` weszłoby w obojczyk płytówki. Rzeczy przy biodrach (sakwy) sprawdzaj w `walk_pole`/`run_pole`: ręka z kosturem idzie tuż przy boku.
- **Szata (D-397):** pomiary z widoku z boku są przesunięte o `SHIFT` (0,03 m): y świata = bieg z arkusza + 0,03, inaczej kapelusz i poły lądują za daleko. Bryły, których nie da się rzucić promieniami (szpiczasty kapelusz z zawiniętym czubkiem), buduj ręcznie z pierścieni wzdłuż krzywej (`tube`) i odsuwaj od głowy (`clear`). Szerokie złote lamówki to osobne komórki siatki z wyglądem `gold`, nie `rims` (te są tylko grubością brzegu). Poły to dzwon (superelipsa) z rozcięciami jako usuniętymi komórkami. Pelerynka: promienie od osi tułowia albo ramienia, zależnie od tego, co bliżej; dodaj rząd nad wypukłością klatki, inaczej płaska ścianka między rzadkimi rzędami przepuszcza szatę („romby”). **Długi materiał** (poły do łydki, kapelusz) oznacz jako miękki (`SOFT` w zestawie): bez tego przy klęku i śmierci podnosi postać we wszystkich kompletach. Co leży pod pelerynką (góra rękawa), dawaj na wagi pelerynki; większy udział ramienia w samej pelerynce psuje inne klipy (rozciąga ją przed klatką przy uniesionej ręce). Dolny rękaw kładź na górnym (`grow` z górnym rękawem) z zakładką na łokciu, ale niedużą: za długa wchodzi w udo przy klęku.
- Zrzut do pokazania autorowi: `cam 2.6 180 10` (niski kąt, postać na cały kadr); tekst profilera kończy się
  na y ≈ 275 px, hełm zaczyna się tuż pod nim, więc przycinaj od 279.

## 5g. Budynki miast: plan, sędzia, tablica barw (`gen_buildings.py`, D-394, D-395, D-400)

Budynek to **plan** (`tools/models/buildings/<nazwa>.json`) składany z zestawu części w jeden `.glb`
(`game/assets/models/buildings/`). Pełny opis plików i komend: `tools/models/README.md` → „Budynki miast”. Kuźnia
(`forge.json`) jest wzorcem: skopiuj jej plan i zmieniaj.

1. **Referencja to arkusze do pomiaru** (prompty: `concept-art/prompty_referencji.md`, rozdz. 4k): rzuty proste na
   magentowym tle z szarym manekinem 1,8 m (skala i linia ziemi), osobno widoki z kamery gry. Zwykły „ładny obrazek”
   w perspektywie nie nadaje się do mierzenia: poproś o arkusz.
2. **Od bryły do detalu, każdy poziom z liczbą.** `building_check.py -- <nazwa> --fit massing` (pudła pod obrysy), potem
   `--fit structure`, dopiero potem powierzchnia i wyposażenie. Nie dłub w detalach, gdy pokrycie obrysów rzutu
   mierniczego (`fixed`) jest poniżej 0,90. Widoki z kamery gry (`"judge": true`) nie dopasowują, tylko oceniają.
3. **Rzuty z generatora obrazków sobie przeczą** (wiata w innym miejscu, skośny „przód”, perspektywa w rzucie z góry).
   Nie uśredniaj: każdy wymiar ma jeden rzut-wzorzec, sprzeczne miejsce wyłącz pudłem `ignore` z opisem `_ignore`
   i powiedz o tym autorowi.
4. **Kolory mają dwie przestrzenie.** `building_kit.PALETTE` to barwy arkusza (stroisz je `--palette`; wiarygodne są
   liczby widoku głównego, zbiorcze „all views” mylą, bo światło zależy od widoku). Kolory dla gry wylicza eksport z
   `tools/models/building_colours.json`. **Nigdy nie poprawiaj palety po wyglądzie w grze.** Kolor w grze odstaje albo
   zmieniło się światło gry: `GODOT=<godot> tools/models/building_colours.sh`, potem `gen_buildings.py` od nowa.
5. Mur z `kit.masonry` ma pod fugami ciemny podkład (`backing`); na powierzchni, która nie stoi pionowo (posadzka,
   okap paleniska), dodaj `levels=True`, inaczej między kamieniami widać na wylot.
6. Wnętrza, które świecą (palenisko, nisza z żarem), maluj gradientem żaru, nie jednym pomarańczem; światło paleniska
   słabe w dzień (`energy` ok. 0,7) z mnożnikiem `night`, inaczej posadzka w południe robi się pomarańczowa.
7. Do `tools/models/buildings/` wkładaj tylko plany: generator bierze stamtąd każdy `*.json`.
8. **W grze**: wpis w `visuals.json` → `station_models` (dotyczy rodzaju stacji, więc budynek staje w każdym mieście;
   układ miast jest obrócony, obejrzyj co najmniej dwa: `tpcity dawnhold|goto armory|cam 15 315 40 5.5 0` oraz
   `tpcity frostpeak|goto armory|cam 15 135 40 -5.5 0`). Kotwica `door` leży na ziemi przed wejściem, pudła `solids`
   nie mogą jej zasłaniać (pilnuje tego `test_visual_assets`). Oglądaj w południe, o zmierzchu i w nocy.
9. **Koszt mierz, nie zgaduj**: `buildings greybox` kontra `buildings models` w `tools/probe/shot.sh` na trzech
   jakościach (`PROBE_PRE="gfx quality low"`...). Cienie liczą siatkę jeszcze raz albo dwa; automatyczne LOD-y Godota
   nie upraszczają muru z osobnych kamieni, dlatego generator robi własne `_Far` i `_Shadow` (D-402); nowy element,
   którego cień lub sylwetkę widać (cienkie belki, łuki), dopisz do `SHADOW_KINDS`.
10. **Kadr stanowiska zależy od strony działki** (`face` w `town_layouts.json`): `goto <stacja>` stawia gracza przed
   drzwiami, `cam 15 <obrót> 42 dx dz` celuje w środek działki. W Dawnhold: front `s` → `315 … 0 -głęb/2-1`, `e` → `45 … -(głęb/2+1) 0`,
   `w` → `225 … +(głęb/2+1) 0`, `n` → `135 … 0 +(głęb/2+1)`; Frostpeak jest obrócony o 180° (obrót +180, przesunięcia z minusem).
   Wiata z dachem jednospadowym nad podwórzem zasłania z kamery wszystko pod sobą: to, co mówi o rzemiośle, stawiaj przed nią (D-411).
11. Mniejszy model niż szara bryła odsłania to, co bryła zasłaniała (głaz w rogu działki we Frostpeak, D-412): obejrzyj działkę
   także z `buildings model <stacja> none`, zanim zaczniesz poprawiać model.
   Przełączniki dev (`buildings greybox`, `buildings model ...`) zostają między zrzutami jednego uruchomienia `shot.sh`:
   w każdym ujęciu pomiaru ustaw stan jawnie, inaczej drugie ujęcie mierzy to samo co pierwsze.
10. **Dach z łupka (D-408)**: tylne ściany są w grze ukryte, więc każda szczelina między rzędami to dziura na wylot
   (magenta na arkuszu). Przy ściętych rogach płytek rzędy muszą zachodzić o ok. 0,3 kroku. Duże ścięcia rogów
   dają „rybią łuskę”: 2–4 cm wystarczą. Krawędzie iglicy (`_pyramid`) rób belką po krzywej, nie drutem.
11. Arkusz bywa sprzeczny także co do **rozstawienia rekwizytów** między rzutami: ustawiaj je wg widoku z kamery gry
   (ten autor ogląda najczęściej), a rzut z góry obrócony na arkuszu pomiń (skaner zakłada x obrazka = x świata).
12. **Stanowiska i domy z części zestawu (D-409)**: bez własnego arkusza budynek składasz z `building_house.py`
   (`stone_storey`, `frame_storey`, `chimney`) i części dachu; część przesuwasz `offset`/`turn`. Nową część zestawu
   sprawdzasz na jej panelu: plan w `buildings/kit/` z `tag` na częściach i widokach (`building_check.py -- kit/walls`).
   Szczyt na murze (belka wiązarowa nad okapem) wbijał krokwie i zastrzały w łupek: krokwie i łuki liczą się teraz od
   połaci, ale nowy kształt dachu zawsze obejrzyj `--look` z góry. Plany stanowisk z `"lean": true` (kamień 12 trójkątów);
   budżet stanowiska z podwórzem ok. 16 tys., zwykłego domu ok. 6 tys.
13. **Budynki projektów rozwoju (D-413)** stoją na działce dopiero po ukończeniu projektu: do zrzutów daj
   `build <miasto> all`, a działkę znajdziesz `goto <działka>` (np. `sw_a`). Szyba lukarny (i każde okno na płycie tynku)
   musi leżeć co najmniej 3 cm przed tynkiem, inaczej w grze migocze albo znika. Belki szachulca nie rysują ścianek od
   strony muru (`beam(back=False)`): po zmianie części, której używa wiele budynków, wyeksportuj wszystkie od nowa.


## 6. Po wszystkim

`docs/ROADMAP.md` (odhacz), `docs/DECISIONS.md` (najwyższy numer `D-` czytaj z `origin/main` tuż przed wpisem,
równolegle pracuje inna sesja), tabela w `tools/models/README.md`, źródło i licencja w `ASSETS.md`
(Tripo: wygenerowane z referencji autora). Trafiłeś na nową pułapkę? Dopisz ją do punktu 5 tego pliku.
