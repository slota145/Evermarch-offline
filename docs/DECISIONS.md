# Dziennik decyzji

Każda istotna decyzja projektowa lub techniczna: data, decyzja, uzasadnienie, kto zdecydował.
Najnowsze na górze.

## 2026-12-11: Ruiny i łuki

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-301 | **Miejsca z ruinami** (`SectorBuilder.ruin_site` / `_ruins`, dane `visuals.json` → `ruin_sites`, szansa per biom w `world.json` → `ruins`): w części sektorów jedno skupisko ruin (wyżyny 40%, pustynia 35%, polany 30%, las 25%, śnieg 20%, bagna 15%), ≥ 20 m od brzegu sektora (więc sąsiedzi nie muszą o nim wiedzieć), ≥ 12 m od drogi, ≥ 70 m od miasta, z dala od obozów i wody. Trzy układy losowane z ziarna: **brama** (łuk w środku, mury, kolumny, gruz), **świątynia** (krąg 3–5 kolumn, leżące kolumny, czasem narożnik), **dom** (narożnik ze schodami, mur, gruz). Łuki, mury i narożniki zwrócone frontem do kamery (najwyżej 45°, inaczej widać je bokiem jako kreskę). Gracz wpada na filary łuku, mury, kolumny i gruz (`solids`: kilka walców w układzie modelu). W śniegu wersja ośnieżona, na pustyni osobny zestaw z piaskowca. Komenda deweloperska `tpruin [n]` (i przycisk „Do ruin” w menu) | Ruiny to „ciekawe miejsca” z konceptów (ROADMAP G2 pkt 5); rzadkie, żeby nie spowszedniały | Autor (ankieta: „Ruiny i łuki”) / Claude |
| D-300 | **Zestaw ruin z kodu** (`tools/models/gen_ruins.py`, referencja `ref_ruiny.jpg`): `Ruin_Arch` (~4,2 m, łuk z klińców z wystającym zwornikiem, prawa strona wykruszona schodkami), `Ruin_Wall` (3,8 m, poszarpana góra, filar na końcu, bloki przed murem), `Ruin_Pillar` (kwadratowy cokół, baza z wałkami, trzon złamany skośnie), `Ruin_Pillar_Fallen`, `Ruin_Corner` (ściany w L ze schodami), `Ruin_Rubble`. Bloki to prostopadłościany ze ściętymi górnymi krawędziami (20 trójkątów) ze szczelinami; mech na całym wierzchu bloku, bluszcz z płaskich listków. 220–1060 trójkątów. Drugi plik `ruins_sand.glb`: ten sam kształt z piaskowca, bez mchu i bluszczu (odcień przez `tint` tylko przyciemnia, więc piaskowiec wychodził brudny). Arkusz: `concept-art/models/ruiny_arkusz.jpg` | Wierne referencji, tanie na telefonie | Claude |

## 2026-12-11: Obozy bandytów i legowiska wilków

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-300 | **Arnika T4** (`gen_node_plants.py`, referencja `ref_ziolo_t4_arnika.jpg`): płaska rozeta szerokich jasnozielonych liści (`oval_leaf`), z niej 6–7 osobnych łodyg różnej wysokości z parą małych liści w połowie, każda z jednym dużym postrzępionym pomarańczowym kwiatem (`sun_flower`: 13 wąskich płatków wokół brązowego środka) albo pąkiem. Wpół zebrana: część łodyg ścięta, rozeta zostaje; po zbiorze: pieńki w mniejszej rozecie i jeden leżący kwiat. Skala 1,4. ~630–680 / ~360–450 / ~250 trójkątów | Autor zaakceptował | Autor / Claude |
| D-299 | **Zwierzęta T1–T6 to jedna leśna drabinka:** zając T1 i jeleń T2 (uciekają), dzik T3, wilk T4, niedźwiedź T5, żubr T6. Biomy dostają **przemalowania** tych samych modeli (np. biały wilk i niedźwiedź w śniegu, piaskowy dzik na pustyni), nie osobne gatunki. Wszystkie sześć modelujemy **w Blenderze z kodu** w jednym stylu (kolory wierzchołków, kości i animacje), a wilk i jeleń z paczki Quaternius zostaną zastąpione. Referencje z Gemini: dwa arkusze na zwierzę (pięć widoków w pozie pod szkielet + sześć zbliżeń), prompty w `concept-art/prompty_referencji.md` rozdz. 4d. Zmienia D-256 w części o zwierzętach (Tripo „na razie nie”) | Sześć sylwetek łatwych do odróżnienia z kamery z góry, cztery już są w danych; 6 modeli i wspólne animacje mieszczą się w budżecie telefonu | Autor (ankieta) |
| D-298 | **Dziurawiec T3** (`gen_node_plants.py`, referencja `ref_ziolo_t3_dziurawiec.jpg`): 8–10 rudych łodyg rozchodzących się w kielich z parami małych ciemnych liści i rozwidleniami u góry, nad nimi szeroka, prawie płaska czapa z ~27 złotych pięcioramiennych kwiatów (`wort_flower`, pomarańczowy środek) i kilku czerwonych pąków na zwartym korpusie (z góry złotym, od spodu zielonym, żeby między kwiatami nie prześwitywała zieleń). Wpół zebrany: jedna strona czapy i jej łodygi ścięte do pieńków; po zbiorze: rude pieńki, liście przy ziemi, jeden opadły kwiat. Skala 1,4. ~1200 / ~700 / ~170 trójkątów | Autor zaakceptował | Autor / Claude |
| D-297 | **Kostury T1–T6** (ogień, mróz, światło, natura) w `gen_held_items.py`, ~1,4 m. T1–T2 sękata gałąź z owijką, od T3 obrobione drzewce z pierścieniami. Głowice wg ikonek: ogień – kryształ w szponach, od T5 złota spirala; mróz – lodowy kryształ, srebrne wstęgi od T4, płatek śniegu na T6; światło – słoneczny pierścień z promieniami i kulą, skrzydełka od T5; natura – splecione gałęzie z liśćmi, kwiaty od T3. Kryształy świecą (materiał Glow). **Płomień kostura ognia** to ten sam efekt co w pochodni (`TorchFire`, mniejszy, nad kryształem) i pali się tylko w dłoni. **Poza walką na plecach** jak włócznia (`back_spear`), w walce w dłoni z narzędziem | D-277 (ankieta autora) | Claude |
| D-296 | **Wystrój obozów potworów** (`SectorBuilder._camp_props`, dane `visuals.json` → `camp_looks`): bandyci i herszt → obóz (ognisko w środku z prawdziwym płomieniem `TorchFire` ×3,2, ławki twarzą do ognia, 1–3 namioty wejściem do środka, skrzynie, beczki, stojak z bronią, czasem wieża strażnicza; dookoła **palisada na łuku 250°** o promieniu 11,5 m, z chorągwią przy wejściu). **Wejście obraca się w stronę drogi**, jeśli ta biegnie obok; elementy i palisada nie stają na drodze (2,6 m), a płoty przydrożne omijają obozy. Wilki i niedźwiedzie → legowisko (jaskinia ×1,45 wejściem do środka, gniazdo, kości). Losowanie z ziarna obozu, więc sąsiednie sektory się zgadzają. Gracz wpada na namioty, skrzynie, ognisko, palisadę i jaskinię; potwory nie (kolizje tylko gracza, jak przy płotach). W śniegu wersje ośnieżone (`*_snow`) | Obozy z gry to dotąd same potwory na trawie; ref. autora (`ref_oboz`, `ref_palisada`, `ref_legowisko`) | Autor (ankieta: „Obozy bandytów”) / Claude |
| D-295 | **Trzy zestawy z kodu** (`tools/models/gen_camp.py`): `camp.glb` (`Camp_Tent`, `Camp_Fire` – płomień i żar jako „Glow”, `Camp_Crate`, `Camp_Barrel`, `Camp_Bench`, `Camp_Rack`), `palisade.glb` (`Pal_Wall_1/2` – odcinek 3 m z zaostrzonymi palami i zastrzałami od środka, `Pal_Short` na końce, `Pal_Tower`, `Pal_Banner`), `den.glb` (`Den_Cave` – podkowa głazów z płytą dachu, mech, ciemne wnętrze; `Den_Bones`, `Den_Nest`). 100–1050 trójkątów na obiekt. Arkusz: `concept-art/models/oboz_arkusz.jpg` | Wierne referencjom, tanie na telefonie | Claude |

## 2026-12-11: Łuki i kusze

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-293 | **Łuk i kusza T1–T6** w `gen_held_items.py`. Łuk refleksyjny ~1,2 m (drewno wg ikonek: T1 jasna brzoza, T2 złote, T3 brązowe, T4 czerwone ze srebrnymi końcówkami, T5 szarobrązowe z fioletowym uchwytem i gwiazdkami, T6 białe ze złotem), owinięty uchwyt, cięciwa przylegająca do zawiniętych końców ramion i odchodząca od nich dopiero na zgięciu (uwaga autora). Kusza ~0,8 m: łoże z kolbą w kolorze drewna wg tieru, metalowe łęczysko wg tieru (miedź, żelazo, kobalt, srebro, fiolet, mithril), strzemię, napięta cięciwa i bełt (T5–T6 ze świecącym grotem). **W walce**: łuk pionowo w lewej dłoni (`left_hand_bow`), kusza w prawej skierowana do przodu (`right_hand_crossbow`); kierunki liczone odwrotnym obrotem dłoni z klipu idle. Takie bronie trzymane są poza chwytem narzędzia (`Outfit.DRAWN`). **Poza walką na plecach**: łuk po skosie (`back_bow`), kusza płasko, łożem w górę (`back_crossbow`). Animacja ataku jest wciąż zamachem jednoręcznym | D-277 (ankieta autora) | Claude |

## 2026-12-11: Drogowskazy i latarnie przy drogach

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-294 | **Szałwia T2** (`gen_node_plants.py`, referencja `ref_ziolo_t2_szalwia.jpg`): rozeta owalnych szarozielonych liści w trzech warstwach (`oval_leaf`: liść złamany wzdłuż nerwu), pośrodku 8–10 pionowych fioletowych kłosów (`sage_spike`: 4–5 okółków zwężających się ku szpicowi). Wpół zebrana: jedna strona liści i część kłosów ścięta do pieńków; po zbiorze: pieńki, kilka małych liści, jeden leżący kłos. Skala 1,5 (przy 1,3 ginęła w trawie), fiolet przesunięty w stronę purpury, bo w grze wychodził niebieski. ~680–810 / ~420–490 / ~200 trójkątów | Autor zaakceptował | Autor / Claude |
| D-292 | **Rozstawienie drogowskazów** (`SectorBuilder._signposts`, liczone z samych linii dróg, więc sektory się zgadzają): na każdych rozstajach (koniec drogi leżący na innej drodze) drogowskaz z trzema strzałkami 4,6 m od środka, w najszerszej luce między drogami; tam, gdzie droga wychodzi z miasta (44 m od środka), drogowskaz z jedną deską 3,7 m z boku drogi, strzałką od miasta, a naprzeciw latarnia z ramieniem nad drogą. **Deski najwyżej 45° od linii wschód–zachód** (kamera patrzy na północ, deski widziane bokiem to kreska); strzałka zachowuje kierunek wschód/zachód. Gracz wpada na słupek (promień 0,22 m). W górach wersja ośnieżona (`world.json` → biom `signs`). Parametry: `visuals.json` → `signposts`. Szkło latarni świeci stale (`glow` 2,0 w `decor_models`, powierzchnia „Glow”, bez węzła światła) | Rozstaje i wyjazdy z miast to miejsca, gdzie gracz szuka kierunku; czytelność z kamery ważniejsza niż realizm ustawienia | Autor (kolejność) / Claude |
| D-291 | **Zestaw drogowskazów z kodu** (`tools/models/gen_signposts.py` → `game/assets/models/signposts.glb`, referencja `ref_drogowskaz.jpg`): `Sign_Single`, `Sign_Single_Tilted` (deska z dwóch desek ze strzałką), `Sign_Cross` (trzy strzałki: prawo / lewo / prawo, lekko krzywe), `Sign_Lantern` (ramię z zastrzałem, żelazna latarnia na haku, szkło jako materiał „Glow”). Słupki i belki z helperów płotów (`gen_fences.py`), więc drewno pasuje do płotów; u stóp 7–8 kamieni. Tył desek tylko trochę ciemniejszy, bo z kamery często widać tył. 286 / 286 / 346 / 468 trójkątów. Latarnia większa niż w pierwszej wersji (szkło 0,38 m, jak na referencji) | Wierne referencji, tanie na telefonie | Claude |

## 2026-12-11: Bronie dwuręczne na plecach

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-290 | **Topór bojowy, młot i włócznia T1–T6** w `gen_held_items.py` (wspólne drzewce `shaft`: owijka, pierścienie i okucie wg tieru; T5 fioletowe, T6 jasne ze złotem). Topór: dwustronne ostrze z półksiężycowymi krawędziami, kolec na górze od T2 (T3 złote romby, T4 zawijasy, T5 gwiazdki, T6 złote skrzydła i klejnot), ~1,2–1,4 m, 730–960 trójkątów. Młot: fazowany obuch z obręczami przy obu obuchach, kolec na grzbiecie od T2, boczne kolce od T4, ~1,0–1,2 m, 570–800 trójkątów. Włócznia: ~1,75 m, liściasty grot z graniem, wąsy przy tulei od T3, 500–680 trójkątów. **W walce w prawej dłoni** (jak miecz, D-280; animacja ataku jest na razie jednoręczna), **poza walką na plecach po skosie**: topór i młot obuchem nad lewym ramieniem (`back_weapon`), włócznia prawie pionowo (`back_spear`), przypięte do `Spine02` (`CharacterModel.PLACES`, `Outfit.CARRY`) | D-277 (ankieta autora: broń na plecach/pasie) | Claude |

## 2026-12-11: Płoty wzdłuż dróg

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-289 | **Rumianek T1, pierwsze zioło** (`gen_node_plants.py`, referencja `ref_ziolo_t1_rumianek.jpg`): zioła `herb_t1..t6` robimy tym samym tokiem co włókna, ale jako niższe, zbite sylwetki (poduszki, rozety, kępki), żeby z góry nie myliły się z roślinami na włókno. Rumianek: niska poduszka pierzastych liści (`palm`) na zwartym zielonym korpusie, 15–17 koszyczków (`daisy`: żółta kopułka w wieńcu 8 białych płatków) na krótkich łodyżkach, kilka pąków. Wpół zebrany: jedna strona ścięta do pieńków; po zbiorze: pieńki, małe listki, dwa leżące kwiaty. Skala 1,3. ~1045–1140 / ~640–680 / ~320 trójkątów. Znane: łata ziemi po zbiorze wygląda jak wystający klocek (jak w D-276) | Autor zaakceptował | Autor / Claude |
| D-288 | **Ciągi płotów przy drogach** (`SectorBuilder._fences`): każdy prosty odcinek drogi dzielony na bloki po 36 m, w bloku rzut ziarnem (nie per sektor, więc sąsiednie sektory się zgadzają) o szansie z `world.json` → biom `fences` {kind, chance}: polany 0,5, wyżyny 0,35, góry 0,3 (`fence_snow`, ośnieżony), las 0,2, bagna 0,08, pustynia brak. Ciąg ma 3–8 przęseł po 2 m, 3,9 m (+/-) od osi drogi, po losowej stronie, żerdziami do drogi; ok. 22% krzywych, 10% połamanych, na końcu sam słupek. Ciąg odpada w całości, gdy słupek stałby poza terenem do chodzenia, przy wodzie, bliżej niż 34 m od miasta, na innej drodze albo na stopniu > 0,7 m. Na pochyłości przęsło jest ścięte (słupki pionowo, żerdzie wzdłuż stoku). Parametry w `visuals.json` → `fence_runs`. **Gracz wpada na płot** (cienkie pudło na przęsło), symulacja i agenci go nie widzą (jak pnie drzew) | Pierwsze „rzeczy ludzkie” z grafik (punkt 5 G2) przy tym, co już mamy: drogach. Krótkie ciągi zostawiają przejścia | Autor (kolejność) / Claude |
| D-287 | **Przęsła do ciągów** w `gen_fences.py`: `Fence_Run`, `Fence_Run_Crooked`, `Fence_Run_Broken` mają jeden słupek na początku (x = −1) i żerdzie na całe 2 m, więc sąsiednie przęsła dzielą słupek (stare segmenty z dwoma słupkami dawały w rzędzie podwójne słupki). Model z innego katalogu i jeden obiekt z zestawu: ścieżka `res://...glb#NazwaObiektu` w `decor_models` | Ciąg wygląda jak jeden płot | Claude |

## 2026-12-11: Pochodnie bez ognia w modelu, płomień jako efekt

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-286 | **Pochodnie T1–T6 przemodelowane bez ognia** (`gen_held_items.py`): grubszy trzonek, duża głowica jak na ikonkach (T1 szmaty z dratwą, T2 wiązka polan w żelaznych obręczach, T3 miedziany kosz, T4 żelazny kosz ze złotym pierścieniem, T5 fioletowy kosz z kolcami i kryształami, T6 złoty kosz z kryształem lodu), 330–910 trójkątów. **Płomień to efekt w grze** (`TorchFire`: `CPUParticles3D`, 24 cząsteczki addytywne, zawsze pionowo w świecie, więc ciągnie się za biegnącą postacią; kolory wg tieru: T1–T4 pomarańcz, T5 róż, T6 błękit) od wierzchu wkładu (`FIRE_Y`). **Światło** (migające `OmniLight3D`, zasięg 5 m, bez cieni) tylko przy pochodni gracza, bo światła kosztują na telefonie. Pochodnia w spoczynku trzymana pionowo przed sobą (kierunek liczony odwrotnym obrotem dłoni z klipu idle). Dev: `cam <dystans> [yaw] [pitch]` | Autor: model płonący wyglądał źle, ogień ma być efektem | Autor / Claude |

## 2026-12-11: Tarcza, pochodnia i księga w lewej ręce

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-284 | **Tarcza, pochodnia i księga T1–T6** w `gen_held_items.py` (`held_items.glb`): tarcza w kształcie herbowej (T1 deski z miedzianym umbo i nitami, T2 żelazo z okuciem krzyżowym, T3 niebieskie pole ze złotym obrzeżem, T4 srebrne zawijasy, T5 granat ze złotą gwiazdą róży wiatrów i klejnotem, T6 jasny błękit ze złotymi skrzydłami), pochodnia z trzonkiem i koszem (płomień i żar świecą, T5 różowy, T6 lodowy), księga z okuciami narożników i gwiazdą od T3. **W walce** (te same warunki co broń w dłoni, D-280): tarcza na lewym przedramieniu, księga płasko w lewej dłoni. **Poza walką**: tarcza na plecach, księga z tyłu pasa; pochodnia zawsze w lewej dłoni (świeci), chowana tylko przy pracy narzędziem. Miejsca w `CharacterModel.PLACES` (przestrzeń szkieletu, jak `CARRY` z D-280), przypisanie w `Outfit.OFFHAND`. Pokazywane u gracza i u postaci gracza grających jako agenci; symulowani gracze nie mają przedmiotów drugiej ręki (symulacja walki ich nie daje). | Domyślny wybór zgodny z D-277 (broń na plecach/pasie); łatwo zmienić w `Outfit.OFFHAND` | Claude |

## 2026-12-11: Drzewa biomów jako warianty drewna T1 (plan na później)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-283 | **Wszystkie drzewa charakterystyczne dla biomów to warianty drewna T1** (plan, jeszcze niewdrożony). Każde drzewo w świecie zostaje zbieralne; na bagnach T1 rośnie jako wierzba płacząca, w oazach jako palma, w innych biomach jako ich drzewa (np. ośnieżona sosna w czapach, wielki dąb z korzeniami, uschnięte drzewo bagienne). Gospodarka bez zmian: każdy wariant daje ten sam `log_t1`, tylko wygląd zależy od biomu (`visuals.json` → `node_models.tree_t1` per biom, każdy wariant z własnymi pniakami). **Zmienia się tylko T1**: kłoda i deska T1 dostają nazwę niezależną od gatunku (dziś „Kłoda brzozowa T1”, „Deska brzozowa T1”) i **nowe ikonki**; T2–T6 zostają gatunkami jak dziś. Wiąże się z Q-018 (drzewa na pustyni) | Daje dużą swobodę dekorowania biomów drzewami bez łamania zasady, że każde drzewo da się ściąć, i bez nowych przedmiotów ani zmian balansu | Autor |

## 2026-12-11: Narzędzia i bronie w dłoniach według ikonek

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-280 | **Miecz i sztylet T1–T6** w `tools/models/gen_held_items.py` (wcześniej `gen_held_tools.py`; plik `game/assets/models/held_items.glb`, 200–360 trójkątów): obosieczna głownia z graniem (przekrój 8-kątny, jaśniejsze szlify), jelec z końcówkami (od T3 zawinięte, T4 płytka, T5 gwiazda z klejnotem, T6 złote skrzydła i klejnot), owijka i głowica wg tieru. **W dłoni** (kość `Tool`) podczas walki: u gracza, gdy rzuca umiejętność albo przez `ooc_seconds` (6 s) od ostatniego trafienia; u agenta, gdy jego zadanie to `fight`. **Poza walką u pasa**: miecz na lewym biodrze po skosie w dół i do tyłu, sztylet na prawym (`Outfit.CARRY`, pozycje w `CharacterModel.CARRY` w przestrzeni szkieletu, przypięte do kości `Hip`; odsunięte tak, żeby nie znikały w zbroi płytowej). Narzędzie przy pracy wypiera broń z dłoni. Agenci: typ broni z `AgentFighters.weapon_type_for` (ten sam co w symulacji walki), postacie gracza grające jako agenci — z ekwipunku. Broń bez modelu (łuk, kostury…) na razie nie jest pokazywana. Dev: `pose attack` pokazuje broń w dłoni | D-277 (ankieta autora); prawdziwy ekwipunek widać bez zmian w symulacji (zasada 4) | Claude |
| D-279 | **Sierp T1–T6** w `gen_held_tools.py` (`sickle_t1`…`sickle_t6`, 320–620 trójkątów): gruby trzonek jednoręczny ze środkiem chwytu w początku układu (kość `Tool` leży w prawej pięści), ostrze-półksiężyc na łuku 255° (najszersze u góry, gruby grzbiet na zewnątrz, jaśniejsza ostra krawędź wewnątrz, szpic), wykończenie wg tieru jak siekiery i kilofy. Pokazywany przy zbieraniu włókien i ziół (klip `gather`); rzemiosło nadal gołymi rękami. Dev: `pose gather <tier>` | Kontynuacja D-277; animacja zbierania prowadzi sierp nisko, poziomo przy ziemi, jak przy żęciu | Claude |
| D-278 | **Siekiera i kilof T1–T6 z kodu** (`tools/models/gen_held_tools.py` → `game/assets/models/held_tools.glb`, siatki `axe_t1`…`pickaxe_t6`, 400–790 trójkątów, kolory wierzchołków, bez tekstur). Modelowane w przestrzeni kości `Tool` postaci (trzonek wzdłuż +Y, ostrze w −Z, środek chwytu w 0), więc pasują do istniejących klipów `woodcut` i `mine`. `CharacterModel` przypina siatkę przez `BoneAttachment3D` do kości `Tool` (obrót `TOOL_SOCKET` cofa zamianę osi z eksportu glTF), a stare narzędzia z Tripo w `human.glb` są usuwane przy wczytaniu. `Outfit.tool_node(typ, tier)` zwraca nazwę siatki; gracz trzyma najlepsze narzędzie z torby, agent narzędzie swojego tieru. Materiał matowy (domyślny połysk przepalał płaskie ostrze do bieli), blade metale (żelazo, srebrzyt, mythril) ciemniejsze niż na ikonkach. Dev: `pose woodcut|mine <tier>`, `cam <odległość> [obrót]` | Pilot stylu przed resztą broni; Tripo tylko dla zwierząt, zbroi i łodzi (D-256) | Claude |
| D-277 | **Broń poza walką na plecach lub u pasa** (dwuręczne, łuk i kostury na plecach; miecz i sztylet u pasa), w walce w dłoni; przy pracy w dłoni narzędzie. **Tiery wyglądają jak na ikonkach**: wspólny kształt typu, metal wg tieru (miedź, żelazo, kobalt, srebrzyt, gwiezdne żelazo, mythril), od T4 zdobienia, w T5–T6 złoto i świecące klejnoty | Najbardziej klimatyczne i wierne ikonkom, które gracz już zna | Autor (ankieta) |

## 2026-12-11: Kolizje klifów i drzew, liście bez czarnych plam

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-285 | **Gwiezdny len T6** (`gen_node_plants.py`, referencja `ref_wlokno_t6_gwiezdny_len.jpg`): ciasny snop 13–15 złotych łodyg różnej wysokości (bursztynowe u dołu, jasne u góry), każda zakończona pięcioramienną gwiazdą (`star_flower`: ostre złamane płatki) albo złotym pąkiem, krótkie liście, złote pędy u podstawy. Wpół zebrany: część łodyg ścięta do pieńków; po zbiorze: wianuszek pieńków, dwie leżące łodygi i opadła gwiazda. Serca kwiatów to materiał „Glow” (jak metal mythrilu): węzeł `fiber_t6` ma `glow` 0,6 i `glow_pulse` 0,4, a `ResourceNodeView` pulsuje teraz każdy węzeł ze świeceniem, nie tylko rudy. Skala 1,4. ~830–960 / ~550–580 / ~250 trójkątów. Seria włókien T1–T6 zamknięta; następne zioła `herb_t1..t6` (niższe, zbite sylwetki) | Autor zaakceptował | Autor / Claude |
| D-282 | **Nocny jedwab T5** (`gen_node_plants.py`, referencja `ref_wlokno_t5_nocny_jedwab.jpg`): skręcony ciemny pień z korzeniami, 7–8 gałęzi wygiętych w parasol jak mała płacząca wierzba, wąskie granatowe liście (pojedyncze ostrza `blade`), 10–12 jasnych pasm jedwabiu (`silk_tassel`: graniasta łezka z ciemnego strąka) na obwodzie korony. Wpół zebrany: jedna strona z pustymi strąkami, część gałęzi przycięta; po zbiorze: pień z kikutami, puste strąki, dwa pasma jedwabiu i liście na ziemi. Liście stonowane do indygo (środek 0,35/0,36/0,51) i kora rozjaśniona, bo w grze wychodziły jaskrawo niebieskie z czarnym pniem. Skala 1,4. ~1080–1190 / ~780–990 / ~340–410 trójkątów | Autor zaakceptował | Autor / Claude |
| D-281 | **Srebrna pokrzywa T4** (`gen_node_plants.py`, referencja `ref_wlokno_t4_srebrna_pokrzywa.jpg`): kępa 7–8 fioletowych łodyg rozchylonych na boki, na każdej 5 pięter skrzyżowanych par ząbkowanych liści (`nettle_leaf`: wachlarz ścian wokół nerwu, duże u dołu, małe u góry), zwisające jasne kitki, siewki na ziemi. Wpół zebrana: część łodyg ścięta do pieńków; po zbiorze: wianuszek pieńków z jasnym przekrojem, siewki, dwa leżące liście. Liście malowane wg normalnej zwróconej w górę i odbarwione do srebrnoszarego (środek 0,57/0,63/0,63), bo w grze jasne wychodziły lodowo białe, a nasycone turkusowe. Skala 1,4. ~1500–1770 / ~820–1200 / ~330 trójkątów | Autor zaakceptował | Autor / Claude |
| D-276 | **Bawełna T3** (`gen_node_plants.py`, referencja `ref_wlokno_t3_bawelna.jpg`): krótki zdrewniały pień, 7–8 rudobrązowych gałęzi z bocznymi gałązkami, na końcach białe kule (`boll`: 4 kłębki `puff`) w brązowych gwiazdkach łupin (`husk`), kilka zielonych pąków, trójklapowe liście (`palm` z 3 palcami). Wpół zebrany: jedna strona bez puchu (puste łupiny), część gałęzi przycięta; po zbiorze: pień z kikutami, łupiny, kłębki na ziemi. Puch przyciemniony (środek 0,80), bo w grze przepalał się do czystej bieli. Skala 1,4 (≈1,2 m). ~1600–1900 / ~1000–1200 / ~300 trójkątów. Znane: łata ziemi na nierównym terenie wygląda jak wystający klocek – do sprawdzenia | Autor zaakceptował | Autor / Claude |
| D-275 | **Konopie T2** (`gen_node_plants.py`, referencja `ref_wlokno_t2_konopie.jpg`): 8–9 grubych, prawie pionowych łodyg, palczaste liście (`palm`: 5 spiczastych palców z pojedynczych ścian) w piętrach, większe na dole; na szczytach oliwkowe kłosy nasion (`seed_spike`); łata ziemi z chwastami. Liście ciemniejsze niż na referencji, żeby nie zlewały się z trawą polan. Skala 1,4 (≈1,9 m). ~1100–1300 / ~520–830 / ~170 trójkątów | Autor zaakceptował | Autor / Claude |
| D-274 | **Rośliny do zbierania wg tieru, pierwsza: len T1** (`tools/models/gen_node_plants.py`, referencja `ref_wlokno_t1_len.jpg`). Trzy etapy jak rudy (pełna kępa / w połowie ścięta / ściernisko), `ResourceNodeView._build_staged_model` obsługuje teraz `ore`, `fiber` i `herb` (`node_models` w `visuals.json`); węzły bez modelu zostają greyboxem. Budowa: łodygi = cienkie graniastosłupy 3-boczne po krzywej, płatki i liście = pojedyncze ściany (shader rysuje obie strony), kwiat 5 płatków z gradientem koloru wierzchołków (jasny środek), torebki = małe kadłuby, łata ziemi. Kołysanie `sway` 0,05. Skala 1,5 (≈1,3 m; przy 1 m kępa ginęła obok postaci). ~1600–1700 / ~900–960 / ~310 trójkątów: ponad budżet roślin (150–600), bo rzadsza kępa wyglądała wyraźnie gorzej; do odchudzenia, gdyby węzłów włókien było na ekranie dużo | Autor zaakceptował („super wygląda”) | Autor / Claude |
| D-273 | **Ruda mythrilu T6** (`gen_node_ores.py`, referencja `ref_ruda_t6_mythril.jpg`): korona z 5 wysokich, zakrzywionych do środka kłów z jasnego kamienia (`fang`: profil liścia, przekrój rombu) i rzędu niższych, szerszych płatków przed nimi, w środku duży graniasty bladoniebieski klejnot (`gem`), wstęgi i ćwieki metalu na płatkach, pierścień `crater_ring`. Wpół wykopana: kły ułamane, klejnot mniejszy. **Świecenie modeli rud:** ściany metalu dostają drugi materiał „Glow” w GLB; `SectorBuilder` przenosi nazwę materiału, `ResourceNodeView` ustawia tym powierzchniom parametr `glow` shadera `decor_model` (EMISSION = kolor × glow) i pulsuje nim wg `glow`/`glow_pulse` węzła, bez węzła światła. Kamień ciemniejszy (beż) niż na referencji i `snow` 0,25, żeby nie zlewał się ze śniegiem. ~1900–2050 / ~1700–1850 / ~1100 trójkątów | Autor zaakceptował („wygląda pięknie”) | Autor / Claude |
| D-272 | **Ruda gwiezdnego żelaza T5** (`gen_node_ores.py`, referencja `ref_ruda_t5_gwiezdne_zelazo.jpg`): ciemny, pochylony meteoryt-jajko (`meteorite`, ikosfera z wgnieceniami) z kraterami po uderzeniach (`pock`: rant + ciemne dno w prawdziwym wgłębieniu), fioletowe żyły-pęknięcia od czubka w dół, kępy graniastych fioletowych kryształów (`burst`: duża u góry, mniejsze po bokach; ciemne u nasady, jasne na czubkach), wokół pierścień `crater_ring` z drugim, nierównym rzędem kamieni. Wpół wykopana: czubek odłupany do jasnej skały, pieńki kryształów. Pierwsza wersja (ikosfera 2, naklejane dzioby, jeden rząd kamieni) była wg autora „płaska”; głębię dały wgniecione kratery, gradient jasności z wysokością, większe kryształy i drugi rząd kamieni. ~2500–2700 / ~2000–2200 / ~1100–1300 trójkątów (więcej niż inne rudy, węzeł rzadki) | Autor zaakceptował | Autor / Claude |
| D-271 | **Ruda srebrzytu T4** (`gen_node_ores.py`, referencja `ref_ruda_t4_srebrzyt.jpg`), po czterech poprawkach autora: jeden okrągły jasny szarozielony głaz pęknięty na 2–3 kawałki (`split_piece`), odchylone u góry na zewnątrz (podstawa w miejscu); powierzchnia kawałków z wypukłych płytek-poduszek w 3 nierównych rzędach, zaokrąglonych ku rowkom, w rowkach jasna srebrzysta skała (żyły); z **całej długości** szczelin wyrastają **graniaste** srebrzystobiałe kryształy (`prism`), największa kępa w środku. Płaskie płytki-kryształy z referencji odrzucone („nie wygląda dobrze”). ~1100–1400 / ~900 / ~1050 trójkątów | Autor zaakceptował | Autor / Claude |
| D-270 | **Ruda kobaltu T3** (`gen_node_ores.py`, referencja `ref_ruda_t3_kobalt.jpg`): stos 3–4 płaskich warstw węglowo-szarej skały (`layer`) z różowo-fioletowym nalotem (kwiat kobaltowy) w szczelinach, wachlarz sześciokątnych niebieskich kryształów (`prism`) z kuleczkami na górze, małe kryształy w szczelinach; wpół wykopana: kikuty kryształów. **Kratery wszystkich rud** (prośba autora): `crater_ring` – zamknięty pierścień nieregularnych głazów różnej wysokości, luki zatkane, bez trójkątnych wcięć; kształt kamieni wg rudy (miedź okrągłe, żelazo kanciaste, kobalt płyty); krater ~750–1150 trójkątów | Autor zaakceptował | Autor / Claude |
| D-269 | **Ruda żelaza T2** (`gen_node_ores.py`, referencja `ref_ruda_t2_zelazo.jpg`): stożek z kanciastych łupkowo-szarych słupów pochylonych do środka (`pillar`) na rdzawym rdzeniu, rdzawe pęknięcia Y (`seams`), ciemne stalowe kostki z fazowanymi rogami (`block`, magnetyt) na czubku i z boków, jasne odblaski tylko na górnych ściankach; krater: niski pierścień kanciastych kamieni z jasnym wnętrzem. Skala 1,3; ~1100–1300 / ~950–1100 / ~530 trójkątów | Autor zaakceptował; sylwetka wyraźnie inna niż okrągła miedź | Autor / Claude |
| D-268 | **Każdy tier rudy dostaje własny model** (jak drzewa), z kodu: `tools/models/gen_node_ores.py`, po 3 warianty × 3 stany: `<Gatunek>_k.glb` (pełna), `_Half_k` (wpół wykopana), `_Empty_k` (krater). `visuals.json` → `node_models` → `ore_t<N>` wskazuje rodzaj z listami `models` / `half` / `stumps`; tier bez modelu dalej używa barwionego `ore_node.glb`. **T1 miedź** (referencja `ref_ruda_t1_miedz.jpg`): kopiec zaokrąglonych kamieni na miedzianym rdzeniu (prześwituje w szczelinach), miedziane pęknięcia w kształcie Y na kamieniach (paski rzucane promieniem na powierzchnię), 3–4 duże samorodki na czubku, małe po bokach, nuta patyny; skala 1,35, na śniegu biała czapa; ~1000–1150 / ~800–900 / ~380 trójkątów | Autor zaakceptował (pęknięcia na jego prośbę) | Autor / Claude |
| D-267 | **Srebrny jesion T6** z kodu (`gen_node_trees.py`, referencja `ref_drzewo_t6_srebrny_jesion.jpg`): smukły, ~9 m, jasnosrebrny gładki pień z rozwidleniem w ~45% wysokości, korona piętrowa z 10–11 okrągłych kęp z płaskimi liśćmi (przepis dębu) w chłodnej srebrzystej zieleni, złote „noski” (nasiona) pod kępami; ~3300 trójkątów, pniak ~200 z jasnym czołem. Dąb zostaje na T3 bez nowego modelu. Podbarwienie biomów (pustynia/śnieg/bagno) zostaje jak u innych drzew | Autor zaakceptował; drzewa na pustyni to osobny temat | Autor / Claude |
| D-266 | **Żelazodrzew T5** z kodu (`gen_node_trees.py`, referencja `ref_drzewo_t5_zelazodrzew.jpg`): wąski, ~9 m, masywny granatowoszary pień z kanciastych płyt z rdzawymi pęknięciami (paski geometrii), kanciaste korzenie-kliny, sztywne konary w V i 7 kęp w kształcie kropli (`pod`: ciemny rdzeń + płaskie liście `pod_leaves`, na prośbę autora jak u innych drzew), oliwkowe z miedzią w świetle; ~1750 trójkątów, pniak ~170 z miedzianym czołem | Autor zaakceptował; liście na kępach dla spójności lasu | Autor / Claude |
| D-265 | **Cis T4** z kodu (`gen_node_trees.py`, referencja `ref_drzewo_t4_cis.jpg`): krótki, gruby pień z 3 zrośniętych, skręconych pni (żłobiona kora), które przechodzą w boczne konary; kopuła z 10 płaskich ciemnych kęp w trzech rzędach i czerwone owoce (czworościany, 4 trójkąty) na brzegach; ~3100 trójkątów, pniak ~360 z bielem i pomarańczowo-czerwonym rdzeniem. Czoło pniaka i owoce przyciemnione po zrzucie z gry (w słońcu świeciły). Wersje biomów jak u brzozy | Rzadkie drzewo wysokiego tieru może być największe i najdroższe; autor zaakceptował | Autor / Claude |
| D-264 | **Sosna T2** z kodu (`gen_node_trees.py`, referencja `ref_drzewo_t2_sosna.jpg`, zatwierdzona przez autora na arkuszu): gruby pomarańczowobrązowy pień z ciemną nasadą, 7 opadających „sukienek” z ząbkowanym brzegiem (jasny brzeg, ciemna góra w cieniu piętra wyżej) i wąski czubek, kilka szyszek; ok. 950 trójkątów, pniak ~250. Najwyższe piętro poszerzone na prośbę autora, czubek węższy od niego. Wersje na śnieg, bagna i pustynię jak u brzozy | Iglaste piętrami (skill); tańsza niż liściaste, bo bez płaskich liści | Autor / Claude |
| D-263 | **Tier drewna = gatunek drzewa**: T1 brzoza, T2 sosna, T3 dąb, T4 cis, T5 żelazodrzew, T6 srebrny jesion (nazwy z D-173). `node_models` w `visuals.json` przyjmuje też id węzła (`tree_t1` → `birch`), a dopiero potem kształt (`tree` → dąb wg biomu), więc gatunki dochodzą po kolei, bez ruszania kodu. Pierwsza: **brzoza T1** z kodu (`tools/models/gen_node_trees.py`, referencja `ref_drzewo_t1_brzoza.jpg`): smukły biały pień z czarnymi kreskami (osobne paski geometrii), ciemna nasada, 5–6 okrągłych kęp, ~1900 trójkątów, pniak ~250. Wersje na śnieg, bagna i pustynię barwione jak dąb. Komendy dev `tpnode <id węzła>` i `deplete [m]` do oglądania drzew i pniaków | Autor: modelujemy tylko drzewa do ścinania, od T1 do T6; po gatunku gracz od razu widzi, jakie drewno zetnie | Autor / Claude |
| D-261 | **Każde drzewo w świecie jest węzłem surowca** (da się je ściąć): drzew-dekoracji nie ma. Węzeł `tree` rysuje model z `visuals.json` → `node_models` (rodzaj `decor_models` wg biomu: dąb, dąb ośnieżony, bagienny, suchy), wielkość rośnie z tierem, po ścięciu zostaje pniak z tymi samymi korzeniami (`Oak_Stump_*`). Dawne drzewa-dekoracje zamienione na węzły w tej samej liczbie: gęstość węzłów polany 100→120, las 130→208, śnieg 90→111, bagna 90→111 (liczba skał, rud, włókien i ziół bez zmian) | Autor: wszystkie drzewa mają być zbieralne. Skutek uboczny: w świecie jest ok. 2× więcej drewna do zebrania (istniejące zapisy zachowują stare węzły) | Autor / Claude |
| D-262 | Drzewa z paczki CC0 (CommonTree, Pine, DeadTree, ich tekstury) i `slim_trees.py` **usunięte**. Do czasu nowych gatunków wszędzie rośnie dąb z kodu, w śniegu przyprószony, na bagnach i pustyni przebarwiony | Autor: zastąpimy je nowymi modelami z referencji | Autor |
| D-260 | **Dąb z kodu zatwierdzony** (autor po teście na telefonie, b295): zostaje zamiast dębów CC0, razem z oknem w koronach. Kolejne drzewa robimy tym samym przepisem, zapisanym w skillu `model-z-referencji` (rozdz. 5a) | Autor: „naprawdę mi się to podoba” | Autor |
| D-258 | **Okno w koronach drzew**: gdy drzewo zasłania postać, jego piksele w promieniu 1,3–3 m od gracza (na ekranie) są przerzedzane wzorem (dithering, bez prawdziwej przezroczystości). Włącznik `see_through` na rodzaj dekoracji w `visuals.json` (wszystkie drzewa), pozycja gracza w globalnym parametrze shadera `player_pos` (ustawia kamera). Cienie drzew zostają całe | Autor chce dużych drzew jak na konceptach; prawdziwa przezroczystość jest droga na telefonie i wymaga sortowania, okno z ditheringu nie kosztuje prawie nic | Autor / Claude |
| D-259 | Korona dębu: kępy mniejsze i ciemne, **oblepione płaskimi liśćmi z geometrii** (romby po 2 trójkąty, ok. 100 na kępę, kolory wierzchołków, bez tekstur i alfy). Drzewo ~2550 trójkątów (jak stare dęby CC0). Skala wraca do 1,0 (ok. 7 m) | Autor: wypróbować liście jak na starych drzewach; geometria zamiast kart z alfą nie daje czarnych plam na telefonie | Autor / Claude |
| D-257 | **Próba: dąb zrobiony kodem** (`tools/models/gen_trees.py`, referencja `concept-art/referencje/ref_drzewo_dab.jpg`) zastępuje dęby CC0: skręcony pień z korzeniami, 3 konary, korona z 7 osobnych kęp; ~1000 trójkątów (było 2400–3500), kolory wierzchołków bez tekstur. Skala 0,72 (ok. 5 m), bo korona jest szeroka i z kamery z góry zasłaniałaby teren. Stare modele zostają w repo, powrót to jedna linia w `visuals.json` | Autor chce sprawdzić, czy drzewa da się robić bez Tripo | Autor / Claude |
| D-256 | **Tripo tylko do zwierząt, kolejnych zbroi i łodzi.** Drzewa, rośliny do zbierania, rudy, skały, rekwizyty i resztę dekoracji robimy w Blenderze z kodu (kolory wierzchołków, bez tekstur); zmienia podział metod z D-255 | Autorowi kończą się kredyty Tripo; modele z kodu są też lżejsze na telefonie i bez kłopotów z alfą liści | Autor |
| D-255 | Modele z referencji autora robi się według **skilla projektu** `.claude/skills/model-z-referencji/`: wybór metody (Blender z kodu dla brył i elementów modułowych, Tripo dla drzew, roślin, zwierząt), budżety trójkątów, obowiązkowe porównanie arkusza z referencją (`tools/models/preview_glb.py`) i zrzut z gry na rendererze telefonu (`tools/probe/shot.sh`) przed pokazaniem autorowi | Autor chce jak najmniej iteracji modeli; sprawdzone gotowe skille z sieci nie znają naszych konwencji ani telefonu, a niesprawdzonych nie instalujemy | Autor / Claude |
| D-254 | **Poprawka uskoku klifu (błąd z D-246)**: zablokowany punkt w pasie klifu dołącza do poziomu przechodniego gruntu **najbliższego mu wysokością** (wcześniej punkty u samego dołu skarpy trafiały na najwyższy poziom w okolicy i powstawały cienkie ścianki z pustką za nimi); samotny zablokowany punkt między przechodnim gruntem zostaje garbem; podstawa ściany i jej kolizji liczona z rysowanego terenu, nie z symulacji (ściany stały do 0,5 m za wysoko). Ścian w sektorze pustyni ok. 40% mniej | Zrzuty autora: klify puste w środku; sonda: ok. 100 ścian na sektor z gruntem niżej tuż za nimi, po poprawce kilka | Autor / Claude |
| D-253 | **Kanion bez ostrych wcięć**: każdy blok warstwy jest zamknięty z obu stron (nie widać pustego środka), końce segmentu zaokrąglają się do tyłu i sięgają 0,45 m poza segment (sąsiedzi stykają się w bruździe, klin przy zewnętrznym narożniku jest wypełniony), górne płyty wystają 2–14 cm nad piasek; lita skała za warstwami ma wierzch (szpara między płytami pokazuje skałę, nie dziurę) | Zrzut autora: płaskie boczne ścianki segmentów i dziury między płytami | Autor / Claude |
| D-252 | Tekstura podłoża (trawa, ścieżka, skała…) **dwa razy drobniejsza**: jeden kafel = 3 m zamiast 6 m (sprawdzone w grze, zostaje). Rozmiar to parametr shadera `ground_tile`, komenda dev `groundtile <m>` zmienia go na żywo (musi dzielić 96 m) | Z góry trawa wyglądała na zbyt dużą przy postaci; autor zatwierdził 3 m po porównaniu z 6 m i 2 m | Claude |
| D-251 | Klif bez rąbka ma u góry **rząd niskich bloków skalnych** okrakiem na krawędzi płaskowyżu (wystają 5–20 cm nad grunt); boki rąbka (ziemia) znikają razem z nim (alfa 0,75 w modelu). Ściany 580–600 trójkątów (było 460–495) | Po zdjęciu rąbka między czubkami kamieni było widać płaskie paski ściany z terenu; autor: łatać skałą | Autor / Claude |
| D-250 | **Klify bez rąbka darni** (goła skała u góry; próba zatwierdzona przez autora 2026-12-11) na polanach, w lesie, na bagnach, wyżynach i pustyni; śnieżne ściany zachowują czapę śniegu. Przełącznik `cap` w `visuals.json` (`false` = bez rąbka), modele bez zmian | Autor: zielona góra klifów wygląda gorzej niż sama skała; łatwo wrócić | Autor |
| D-249 | **Każdy segment ściany klifu ma bryłę kolizji** (prostopadłościan: 0,9 m przed linią ściany, 0,6 m za nią), w tym samym obiekcie statycznym co pnie i głazy. Blokada z symulacji (D-246) zostaje dla agentów i potworów | Kamienie ściany wystają ok. 1 m przed grunt blokowany przez symulację, więc gracz wchodził między nie (zrzuty z b257) | Autor (uwaga z testu) / Claude |
| D-248 | **Liście nie przyjmują cieni** (`leaf_model.gdshader`, `shadows_disabled`); kształt korony daje odcień zależny od tego, czy kępka patrzy w górę czy w dół, a liście widziane od tyłu są oświetlone jak od przodu. Drzewa dalej rzucają cień na ziemię. Ściany klifów mają to samo światło co teren (`cliff_model.gdshader`, bez „miękkiego” światła dekoracji), więc rąbek darni nie odcina się od gruntu rano i wieczorem | Na telefonie mapy cieni są zgrubne (widać ząbki cienia na głazach) i korona cieniująca samą siebie dawała czarne plamy; na PC tego nie widać, więc usuwamy przyczynę zamiast stroić parametry. Poprawka z D-190 (tekstury liści) zostaje | Zrzuty autora z telefonu / Claude |
| D-247 | **Pnie drzew, głazy, kaktusy i pniaki zatrzymują gracza**: `collide` (promień) w `visuals.json`, jeden statyczny obiekt z walcami na sektor. Krzewy, kłody, kwiaty i kamyki zostają przechodnie. Agenci i potwory dalej chodzą po symulacji (bez omijania drzew) | Gracz ślizga się wokół pnia sam (`move_and_slide`); omijanie setek drzew przez agentów kosztowałoby wyszukiwanie ścieżek bez widocznej korzyści | Autor (uwaga z testu) / Claude |
| D-246 | **Ściana klifu stoi tam, gdzie symulacja blokuje przejście.** Teren rysuje zablokowane punkty jako pionowy uskok biegnący środkiem pasa klifu (wcześniej: każdy stromy stok podnoszony w górę, więc ściana stała u dołu pasa, a strome, ale przechodnie zbocza gór dostawały ściany bez bariery). Na stromym gruncie, po którym da się chodzić (rampy), ścian nie stawiamy. Limit ścian na sektor 1600 | Autor przechodził przez ściany i stawał na nich; bariera i wygląd muszą wynikać z tego samego źródła | Autor (uwaga z testu) / Claude |

## 2026-12-11: Spokojniejszy idle postaci

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-245 | **Okno drużyny** (skrót pod minimapą, klawisz P): członkowie z portretem, zajęciem, stanem, zapłatą i torbą oraz do 8 graczy w promieniu 45 m. Dotknięcie wiersza otwiera kartę gracza (zaproś/weź z torby/usuń). Symulowani gracze dostają **stały portret wyliczony z id** (bez zmian w zapisie). Lista po lewej w HUD też z portretami | Drużynę i zapraszanie da się ogarnąć bez celowania palcem w postacie w świecie | Claude |
| D-244 | Pod minimapą **pasek skrótów**: mapa (M), umiejętności (K), moje zlecenia (J), menu. Zlecenia otwarte z paska pokazują tylko własne zlecenia (bez przyjmowania i oddawania). Rynek, warsztat i budowa **nie** dostają skrótów, bo działają tylko przy stanowiskach w mieście | Handel i rzemiosło mają być lokalne (styl Albionu); z dowolnego miejsca tylko podgląd tego, co nie łamie gospodarki | Claude |
| D-243 | Animacja spoczynku (`idle`) to **Breathing Idle z Mixamo** zamiast klipu z Tripo: luźne ręce, lekko ugięte kolana, przenoszenie ciężaru. Wszędzie: na ekranie postaci, w świecie i u agentów. Animację przenosi na nasz szkielet `tools/models/retarget_mixamo.py` (ręce z pozy T wyrównane do naszej pozy A po kierunkach kości). Do repo trafia tylko gotowy klip, bez pliku FBX z Mixamo | Autor: dotychczasowa postać stała „na baczność” | Autor |

## 2026-12-10: Kształt ścian kanionu (G2, punkt 3, siódma poprawka)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-241 | Ściana kanionu to **warstwy zaokrąglonych bloków piaskowca** wg `concept-art/referencje/ref_pustynia.jpg` (`shelf` w `gen_rocks.py`): każda warstwa cofnięta względem niższej, cienkie ciemne szwy między nimi, zamknięte końce segmentu. Wierzch to nierówne płyty o zaokrąglonej krawędzi, na które **piasek płaskowyżu nachodzi językami** (zakrywa prostą linię terenu). 610–720 trójkątów na segment, 260–290 na wąski | Autor: kanciaste bloki nie przypominały referencji, a góra ściany kończyła się kanciasto | Autor (uwagi + referencja) |

## 2026-12-10: Ściana przy każdym klifie i kolory pustyni (G2, punkt 3, szósta poprawka)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-229 | Limit ścian na sektor podniesiony z 400 do **1200** (osobny od limitu zwykłych ozdób), a krótkie odcinki (< 2,3 m: rogi, schodki ukośnych krawędzi) dostają **wąskie, lekkie modele** `*_S1..2` (160–200 trójkątów zamiast ściśniętego pełnego segmentu) | Autor: dużo ziemnych klifów było gołych – w górach sektor ma ponad 900 odcinków, a limit 400 losowo je pomijał | Autor (uwaga) + Claude |
| D-230 | Ściany sektora są trzymane w **16 grupach (4×4)**, żeby karta nie rysowała tych poza kadrem; pełne segmenty odchudzone do 370–520 trójkątów. W kadrze wychodzi mniej trójkątów niż przed zmianą (góry: 188 tys. wobec 204 tys.) | Budżet telefonu przy trzykrotnie większej liczbie ścian | Claude (domyślne) |
| D-231 | Odcinki ściany obejmują też **brzeg sektora** (linia brzegowa należy do sektora z wyższą stroną, kratka brzegowa do sektora, w którym się zaczyna) | Autor: na styku sektorów zostawała szczelina między ścianą a klifem terenu | Autor (uwaga) + Claude |
| D-232 | Pustynia w kolorach referencji autora (`concept-art/referencje/ref_pustynia.jpg`): blady, brzoskwiniowy piasek i terakotowe skały zamiast nasyconej żółci i pomarańczu. Kolor gruntu dobrany pomiarem ze zrzutu (w świetle dnia jasne kolory się prześwietlają i żółkną), więc w danych wygląda szaro-różowo; minimapa ma osobny `map_color` | Autor: pustynia i jej klify były przesaturowane | Autor (uwaga + referencja) |

## 2026-12-10: Klify bez prześwitów (G2, punkt 3, piąta poprawka)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-225 | Za kamieniami segmentu jest **lita skała** (`core` w `gen_rocks.py`): fasetowana płaszczyzna w kolorach skały, pochylona jak ściana i zawinięta na obu końcach; zastępuje ciemną płytę tła. Kamienie tylnego rzędu są szersze | Autor: między kamieniami i na rogach było widać teren za klifem | Autor (uwaga) + Claude |
| D-226 | Odcinek ściany ma **jedną wysokość** (uskoki grupowane co 0,75 m, segment brany do najniższego), a segment można ścisnąć w pionie do 0,45; warstwy kanionu kończą się 0,1 m pod wierzchem. Głazy i kamyki bliżej ściany (do 1 m) | Autor: części klifu wystawały ponad teren, a głazy leżały z dala od ściany | Autor (uwaga) + Claude |
| D-227 | Ściany dostaje **każdy klif sektora**, także tam, gdzie wchodzi sąsiedni biom (ściana w stylu biomu sektora) | Na granicach biomów zostawały gołe stoki | Claude (domyślne) |

## 2026-12-10: Kształt skarpy i trawa na krawędzi (G2, punkt 3, czwarta poprawka)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-222 | Segment ściany to **trzy rzędy kamieni** jak w profilu z referencji: wysokie bloki pochylone w głąb płaskowyżu, niższe bloki oparte o nie, głazy u stopy (stopa wysunięta ok. 1 m). Kamień (`stone` w `gen_rocks.py`) ma nieregularny przekrój, lekkie wybrzuszenie i ściętą, przechyloną górę. 500–740 trójkątów na segment | Autor: skarpa była zbyt pionowa i złożona z ewidentnych prostokątów | Autor (uwaga) + Claude |
| D-223 | Podniesiony stok (D-217) i górna krawędź uskoku **nie dostają już skalnej tekstury ani koloru**: to zwykły grunt płaskowyżu aż do krawędzi | Autor: trawa tuż przy klifie miała inną teksturę niż reszta łąki | Autor (uwaga) + Claude |
| D-224 | Rąbek darni dostaje **tę samą teksturę gruntu co teren** (`cap_layer` w `visuals.json`, próbkowana w `decor_model.gdshader` po współrzędnych świata) i kolor gruntu biomu (`cap_tint` = średnia `ground`/`ground2`); kępki trawy z modelu usunięte (rośnie tam trawa gry). Zastępuje kolory z pomiaru (D-221) | Autor: kępy trawy na klifie miały zły kolor | Autor (uwaga) + Claude |

## 2026-12-10: HUD, portrety i ikony umiejętności (styl UI, krok 4)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-213 | HUD w malowanym stylu wg `concept-art/ui/hud_reference.jpg`: portret w żelaznym pierścieniu, imię na pergaminowej tabliczce, paski życia/energii w kutej ramie z liczbami (`HudBar`), banner strefy u góry (w pionie pod panelem gracza), okrągła minimapa przycięta do koła (`clip_children`) w ramie kompasu, kuty pasek umiejętności, kamienne przyciski z ikonami (torba, menu, wierzchowiec, akcja). Brak tarczy tieru i czatu z konceptu (nie ma jeszcze poziomu postaci ani czatu) | Wygląd jak na koncepcie autora; czytelność na tle świata bez ciemnych paneli | Autor (koncept) + Claude |
| D-214 | Postać ma **portret** (1–12, `assets/portraits/`), wybierany w kreatorze, zapisywany w postaci (`portrait`), widoczny na kartach postaci i w HUD. Stare zapisy dostają portret 1; nowe postacie w kreatorze losowy. Lista postaci w grze (stary kreator) na razie tworzy z portretem 1 | Twarz w HUD i na liście bez renderowania modelu; portret niezależny od modelu 3D, więc działa też przed modelem kobiecym | Autor (prompty) + Claude |
| D-242 | Menu pauzy → Postacie otwiera **ten sam ekran postaci** co menu główne (`CharacterScreen` w trybie „w grze”): przełączanie postaci złotym przyciskiem, zajęcia nieaktywnej postaci jako 6 przycisków z krótkimi nazwami, czerwony przycisk usuwania z potwierdzeniem, kreator z portretami. Stara lista, stary kreator i płaska sylwetka (`CharacterList`, `CharacterCreator`, `CharacterPreview`) usunięte | Jeden ekran postaci w całej grze; postać utworzona w grze też wybiera portret | Claude |
| D-240 | Malowane logo „EVERMARCH” z herbem (tarcza z wieżą, miecz i kilof: walka i rzemiosło) w menu głównym zamiast napisu z czcionki. Ten sam herb to ikona aplikacji: na Androidzie ikona adaptacyjna (tło = rozmyty obraz, pierwszy plan = obraz zmniejszony do widocznych 2/3, z miękką krawędzią) i zwykła 192 px; `icon.png` jako ikona projektu/okna | Jeden rozpoznawalny znak gry; launcher przycina ikonę do koła lub zaokrąglonego kwadratu, herb musi się zmieścić | Autor (Gemini) + Claude |
| D-228 | Menu główne: malowane tło na cały ekran (osobne na poziom i pion) z gradientem przyciemniającym stronę menu, złoty tytuł, kamienny panel. Główna akcja na złotym przycisku: „Kontynuuj” z portretem i imieniem ostatnio granej postaci albo „Nowa gra”, gdy nie ma zapisu; „Postacie” tylko z zapisem; Wyjście czerwone. Tło z Gemini (prompty 24–25): widok na miasto ze wzgórza o złotej godzinie | Spójność z ekranem postaci i HUD; jedno dotknięcie wraca do gry | Claude |
| D-216 | Wielkość minimapy w ustawieniach: 70–160% (domyślnie 100%; zasięg w metrach ten sam, większa = dokładniejsza). Pasek umiejętności skaluje ramę do wysokości rzędu (`NinePatchStyle.fit_height`), a w pionie rysuje dwie ramy, po jednej na rząd (`rows`); dolna jest odwrócona do góry nogami i lekko wsunięta pod górną (`flip_alternate`, `row_overlap`), więc para wygląda jak jedna rama | Autor: minimapa za mała; zdobienia na końcach ramy rozjeżdżały się przy rozciąganiu w pionie | Autor (uwaga) + Claude |
| D-215 | Portrety i ikony umiejętności tniemy w trybie **kafelka**: środek zostaje z oryginalnych pikseli, od magenty odmieszany jest tylko brzeg (6 px). `NinePatchStyle.center_width` trzyma środkowy ornament (złoty romb banera i paska umiejętności) w stałym rozmiarze; rozciągają się części obok | Fiolety i róże w obrazku nie stają się przezroczyste; ornament się nie rozjeżdża | Claude |

## 2026-12-10: Ekran postaci (styl UI, krok 3)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-209 | Ekran postaci w menu (`CharacterScreen`): malowane tło karczmy (osobne na pion i poziom, z Gemini), na podeście animowany `CharacterModel` w przezroczystym SubViewport; kamerę ustawia `CharacterStage` tak, by stopy trafiły w punkt podestu zapisany przy tle. Lista kart postaci (wybrana złota, drugi tap = graj), pergaminowa karta ekwipunku (tylko w poziomie), kreator z podglądem na żywo w startowym stroju. Lista postaci w grze (zajęcia, usuwanie) na razie zostaje stara | Wygląd jak na koncepcie autora; prawdziwy model zamiast płaskiej sylwetki; malowane tło tańsze od sceny 3D karczmy | Autor (koncept) + Claude |

## 2026-12-10: Styl UI: malowane elementy (krok 1)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-205 | Styl UI wg konceptów autora (`concept-art/ui/`): drewno, pergamin, kute okucia, złoto. Elementy (ramki, przyciski, sloty, zakładki) maluje Gemini na arkuszach z magentą (`docs/UI_PROMPTS.md`); `tools/ui/slice_ui.py` wycina je jako osobne bloby do `game/assets/ui/` | Ten sam potok co ikony; wygląd zgodny z konceptem | Autor (koncept) + Claude |
| D-206 | Własny StyleBox `NinePatchStyle` rysuje 9-slice **w skali** (tekstura w wysokiej rozdzielczości, rogi małe na ekranie) i umie wypełnić środek kolorem; marginesy elementów w `UiSkin`. Motyw `main_theme.tres` generuje `tools/ui/build_theme.gd` | `StyleBoxTexture` rysuje rogi 1:1 – byłyby za duże albo rozmyte na telefonach | Claude |
| D-207 | Domyślny panel to **ciemny kamień**, przycisk to **drewno**; warianty `ButtonGold/Green/Red/Steel/Stone` i `HeaderLabel` w motywie. Pergaminowe okna z ciemnym tekstem dochodzą ekran po ekranie | Istniejące teksty w oknach są jasne; zmiana całego motywu naraz bez łamania czytelności | Claude (domyślne) |
| D-208 | Tekstury 2D filtrowane z mipmapami (`default_texture_filter` = liniowy z mipmapami; ikony i UI importowane z mipmapami) | Duże malowane tekstury rysowane w małym rozmiarze nie migoczą | Claude |

## 2026-12-10: Wierzch klifu to sam teren (G2, punkt 3, druga poprawka po uwagach autora)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-217 | **Stromy stok dostaje wysokość płaskowyżu nad nim** (`SectorBuilder.compute`: nachylenie ≥ 0,6 → maksimum z otoczenia 7×7 punktów siatki). Klif w siatce terenu to uskok na jednej kratce, a trawa płaskowyżu dochodzi do samej krawędzi. Tylko wygląd: symulacja (`WorldMap`) bez zmian, stok i tak blokuje przejście | Autor: płaska „płyta” na wierzchu segmentów wyglądała źle; w referencji wierzch klifu to ta sama łąka co dalej | Autor (uwaga) + Claude |
| D-218 | Górna krawędź uskoku jest w siatce **przesunięta o 0,5 m w stronę spadku** (poza brzegiem sektora), więc trawa zaczyna się 0,75 m za licem ściany, a stroma ścianka terenu chowa się za modelami | Bez tego między kolumnami a trawą zostawał pas gołego stoku | Claude (domyślne) |
| D-219 | Segmenty stoją **wzdłuż uskoku w siatce** (co 3 kratki, 4 kierunki), a nie w losowych punktach stoku; czapa modelu to już tylko **wąski, postrzępiony rąbek darni z frędzlami** nad szczytami kolumn (zastępuje dużą czapę z D-211) | Ciągła ściana bez dziur; rąbek łamie prostą linię siatki | Claude (domyślne) |

## 2026-12-10: Narożniki klifów i kolor rąbka (G2, punkt 3, trzecia poprawka)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-220 | Segmenty ściany są rozkładane **na całej długości każdego prostego odcinka uskoku** i ściskane / rozciągane wszerz tak, żeby pokryły go od końca do końca (odcinek ≤ 5 m = jeden segment); zastępuje stały rozstaw co 3 kratki z D-219 | Autor: w narożnikach prześwitywał goły stok; krótkie „schodki” na ukośnych krawędziach nie dostawały żadnego segmentu | Autor (uwaga) + Claude |
| D-221 | Kolory rąbka darni (`cap_tint`) **dobrane pomiarem ze zrzutu** do średniego koloru trawy z teksturą (ok. 0,68 poprzedniej jasności; pustynia bardziej pomarańczowa) | Autor: rąbek był wyraźnie jaśniejszy od trawy za nim | Autor (uwaga) + Claude |

## 2026-12-10: Klify jako ściany z segmentów (G2, punkt 3, poprawka po uwagach autora)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-210 | Luźne skały pod stokiem (D-202) zastąpione **segmentami ściany klifu** wg referencji autora (`concept-art/referencje/ref_klif_wyzyny_*.jpg`): kolumny kamienia jedna przy drugiej, półki, głazy u podstawy, czapa z nawisem. Segment = 3,75 m klifu, 3 m wysokości; gra rozciąga go do faktycznej wysokości ściany i stawia **wzdłuż całej krawędzi** (do 400 na sektor) | Autor: poprzednie klify „wyglądały biednie i nie przypominały referencji” | Autor (uwaga) + Claude |
| D-211 | Czapa segmentu (wierzch płaskowyżu) ma w modelu **alfę wierzchołka 0** i jest barwiona kolorem gruntu biomu (`cap_tint` w `visuals.json`); stąd osobne rodzaje ozdób `cliff_wall`, `_glade`, `_forest`, `_swamp` na tym samym modelu | Jeden model kamienia pasuje do każdego zielonego biomu bez szwu koloru na krawędzi | Claude (domyślne) |
| D-212 | Kanion (pustynia) i ośnieżona ściana (góry) zbudowane tym samym sposobem bez własnej referencji; do dopracowania, gdy autor wygeneruje `ref_klif_kanion` i `ref_klif_snieg` | Spójny wygląd klifów we wszystkich biomach od razu | Claude (domyślne) |

## 2026-12-10: Skały klifowe (G2, punkt 3)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-202 | Skały klifowe to **modele generowane kodem w Blenderze** (`tools/models/gen_rocks.py`): płyty (wyżyny, także polany/las/bagna), warstwy kanionu (pustynia), bloki z soplami (góry); po 3 warianty, 90–210 trójkątów | Bryły z otoczek wypukłych dają styl low-poly z grafik bez zewnętrznych paczek; śnieg na blokach dokłada shader (`snow`) | Claude (domyślne) |
| D-203 | Skały stają **automatycznie u stóp klifów**: `SectorBuilder._cliff_feet` szuka w siatce wysokości sektora miejsc, gdzie teren obok rośnie ≥ 1,8 m na ~4 m, i obraca model plecami do ściany. Ozdoby z flagą `cliff` w `visuals.json`; liczba na sektor w `world.json` | Bez dodatkowych zapytań do mapy (korzysta z policzonych wysokości); skały są ozdobą bez kolizji, sam stok terenu nadal blokuje przejście | Claude (domyślne) |
| D-204 | Teren klifu (pomalowany stok) **zostaje** pod modelami; modele go zasłaniają tylko częściowo (do 90 na sektor) | Budżet trójkątów telefonu; pełna wymiana stoków na modele to osobny, duży krok | Claude (domyślne) |

## 2026-12-10: Woda per biom (G2, punkt 2)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-199 | Jeden shader wody, **cztery wyglądy**: zwykła (polany, las, wyżyny), **lód** (góry), **bagno z rzęsą**, **oaza** (pustynia). Biom wybiera wygląd polem `water_look` w `world.json`; waga trafia do koloru wierzchołków siatki wody (8×8 pól na sektor), więc na granicy biomów wygląd przechodzi płynnie | Jeden materiał = brak dodatkowych przebiegów; gałęzie shadera liczą się tylko tam, gdzie dany wygląd występuje | Claude (domyślne) |
| D-200 | Maski szczegółu wody (spękania lodu, szron, rzęsa) w jednej teksturze `water_detail.png`, generowanej kodem (`tools/textures/gen_water.py`) | Jak przy gruncie (D-196): spójny styl, bez licencji | Claude (domyślne) |
| D-201 | W górach i na pustyni jest **więcej wody** (`water` 0,1 → 0,21 i 0 → 0,19), żeby zamarznięte jeziora i oazy w ogóle występowały. Lód nadal blokuje przejście jak woda. Zmienia to ukształtowanie tych biomów także w starych zapisach | Bez wody nie ma czego pokazać; chodzenie po lodzie to osobna decyzja projektowa | Claude (domyślne, łatwe do cofnięcia w danych) |

## 2026-12-10: Tekstury terenu (G2, punkt 1)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-196 | Teren dostaje **8 kafelkowych tekstur szczegółu** (trawa, ścieżka, skała, piasek, glina, śnieg, błoto, mech), **generowanych kodem** (`tools/textures/gen_ground.py`, numpy + Pillow) zamiast paczek CC0 | Spójny malowany styl, zero licencji, każdą teksturę można poprawić jedną zmianą w skrypcie; referencje z Gemini (`ref_tex_*`) mogą je później zastąpić plik w plik | Claude (domyślne) |
| D-197 | Tekstury są zapisane **względem własnej średniej** (0,5 = bez zmiany) i **mnożą kolor wierzchołka**; nie niosą własnego koloru | Palety biomów, drogi, błoto i barwy stref z danych zostają bez zmian; z daleka (mipmapy) tekstura znika do neutralnej szarości, więc nic nie migocze | Claude (domyślne) |
| D-198 | Wagi 8 warstw na wierzchołek (`CUSTOM0`/`CUSTOM1`, format float), liczone w `SectorBuilder` z danych biomu (`world.json`: `layers`, `layer_mix`), drogi, błota i nachylenia; shader próbkuje tylko warstwy obecne w danym miejscu (zwykle 1–2). Kafel 6 m, tekstury 512 px w jednej `Texture2DArray` | Koszt na telefonie to 1–2 próbki tekstury na piksel; format 8-bitowy odpadł, bo renderer Compatibility gubi w nim kanał alfa | Claude (domyślne) |

## 2026-12-10: Ikony przedmiotów z Gemini

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-194 | Ikony przedmiotów są **malowane w Gemini** (zamiast renderu modeli 3D z ROADMAP): arkusz 6 tierów w siatce 3×2 na magentowym tle, prompty w `docs/ICON_PROMPTS.md`. Arkusze źródłowe w `concept-art/icon-sheets/<id>.jpg`, cięcie skryptem `tools/icons/slice_sheet.py` do `game/assets/icons/items/<id>_tN.png` (128 px, przezroczystość, wspólny kadr dla 6 tierów, żeby zostały różnice wielkości) | Autor wybrał Gemini; ikony wyglądają lepiej niż render prostych modeli i powstają szybko | Autor |
| D-195 | Gra szuka ikony po id przedmiotu (`Data.item_icon`); bez pliku zostaje kafelek z nazwą, więc ikony można dodawać zestawami. Slot z ikoną ma ciemne tło kategorii (bez rozjaśniania wg tieru), nazwa idzie do podpowiedzi. Ikony także w wierszach rynku i craftingu | Stopniowe dodawanie bez psucia UI; jasne ikony (mythril) czytelne na ciemnym tle | Claude |

## 2026-12-10: G1, postać z modelu i widoczna zbroja

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-191 | Gracz i agenci to **jeden model człowieka** `assets/characters/human.glb` zamiast kapsuły: ciało, wszystkie części trzech kompletów zbroi (płyta, skóra, materiał), siekiera, kilof i 10 animacji. Model powstaje z kompletów z `concept-art/models/tripo/` skryptem `tools/models/build_character_asset.py`. Gra rozpoznaje węzły po nazwach: `Armor__<slot>-<typ>` to część zbroi, a `Body__<slot>-<typ>__...` to kawałek skóry chowany pod którąkolwiek z wymienionych części. Tekstury mają 512 px, a powtórzone obrazy są scalane | Prośba autora („dodajmy to do gry”); jeden szkielet pozwala mieszać części kompletów; budżet telefonu | Autor / Claude |
| D-192 | Animacja wynika ze stanu: chód i bieg zależą od prędkości, rąbanie siekierą, kopanie kilofem, zbieranie sierpem lub rękami, cios lub czar (kostury) podczas umiejętności, drgnięcie po trafieniu i śmierć. Agenci **nie mają ekwipunku w symulacji**, więc ich strój wynika z rodzaju pracy, tieru i id (`Outfit.for_agent`, tylko wygląd). Postacie gracza grające jako agenci noszą swój prawdziwy ekwipunek | Wygląd nie może zmieniać symulacji (zasada 4) | Claude |
| D-193 | Na razie bez modeli: **hełmy skórzany i materiałowy** (głowa zostaje odkryta), **broń, tarcza, peleryna i plecak**, kolor/zdobienia według tieru. Kolor z kreatora postaci nie jest widoczny na modelu. Agenci są rysowani do 40 m i bez cieni, gracz z cieniem | Kolejne kroki G1; wydajność na telefonie | Claude |

## 2026-12-10: Mythril jako metal T6

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-190 | Metal T6 to **mythril** (ruda i sztabka mythrilu) zamiast smoczej stali (zmienia D-173). Żyła ma jasny, srebrzysto-niebieski kolor i **lekko świeci** – pole `glow` w `resource_nodes.json` (siła emisji materiału, bez źródła światła, więc tanie na telefonie); `glow_pulse` (0–1) to siła pulsowania, cykl ok. 2,6 s. Mythril: `glow` 0.7, `glow_pulse` 0.6. Świecenie ma kolor żyły, a nie białe, żeby w szczycie pulsu kryształy nie przepalały się do bieli | Autor chciał bajkowy, rozpoznawalny metal najwyższego tieru; świecenie wyróżnia żyłę z daleka | Autor |

## 2026-12-10: G1, ozdoby i zwierzęta z paczek CC0

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-185 | Gotowe modele tylko na licencji **CC0**, z rodziny paczek **Quaternius**: Stylized Nature MegaKit (skały, kamyki, krzewy, kwiaty, paprocie, grzyby), Ultimate Nature Pack (kaktusy, kłody, pniaki, skały z mchem i śniegiem, lilie wodne) oraz Ultimate Animated Animal Pack (wilk, łania, jeleń z animacjami). Źródła i zmiany są w `ASSETS.md`. Do repo trafiają tylko używane modele, tekstury zmniejszone do 512 px | Prośba autora o ozdoby i zwierzęta; jeden autor = spójny styl low-poly; CC0 nie wymaga zgód ani podpisów. To pliki danych, nie addony | Autor / Claude |
| D-186 | Które modele rysują dany rodzaj ozdoby (`decor_models`) i potwora (`monster_models`), decyduje `data/visuals.json`: lista plików (losowany jeden na miejsce), skala, wiatr, cień, „na wodzie” (lilie), „przy brzegu” (pałki). Ozdoby to nadal MultiMesh (jeden na wariant modelu), bez kolizji | Dane zamiast kodu; koszt na telefonie jak dotąd | Claude |
| D-187 | **Pałki wodne** budujemy w kodzie (kępa łodyg z brązowymi kolbami i liśćmi), bo żadna paczka CC0 w tym stylu ich nie ma. Rosną tylko przy wodzie na bagnach | Brak gotowego modelu | Claude |
| D-189 | **Drzewa** z tej samej paczki (MegaKit): liściaste zamiast dębów z brył, sosny (także w lesie i na wyżynach), martwe drzewa na bagnach. Pobieranie płaskiej paczki Ultimate Nature z Google Drive było zablokowane limitem, a MegaKit pasuje stylem do krzewów i skał. Kora jest **odchudzana w Blenderze** skryptem `tools/models/slim_trees.py` (z ~3–6,5 tys. do ~1,1–2,8 tys. trójkątów na drzewo), liście zostają. W lesie 80 drzew liściastych i 30 sosen na sektor. Sosny na śniegu dostają w shaderze **śnieżną czapę** na górnych ścianach (`snow` w danych) | Spójny styl; budżet telefonu (kamera z góry nie widzi kory) | Autor / Claude |
| D-190 | **Poprawki po teście na telefonie.** (1) Czarne plamy w koronach i krzewach: przezroczyste piksele tekstur liści miały czarny kolor, a mipmapy i kompresja na telefonie wciągały go w krawędzie liści. Dlatego wypełniamy je kolorem sąsiednich liści (alpha bleeding) i wycinamy liście od progu przezroczystości co najmniej 0,45. (2) Poszarpane pnie: kora upraszczana łagodniej (drzewa ~1,6–3,5 tys. trójkątów), za to w lesie 65 drzew liściastych i 24 sosny na sektor. (3) Kamera: przybliżenie do 4 m, maksymalne oddalenie 22 m zamiast 32, domyślnie 14 m. Postacie wydają się większe bez zmiany ich skali | Zrzuty ekranu autora z telefonu | Autor / Claude |
| D-188 | **Dzik i niedźwiedź** zostają na razie szarymi bryłami: Quaternius nie ma ich w tym stylu, a inne paczki CC0 nie pasują wyglądem. Można je później wygenerować w Tripo (jak postacie) | Spójność stylu ważniejsza niż szybka podmiana | Claude |

## 2026-12-10: G1, świat z kodu (teren, woda, niebo, trawa, mgła)

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-179 | Ta sesja robi w G1 **świat z kodu**; modele postaci i węzłów robi równolegle inna sesja | Ankieta autora; brak kolizji między sesjami | Autor (ankieta) |
| D-180 | **Pora dnia** wyłącznie dla wyglądu: pełna doba trwa **40 min gry**, start o 9:00. Noc (20:30–5:00) jest rozjaśniona światłem księżyca, żeby dało się grać. Kolory nieba, słońca i otoczenia to klucze w `data/visuals.json`. Na razie pora dnia nie wpływa na rozgrywkę | Klimat bez zmian w symulacji; czytelność na telefonie | Claude |
| D-181 | **Mgła** ma kolor i gęstość biomu, na którym stoi gracz (las i bagna gęściej). **Klimat stref**: w czerwonej strefie mgła jest lekko czerwonawa, w czarnej ciemna i gęsta, a światło przygaszone. Przejścia między obszarami są płynne | „Mgła/klimat stref” z planu; mgła przy okazji ukrywa brzeg wczytanych sektorów | Claude |
| D-183 | Shadery liczą szum z **tekstury** (`EnvTextures`, bezszwowy NoiseTexture2D) we współrzędnych **względem punktu obok gracza** (wielokrotność 96 m), a nie z dużych współrzędnych świata. Na telefonie duże liczby traciły precyzję i woda robiła się w prostokąty | Błąd zgłoszony przez autora (zrzut z telefonu) | Claude |
| D-184 | Styl jak na grafikach koncepcyjnych. **Woda**: przejrzysta turkusowa płycizna, morska zieleń przechodząca w głęboki niebieski, cienka linia piany przy brzegu, rzadkie białe grzebienie fal w plamach. **Teren**: głębsze zielenie z ciepłymi i chłodnymi plamami, jasny kamień w blokach z fugami na stromych ścianach, jaśniejszy brzeg. Mniej mgły | Prośba autora | Autor |
| D-182 | Zamiast tekstur są shadery: **teren** (kolory wierzchołków jak dotąd plus proceduralne plamy, ziarno i warstwy skał na stokach), **woda** (zmarszczki, kolor wg głębokości i piana przy brzegu z bufora głębi) oraz **wiatr** dla krzewów, koron drzew, trzcin i paproci. **Gęsta trawa** rośnie wokół gracza w promieniu 30 m: kępy po 5 źdźbeł, w kawałkach 10×10 m, z gęstością i kolorem wg biomu; na śniegu i pustyni jej nie ma. Tryb dev `gfx` wyłącza trawę, mgłę i cienie oraz ustawia porę dnia | Brak zależności i plików graficznych; koszt na telefonie pod kontrolą, a gęstość zmienia się w danych | Claude |

## 2026-12-10: M10d, ulepszenia warsztatów

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-176 | **Wytwarzanie trwa**: partia receptury zajmuje `time` z danych (1 s dla półproduktów, 3 s dla broni i zbroi, 5 s dla wierzchowców) razy mnożnik warsztatu. Gracz widzi pasek postępu w oknie i na HUD-zie, może przerwać. Okno można zamknąć, a praca trwa dalej. Odejście od warsztatu ją przerywa | Ankieta autora („czas + zwrot”); czasy z danych, bez nowych pól | Autor (ankieta) / Claude |
| D-177 | Po ukończeniu **Cechu rzemieślników** (zwrot teraz **10%**, wcześniej 15%) miasto buduje dalej **ulepszenia warsztatów**: poziom 2 (deski, bloki T3 i sztabki T3; 25% szybciej, +5% zwrotu) i poziom 3 (towary T5; 50% szybciej, +10% zwrotu). Każdy warsztat ulepsza się osobno, a dostawy przyjmuje tablica przed Cechem. Kolejny warsztat wybiera się przyciskiem „Wybierz” (zmiana tylko przed pierwszą dostawą), domyślnie idzie kolejność z danych (huta pierwsza). Mieszkańcy dostarczają towary przez rynek, jak przy budynkach | Ankieta autora; ta sama mechanika co budowa budynków | Autor (ankieta) / Claude |
| D-178 | Ulepszony warsztat ma rusztowanie w trakcie budowy i poziom na szyldzie („Huta III”). **Agenci-rzemieślnicy** korzystają z tych samych mnożników czasu i zwrotu w swoim mieście | Bonusy także dla agentów (ankieta) | Autor (ankieta) |

## 2026-12-10: Nazwy materiałów T1–T6

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-173 | Każdy tier surowca to **osobny, nazwany materiał** (tier nadal w nazwie). Metale: miedź, żelazo, kobalt, srebrzyt, gwiezdne żelazo, smocza stal (od D-190: mythril). Drewno: brzoza, sosna, dąb, cis, żelazodrzew, srebrny jesion. Kamień: wapień, piaskowiec, granit, bazalt, marmur, obsydian. Włókno: len, konopie, bawełna, srebrna pokrzywa, nocny jedwab, gwiezdny len. Zioła: rumianek, szałwia, dziurawiec, arnika, krwawnik księżycowy, smoczy kwiat. Skóry wg grubości: cienka, lekka, średnia, gruba, twarda, pancerna | Klimat świata i czytelność tieru; przetworzone dostają nazwy od materiału (sztabka miedzi, deska dębowa, tkanina lniana, gruba skóra garbowana) | Autor (ankieta) |
| D-174 | Nazwy i kolory węzłów per tier w `tools/gen_items.py` (listy po 6); żyła rudy barwiona kolorem metalu z `resource_nodes.json` | Dane zamiast kodu, jedno miejsce zmian | Claude |
| D-175 | **Każdy materiał dostanie własny model węzła i własną ikonę** (G1/G2); do tego czasu modele współdzielą kształt i różnią się kolorem | Decyzja autora | Autor |

## 2026-12-10: M10c, zlecenia miejskie

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-168 | Zlecenia na **tablicy ogłoszeń** na placu (przy rynku) ze **złotym „!”** nad nią i na minimapie, gdy są oferty i masz wolne miejsce; **„?”**, gdy coś możesz oddać w tym mieście | Ankieta autora; nie wymaga systemu dialogów, pasuje do tablicy budowy | Autor (ankieta) |
| D-169 | Rodzaje: **dostawa** (surowce, półprodukty i mikstury leczenia T1–T4, wartość 1,5–9 tys. srebra po cenie rynkowej, nagroda 140% tej wartości) i **polowanie** (potwory z obozów miasta, 4–10 sztuk, tier taki jak obóz lub wyższy; nagroda za sztukę wg tieru). Dane w `data/contracts.json` | Dostawy kierują gracza tam, gdzie brakuje towarów; polowania dają cel walce | Claude |
| D-170 | 4 oferty na miasto, odświeżanie co 4 h gry, **najwyżej 3 przyjęte** naraz (wszystkie miasta), **24 h** na wykonanie (potem przepadają bez kary), można porzucić. Oddaje się w mieście, które wystawiło zlecenie; dostawy można oddawać po trochu | Prosto, czytelnie i bez stresu | Claude |
| D-171 | **Mieszkańcy też wykonują zlecenia**: przy odświeżeniu każda oferta ma 20% szans, że weźmie ją mieszkaniec (lista „ostatnio wykonali” na tablicy). Przy dostawie miasto naprawdę kupuje te towary na rynku (zlecenie kupna 120% ceny), więc to realny popyt | „Zlecenia dla gracza i agentów” z planu, bez osobnej logiki agentów | Claude |
| D-172 | Kolejny krok **M10d: ulepszenia warsztatów**. Pojawi się **czas wytwarzania** z paskiem postępu, a poziom warsztatu skróci go i podniesie zwrot surowców. **Cech rzemieślników** da +10% zwrotu dla wszystkich warsztatów i **odblokuje ulepszenia** (każdy warsztat osobno, poziomy 1→3, budowane jak budynki). Bonusy działają **także dla agentów** | Ankieta autora | Autor (ankieta) |

## 2026-12-10: G1, pierwszy model – żyła rudy żelaza

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-165 | Modele nieożywionych obiektów **generowane skryptem Blendera** (`tools/models/*.py`, `blender -b -P ...`) do `.glb` w `game/assets/models/`; skrypt jest źródłem prawdy, `.glb` commitujemy jako wynik | Powtarzalne, deterministyczne (seed), poprawki przez kod, bez kosztów generatorów AI; Blender to narzędzie, nie zależność gry | Claude (próba autora z referencją z Gemini) |
| D-166 | Styl: low-poly z płaskim cieniowaniem, kolory **malowane w kolorach wierzchołków** (bez tekstur), budżet 400–900 trójkątów na węzeł; materiały ustawia gra (wspólne, odcień rudy wg tieru) | Tanie na telefonie (jeden materiał na część, brak tekstur), spójne z referencją „hand-painted” | Claude |
| D-167 | Żyła rudy: rozmiar wg tieru (T1–2 mała, T3–4 średnia, T5–6 duża), **3 stany wydobycia** wg ładunków (pełna > połowa wydobyta > pusty krater), losowy stały obrót z `uid` | Wg arkusza referencyjnego; stan węzła widać z daleka | Claude |

## 2026-12-10: M10b, poziomy miast i rozbudowa

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-160 | Rozbudowa to **budynki z bonusami** stawiane po kolei na działkach; **poziom miasta = 1 + gotowe budynki** (1–5). Kolejność i koszty w `data/town_buildings.json`: Domy (deski i bloki T1, +8 mieszkańców), Karczma (T2 + tkanina, leczenie poza walką w mieście ×3), Magazyn (T3 + sztabki, opłaty rynkowe −50%), Cech rzemieślników (T4 + skóra, 15% surowców wraca przy wytwarzaniu w tym mieście) | Ankieta autora | Autor (ankieta) + Claude |
| D-161 | **Zapłata jak na rynku**: miasto płaci 105% ceny rynkowej, co najmniej 110% i najwyżej 200% ceny bazowej, i zawsze więcej niż jego zwykły popyt. Dostawy przyjmuje tablica na placu budowy (gracz) albo stałe zlecenia kupna miasta na rynku (wszyscy: agenci, handlarze, gracz) | Ankieta autora; przy 110% bazowej budowa przegrywała ze zwykłym popytem miasta na deski i stała w miejscu | Autor (ankieta) + Claude |
| D-162 | **Plac budowy**: rusztowania, budynek rośnie z postępem (co 5%), tablica przy drzwiach otwiera okno dostaw; po ukończeniu stoi gotowy budynek, a działka blokuje ruch | Ankieta autora | Autor (ankieta) |
| D-163 | Miasta **tylko rosną** (bez utrzymania i upadku); zniszczenia mogą dojść z oblężeniami w M12 | Ankieta autora | Autor (ankieta) |
| D-164 | Tempo bez gracza (seed 1): poziom 2 po ok. 6–7 dniach, poziom 3 po ok. 2 tygodniach. Dalej budowa staje na towarach, których w danym mieście nikt nie robi (np. bloki T3 w placówkach, skóra T4), i to jest okazja dla gracza | Gracz realnie przyspiesza rozwój, a miasta nie dochodzą do końca same | Claude |

## 2026-12-10: M10a, nowy układ miast

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-153 | Kolejność: najpierw **rosnące miasta (M10)**; unikatowe umiejętności i nowe bronie (M9d) przesunięte na dużo później | Prośba autora | Autor |
| D-154 | Miasta **64×64 m** (było 24×24), **4 bramy** (po jednej z każdej strony, z wieżami), w środku **rynek z placem**, ulice od bram do placu, 4 kwartały: rzemieślniczy (huta, kamieniarz, tartak, warsztat), z bankiem i rzemiosłem lekkim (bank, zbrojmistrz, tkalnia, garbarnia), z alchemikiem i stajnią przy bramie, oraz wolne działki | Ankieta autora; miejsce na docelowe, większe modele budynków | Autor (ankieta) |
| D-155 | Układ miasta to dane: `data/town_layouts.json` (działki: prostokąt, drzwi, strona drzwi; stanowisko albo wolna działka mała/duża). Miasta w `cities.json` wskazują układ i **obrót o 90°** (`layout_turn`), więc wyglądają różnie przy jednym szablonie | Dane zamiast kodu; łatwa podmiana na unikalne układy | Claude |
| D-156 | **Bank jako osobny budynek** na placu (otwiera zakładkę banku na rynku) | Czytelniejsze miasto; zapowiedź z ankiety | Claude |
| D-157 | Ruch w mieście: **siatka 1 m wewnątrz murów** (`CityNav`, A* + skracanie po linii widoku), budynki i mury blokują, bramy otwarte; wyjście przez **najbliższą bramę względem celu**. Stanowisko „stoi” przy drzwiach (tam podchodzi gracz i czekają agenci) | Większe miasto z budynkami wymaga omijania przeszkód; tanie (64×64 komórek) i z pamięcią podręczną | Claude |
| D-158 | 10 wolnych działek (6 małych, 4 duże podwórza) czeka na budynki z rozwoju miasta (M10b). Obozy potworów odsunięte od murów i od dróg z bram, drogi z mapy świata zaczynają się i kończą przy bramach | Miasto ma miejsce, by rosnąć | Claude |
| D-159 | Rozwój miasta (M10b) napędzają **dostawy surowców** do projektów rozbudowy (gracz i agenci dostają srebro), poziomy 1–5 | Ankieta autora | Autor (ankieta) |

## 2026-12-10: M9c, alchemia

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-149 | **6 mikstur T1–T6**: leczenie (natychmiast + w czasie), energia (+energia i odnowa), odporność (+30% pancerza i odporności magicznej na 15 s), siła (+15% obrażeń na 15 s), szybkość (+30% na 10 s), oczyszczenie (zdejmuje spowolnienia, ogłuszenia i trucizny + małe leczenie). Moc leczenia/energii rośnie jak sprzęt (`tier_mult`), wzmocnienia +10% na tier | Ankieta autora: 6 rodzajów | Autor (ankieta) |
| D-150 | Nowe stanowisko **stół alchemika** w każdym mieście; mikstura = zioła tieru + dodatek tego samego tieru (włókno, ruda, skóra, kamień), **3 sztuki z jednego wytworzenia** | Zioła dostają główne zastosowanie; partie jak w Albionie | Claude |
| D-151 | **Dwa sloty mikstur**: w torbie wybierasz miksturę i „Do slotu 1/2” (slot wskazuje rodzaj, pije się z torby); dwa przyciski na HUD (klawisze 7 i 8) pokazują liczbę sztuk i odnowienie; **odnowienie 30 s osobno dla każdego slotu** | Ankieta autora: dwa sloty | Autor (ankieta) + Claude |
| D-152 | Agenci-alchemicy (stół alchemika); miasta kupują mikstury leczenia T1–T3, sklep sprzedaje leczenie i energię T1 | Mikstury mają rynek od początku | Claude |

## 2026-12-10: M9b, ręka pomocnicza, rękawice, plecy

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-144 | **Ręka pomocnicza** (zbrojownia, T1–T6): tarcza (pancerz, zdrowie, odporność), księga (energia, odnowa energii, +obrażenia), pochodnia (odporność, szybkość, odnowa energii) – tylko statystyki pasywne, bez nowego przycisku. Bez wymagań specjalizacji | Ankieta autora; telefon nie zmieści więcej przycisków | Autor (ankieta) |
| D-145 | **Broń dwuręczna** blokuje rękę pomocniczą: założenie jej zdejmuje przedmiot z drugiej ręki do torby; przedmiot w drugiej ręce obok broni dwuręcznej nic nie daje | Jak w Albionie | Autor (ankieta) |
| D-146 | **Rękawice** płytowe/skórzane/materiałowe jako czwarty element zbroi (pasywne statystyki, rosną z tierem i specjalizacją typu zbroi; bez umiejętności) | Ankieta autora | Autor (ankieta) |
| D-147 | **Plecy – jeden slot**: peleryna (tkalnia: odporność, regeneracja zdrowia) **albo** plecak (garbarnia: udźwig +30…+105 kg i +4…+9 miejsc w torbie). Plecaka nie da się zdjąć, gdy jego miejsca są zajęte; przy zdejmowaniu rzeczy przesuwają się na wolne miejsca | Wybór między walką a transportem | Autor (ankieta) |
| D-148 | Ekwipunek: 8 slotów (broń, druga ręka, głowa, tułów, dłonie, stopy, plecy, wierzchowiec) w zawijanym rzędzie nad torbą | Mieści się w pionie | Claude |

## 2026-12-10: M9a, nowe bronie

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-138 | M9 podzielony: **M9a** nowe bronie, **M9b** ręka pomocnicza, rękawice i plecy | Etapami; szybszy test nowych broni | Autor (ankieta) |
| D-139 | 7 nowych typów broni T1–T6 (zbrojownia, sklep T1): **topór bojowy** (krwawienie, wzmocnienie obrażeń), **sztylet** (szybkie ciosy, trucizna, uniki), **włócznia** (zasięg, przebicia w linii, skok), **kusza** (ciężkie bełty, sieć, strzał snajperski), **kostur mrozu** (spowolnienia, zamrożenie, zamieć), **kostur natury** (leczenie w czasie, korzenie, kora), **młot** (ogłuszenia, tarcza, trzęsienie ziemi). Każdy: atak podstawowy, 2 wybory na Q i W, jedna E; każdy to też specjalizacja z wymaganiami tierów | Umiejętności z istniejących efektów – tylko dane, bez nowego kodu walki | Autor (ankieta) + Claude |
| D-140 | **Dwuręczne**: łuk, topór bojowy, włócznia, kusza, młot (`two_handed` w `combat.json`); jednoręczne: miecz, sztylet, kostury. Na razie tylko oznaczenie (i opis przedmiotu); w M9b dwuręczna broń blokuje rękę pomocniczą, a jej umiejętności są nieco mocniejsze | Jak w Albionie | Autor (ankieta) |
| D-141 | Atak podstawowy każdej broni mieści się w 30–70 obrażeń/s na T1 (miecz 50); wolniejsze bronie biją mocniej | Prosta reguła balansu pilnowana testem | Claude |
| D-143 | W przyszłości więcej broni, ale **najpierw bardziej unikatowe umiejętności** obecnych broni (etap M9d w planie) | Uwaga autora po teście M9a | Autor |
| D-142 | Myśliwi i rozbójnicy (agenci) losują też nowe bronie (`agent_combat.weapons`) | Nowe bronie widać w świecie i na rynku | Claude |

## 2026-12-09: M8c, miasta, banki, wierzchowce i handel

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-131 | **4 miasta**: Świtogród (stolica, środek mapy) + Ciernigaj (lasy, zachód), Mroźny Szczyt (śnieg, północ), Bagnowiec (bagna, wschód) na końcach dróg; każde ma te same stanowiska (z nową stajnią), własne modyfikatory cen, popyt i obozy. Tier sektora liczony od najbliższego miasta, ale wokół miast-placówek rośnie 1,8× szybciej (`tier_growth`) | Ankieta autora: 4 miasta na końcach dróg; placówki leżą w niebezpieczniejszych krainach | Autor (ankieta) + Claude |
| D-132 | **Osobny bank w każdym mieście**: zakładka „Bank” na rynku pokazuje rzeczy przechowywane w tym mieście (odbiór pojedynczo lub wszystko) i pozwala odłożyć rzeczy z torby; przedmioty nie przenoszą się same między miastami. Śmierć – odrodzenie w najbliższym mieście | Ankieta autora; transport fizyczny tworzy handel (D-008) | Autor (ankieta) |
| D-133 | **Wierzchowce** (`tools/gen_items.py`): koń (szybki, mały udźwig: jazda ×1,6–1,9, +20–70 kg) i wół (wolny, duży udźwig: ×1,1–1,25, +120–420 kg) T1–T6 ze stajni (skóra garbowana + zioła, wół także deski) i ze sklepu miejskiego (T1–T2). Nowy slot ekwipunku „Wierzch.”: udźwig działa zawsze, gdy wierzchowiec jest założony; prędkość tylko podczas jazdy | Ankieta autora: kupowane/craftowane, dosiadane | Autor (ankieta) |
| D-134 | Dosiadanie: przycisk „Dosiądź” (klawisz R) i 1,5 s przygotowania z paskiem „Dosiadanie…” nad umiejętnościami (przerywa je ruch); nie da się dosiąść w walce (4 s od ostatniego ciosu); trafienie albo użycie umiejętności zrzuca z siodła. Śmierć w strefie czerwonej/czarnej (gdy działa PK) = **wierzchowiec stracony** | Jak w Albionie: wierzchowiec do podróży, nie do walki; ryzyko w groźnych strefach | Autor (ankieta) + Claude |
| D-135 | **Kupcy** (nowy zawód agentów, 2–3 w mieście, z wołem swojego tieru): kupują od razu tanie oferty u siebie, jeśli w innym mieście ktoś płaci ≥15% więcej po podatku (zysk ≥200 srebra), jadą tam (podróż abstrakcyjna: odległość × 1,3 / tempo wołu + 2 min załadunku), sprzedają do zleceń kupna nie poniżej kosztu, wracają z ładunkiem powrotnym, jeśli się opłaca. Konta kupców są w każdym mieście | Ceny między miastami się wyrównują, a różnice wciąż istnieją (koszt drogi, próg marży) | Claude |
| D-136 | Placówki mają po 30 agentów (stolica 50, `cities.json` → `agents`); miasto startowe w `rules.json` → `start_city` | Wydajność symulacji (4 miasta × 50 = 2,5× wolniej w testach) | Claude |
| D-137 | Kolejność miast/identyfikatorów sortowana jako tekst (`GameData.sorted_ids`) | Sortowanie `StringName` w Godocie nie jest alfabetyczne – miasto startowe i kolejność agentów zależały od przypadku | Claude |

## 2026-12-09: M8a+, poprawki świata po teście na telefonie

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-103 | Sektory **160 m** (pole 4× większe), dalej 8×8 → świat 1280×1280 m; `origin` w `world.json` stawia miasto na środku sektora **D4** | Prośba autora o większe strefy; miasto w środku swojego sektora | Autor (ankieta) |
| D-104 | Nowa mapa biomów: każdy biom ma swój główny region (śnieg na północy, lasy na zachodzie, bagna na wschodzie, pustynia na południu, polany wokół miasta), ale pojedyncze sektory są porozrzucane po całej mapie | Układ jak w Albionie: skupienie + rozrzut | Autor (referencje) |
| D-105 | **Każdy sektor ma tier T1–T6**: 1 + odległość od miasta (w sektorach) × 0,75 + premia biomu (śnieg +0,8, wyżyny/bagna/pustynia +0,4, polany −0,3) + premia krawędzi świata 0,7 ± 0,45 losowo; sąsiedzi różnią się najwyżej o 2; sektor miasta zawsze T1. Opcjonalnie ręczna `tier_map` w danych | Tiery rosną od miasta z lekkim rozrzutem | Autor (ankieta) |
| D-106 | **Strefa wynika z tieru sektora**: T1–T2 niebieska, T3–T4 żółta, T5 czerwona, T6 czarna (`rules.json` → `zones.tiers`); pierścienie wokół miasta zostają tylko dla testów bez mapy; czarne krainy z nazwami usunięte | Jasna zasada: kolor strefy = ryzyko = tier | Autor (ankieta) |
| D-107 | Tier węzłów = tier sektora (±1 z szansą 20%); węzły powyżej T3 do czasu M8b spadają do T3; tier dzikich obozów = tier sektora, na razie najwyżej T3 (`camps.max_tier`) | Surowce i potwory pasują do koloru strefy; łupy istnieją tylko do T3 | Claude |
| D-108 | **Teren z płaskowyży** zamiast pomarszczonych wzgórz: poziomy co 3 m z kwantyzowanego szumu, rozdzielone klifami (2–3,5 m, nie do przejścia) i łączone rampami (~10 m). Liczba poziomów zależy od biomu (`terraces`: bagna 0,6, polany 1,1, lasy 1,8, pustynia 2,2, wyżyny 3,0, śnieg 3,6); drobne nierówności tylko kosmetyczne | Styl Albionu: czytelne płaskowyże, więcej pięter w górach | Autor (referencje) |
| D-109 | Rampy: część krawędzi z szumu (25%), drogi zawsze łagodne, a generator **dokłada rampę do każdego większego płaskowyżu**, który inaczej byłby nieosiągalny (poziom po poziomie); małe kieszenie zostają zamknięte | Każdy płaskowyż z surowcami da się zdobyć | Claude |
| D-110 | Góry nie do przejścia to teraz osobne masywy skalne (szum FBM), nie grzbiety | Grzbiety odcinały całe połacie mapy | Claude |
| D-111 | Siatka ścieżek liczona raz w wątkach i **zapisywana w `user://cache`** (klucz: ziarno + dane świata); kolejne uruchomienia wczytują ją w ~10 ms | Budowa siatki 1280×1280 m trwa ~0,8 s na PC | Claude |
| D-112 | Siatka terenu co 1,25 m (kolory co 2,5 m, skała wg nachylenia per wierzchołek), przekątne trójkątów dopasowane do terenu | Ostre krawędzie klifów bez „ząbków” | Claude |
| D-113 | Wydajność dużego świata: potwory wybudzane przez kubełki przestrzenne, walka tyka tylko nieśpiące jednostki, węzły sprawdzane porcjami co 3 s; trasy: ważony A* + tylko zakręty ścieżki przed wygładzaniem | ~800 potworów i ~6400 węzłów przy ~0,4–0,6 ms/tik; trasa przez pół świata < 1 ms średnio | Claude |
| D-114 | Efekty walki są „rozgrzewane” po wejściu do świata: każdy rodzaj odgrywany raz, 30 m pod ziemią przy graczu (także znaczniki statusów, znaczniki obszaru, liczby obrażeń i pasek HP – te ignorują głębię, więc są zmniejszone/prawie przezroczyste); siatki pierścieni i znaczników są współdzielone (cache) | Pierwszy meteoryt powodował chwilowy spadek FPS (przygotowanie shaderów i znaków czcionki przy pierwszym użyciu) | Claude |
| D-115 | Przewijanie palcem we wszystkich listach własnym pomocnikiem `TouchScroll` (ScrollContainer i RichTextLabel): przeciąganie działa także zaczęte na przycisku; po przesunięciu o 14 px wciśnięcie przycisku jest anulowane | Przyciski w Godot zatrzymują dotyk, więc wbudowane przewijanie działało tylko między nimi | Claude |
| D-116 | Wybór przedmiotu w menu deweloperskim: kategoria → podkategoria (typ zbroi/broni/narzędzia albo rodzina surowca) → filtr tieru → przedmiot (`ItemCatalog`) | Długa rozwijana lista nie przewijała się na telefonie i trudno było w niej coś znaleźć | Claude |
| D-117 | Tryb deweloperski: **licznik ścinek** (`HitchMonitor`, komenda `hitches`) – każda długa klatka z czasem renderu CPU/GPU, liczbą kompilacji pipeline'ów ostatnim zdarzeniem walki i **najdroższymi sekcjami kodu** (`Perf` w `core/`: symulacja, reakcje na walkę, łup, HUD, widoki), pod licznikiem FPS i w konsoli | Ścinki przy meteorycie widać tylko na telefonie (Vulkan); w CI/xvfb nie da się ich zmierzyć | Claude |
| D-118 | Materiały efektów (efekty, znaczniki obszaru, etykiety): po jednym egzemplarzu każdego rodzaju jest **trzymany przez całą grę i narysowany raz przy rozgrzewce** | Godot zwalnia skompilowane pipeline'y shadera razem z jego ostatnim materiałem, więc każdy nowy efekt kompilował je od nowa (ścinka 100–500 ms na telefonie, potwierdzone na programowym Vulkanie przez liczniki kompilacji) | Claude |
| D-119 | Widoki potworów tworzone najwyżej po 2 na klatkę | Obóz wchodzący w zasięg tworzył kilka widoków naraz (~60 ms na telefonie) | Claude |
| D-120 | Materiał potwora ma emisję włączoną na stałe (czarna = brak błysku); błysk trafienia zmienia tylko kolor. Materiały widoku potwora (ciało, głowa, paski HP, pierścień) trzymane na stałe i rysowane przy rozgrzewce | Przełączanie `emission_enabled` przy trafieniu to inny wariant shadera – kompilowany przy pierwszym trafieniu po przerwie (ścinka ~400 ms przy meteorycie w obozie) | Claude |
| D-121 | Wszystkie przedmioty T1–T6 (surowce, półprodukty, narzędzia, bronie, zbroje), receptury i węzły generuje `tools/gen_items.py` (zastępuje `gen_gear.py`); wartości T1–T3 bez zmian, wyżej ×2,7 na tier; półprodukt = 2× surowiec + półprodukt tieru niżej | Jedno źródło prawdy dla łańcuchów; balans przez tabelę w skrypcie | Claude |
| D-122 | Siła przedmiotów rośnie ~20%/tier liniowo (`tier_mult` 0,3 → T6 = 2,5×); potwory: HP +70%/tier, obrażenia +50%/tier, pancerz +40%/tier (wcześniej 90/60/50) | Ankieta autora: umiarkowany wzrost; potwory T6 nie mogą być gąbkami na HP | Autor (ankieta) + Claude |
| D-123 | Nowe surowce: włókno → tkalnia → tkanina (zbroje materiałowe), skóra surowa (łup) → garbarnia → skóra garbowana (zbroje skórzane), zioła (na sprzedaż, pod alchemię); narzędzie: sierp (włókno, zioła) w zestawie startowym | Ankieta autora: tiery i nowe surowce naraz | Autor (ankieta) |
| D-124 | Potwory: te same + niedźwiedź (od T4) i herszt bandytów (od T5) – pole `min_tier`; jeleń to zwierzyna łowna (`flee`): nie atakuje, ucieka od napastnika w obrębie smyczy | Ankieta autora: te same + 1–2 nowe | Autor (ankieta) |
| D-125 | Wymagania specjalizacji tierów: poziomy 0/10/30/50/70/90, mnożnik sławy za tier 1/2,5/6/12/22/40 | Rozłożenie 100 poziomów na 6 tierów | Claude |
| D-126 | Agenci: nowe zawody (zbieracz włókna, zielarz, tkacz, garbarz), 50 agentów na miasto, wzór tierów sięga T6; myśliwi sprzedają też łup-półprodukty (tkanina) | Łańcuchy nowych surowców działają bez gracza; T4–T6 rzadkie | Claude |
| D-127 | Gospodarka agentów: przetwórcy kupują partie do 40 (było 12), więc konkurują o surowce; zbieracz wybiera tier o najlepszym zarobku na godzinę; przy cenie poniżej 60% bazowej część zbieraczy bierze pracę w mieście (podaż spada) | Surowce leżały na dolnej granicy cen (0,15 ceny bazowej): przetwórcy zawsze dostawali towar i obniżali oferty, a zbieracze nie mieli lepszego zajęcia | Claude |
| D-128 | Sklep miejski sprzedaje narzędzia T1–T6 (×2,0 do ×1,5 ceny bazowej, sufit cenowy); zbieracz z narzędziem niższego tieru kupuje swoje za ≤60% oszczędności i wystawia zlecenie kupna; przetwórcy wyższych tierów dostają większy kapitał startowy | Kowale narzędzi bankrutowali, więc zbieracze T3+ zbierali T1–T2 i zalewali rynek | Claude |
| D-129 | Zakupy miasta (zlecenia popytu) liczone w 6 częściach rozłożonych w czasie zamiast wszystkich naraz co 5 minut gry | Mniejszy jednorazowy koszt klatki | Claude |
| D-130 | Sektor: siatka terenu i bufory dekoracji liczone w wątku roboczym; widoki węzłów surowców dodawane po 8 na klatkę (najbliższe sektory najpierw) i współdzielą siatki/materiały; widoki agentów tworzone najwyżej po 3 na klatkę, kapsuły współdzielone, glify imion rozgrzewane na starcie | Ścinki 45–65 ms przy wchodzeniu w nowy sektor i do miasta pełnego agentów (zrzut z telefonu) | Claude |

## 2026-12-09: M8a, otwarty świat

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-093 | M8 podzielony na **M8a** (świat, sektory, teren, biomy, minimapa), **M8b** (tiery T1–T6, nowe surowce), **M8c** (miasta, handel, wierzchowce) | Mniejsze kroki, każdy grywalny | Autor (ankieta) |
| D-094 | Świat **8×8 sektorów po 80 m** (640×640 m); miasto startowe w sektorze E4 | Kompromis: przestrzeń na 3–4 miasta i 6 biomów, lekki dla telefonu | Autor (ankieta) |
| D-095 | **Stała mapa + losowe detale**: biomy, drogi i miasta w `world.json`, wzgórza, woda, węzły i obozy z ziarna świata | Świat da się dopracować ręcznie, a każda gra ma inne detale | Autor (ankieta) |
| D-096 | Teren: **łagodne wzgórza**, góry i woda nie do przejścia, drogi zawsze wolne; symulacja pozostaje płaska (y = 0), wysokość dodaje tylko warstwa 3D | Czytelne z kamery z góry; logika bez zmian i testowalna headless | Autor (ankieta) + Claude |
| D-097 | Ścieżki po siatce 4 m (A* `AStarGrid2D`) zamiast navmesh; komórka zablokowana, jeśli róg albo środek jest w wodzie lub górach; zamknięte kieszenie terenu też blokowane | Jedna nawigacja dla gracza, agentów i testów; bez pieczenia navmesh przy streamingu | Claude |
| D-098 | Streaming: sektory w zasięgu 70 m ładowane w tle (WorkerThreadPool), jeden sektor na klatkę na scenę, zwalnianie od 115 m; dekoracje jako MultiMesh | Płynny ruch po świecie na telefonie | Claude |
| D-099 | Potwory śpią, gdy w promieniu 55 m od obozu nie ma gracza ani walczącego agenta | ~350 potworów na mapie bez kosztu na telefonie | Claude |
| D-100 | Strefy w nowej skali: niebieska do 60 m od miasta, żółta do 140 m, dalej czerwona; czarne krainy w rogach (Mroczny las, Lodowe Szczyty, Spalone Pustkowia, Topielisko) | Dłuższa droga do niebezpiecznych stref i lepszych surowców | Claude |
| D-101 | Węzły: tier z odległości od miasta (T1 < 75 m, T2 < 155 m, dalej T3; do T6 w M8b); dzikie obozy co najmniej 85 m od miasta, tier potworów rośnie z odległością | Prosta progresja przestrzenna, jak w Albionie | Claude |
| D-102 | Minimapa obraca się razem z kamerą (góra mapy = góra ekranu), z literą N na brzegu; dotknięcie otwiera mapę świata | Na telefonie łatwiej się orientować | Claude |

## 2026-12-09: M7c, efekty umiejętności

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-088 | Efekt każdej umiejętności opisany w danych: pole `fx` w `combat.json` (typy: `slash`, `projectile`, `burst`, `beam`, `aura`, `dash`; kolor, rozmiar, kształt, efekt wstępny) | Nowe bronie z M9 dostaną efekty bez zmian w kodzie | Claude |
| D-089 | Efekty to proste siatki bez oświetlenia animowane tweenami + `CPUParticles3D`, mieszanie przez przezroczystość (bez addytywnego) | Działa jednakowo na każdym telefonie; addytywne efekty znikały na jasnej trawie | Claude |
| D-090 | Ustawienie **Efekty walki: Pełne / Oszczędne**; tryb oszczędny wyłącza większość cząsteczek i dodatkowe warstwy; znaczniki stanów tylko dla jednostek w promieniu 45 m | Budżet słabszych telefonów | Claude |
| D-091 | Symulacja wysyła zdarzenie `hit` (umiejętność, cele, punkt, kierunek) przed zadaniem obrażeń; efekty tylko słuchają zdarzeń | Efekty nie wpływają na logikę walki i nie są potrzebne w testach headless | Claude |
| D-092 | Celowanie przeciąganiem: umiejętność celuje w punkt pod palcem (krąg ograniczony zasięgiem, stożek/linia w stronę palca); puszczenie nad przyciskiem anuluje. Ciosy z ciała (stożek, linia, krąg wokół siebie) wychodzą z miejsca, w którym postać jest w chwili trafienia, i bez ręcznego celowania obracają się za celem; znacznik na ziemi podąża za rzucającym | Prośba autora: skille pudłowały, gdy postać lub cel się ruszały | Autor |

## 2026-12-09: Plan grafiki i broni

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-081 | Przed M8 etap **M7c: efekty umiejętności** (dane w `combat.json`, budżet mobilny) | Walka już działa, efekty najbardziej poprawią jej czytelność | Autor |
| D-082 | Grafika w dwóch krokach: **G1** (po M8) – darmowe paczki CC0 w jednym spójnym stylu + teren, woda, niebo, trawa i efekty generowane kodem; **G2** – docelowe modele (np. Tripo) stopniowo, po kawałku, równolegle z innymi etapami | Generowanie docelowych modeli jest kosztowne; gra ma wyglądać dobrze wcześniej | Autor |
| D-085 | Świat z **biomami** (śnieżne góry, wyżyny, lasy, bagna, polany, pustynie); każdy biom ma inne bogactwo surowców (M8) | Specjalizacja regionów napędza handel między miastami, jak w Albionie | Autor |
| D-086 | Docelowo **tiery T1–T6** (wprowadzane w M8 razem ze światem) | Dłuższa drabinka postępu, ale do udźwignięcia w balansie | Autor (ankieta) |
| D-087 | Nowe zbierane surowce: **włókno**, **skóry ze zwierząt łownych**, **rośliny alchemiczne**; alchemia (mikstury) jako etap M9b | Każdy biom ma swoją specjalność; nowe łańcuchy produkcji | Autor (ankieta) |
| D-084 | Ekwipunek w M9 dostaje sloty **rękawice** i **plecy** (peleryna albo plecak); od G1 założone przedmioty są widoczne na postaciach (gracz i agenci) | Więcej wyborów w buildzie; widać, kto jak jest uzbrojony | Autor |
| D-083 | Nowy etap **M9: więcej broni i zbroi** (nowe typy, ręka pomocnicza, peleryny); dalsze etapy przesunięte o jeden (M10–M14) | Więcej stylów walki; po G1 nowe bronie od razu dostają modele | Autor |

## 2026-12-09: M7b, strefy, kary i walczący agenci

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-072 | Strefy jako **pierścienie od miasta**: niebieska (miasto i okolice, < 38 m od centrum), żółta (< 62 m), czerwona (dalej, głównie południe) + **Mroczny las** (czarna strefa w rogu SW: łupy ×1,6, +50% szans na dodatkową sztukę przy zbieraniu). Kolor strefy na ziemi i w HUD (pole mapy) | Działa na mapie testowej; sektory w M8 przejmą strefy | Autor (ankieta) |
| D-073 | Kary za śmierć **łagodniej** (Q-012): ekwipunek nigdy nie przepada. Każda śmierć zużywa ekwipunek (niebieska 4%, żółta 8%, czerwona 12%, czarna 15% wytrzymałości). W czerwonej i czarnej strefie torba zostaje na ziemi jako **worek** (30 min; podnosisz, przechodząc obok) | Ryzyko bez frustracji | Autor (ankieta) |
| D-074 | Wytrzymałość tylko dla noszonych przedmiotów; zepsuty (0%) nic nie daje. Zdjęty uszkodzony przedmiot pamięta zużycie (per rodzaj przedmiotu, uszkodzona sztuka idzie pierwsza). Naprawa w **zbrojowni**: 30% wartości × brakująca część | Torba nie ma stanów per sztuka; prosto i bez nadużyć | Claude |
| D-075 | **Specjalizacje**: poziom 0–100 dla każdego typu broni i zbroi, rosną od sławy za zabójstwa (broń 100%, każda część zbroi 34%; T2 ×2,5, T3 ×6). Bonus: broń +0,5% obrażeń/poziom, zbroja +0,3% statystyk/poziom. **T2 wymaga poziomu 10, T3 – 30** (T1 bez wymagań) | Rozwój przez używanie, jak w Albionie | Autor (ankieta) |
| D-076 | Ustawienie świata **PK w 3 trybach** (Q-010): *napadają wszystkich* / *bez gracza* (gracz i jego postacie bezpieczni, agenci napadają się nawzajem) / *wyłączeni* (nikt nie napada, czerwona i czarna działają jak żółta). Zmiana w menu pauzy; domyślnie pełne | Każdy wybiera poziom ryzyka | Autor |
| D-077 | Agenci poza miastem (i drużyna wszędzie) dostają jednostkę walki: potwory ich widzą. Zbieracze omijają obozy (9 m), bronią się i uciekają przy 30% zdrowia; po śmierci wracają do miasta po 90 s (w czerwonej/czarnej zostawiają worek) | Żywy, niebezpieczny świat bez masakry ekonomii | Claude |
| D-078 | Nowe profesje: **myśliwi** (polują przy obozach swojego tieru, sprzedają skóry/tkaniny) i **rozbójnicy** (T3, czają się w czerwonej/czarnej strefie, napadają ludzi gdy PK pozwala, zabierają worek ofiary). Starsze światy dostają ich przy wczytaniu; populacja 43 na miasto | Walka zasila rynek, PK ma twarz | Claude |
| D-079 | Drużyna walczy z liderem: atakuje jego cel i tych, którzy atakują lidera lub drużynę (Q + E + auto-atak), nie ucieka; po śmierci członek wypada z drużyny. Sława za zabójstwa drużyny trafia do gracza, jeśli walczył | Wspólna walka | Claude |
| D-080 | Drużyna i własne postacie są w drużynie gracza (nie da się ich trafić); gracz nie atakuje zwykłych agentów, rozbójników tylko przy pełnym PK. Zapis v6: ustawienie PK, worki, zużycie i specjalizacje | Proste, czytelne zasady | Claude |

## 2026-12-09: M7a, walka

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-061 | M7 podzielone: **M7a** walka, potwory, śmierć z odrodzeniem; **M7b** strefy, kary, wytrzymałość, specjalizacje, walczący agenci, PK | Mniejsze kroki, szybciej do testu | Autor (ankieta) |
| D-062 | Bronie na start: **miecz, łuk, kostur ognia, kostur światła**; zbroje: płyty / skóra / szata na głowę, tułów i stopy; T1–T3 | Cztery role (zwarcie, dystans, magia, leczenie) | Autor (ankieta) |
| D-063 | Celowanie: **oba tryby** – tap przycisku = auto-cel (zaznaczony wróg / najbliższy / punkt przed tobą), przeciągnięcie przycisku = ręczne celowanie z podglądem na ziemi; na PC klawisze 1–6 celują kursorem | Wygoda jedną ręką + precyzja | Autor (ankieta) |
| D-064 | Śmierć (do M7b): plansza, 5 s, odrodzenie przy rynku z pełnym zdrowiem, bez utraty przedmiotów | Kary dopiero ze strefami | Autor (ankieta) |
| D-065 | Przyciski: 1 = Q (2 opcje), 2 = W (2 opcje), 3 = E (specjalna), 4–6 = umiejętność hełmu, zbroi i butów; wybór per typ broni zapisany w postaci | Jak w Albionie, mieści się w 6 przyciskach HUD | Claude |
| D-066 | Model walki: zdrowie + energia, auto-atak na zaznaczonym celu (tap w potwora; tap w ziemię przerywa), obrażenia fizyczne/magiczne redukowane pancerzem/odpornością (k/(k+r), k = 100), tarcze, DoT/HoT, spowolnienia, ogłuszenia, doskoki; telegrafy dla ataków z czasem rzucania | Proste, czytelne na telefonie, w całości w danych | Claude |
| D-067 | Potwory w **obozach** przy mieście (`cities.json` → `camps`; T1 blisko, T3 daleko), nie są zapisywane (po wczytaniu obozy są pełne); w trakcie przewijania czasu nie walczą | Prostota; sektory w M8 | Claude |
| D-068 | Łupy: **skóry** (wilk, dzik) i **tkaniny** + srebro (bandyta) trafiają od razu do torby; z nich (oraz z sztabek i desek) zbroje i bronie w nowej **zbrojowni** w mieście. Sklep miejski sprzedaje gear T1 (2× ceny) | Walka zasila gospodarkę; agenci jeszcze nie wytwarzają gearu | Claude |
| D-069 | Każda postać (także w starych zapisach, zapis v5) dostaje miecz T1 i skórzany komplet T1 | Od razu można walczyć | Claude |
| D-070 | Agenci są na razie niewidzialni dla potworów | Walczący agenci w M7b | Claude |
| D-071 | Smycz potwora: po wyjściu poza swój teren potwór **wraca do obozu** (szybciej niż zwykle), ignoruje atakujących i leczy się po drodze (10%/s); pełne zdrowie dopiero w domu | Poprawka: wcześniej leczył się do pełna w miejscu i od razu znów atakował (pętla) | Autor (zgłoszenie) |

## 2026-12-09: M6, postacie i sloty

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-054 | Zmiana postaci: ekran **Postacie** w menu głównym i w menu pauzy; świat zapisuje się i wczytuje jako wybrana postać, tam gdzie stała | Szybkie przełączanie bez wychodzenia do menu | Autor (ankieta) |
| D-055 | Nieaktywna postać **tylko zbiera i odkłada**: wybierasz zajęcie (odpoczywa / drewno / kamień / ruda), zebrane surowce trafiają do magazynu gracza na rynku (zakładka Odbiór); nie handluje | Bezpieczne i przewidywalne | Autor (ankieta) |
| D-056 | **4 sloty** postaci na świat; **srebro, zlecenia i magazyn wspólne** (konto gracza), torby i pozycje osobne; narzędzia własnych postaci się nie zużywają | Prostota; jak „konto” w MMO. Limit slotów w `rules.json` | Claude |
| D-057 | Kreator greybox: imię (z losowaniem), 8 kolorów, wzrost i budowa (3 warianty); podgląd 2D | Wystarczy przed docelową grafiką | Claude |
| D-058 | **Drużyna do 5 osób**: członkowie idą za liderem, a gdy lider stoi, zbierają pasujące węzły w promieniu 10 m do swoich toreb; z ich toreb możesz wziąć (własne postacie) lub kupić po ich cenie (agenci) | Wspólne cele przed walką; walka w drużynie dojdzie w M7 | Autor (ankieta) + Claude |
| D-059 | Agent decyduje sam: bez zapłaty zgadza się w ~30%, z pełną stawką (100/200/350 srebra/h dla T1/T2/T3) zawsze; po odmowie czeka 20 min; odchodzi, gdy nie płacisz albo (bez zapłaty) kończy sesję; zajęty wytwarzaniem lub offline – nie dołączy | Zaproszenie ma znaczenie, a srebro dostaje nowe zastosowanie | Autor (ankieta) |
| D-060 | Zmiana postaci rozwiązuje drużynę; zapis w wersji 4 (postacie, drużyna), stary zapis staje się postacią „c1” | Prostota i zgodność wstecz | Claude |

## 2026-12-09: M5, symulowani gracze

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-044 | **36 symulowanych graczy na miasto** w 7 zawodach (drwal, łamacz kamienia, górnik, tracz, kamieniarz, hutnik, kowal narzędzi), poziomy T1–T3 rozłożone wzorem w każdym zawodzie; imiona słowiańskie z listy | Każde ogniwo łańcucha (surowiec → materiał → narzędzie) ma wykonawców na każdym poziomie | Claude (`agents.json`) |
| D-045 | Agenci mają **sesje online/offline** (1,5–3,5 h / 2–5 h) i przerwy; ich zlecenia zostają na rynku, gdy są offline | Zachowanie jak prawdziwi gracze; mniej zdarzeń do liczenia | Claude |
| D-046 | Ceny: każdy agent ma własne **„ceny w głowie”** – uczy się z transakcji (sprzedało się → drożej, nie sprzedało → taniej) i lekko podąża za średnią rynkową. Rzemieślnik wybiera recepturę o największym zysku na tyle partii, na ile go stać | Proste, sprawdzone podejście (agent-based markets); ceny wyłaniają się same | Claude |
| D-047 | **Miasto jako ujście i źródło**: kupuje materiały (`demand_per_day`, cena dopasowuje się do niedoboru/nadmiaru, 0,6–1,4× bazowej) i prowadzi **sklep** z narzędziami po 2–3× ceny bazowej (zawsze dostępne) | Bez tego gospodarka zamarzała (brak narzędzi, brak popytu); sklep to sufit cen i pomoc dla gracza | Claude |
| D-048 | Narzędzia agentów **zużywają się** (1000 użyć); narzędzia gracza na razie nie (wytrzymałość przyjdzie z walką w M7) | Popyt na narzędzia napędza kowali | Claude |
| D-049 | Ujścia srebra: utrzymanie (80/dzień) + „luksus” 5%/dzień od nadwyżki ponad 4000 srebra, opłaty i podatki rynku; agent bez srebra i bez możliwości pracy bierze **pracę dorywczą** (120/h) | Ilość pieniędzy ma sufit, nikt nie utyka na zawsze | Claude |
| D-050 | „Fałszywi handlarze” z M4 **domyślnie wyłączeni** (zostają jako przełącznik w menu dev) | Ceny tworzą teraz agenci | Claude |
| D-051 | LOD v1: **szczegółowy** (prawdziwe węzły, widoczni do 45 m od gracza) i **abstrakcyjny** (przewijanie czasu, rozgrzewka 12 h nowego świata); ruch po prostych odcinkach przez bramę, bez navmesha | Wystarczy na jedną strefę greybox; poziom pośredni i navmesh dojdą z sektorami (M8) | Claude |
| D-052 | Układ miasta (środek, brama, pozycje warsztatów i rynku) przeniesiony do `cities.json` | Symulacja zna miasto bez sceny 3D | Claude |
| D-053 | Zapis w wersji 3 (agenci); starsze zapisy dostają nową, rozgrzaną populację przy wczytaniu | Zgodność wstecz | Claude |

## 2026-12-09: M4, rynek

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-037 | Waluta: **srebro** (liczby całkowite); gracz zaczyna z 2000; wartości bazowe przedmiotów w `items.json` (`value`, T1 surowiec ≈ 30) | Jak w Albionie; ceny ×10 dają sensowną rozdzielczość przy groszowych surowcach. Druga waluta (Q-014) – jeśli kiedyś, to później | Claude (łatwe do zmiany) |
| D-038 | Księga zleceń: **priorytet ceny, potem czasu; transakcja po cenie zlecenia, które czekało** | Standard giełdowy, przewidywalny dla gracza | Claude |
| D-039 | Opłaty: **1,5% za wystawienie zlecenia** (bezzwrotna, tylko gdy zlecenie trafia do księgi) i **4% podatku od sprzedaży**; zlecenia gracza ważne 24 h czasu gry | Ujścia srebra (sink) zgodnie z wizją; kupno/sprzedaż „od ręki” bez opłaty za wystawienie | Claude (dane w `rules.json`) |
| D-040 | Depozyt: wystawiony towar i srebro na kupno są **zablokowane od razu**; srebro ze sprzedaży trafia od razu do sakiewki; towar kupiony zleceniem oraz zwroty (anulowane/wygasłe) trafiają do **„Odbioru” na rynku danego miasta** | Fizyczny handel między miastami (D-008): towar jest tam, gdzie go kupiono | Claude |
| D-041 | „Fałszywi” handlarze (M4) mają nieograniczone srebro i towar; ceny referencyjne wracają do ceny bazowej miasta, a handel gracza je przesuwa (sprzedaż obniża, kupno podnosi). Nowy świat ma 2 h „rozgrzewki” rynku | Żywe ceny od pierwszej minuty; w M5 zastąpią ich agenci z realnymi portfelami | Claude |
| D-042 | Miasta jako dane (`cities.json`, mnożniki cen per przedmiot/kategoria); pierwsze miasto: **Świtogród** (taniej drewno, drożej ruda) | Podstawa pod różnice cen między miastami (M8) | Claude |
| D-043 | Zapis w wersji 2 (srebro + rynki, migracja z v1); komenda dev `skiptime` przewija czas świata, a rynek i surowce nadrabiają zaległe kroki | Test przyspieszonego czasu i przyszłego „nadrabiania” czasu offline (D-014) | Claude |

## 2026-12-09: M3, auto-aktualizacja

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-033 | Klucz podpisu APK: **testowy klucz w repo** (`tools/android/evermarch-test.keystore`, hasło `evermarch-test`); jeśli istnieją sekrety `ANDROID_KEYSTORE_BASE64` / `_PASSWORD` / `ANDROID_KEY_ALIAS`, CI używa ich | Zero konfiguracji dla autora. Ryzyko (ktoś podpisze własne APK tym kluczem) jest akceptowalne przy testach; **przed publicznym wydaniem przejść na klucz w sekretach** (wymaga jednorazowej reinstalacji) | Autor + Claude |
| D-034 | Wydania: GitHub Release `b<numer buildu>` przy każdym pushu do `main`; gra czyta `releases/latest/download/latest.json`; o nowości decyduje numer buildu | Stały adres, bez własnego serwera; numer buildu rośnie monotonicznie | Claude |
| D-035 | Buildy wydań to na razie **debug** (z menu dev) | Faza testów; wersja „release” bez narzędzi dev dojdzie przed publicznym wydaniem | Claude |
| D-036 | Instalacja aktualizacji bez własnego pluginu Androida (`OS.shell_open` → FileProvider Godota → instalator systemu) | Brak budowania Gradle/AAR w CI | Claude |

## 2026-12-09: M2, pierwsza pętla

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-026 | Dane gry w **JSON** (`game/data/`), ładowane do typowanych klas (`ItemDef`, `RecipeDef`, `NodeDef`) z walidacją w teście | Łatwe do edycji i generowania; test pilnuje spójności odwołań | Claude |
| D-027 | Linie surowców: drewno→deska, kamień→blok, ruda→sztabka, w tierach T1–T3; **rafinacja T2+ wymaga 1 materiału niższego tieru** (jak w Albionie) | Popyt na niższe tiery nie znika wraz z postępem | Claude |
| D-028 | Narzędzie wybierane automatycznie z torby (najwyższy pasujący tier); bez slotów ekwipunku w M2 | Prościej na start; ekwipunek postaci dojdzie z walką (M7) | Claude |
| D-029 | Zbieranie postępuje w **tickach symulacji** i powtarza się do wyczerpania węzła / pełnej torby | Spójne z przyspieszaniem czasu i przyszłymi agentami | Claude |
| D-030 | Crafting na razie **natychmiastowy** (pole `time` w recepturach zarezerwowane) | Mniej UI na start; kolejki craftingu później | Claude |
| D-031 | Zapis: jeden slot `user://saves/world_1.json`, zapis atomowy (plik tymczasowy + zmiana nazwy); zapisywane tylko zmienione węzły | Rozmieszczenie węzłów jest deterministyczne z seeda | Claude |
| D-032 | Okna (torba, crafting) **nie pauzują** gry; pauzuje tylko menu pauzy | Klimat MMO: świat żyje dalej | Claude |

## 2026-12-09: M1, greybox

| # | Decyzja | Uzasadnienie | Źródło |
|---|---|---|---|
| D-020 | Joystick: **wbudowany `VirtualJoystick` (Godot 4.7)** w trybie dynamicznym, steruje akcjami `move_*` | Mniej własnego kodu; obsługuje multitouch | Claude |
| D-021 | Chodzenie po ścieżce: **własny `PathFollower`** + `NavigationServer3D.map_get_path` zamiast `NavigationAgent3D` | Agent mierzył odległość w 3D i nie „dochodził” do punktów (navmesh ~0,5 m nad gruntem); własny follower działa bez węzłów, więc przyda się symulowanym graczom (LOD REDUCED) | Claude |
| D-022 | Sterowanie dotykiem w świecie: tap = idź, 1 palec = obrót kamery, 2 palce = zoom; joystick w lewym dolnym rogu | Standard gier mobilnych; nie koliduje z przyciskami | Claude |
| D-023 | Menu pauzy **zatrzymuje grę** | Gra offline, gracz może odejść od telefonu | Claude (łatwe do zmiany) |
| D-024 | Kamera w pionie: szerszy kąt w poziomie i +12° nachylenia | W pionie bez tego widać głównie niebo | Claude |
| D-025 | Tłumaczenia przez CSV (`i18n/strings.csv`, klucze w tekstach kontrolek); pliki `.translation` generowane przy imporcie | Standard Godota, łatwe dodawanie języków | Claude |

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
