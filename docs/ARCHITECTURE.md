# Architektura techniczna

> Plan wstępny. Szczegóły doprecyzowujemy w miarę budowania; zmiany zapisujemy w `DECISIONS.md`.

## Silnik i język

- **Godot 4.7.x** (stable; w CI przypinamy konkretną wersję, np. 4.7.2), renderer **Mobile**
  (Vulkan; fallback Compatibility dla słabych telefonów do rozważenia).
- **GDScript ze statycznym typowaniem.** Gorące ścieżki symulacji (tysiące agentów, dopasowywanie
  zleceń) w razie potrzeby przeniesiemy do **GDExtension (C++)**, dopiero po zmierzeniu, że trzeba.
- C# świadomie pomijamy: eksport .NET na Androida jest mniej dojrzały i komplikuje CI.

## Warstwy

```
┌──────────────────────────────────────────────┐
│ Prezentacja (world/, ui/)                     │  węzły 3D, animacje, kamera, HUD
│   ↑ czyta stan / wysyła komendy               │
├──────────────────────────────────────────────┤
│ Symulacja (sim/)                              │  czysta logika: ekonomia, agenci, walka,
│   tick-based, deterministyczna (seed)         │  świat, miasta, gildie; bez węzłów 3D
├──────────────────────────────────────────────┤
│ Dane (data/)                                  │  definicje przedmiotów, receptur, mobów...
└──────────────────────────────────────────────┘
```

- **Symulacja nie zna prezentacji.** Prezentacja subskrybuje zdarzenia (EventBus) i odczytuje stan.
  Dzięki temu: testy headless, przyspieszanie czasu, symulacja dalekiego świata bez renderu.
- **Stała częstotliwość ticków** symulacji (np. 10/s dla logiki świata, wolniejsze ticki ekonomii),
  niezależna od FPS.
- **Deterministyczny RNG z seedem** per świat, co ułatwia odtwarzanie błędów.

## Symulowani gracze (agenci)

- Agent = dane (`AgentState`) + mózg (utility AI: ocena celów → plan → akcje).
- **LOD symulacji**:
  - `FULL`: agent ma węzeł 3D, nawigację, animacje (promień wokół gracza);
  - `REDUCED`: logika na grafie punktów/ścieżek bez fizyki (załadowane sektory);
  - `ABSTRACT`: symulacja statystyczna co N sekund (niezaładowane sektory).
- Przejścia między poziomami muszą być spójne (agent nie „teleportuje” towaru ani pozycji).
- Budżet: setki agentów FULL/REDUCED nie jest celem na telefonie; zakładamy ~20–40 widocznych,
  kilkaset–kilka tysięcy ABSTRACT (do zmierzenia).

**Stan po M5 (v1)** – `game/sim/agents/`, dane `game/data/agents.json`:
- `Agent` = stan (zawód, poziom, sakiewka, torba, „ceny w głowie”, zlecenia, zadanie, trasa, dziennik).
  `AgentPopulation` = decyzje i pętla zdarzeń: każde zadanie kończy się w `busy_until`, wtedy
  stosujemy efekt i wybieramy następne (handel → wyprawa/wytwarzanie → powrót → handel; sesje
  online/offline; przerwy; praca dorywcza, gdy agent utknie bez srebra).
- Poziomy szczegółowości v1: **szczegółowy** (normalna gra: zbieracze chodzą do prawdziwych węzłów
  i je wyczerpują; widok `AgentView` tylko w promieniu 45 m od gracza) i **abstrakcyjny**
  (przewijanie czasu, rozgrzewka świata: cała wyprawa to jedno zdarzenie z wyliczonym wynikiem).
  Od D-368 abstrakcyjna wyprawa idzie tam, gdzie surowiec naprawdę rośnie: `AgentPopulation.gather_reach`
  to odległość miasta od 8. najbliższego węzła danego rodzaju na mapie (bez mapy: `cities.json` → `gather_distance`;
  dalej niż `gather_max_reach` = rodzaj niedostępny, wyprawa bierze niższy tier). `WorldState.generate_world`
  woła `fit_professions_to_map`: zbieracze świeżej populacji przechodzą do zawodów, których surowiec rośnie przy
  mieście (plan zawodów per miasto, `far_gatherer_weight`), resztę dowożą kupcy.
  Ruch po trasach z `WorldMap.route` (od M8a omija wodę i góry; od M10a przez najbliższą bramę i wokół budynków miasta: `CityNav`).
- `WorldState.update` przesuwa gospodarkę (rynki + agenci) odcinkami po 60 s (`ECON_SLICE`), więc
  przy długim przewijaniu zdarzenia zostają mniej więcej w kolejności czasu.
- Agenci handlują przez to samo API rynku co gracz (`CityMarket.sell/buy`, prawdziwe srebro i towar).
  Popyt miasta (`CityBuyer`) i sklep miejski (sufit cen narzędzi) domykają obieg pieniądza.
  Od D-369 miasto płaci ze **skarbca** (`CityMarket.treasury`): wpływy to podatki, opłaty, sklep, utrzymanie
  agentów (`fund`) i mały dzienny dopływ (`_add_income`); wydatki to skup, projekty rozbudowy i praca dorywcza
  (`spend`). `CityBuyer.treasury_mult` obniża cenę skupu przy pustoszejącym skarbcu, `_budget` nie pozwala
  wystawić zleceń ponad stan skarbca. Srebro tworzą już tylko dopływ do skarbców i łupy z potworów.
  Od D-370 agent liczy wygładzony dzienny dochód (`stats.income`, przy opłacie utrzymania), a `_consider_career`
  przy wizycie na rynku przenosi źle zarabiających do najlepiej płatnego zawodu miasta (`career_board`, cache na dzień).
  D-371: `_min_ask` (dolna cena surowca u zbieraczy i myśliwych), `_acquire(..., max_price)` (rzemieślnik płaci do
  wartości produktu minus marża), `_camp_value` / `_kill_rate` (wybór obozu przez myśliwego), `_cheapest_craft` (praca
  dorywcza, gdy nie stać na jedno wytworzenie).
  D-372: `_input_cost` (rzemieślnik nie sprzedaje poniżej kosztu składników), `_unsold` (zapas w torbie i zleceniach:
  limit wartości zapasu w `_choose_recipe`, przecena łupu w `_camp_value`), `tier_shift` w `_start_agent`; `CityBuyer`
  kupuje towar o popycie poniżej 1/dzień, gdy uzbiera się sztuka.
- **Wirtualni gracze** (D-375, `sim/agents/virtual_population.gd`, `virtual_group.gd`): gracze „innych sesji”,
  których nie ma w świecie 3D. Grupa = miasto × zawód × tier (`VirtualGroup`: liczba członków, wspólny portfel,
  magazyn `Inventory`, narzędzia jako liczniki). Krok co 2 h gry: zbieracze i myśliwi wytwarzają surowiec wg
  czasu zbierania węzła i odległości (jak wyprawy agentów, `work_share`), zużywają i kupują narzędzia;
  rzemieślnicy wybierają najbardziej opłacalną recepturę, kupują składniki, wytwarzają; wszyscy sprzedają przez
  prawdziwą księgę zleceń (opłaty, podatki, dolne ceny jak u agentów). Raz dziennie utrzymanie do skarbca i
  zmiana zawodu: część członków najgorzej płatnej grupy tieru przechodzi do najlepiej płatnej (z udziałem w srebrze).
  Popyt miasta (`CityMarket.set_demand_mult`) rośnie z liczbą wirtualnych (`demand_share`). Zapis: `virtual` w zapisie
  świata; starszy zapis dostaje nowe grupy. Ustawienia: `agents.json` → `virtual`. Dev: `virtual [miasto|on|off]`.
  D-376: grupy `adventure` (poszukiwacze przygód): komplet `kit` (broń, hełm, napierśnik, buty, mikstury) w `tools`,
  zużycie `slot_wear`, monety wg `_adventure_income` (koszt zużycia kompletu × `adventure_income_ratio`), zakupy
  `_buy_gear` (najtańsze oferty względem bazy, reszta jako zlecenie kupna). Nie liczą się do popytu miasta ani zmian zawodu.
- Miasto startowe (D-384): `CityDef.start_info` (z `cities.json` → `start`) czyta kreator (`CharacterScreen._city_picker`);
  wybór idzie w `look["city"]` do `WorldState.create_character`, które zapisuje `PlayerCharacter.home` i stawia postać
  w `start_position(city)` (`market_spot`: 6 m przed wejściem na rynek; w `start_city` klasyczny `SPAWN`).
- Odpływ srebra (D-379), w `CityMarket`: `station_fee_for(recipe, n)` / `charge_station(wallet, recipe, n)` (opłata
  warsztatu, `market.station_fee`; płacą `WorldState._update_craft`, `AgentPopulation._finish_craft`,
  `VirtualPopulation._craft`), `burn(silver)` liczy srebro znikające z gry w `totals["burned"]`; część podatku
  (`tax_burn_share`) i nadwyżka skarbca ponad `treasury.cap_days` (`overflow_decay`, w `_add_income`) też tam trafiają.
- Test `test_agents::test_economy_30_days`: 30 dni gry bez ekranu (~10 s), sprawdza że rynek żyje,
  ceny i ilość srebra mają granice.

**Postacie gracza i drużyna (M6)** – `game/sim/characters/player_character.gd`:
- `WorldState.characters` (sloty) + `active_id`. Aktywna postać = węzeł `Player`; pozostałe to
  **własne agenty** (`Agent.owned`) w tej samej `AgentPopulation`, korzystające z torby postaci
  (ten sam obiekt `Inventory`). Nie mają konta na rynku: zebrane surowce `CityMarket.deposit()`
  do magazynu gracza. Srebro (`player_wallet`) jest wspólne.
- Zmiana postaci: `WorldState.switch_to()` (stara postać → agent, nowa ← agent), zapis i
  ponowne wczytanie sceny świata (`Game.switch_character`).
- Drużyna: `AgentPopulation.party` + `set_leader()` (pozycja gracza w każdym kroku). Członek
  ma zadanie `follow` (krótkie odcinki co 0,5 s do miejsca w szyku); gdy lider stoi, idzie do
  wolnego węzła w promieniu 10 m i zbiera w krótkich seriach. Płace co godzinę z `player_wallet`.

## Walka (M7a)

`game/sim/combat/` – bez węzłów, testowalne headless:
- `SkillDef`, `MonsterDef` (dane `combat.json`), `Equipment` (broń/głowa/tułów/stopy postaci),
  `Loadout` (statystyki z ekwipunku i 6 przycisków umiejętności).
- `Combatant` (gracz lub potwór: zdrowie, energia, efekty, cooldowny, cel) i `CombatSystem`
  (rzucanie: koszt, cooldown, kształt target/self/self_circle/circle/cone/line, opóźnione trafienia
  = telegrafy, obrażenia z pancerzem/odpornością, tarcze, DoT/HoT, buffy, spowolnienia,
  ogłuszenia, doskoki, regeneracja). Zdarzenia (`event`) dla warstwy wizualnej.
- `MonsterManager`: obozy z `cities.json`, AI (wędrówka, aggro, pościg, auto-atak, atak
  specjalny z telegrafem, smycz do domu), łupy, respawn.
- `WorldState`: `combat`, `monsters`, `player_unit` (aktywna postać); walka liczy się tylko
  w trybie szczegółowym, przy przewijaniu czasu potwory wracają do obozów.

Warstwa świata (`game/world/combat/`): `MonsterView`, `TelegraphView` (też podgląd celowania),
`CombatViews` (liczby obrażeń, telegrafy), `PlayerCombat` (cel, auto-atak z podchodzeniem,
kolejkowanie umiejętności poza zasięgiem). UI: `SkillButton` (tap/przeciągnięcie), `SkillPanel`,
ekwipunek w torbie, `DeathScreen`.

## Strefy, kary i walczący agenci (M7b)

- `sim/zones/ZoneMap`: strefa z pozycji (pierścienie wokół miast + prostokątne obszary z
  `rules.json` → `zones`) i jej zasady (zużycie, utrata torby, rozbójnicy, łupy, zbieranie).
- `Equipment`: wytrzymałość noszonych rzeczy (`durability`), zużycie zdjętych (`bag_wear`),
  naprawy; `Loadout` pomija zepsute. `Mastery` (sim/combat): sława → poziomy typów broni i zbroi,
  wymagania tierów (sprawdzane w `Equipment.equip`), bonusy w `Loadout.stats`.
- `WorldState`: `zones`, `pk_mode` (full / no_player / off → `CombatSystem.is_enemy`), kary za
  śmierć, `sacks` (worki z torbą; podnoszone automatycznie), naprawy, sława.
- Drużyny walki: `player` (gracz, jego postacie, drużyna), `citizen` (agenci), `bandit`
  (rozbójnicy), `monster`. Potwory walczą ze wszystkimi; rozbójnicy z ludźmi zależnie od PK.
- `sim/agents/AgentFighters`: jednostki walki agentów poza miastem; wybór wroga (odwet, cel
  lidera, polowanie, napad), ruch i umiejętności, ucieczka, śmierć. `AgentPopulation` daje
  zadania `fight` / `patrol` / `dead` (myśliwi i rozbójnicy, `begin_fight` / `end_fight`).

Warstwa świata: kolory stref wpisane w teren (`SectorBuilder`), `SackView`,
paski zdrowia i wygląd rozbójników w `AgentView`; UI: strefa w HUD, wytrzymałość i wymagania w
torbie, specjalizacje w oknie umiejętności, naprawa w zbrojowni, PK w menu pauzy.

## Otwarty świat (M8a)

- Dane: `data/world.json` – siatka sektorów, mapa biomów (litera na sektor), parametry biomów
  (wzgórza, góry, woda, gęstość i proporcje węzłów, potwory, dekoracje), drogi, szum.
- `sim/world/WorldMap` (bez węzłów): sektory i nazwy (A1–H8), biom w punkcie (falujące
  granice), `sample(x, z)` → wysokość / góry / woda, przejezdność, `route(from, to)` – A* po
  siatce 4 m (`AStarGrid2D`, współdzielona dla ziarna) z wygładzaniem, przez bramy miast.
- `sim/world/WorldGen`: węzły surowców per sektor i dzikie obozy, deterministycznie z ziarna (obozy samej zwierzyny,
  D-381: `_place_game_camps`, osobne przejście z własnym ziarnem, dopisane na koniec `wild_camps`);
  `WorldState.generate_world()` (wywoływane przez scenę świata przed wczytaniem zapisu) ustawia
  `map`, `sector_nodes`, `wild_camps` i podpina mapę do agentów (`route`) i potworów (omijanie
  wody, usypianie dalekich).
- Symulacja jest płaska (y = 0). Warstwa świata: `world/sectors/Ground` (wysokość terenu dla
  widoków, raycast kamery), `SectorStreamer` (ładowanie sektorów w wątkach), `SectorBuilder`
  (siatka terenu z kolorami wierzchołków, woda, dekoracje MultiMesh, widoki węzłów),
  `TownBuilder` (mury, stacje). Gracz chodzi po wysokości terenu, `walkable` i `router` z mapy.
- UI: `MapImage` (obraz świata liczony w tle), `Minimap` w HUD, `WorldMapPanel`.
- M8a+: sektory 160 m, `origin` świata w danych. `WorldMap` liczy **tier sektora** (`tier_of_sector`,
  `tier_at` z falującymi granicami jak biomy); `ZoneMap.map` – strefa = `zones.tiers[tier]`.
  Teren: `_eval(x, z)` → (wysokość, blokada = skała lub klif, woda, poziom płaskowyżu z flagą rampy);
  poziom = podłoga z szumu × `terraces` biomu, krawędź poziomu to klif albo rampa (szerokość z maski
  ramp: szum, drogi, punkty ramp). Siatka ścieżek: narożniki co 4 m liczone w `WorkerThreadPool`,
  komórka otwarta, gdy narożniki wolne i na jednym poziomie (albo przy rampie); `_connect_plateaus`
  dokłada punkty ramp do nieosiągalnych płaskowyży; wynik i punkty ramp w `user://cache`
  (`WorldMap.cache_dir`, ustawiane przez `Game`). `SectorBuilder`: siatka 1,25 m, kolory 2,5 m,
  skała wg nachylenia, przekątne wg terenu.
- M10a: układ miasta w `data/town_layouts.json` (działki: prostokąt, drzwi, strona; stanowisko albo wolna
  działka), `CityDef._apply_layout` obraca go o `layout_turn` × 90°. `CityDef.station_pos` = punkt przed
  drzwiami (tam stoi `StationView`, budynek wypełnia działkę), `station_spot`/`market_spot` = miejsca agentów.
  `sim/world/CityNav`: siatka 1 m wewnątrz murów (budynki + margines i mury zablokowane, bramy otwarte),
  A* + skracanie po linii widoku, pamięć tras. Wolne komórki miasta w siatce świata są zablokowane,
  więc `WorldMap.route` łączy: trasa w mieście → najlepsza brama (`best_gate`) → siatka świata.
- M10b: `sim/city/CityGrowth` (pole `CityMarket.growth`, zapisywane z rynkiem): projekty z `town_buildings.json`,
  `delivered`, `built`, poziom; co 5 min wystawia zlecenia kupna (właściciel `CITY`, cena z `_update_price`),
  wypełnienia liczą się jako dostawy. `apply_to_city()` oznacza działki w `CityDef.lots` (`built`, `site`,
  `project`) i przebudowuje `CityNav`. Efekty: `effect(key)` (suma albo iloczyn dla `*_mult`), używane przez
  `CityMarket.apply_growth` (opłaty), `WorldState.town_effect` (leczenie w mieście, zwrot przy wytwarzaniu),
  `AgentPopulation.grow_city` (nowi mieszkańcy). `WorldState.city_grew` / `city_progressed` → `game_world`
  przebudowuje miasto (`TownBuilder.build(..., growth)`), okno `ConstructionPanel`.
- M10c: `sim/city/ContractBoard` (`WorldState.contracts`, zapis „contracts”): oferty per miasto, przyjęte zlecenia gracza,
  `update(t)` co `refresh_hours` (mieszkańcy biorą oferty → `npc_order` kupna na rynku, nowe oferty, terminy),
  `on_kill` z `_monster_killed`, `turn_in` przy tablicy (`notice_board` w układzie miasta), `marker()` → „!”/„?”
  (Label3D nad tablicą w `game_world`, minimapa). UI: `ContractPanel`.
- M10d: `CityGrowth` po ostatnim budynku zwraca w `current()` projekty `kind: upgrade` (`upgrade_<warsztat>_<poziom>`,
  dane `upgrades` w `town_buildings.json`), `station_levels` i `upgrade_target` są zapisywane; `time_mult(st)` /
  `craft_return(st)` (Cech + poziom) czytają `WorldState.workshop_*` i agenci (`_start_craft`, `_finish_craft`).
  Wytwarzanie gracza to `WorldState.craft_job` (`start_craft` / `cancel_craft`, partia w `update`, sygnały
  `crafted` / `craft_stopped`); `CraftingPanel` tylko o nie prosi i pokazuje postęp.

- M11a: `sim/guilds/Guild` (członkowie z rangą, stażem, wkładem i progiem dochodu; skarbiec `Wallet`; kronika) i
  `sim/guilds/GuildRegistry` (`WorldState.guilds`, zapis „guilds”, dane `guilds.json`): `populate` przy starcie świata,
  `update(t)` z dobową rundą (składki od przyrostu dochodu netto z rynku: agenci przez `Agent` + portfel, gracz przez
  sygnał `CityMarket.player_settled`; awanse, odejścia, nabór), akcje gracza zwracają pusty tekst albo klucz błędu
  (`found`, `join`, `leave`, `disband`, `hand_over`, `invite`, `kick`, `set_rank`, `set_dues`, `deposit`, `withdraw`).
  Sygnały `changed` (okno) i `notice` (dymki HUD). `AgentPopulation.guilds` obniża stawkę drużyny dla członków gildii.
  UI: `ui/guild/GuildPanel`, przycisk w `PartyPanel`, wiersz i przycisk w `MemberCard`, skrót w `AgentView`.

- M11b: `sim/guilds/GuildSeats` (`GuildRegistry.seats`, dane `guild_buildings.json`): poziomy budynków (`Guild.levels`),
  magazyn (`Guild.stock`), budowa w toku (`Guild.build`), efekty (`effect(g, klucz)`: wartość bazowa albo z najwyższego
  zbudowanego poziomu), `wanted(g)` (czego brakuje do następnych poziomów), `donate` (gracz) i `agent_gift` (wołane
  z `AgentPopulation._dispose`), `start_build` / `update` / `daily`, wejście (`Guild.entrance`, `place_entrance`,
  `fit_entrances` po wygenerowaniu mapy), szybka podróż (`travel_fee`, `travel`). `WorldState.guild_enter / guild_leave /
  guild_travel` i `in_hall`; `Combatant.hidden` wyłącza gracza z walki. Widok: `world/guild/GuildEntrances` (wejścia jako
  `StationView` o id `guild_entrance:<id>`) i `world/guild/GuildHallView` (dziedziniec poza mapą; `Ground.set_flat`,
  własna chodliwość); `game_world` przełącza je w `_open_hall` / `_close_hall` (każdy teleport zamyka dziedziniec).

## Wygląd świata (G1, G3)

- `data/visuals.json`: pora dnia (klucze kolorów, wysokość słońca), światło i postprocess (`light`), mgła, korekcja kolorów i trawa per biom, klimat stref, wiatr. Ładowane do `GameData.visuals`.
- `core/DayCycle` (czysty, testowany): godzina z `GameClock.sim_time`, interpolacja kluczy, kąty słońca i księżyca.
- `world/environment/WorldLighting`: `WorldEnvironment` (ProceduralSky, tonemapping, mgła w głębi, korekcja kolorów, SSAO),
  słońce/księżyc; co 0,5 s czyta biom i strefę pod graczem i płynnie przechodzi do ich wyglądu (G3).
  - `core/BiomeLook` (czysty, testowany): wygląd miejsca = `visuals.json` → `light.grade` + klucze biomu + strefa
    (`with_zone`); `blend` (płynne przejście), `grade_curve` / `grade_image` (krzywa 1D na kanał dla
    `Environment.adjustment_color_correction`: gamma półtonów, odcień świateł i cieni). Gamma działa tylko w pełnym dniu.
  - Mgła: tryb depth od `fog_start` × odległość kamery (gracz zostaje czysty) do `fog_depth` m dalej, siła `fog_max`;
    mgiełka przy ziemi to mgła wysokościowa nad poziomem gracza (`mist_height`, `mist_density`).
  - Jakość (`Settings.graphics_quality` → `apply_quality`, presety w `light.quality`): cienie (podziały, zasięg, atlas,
    filtr miękki), SSAO, liczba promieni. Opcja w `SettingsPanel`; telefon startuje na „medium”, PC na „high”.
  - `world/environment/LightShafts` + `light_shaft.gdshader`: kilka addytywnych quadów (bez tekstur) w polu widzenia,
    pochylonych wzdłuż słońca i obróconych do kamery; jasność = `shafts` biomu × światło dnia.
  - `world/environment/BiomeAmbience` + `ambient_particles.gdshaderinc` (G3 p. 3): cząsteczki biomów (śnieg, pył,
    motyle, liście, pyłki, świetliki, zarodniki). Jeden `ArrayMesh` z quadami na efekt, cały ruch w shaderze wierzchołków:
    każda cząsteczka ma stałe losowe miejsce w pudle zawijanym wokół kadru (wychodzi jedną stroną, wraca drugą), wspólny
    dryf (wiatr, opadanie) i własne błądzenie; bez `CPUParticles3D` i bez pracy skryptu na cząsteczkę. Węzeł tylko
    przesuwa pudła za kamerą i wygasza efekty. `core/AmbienceMix` (czysty, testowany): siła efektu = udział biomu
    (`biomes.<id>.ambience`) × pora dnia (`when`), płynne przejścia. Definicje w `visuals.json` → `ambience`, liczba
    cząsteczek × `light.quality.<q>.particles`. Dev: `gfx particles [efekt 0-1|clear]`.
  - AO terenu: `SectorBuilder._bake_ao` (wątek budowania chunka) zapisuje w alfie koloru wierzchołka horyzont
    w 8 kierunkach (co drugi wierzchołek, reszta interpolowana) i cień kontaktowy wokół brył kolizji, pni i skał;
    `terrain.gdshader` → `AO` (+ `AO_LIGHT_AFFECT`, żeby było widać z góry), dev `gfx ao` (`ao_strength`).
- `world/environment/GrassField`: kawałki 10×10 m z `MultiMesh` (kolor per instancja) w promieniu wokół gracza, 2 na klatkę.
- `EnvTextures`: wspólne tekstury szumu (zwykła i normal map); shadery próbkują je względem `uv_origin`
  (`SectorBuilder.set_uv_origin`, co klatkę z `game_world`), bo duże współrzędne tracą precyzję na telefonach.
- Modele CC0 (`game/assets/`, źródła w `ASSETS.md`): `SectorBuilder` rysuje ozdoby z `visuals.json` → `decor_models` (MultiMesh na wariant, shader `decor_model.gdshader`: tekstura/kolor wierzchołków, wycinane liście, wiatr). `MonsterView` ładuje animowany model z `monster_models` (AnimationPlayer: spoczynek/chód/bieg wg prędkości, atak przy zamachu, nakładka przy trafieniu); kształty bez modelu zostają bryłami
- **Budynki miast (G3 p. 2, D-400, D-408)**: `visuals.json` → `station_models` (rodzaj stacji → `{model, glow, light{color, energy, night, range, attenuation}, smoke, see_through, far}`); są kuźnia (`armory`), rynek (`market`), huta (`smelter`) i pozostałe stanowiska (`stonemason`, `sawmill`, `workbench`, `bank`, `loom`, `tannery`, `alchemy`, `stable`; D-411) oraz budynki projektów rozwoju miasta pod identyfikatorem projektu (`houses`, `tavern`, `warehouse`, `craft_guild`; D-413, `TownBuilder` przekazuje im `front` działki). Dekoracje świata trzymają się co najmniej 2 m poza kwadratem murów (`WorldMap.city_gap`, D-412).
  `world/sectors/BuildingModel` czyta `.glb` z `assets/models/buildings/`: `of(def)` daje siatkę z materiałem ozdób
  (`SectorBuilder._model_mesh`: kolory wierzchołków, powierzchnia `Glow`), `places(path)` puste węzły pliku: `Anchor_door`,
  `Anchor_sign`, `Anchor_fire`, `Anchor_smoke` i `Solid_<n>` (pudła kolizji: środek + skala = połowa rozmiaru), `turn_to(front)`
  obrót przodu modelu (+Z) do frontu działki. `StationView.setup(..., front)` stawia model kotwicą `door` na punkcie drzwi
  działki, rysuje siatkę `<Nazwa>_Far` od `far` m od kamery (domyślnie 45) i rzuca cień siatką `<Nazwa>_Shadow` (D-402), dodaje kolizje z pudeł, szyld, światło paleniska (`OmniLight3D` bez cieni; `energy` w dzień × `night` po zmroku przez
  `WorldLighting.daylight`) i dym (`CPUParticles3D`). Stacja bez wpisu (albo `buildings greybox`) zostaje szarą bryłą.
  Modele powstają poza grą: `tools/models/gen_buildings.py` z planów `tools/models/buildings/*.json` (opis w `tools/models/README.md`);
  test `test_visual_assets` pilnuje, że każdy model ma kotwice i pudła, a punkt drzwi jest wolny.
- Tekstury gruntu (G2): `assets/terrain/*.png` (generator `tools/textures/gen_ground.py`) → `EnvTextures.ground()`
  (`Texture2DArray`). `SectorBuilder._layers` liczy wagi 8 warstw (`GROUND_LAYERS`) z biomu (`layers`, `layer_mix`),
  drogi, błota i nachylenia; trafiają do siatki jako `CUSTOM0`/`CUSTOM1`. Tekstura mnoży kolor wierzchołka (0,5 = neutralnie).
- Woda per biom (G2): `SectorBuilder._water` buduje siatkę 8×8 z kolorem wierzchołka = waga wyglądu
  (r lód, g bagno, b oaza; z `water_look` biomu). `water.gdshader` miesza wyglądy; maski w `assets/terrain/water_detail.png`.
- Klify (G2): `assets/nature/rocks/*.glb` (`tools/models/gen_rocks.py`): segmenty ściany, kolory w wierzchołkach
  (`vertex_colors`), rąbek darni z alfą 0 barwiony `cap_tint` × tekstura gruntu `cap_layer`. `SectorBuilder.compute` rysuje punkty zablokowane w symulacji (`sample().y ≥ 0,5`) jako pionowy uskok:
  w pasie klifu punkt dołącza do poziomu przechodniego gruntu najbliższego mu wysokością, zbocze góry rośnie od podnóża
  (tylko siatka terenu, nie symulacja; ściana = bariera, ścian na przechodnim stoku nie stawiamy), `_mesh_arrays` dosuwa górną krawędź do spadku,
  a `_cliff_feet` znajduje proste odcinki uskoku w siatce i dzieli je na segmenty (z szerokością); ozdoby z flagą `cliff` stają tam plecami do ściany,
  rozciągnięte w pionie do jej wysokości. Krótkie odcinki biorą wąskie modele (`cliff_small` ostatnich z listy);
  instancje ścian są dzielone na grupy 4×4 na sektor (klucz `rodzaj#wariant@grupa`), żeby działało odrzucanie poza kadrem.
- Drzewa to węzły surowców, nie dekoracje: `ResourceNodeView` bierze model z `visuals.json` → `node_models.tree[biom]` (rodzaj z `decor_models`, siatki przez `SectorBuilder.model_meshes`), pniak (`stumps`) po wyczerpaniu
- **Sektor a chunk**: sektor (320 m, `world.json` → `sector_size`) to jednostka gry: biom, tier, strefa, pole mapy; chunk (160 m, `chunk_size`) to jednostka budowania i ładowania terenu. `WorldMap.chunk_at / chunk_rect / sector_of_chunk`; `SectorBuilder` i `SectorStreamer` pracują na chunkach, `WorldGen` rozmieszcza węzły per sektor i zapisuje je też per chunk (`WorldState.chunk_nodes`), liczby ozdób w `biomes.*.decor` są na chunk, `density` węzłów i obozy na sektor
- **Układ świata (D-360…D-362)**: wszystko w danych. `world.json`: `map` (biom na sektor), `tiers.tier_map` (tier na sektor, cyfra; nadpisuje wzór z odległości), `roads` (pierścień + trzy skróty przez węzeł w środku), `biomes.*.nodes` i `monsters` (ścisła tabela surowców i zwierzyny na biom). `cities.json`: sześć miast, `price_mod` wynika z tego, czego biom miasta nie ma
- **Złoża przy skale (D-363)**: `WorldGen._place_nodes` dzieli węzły sektora na złoża (`nodes.rock_kinds`) i resztę. Złoża: `_place_formations` (duże skały w otwartym terenie → `WorldState.rock_sites`, per chunk: x, z, obrót, model, skala), `_ring_nodes` (złoża wokół formacji), `_cliff_nodes` (komórki siatki ścieżek przy zamkniętej komórce + `WorldMap.rock_within`). Każde złoże i formacja dopisuje łatę do `WorldState.rock_ground` (per chunk: x, z, promień). `SectorBuilder.chunk_extras(world, chunk)` podaje oba zestawy do `compute()`: formacje jako dekoracje `big_rock*` biomu z kolizją, łaty jako warstwa `rock` i kolor `ROCKY_GROUND` na wierzchołkach terenu
- **Skupiska (D-364)**: `biomes.*.node_clumps.<rodzaj>` (`size`, `open`, `path_size`, `path`) + `WorldMap.clump_noise(x, z, size, layer)`; `WorldGen._add_node` odrzuca miejsce poza skupiskiem albo na przejściu. Dziś tylko drzewa w lesie
- **Skupiska surowców (D-367)**: `WorldGen._place_nodes` liczy udział każdego rodzaju w sektorze i stawia skupiska (`nodes.cluster_size`, `cluster_radius`); `_add_node(..., only)` wymusza rodzaj skupiska, `_tier_step` losuje przesunięcie tieru z `nodes.tier_roll`. Łaty miękkiej ziemi: `WorldState.soil_ground` → `chunk_extras` → kolor terenu (`SectorBuilder.SOIL`)
- **Układ ozdób (D-365)**: `SectorBuilder.decor_layout` (z `visuals.json`) – per rodzaj `group`, `spread`, `near` (road/cliff/tree/rock/water), `near_share`, `near_dist`; `_decor_spot` wybiera środek kępy. Kotwice drzew i skał podaje `chunk_extras` (węzły chunka + formacje). Rodzaje z ≥ `DECOR_SPLIT_MIN` sztuk dostają klucze `rodzaj#wariant@grupa` (`DECOR_CELLS`² grup na chunk), jak ściany klifów
- Okno w drzewach: rodzaje z `see_through` w `visuals.json` przerzedzają (dithering w `decor_model.gdshaderinc`) piksele, które zasłaniają gracza; pozycję podaje `CameraRig` przez globalny parametr shadera `player_pos` (`project.godot` → `[shader_globals]`). Przebieg cieni (rzut prostokątny) jest pomijany
- Kolizje dekoracji: `decor_models.<rodzaj>.collide` (promień w m) → jeden `StaticBody3D` „DecorSolids” na sektor
  z walcami oraz prostopadłościanem na każdy segment ściany klifu (kształty bez węzłów, warstwa `WORLD`); zatrzymuje tylko gracza (`move_and_slide`), agenci i potwory
  chodzą po symulacji. Shadery modeli: wspólna treść w `decor_model.gdshaderinc`, warianty `decor_model`
  (miękkie światło), `leaf_model` (liście: bez przyjmowania cieni), `cliff_model` (światło jak teren).
- Shadery: `terrain.gdshader` (kolory wierzchołków × tekstury gruntu + szczegół proceduralny), `water.gdshader` (głębia z
  `hint_depth_texture`, osobny wzór dla renderera Compatibility), `grass.gdshader`, `decor.gdshader` (wiatr).
  `SectorBuilder` używa ich dla terenu, wody i dekoracji.

## Efekty walki (M7c)

- `SkillDef.fx` (z `combat.json`): opis efektu umiejętności; `GameData` sprawdza typy.
- `CombatSystem` emituje zdarzenie `hit` (skill, cele, punkt, kierunek) oraz `skill` w
  `telegraph` i `from` w `dash`.
- `world/combat/SkillFx`: słucha zdarzeń walki i rysuje cięcia, pociski, wybuchy, promienie,
  aury, smugi doskoków, iskry trafień, leczenie i śmierć (siatki + `CPUParticles3D`, sprzątane
  po zakończeniu). `StatusMarker`: znaczniki stanów nad jednostką (ogłuszenie, spowolnienie,
  krwawienie, podpalenie, leczenie w czasie, tarcza, wzmocnienie).
- Jakość: `GameSettings.fx_quality` (`high` / `low`), komenda deweloperska `fx`.

## Gospodarka

- Rynek per miasto: księga zleceń (bid/ask), dopasowywanie przy składaniu zlecenia, prowizje, podatki.
  Zaimplementowane w M4 (`game/sim/market/`):
  - `OrderBook`: czyste dopasowywanie (priorytet ceny, potem czasu; transakcja po cenie zlecenia
    czekającego w księdze), anulowanie, wygasanie, wycena „od ręki” (`quote`).
  - `CityMarket`: rynek jednego miasta; depozyt (towar/srebro zablokowane przy wystawieniu),
    opłata za zlecenie, podatek od sprzedaży, „Odbiór” (towary czekające na gracza), historia cen
    (`PriceHistory`, koszyki czasowe), sygnały dla UI.
  - `FakeTraders`: tymczasowa płynność; ceny referencyjne wokół ceny bazowej miasta
    (`items.json` `value` × `cities.json` `price_mod`), reagują na handel gracza. W M5 zastąpią ich agenci
    (właściciel zlecenia to dowolny `StringName`).
  - Srebro gracza: `Wallet` (`game/sim/economy/`). Parametry: `rules.json` → `market`.
- Wszystkie przepływy pieniędzy i towarów przez jedną warstwę transakcji (audyt w trybie dev,
  wykrywanie „drukowania” pieniędzy/przedmiotów).
- Źródła i ujścia (faucets/sinks) mierzone i widoczne w panelu dev, bo balans gospodarki to podstawa.

## Świat i sektory

- Świat = siatka sektorów (rozmiar do ustalenia, np. 256×256 m). Każdy sektor to osobna scena/zasób
  danych (teren, węzły, obiekty), ładowana w tle (`ResourceLoader.load_threaded_request`).
- Ładowane: sektor gracza + sąsiedzi; zwalnianie z histerezą.
- Stan sektora (wyczerpane węzły, właściciel, budowle) żyje w symulacji, nie w scenie.

## Zapis

- Format: wersjonowany (np. JSON skompresowany lub binarny `FileAccess` + `var_to_bytes`), z migracjami.
- Jeden plik świata (ekonomia, miasta, agenci, sektory) + pliki postaci gracza w tym świecie.
- Opcja świata „nadrabianie czasu” (D-014): przy wczytaniu symulacja ABSTRACT przewija czas od ostatniego zapisu (z limitem).
- Autozapis okresowy i przy wyjściu do tła (Android `NOTIFICATION_APPLICATION_PAUSED`).

## UI i wejście

- Wejście przez **akcje** (`InputMap`) i warstwę abstrakcji: joystick dotykowy i klawiatura/mysz
  generują te same komendy.
- Dwa układy HUD (pion/poziom) przełączane przy zmianie rozmiaru okna; wspólne komponenty.
- Bezpieczne obszary (notch) na telefonach.

## Kamera

- `CameraRig` z trybami: `TopDown` (domyślny), `Boat`, `Ship`, `Flying`, `Interior`;
  płynne przejścia, ustawienia użytkownika (kąt, zoom).

## Auto-aktualizacja (Android)

1. Gra pobiera `latest.json` (wersja, numer buildu, URL APK, sha256, changelog).
2. Jeśli nowsza, pobiera APK (`HTTPRequest`, z postępem), weryfikuje sha256.
3. Uruchamia instalator systemowy przez plugin Androida (FileProvider + intent
   `ACTION_VIEW`/`PackageInstaller`), wymaga `REQUEST_INSTALL_PACKAGES` i zgody użytkownika
   na „instalację z nieznanych źródeł”.
4. APK musi być zawsze podpisany **tym samym kluczem** (keystore trzymany w sekretach CI, nigdy w repo).
- Hosting APK: **GitHub Releases tego repo** (repo publiczne, D-012); `latest.json` jako asset najnowszego wydania.
- Na PC: na start komunikat „jest nowa wersja” + link; automatyczna podmiana później.

## CI/CD (GitHub Actions)

- Każdy push: testy headless (`godot --headless`), lint (gdtoolkit / `gdformat --check`).
- Push do `main`: buildy debug APK + Windows + Linux jako artefakty.
- Tag `vX.Y.Z`: podpisany release APK + `latest.json` → publikacja.

## Tryb deweloperski

- Włączany flagą builda (`debug` / feature tag `dev`) lub ukrytym gestem w buildach testowych.
- Konsola komend z rejestrem (`DevCommands.register("tp", ...)`), nakładki debug, inspektory.
- W buildzie dla „graczy” kod dev wyłączony.
