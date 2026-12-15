# Modele generowane skryptem (Blender)

Modele obiektów nieożywionych powstają z kodu: skrypt Blendera jest źródłem, `.glb` w
`game/assets/models/` to wynik (commitowany). Zobacz D-165–D-167 w `docs/DECISIONS.md`.

```
blender -b -P tools/models/gen_ore_node.py -- game/assets/models/ore_node.glb
# z arkuszem podglądu (Cycles CPU, ~20 s):
blender -b -P tools/models/gen_ore_node.py -- game/assets/models/ore_node.glb --render /tmp/ore_sheet.png
```

Podgląd dowolnego modelu (przód, bok, kamera gry; trójkąty i wymiary):
`blender -b -P tools/models/preview_glb.py -- <model.glb> <out.png> [filtr nazwy]`.
Cała procedura „model z referencji”: `.claude/skills/model-z-referencji/SKILL.md`.

Po zmianie `.glb` uruchom `godot --headless --path game --import`.

| Plik | Części | Trójkąty |
|---|---|---|
| `ore_node.glb` | `{Small,Medium,Large}_{Base,OreA,OreB,Chips}` | ~480 / ~670 / ~840 |
| `held_items.glb` (`gen_held_items.py`, referencja: ikonki `game/assets/icons/items/<typ>_t*.png`, podgląd `concept-art/models/narzedzia_siekiera_kilof.jpg`, `narzedzia_sierp.jpg`, `bronie_miecz_sztylet.jpg`, `lewa_reka_tarcza_pochodnia_ksiega.jpg`, `pochodnie_bez_ognia_efekt.jpg`, `bronie_dwureczne.jpg`, `luki_kusze.jpg`, `kostury.jpg`, `narzedzia_noz_do_skorowania.jpg`) | `axe`, `pickaxe`, `sickle`, `sword`, `dagger`, `skinning_knife`, `shield`, `torch`, `book`, `battleaxe`, `hammer`, `spear`, `bow`, `crossbow`, `fire_staff`, `frost_staff`, `holy_staff`, `nature_staff` × `_t1-6` w przestrzeni kości `Tool` (skala postaci 1,0; `--render arkusz.png [--only sword,dagger]`) | ~200–790 |
| `fences.glb` (`gen_fences.py`, referencja `concept-art/referencje/ref_plot.jpg`) | `Fence_{Straight,Crooked,Broken,Corner,Post}`, do ciągów co 2 m: `Fence_Run{,_Crooked,_Broken}` (jeden słupek na początku) | ~320 / ~320 / ~500 / ~250 / ~70; ciągi ~250 / ~250 / ~430 |
| `signposts.glb` (`gen_signposts.py`, referencja `concept-art/referencje/ref_drogowskaz.jpg`, podgląd `concept-art/models/drogowskazy_arkusz.png`) | `Sign_Single`, `Sign_Single_Tilted`, `Sign_Cross`, `Sign_Lantern` (szkło: materiał `Glow`) | ~290 / ~290 / ~350 / ~470 |
| `camp.glb` (`gen_camp.py`, referencja `concept-art/referencje/ref_oboz.jpg`, podgląd `concept-art/models/oboz_arkusz.jpg`) | `Camp_Tent`, `Camp_Fire` (płomień: `Glow`), `Camp_Crate`, `Camp_Barrel`, `Camp_Bench`, `Camp_Rack` | ~260 / ~430 / ~310 / ~210 / ~100 / ~390 |
| `palisade.glb` (`gen_camp.py`, referencja `ref_palisada.jpg`) | `Pal_Wall_1`, `Pal_Wall_2`, `Pal_Short`, `Pal_Tower`, `Pal_Banner` | ~630 / ~630 / ~280 / ~1050 / ~250 |
| `den.glb` (`gen_camp.py`, referencja `ref_legowisko.jpg`) | `Den_Cave`, `Den_Bones`, `Den_Nest` | ~380 / ~940 / ~390 |
| `ruins.glb`, `ruins_sand.glb` (`gen_ruins.py`, referencja `concept-art/referencje/ref_ruiny.jpg`, podgląd `concept-art/models/ruiny_arkusz.jpg`) | `Ruin_Arch`, `Ruin_Wall`, `Ruin_Pillar`, `Ruin_Pillar_Fallen`, `Ruin_Corner`, `Ruin_Rubble` | ~970 / ~800 / ~300 / ~270 / ~1060 / ~220 |
| `wagons.glb` (`gen_wagons.py`, referencja `concept-art/referencje/ref_woz.jpg`, podgląd `concept-art/models/wozy_arkusz.jpg`) | `Wagon_Covered`, `Wagon_Hay`, `Wagon_Broken`, `Wagon_Spare`, `Wagon_Cargo` | ~1610 / ~750 / ~530 / ~190 / ~730 |
| `game/assets/nature/rocks/*.glb` (`gen_rocks.py`, referencja `concept-art/referencje/ref_klif_wyzyny_*.jpg`, podgląd `concept-art/models/cliff_rocks_sheet.png`) | `Cliff_Wall_1-3`, `Canyon_Wall_1-3`, `Snow_Wall_1-3` (segment ściany 4,2 × 3 m) | 210–340 |
| `game/assets/nature/trees/Oak_1-3.glb`, `Oak_Stump_1-3.glb` (pniak po ścięciu, ~110) (`gen_trees.py`, referencja `concept-art/referencje/ref_drzewo_dab.jpg`, podgląd `concept-art/models/dab_arkusz.png`) | pień z korzeniami, konary, 7 kęp oblepionych płaskimi liśćmi | ~2550 |
| `game/assets/nature/trees/Birch_1-3.glb`, `Birch_Stump_1-3.glb` (`gen_node_trees.py`, drewno T1, referencja `concept-art/referencje/ref_drzewo_t1_brzoza.jpg`, podgląd `concept-art/models/brzoza_arkusz.png`) | biały pień z czarnymi kreskami, ciemna nasada z korzeniami, gałęzie, 5–6 okrągłych kęp; pniak ze ściętym czołem | ~1900 / ~250 |
| `game/assets/nature/trees/Palm_1-3.glb`, `Palm_Stump_1-3.glb` (`gen_biome_trees.py`, drewno T1 na pustyni, referencja `concept-art/referencje/ref_drzewo_palma.jpg`, podgląd `concept-art/models/drzewa_biomow.jpg`) | łuskowaty pień wygięty w bok, szara bulwa z korzeniami, 13 łukowatych liści pierzastych (2 suche), 4 młode w środku, 2 kiście daktyli | ~2300 / ~290 |
| `game/assets/nature/trees/Willow_1-3.glb`, `Willow_Stump_1-3.glb` (`gen_biome_trees.py`, drewno T1 na bagnach, `ref_drzewo_wierzba.jpg`) | sękaty pień na łukowatych korzeniach, 4 krzywe konary, kopuła z 5 poduch, zasłony z zygzakowatych pasm do ziemi, kępki mchu | ~3500 / ~440 |
| `game/assets/nature/trees/WindPine_1-3.glb`, `WindPine_Stump_1-3.glb` (`gen_biome_trees.py`, drewno T1 na wyżynach, `ref_drzewo_sosna_wichrowa.jpg`) | srebrzysty skręcony pień pochylony z wiatrem, korzenie oplatające płaską skałę, długie konary z płaskimi talerzami igliwia, suche kikuty | ~1200 / ~270 |
| `game/assets/nature/trees/Spruce_1-3.glb`, `Spruce_Stump_1-3.glb` (`gen_biome_trees.py`, drewno T1 w śniegu, `ref_drzewo_swierk.jpg`) | prosty rudy pień, okółki krótkich gałęzi, dół suchy i goły, wyżej rzadkie kępy igliwia ze śniegiem, sople, złamany drugi wierzchołek | ~2600 / ~255 |
| `game/assets/nature/trees/Pine_1-3.glb`, `Pine_Stump_1-3.glb` (`gen_node_trees.py`, drewno T2, referencja `concept-art/referencje/ref_drzewo_t2_sosna.jpg`, podgląd `concept-art/models/sosna_arkusz.png`) | pień z korzeniami i sękami, 7 pięter-„sukienek” z ząbkami (`skirt`), czubek, szyszki; pniak | ~950 / ~250 |
| `game/assets/nature/trees/Yew_1-3.glb`, `Yew_Stump_1-3.glb` (`gen_node_trees.py`, drewno T4, referencja `concept-art/referencje/ref_drzewo_t4_cis.jpg`, podgląd `concept-art/models/cis_arkusz.png`) | pień z 3 skręconych pni, konary, 10 płaskich kęp, owoce; pniak | ~3100 / ~360 |
| `game/assets/nature/trees/Ironwood_1-3.glb`, `Ironwood_Stump_1-3.glb` (`gen_node_trees.py`, drewno T5, referencja `concept-art/referencje/ref_drzewo_t5_zelazodrzew.jpg`, podgląd `concept-art/models/zelazodrzew_arkusz.png`) | pień z płyt i rdzawych pęknięć, korzenie-kliny, konary w V, 7 kęp-kropli z liśćmi; pniak | ~1750 / ~170 |
| `game/assets/nature/trees/SilverAsh_1-3.glb`, `SilverAsh_Stump_1-3.glb` (`gen_node_trees.py`, drewno T6, referencja `concept-art/referencje/ref_drzewo_t6_srebrny_jesion.jpg`, podgląd `concept-art/models/srebrny_jesion_arkusz.png`) | srebrny pień z rozwidleniem, piętrowa korona z kęp z liśćmi, złote nasiona; pniak | ~3300 / ~200 |
| `game/assets/nature/ores/Copper_1-3.glb`, `Copper_Half_1-3.glb`, `Copper_Empty_1-3.glb` (`gen_node_ores.py`, ruda T1, referencja `concept-art/referencje/ref_ruda_t1_miedz.jpg`, podgląd `concept-art/models/miedz_arkusz.png`) | kopiec kamieni na miedzianym rdzeniu, pęknięcia Y, samorodki; wpół wykopana; krater | ~1000–1150 / ~800–900 / ~1000–1150 |
| `game/assets/nature/ores/Iron_1-3.glb`, `Iron_Half_1-3.glb`, `Iron_Empty_1-3.glb` (`gen_node_ores.py`, ruda T2, referencja `concept-art/referencje/ref_ruda_t2_zelazo.jpg`, podgląd `concept-art/models/zelazo_arkusz.png`) | stożek kanciastych słupów, rdzawe pęknięcia, stalowe kostki; wpół wykopana; krater | ~1100–1300 / ~950–1100 / ~900–1000 |
| `game/assets/nature/ores/Cobalt_1-3.glb`, `Cobalt_Half_1-3.glb`, `Cobalt_Empty_1-3.glb` (`gen_node_ores.py`, ruda T3, referencja `concept-art/referencje/ref_ruda_t3_kobalt.jpg`, podgląd `concept-art/models/kobalt_arkusz.png`) | stos warstw skały z różowym nalotem, wachlarz niebieskich kryształów; wpół wykopana; krater | ~900 / ~730 / ~800 |
| `game/assets/nature/ores/Silverite_1-3.glb`, `Silverite_Half_1-3.glb`, `Silverite_Empty_1-3.glb` (`gen_node_ores.py`, ruda T4, referencja `concept-art/referencje/ref_ruda_t4_srebrzyt.jpg`, podgląd `concept-art/models/srebrzyt_arkusz.png`) | pęknięty okrągły głaz z płytek z jasnymi żyłami, graniaste kryształy w szczelinach; wpół wykopana; krater | ~1100–1400 / ~900 / ~1050 |
| `game/assets/nature/ores/StarIron_1-3.glb`, `StarIron_Half_1-3.glb`, `StarIron_Empty_1-3.glb` (`gen_node_ores.py`, ruda T5, referencja `concept-art/referencje/ref_ruda_t5_gwiezdne_zelazo.jpg`, podgląd `concept-art/models/gwiezdne_zelazo_arkusz.png`) | pochylony meteoryt z kraterami, fioletowe żyły i kępy kryształów, pierścień kamieni; wpół wykopana; krater | ~2500–2700 / ~2000–2200 / ~1100–1300 |
| `game/assets/nature/ores/Mythril_1-3.glb`, `Mythril_Half_1-3.glb`, `Mythril_Empty_1-3.glb` (`gen_node_ores.py`, ruda T6, referencja `concept-art/referencje/ref_ruda_t6_mythril.jpg`, podgląd `concept-art/models/mythril_arkusz.png`; metal ma materiał „Glow”, który w grze świeci) | korona kamiennych kłów wokół niebieskiego klejnotu; wpół wykopana; krater | ~1900–2050 / ~1700–1850 / ~1100 |
| `game/assets/nature/plants/Flax_1-3.glb`, `Flax_Half_1-3.glb`, `Flax_Empty_1-3.glb` (`gen_node_plants.py`, włókno T1, referencja `concept-art/referencje/ref_wlokno_t1_len.jpg`, podgląd `concept-art/models/len_arkusz.png`) | kępa lnu z niebieskimi kwiatami i złotymi torebkami; w połowie ścięta; ściernisko | ~1600–1700 / ~900–960 / ~310 |
| `game/assets/nature/plants/Hemp_1-3.glb`, `Hemp_Half_1-3.glb`, `Hemp_Empty_1-3.glb` (`gen_node_plants.py`, włókno T2, referencja `concept-art/referencje/ref_wlokno_t2_konopie.jpg`, podgląd `concept-art/models/konopie_arkusz.png`) | wysoka kępa konopi z palczastymi liśćmi i kłosami nasion; w połowie ścięta; ściernisko | ~1100–1300 / ~520–830 / ~170 |
| `game/assets/nature/plants/Cotton_1-3.glb`, `Cotton_Half_1-3.glb`, `Cotton_Empty_1-3.glb` (`gen_node_plants.py`, włókno T3, referencja `concept-art/referencje/ref_wlokno_t3_bawelna.jpg`, podgląd `concept-art/models/bawelna_arkusz.png`) | krzak bawełny z białymi kulami puchu w łupinach; w połowie zebrany; pień z kikutami | ~1600–1900 / ~1000–1200 / ~300 |
| `game/assets/nature/plants/Nettle_1-3.glb`, `Nettle_Half_1-3.glb`, `Nettle_Empty_1-3.glb` (`gen_node_plants.py`, włókno T4, referencja `concept-art/referencje/ref_wlokno_t4_srebrna_pokrzywa.jpg`, podgląd `concept-art/models/srebrna_pokrzywa_arkusz.png`) | kępa fioletowych łodyg ze srebrnymi ząbkowanymi liśćmi i kitkami; w połowie ścięta; wianuszek pieńków | ~1500–1770 / ~820–1200 / ~330 |
| `game/assets/nature/plants/Nightsilk_1-3.glb`, `Nightsilk_Half_1-3.glb`, `Nightsilk_Empty_1-3.glb` (`gen_node_plants.py`, włókno T5, referencja `concept-art/referencje/ref_wlokno_t5_nocny_jedwab.jpg`, podgląd `concept-art/models/nocny_jedwab_arkusz.png`) | płaczący granatowy krzew z wiszącymi pasmami jedwabiu; w połowie zebrany; pień z kikutami | ~1080–1190 / ~780–990 / ~340–410 |
| `game/assets/nature/plants/Starflax_1-3.glb`, `Starflax_Half_1-3.glb`, `Starflax_Empty_1-3.glb` (`gen_node_plants.py`, włókno T6, referencja `concept-art/referencje/ref_wlokno_t6_gwiezdny_len.jpg`, podgląd `concept-art/models/gwiezdny_len_arkusz.png`) | złoty snop z gwiaździstymi kwiatami o świecących sercach (materiał „Glow”); w połowie ścięty; wianuszek pieńków | ~830–960 / ~550–580 / ~250 |
| `game/assets/nature/plants/Chamomile_1-3.glb`, `Chamomile_Half_1-3.glb`, `Chamomile_Empty_1-3.glb` (`gen_node_plants.py`, zioło T1, referencja `concept-art/referencje/ref_ziolo_t1_rumianek.jpg`, podgląd `concept-art/models/rumianek_arkusz.png`) | niska poduszka pierzastych liści z białymi koszyczkami; w połowie ścięta; pieńki i leżące kwiaty | ~1045–1140 / ~640–680 / ~320 |
| `game/assets/nature/plants/Sage_1-3.glb`, `Sage_Half_1-3.glb`, `Sage_Empty_1-3.glb` (`gen_node_plants.py`, zioło T2, referencja `concept-art/referencje/ref_ziolo_t2_szalwia.jpg`, podgląd `concept-art/models/szalwia_arkusz.png`) | rozeta szarozielonych liści z fioletowymi kłosami; w połowie ścięta; pieńki i leżący kłos | ~680–810 / ~420–490 / ~200 |
| `game/assets/nature/plants/Wort_1-3.glb`, `Wort_Half_1-3.glb`, `Wort_Empty_1-3.glb` (`gen_node_plants.py`, zioło T3, referencja `concept-art/referencje/ref_ziolo_t3_dziurawiec.jpg`, podgląd `concept-art/models/dziurawiec_arkusz.png`) | kielich rudych łodyg ze złotą czapą kwiatów; w połowie ścięty; rude pieńki i opadły kwiat | ~1200 / ~700 / ~170 |
| `game/assets/nature/plants/Arnica_1-3.glb`, `Arnica_Half_1-3.glb`, `Arnica_Empty_1-3.glb` (`gen_node_plants.py`, zioło T4, referencja `concept-art/referencje/ref_ziolo_t4_arnika.jpg`, podgląd `concept-art/models/arnika_arkusz.png`) | rozeta z wysokimi łodygami i dużymi pomarańczowymi kwiatami; w połowie ścięta; pieńki w rozecie i leżący kwiat | ~630–680 / ~360–450 / ~250 |
| `game/assets/animals/hare.glb` (`gen_animals.py`, zając T1, referencja `concept-art/referencje/ref_zwierze_t1_zajac_a.jpg` i `_b.jpg`, podgląd `concept-art/models/zajac_arkusz.png`, `zajac_w_grze.jpg`; `--only hare --render arkusz.png` daje pięć widoków jak na referencji; `--compare katalog` liczy pokrycie konturów z referencją i rysuje różnice, a z plikiem `katalog/hare_old.glb` porównuje też ze starszym modelem; `--plain` buduje samo pierwsze przybliżenie; pomiary referencji w `animal_ref.py`, D-307) | tułów, szyja, głowa, uszy, nogi z trzech części, ogon jako osobne zamknięte bryły oznaczone nazwą kości, dopasowane do konturów z arkusza; kolory wierzchołków liniowe, rzutowane z referencji | ~2900 |
| `game/assets/animals/deer.glb` (`gen_animals.py`, jeleń T2, referencja `concept-art/referencje/ref_zwierze_t2_jelen_a.jpg` i `_b.jpg`, podgląd `concept-art/models/jelen_arkusz.png`, `jelen_w_grze.jpg`, `jelen_porownanie.jpg`; `--only deer`) | Byk jelenia: tułów–szyja–głowa i nogi jako ciągłe skóry jak u zająca, poroże z rur (tyka + 5 odnóg), kolory strefami z progami ustawionymi pod fasetowane światło arkusza | ~2650 |
| `game/assets/animals/horse.glb` (`gen_animals.py --only horse` + `horse_tack.py`, koń – wierzchowiec, referencje `concept-art/referencje/ref_wierzchowiec_kon_a/b/c.jpg`, arkusz `concept-art/models/kon_rzad_t1_t6.jpg` (`--tack`), zrzuty `kon_t1_w_grze.jpg`, `kon_t6_w_grze.jpg`; D-374) | Koń z arkusza A jak zwierzęta T1–T6; kopyto ma dwa pierścienie (z jednym noga kończyła się 5 cm nad ziemią i nie było kości stopy). 6 maści to ta sama siatka przemalowana paletą (`HORSE_COATS`), rząd T1–T6 osobnymi siatkami na tym samym szkielecie: skorupy z powierzchni konia + siodło, juki, strzemiona, wodze | ~2560 + rząd 580–2560 |
| `game/assets/animals/ox.glb` (`gen_animals.py --only ox` + `ox_tack.py`, wół juczny – wierzchowiec, referencje `concept-art/referencje/ref_wierzchowiec_wol_a/b/c.jpg`, arkusz `concept-art/models/wol_rzad_t1_t6.jpg` (`--tack`), zrzuty `wol_t1_w_grze.jpg`, `wol_t6_w_grze.jpg`; D-378) | Wół z arkusza A; 6 maści (`OX_COATS`), rząd T1–T6 na tym samym szkielecie: siodło juczne z kozłami, worki, skrzynki, skrzynie, kropierz; paski jako taśmy w przekroju ciała (`_strap`). Klipy z konia | ~2000 + rząd 1000–2100 |
| `game/assets/animals/boar.glb`, `wolf.glb`, `bear.glb`, `wisent.glb` (`gen_animals.py`, referencje `ref_zwierze_t3..t6_*_a.jpg`; D-311, D-312; arkusze `concept-art/models/zwierzeta_paczka.jpg`, `zwierzeta_glowy.jpg`, w grze `zwierzeta_w_grze.jpg`) | Tabele dla `quadruped`: dzik z grzywą i szablami, wilk z trójkątnymi uszami, kryzą i kitą, niedźwiedź z pazurami, żubr z rogami i brodą | ~2200 / 2000 / 2000 / 2450 |
| gracz, próba – **zastąpiony przez bohatera** (D-398) (D-331–D-333, D-335, D-336, D-338, D-339, D-342, D-344, D-346, D-348, D-353, D-355, D-366, D-377: 18 klipów (z `crossbow`, `*_pole`, `ride` i `ride_run`), `--check` sprawdza ruch i obrót narzędzi; był w grze jako `game/assets/characters/player.glb`: `--only player --game game/assets/characters`, bez `--plain`) (`gen_humanoids.py -- <katalog> --only player [--render arkusz.png] [--compare katalog] [--posed katalog: zbroja w pozie z arkusza, różnice w cm] [--game katalog --anims arkusz.png --movie katalog]`, referencje `concept-art/referencje/ref_humanoid_gracz_b.jpg` ciało, `_c.jpg` zbliżenia, `_a_skora/_plyty/_szata.jpg` zbroje, `_d_*.jpg` części osobno; podgląd `concept-art/models/gracz_proba.jpg`) | Ten sam generator co goblin, tabela `player_spec`: ciało z arkusza B, twarz z liczb, włosy, `undercloth` i 3 komplety po 4 części jako osobne węzły (`Head_plate`, `Chest_robe`, ...); skóra pod ubraniem to węzeł `Skin` do schowania | ciało 3550, komplety 4350–4770 |
| bohater – **w grze** jako `game/assets/characters/player.glb` (gracz, symulowani gracze, bandyci: `gen_human.py -- game/assets/characters/player.glb --game`) (D-382, D-385, D-386, D-387, D-393, D-396, D-397, D-398, D-399, D-401) (`gen_human.py -- <out.glb> [--game: szkielet i 18 klipów gracza] [--check: kontrola klipów] [--show plate|leather|robe: komplet na arkuszu, w porównaniu i w kontroli] [--tier 1..6: tier tego kompletu, domyślnie 4] [--paint game/data/armor_tiers.json: palety tierów dla shadera zbroi] [--bare: bez zbroi] [--render arkusz.png] [--compare porownanie.png: obrys nałożony na arkusz, pokrycie i różnice w mm] [--blend scena.blend]`; moduły: `human_ref.py` pomiary arkusza, `human_mesh.py` bryła, cięcie na części gry, wagi i powrót do pozy T, `human_plates.py` kładzenie blach (`Smith`), `human_set_plate.py` komplet płytowy, `human_set_leather.py` skórzany, `human_set_robe.py` szata maga (poły i kapelusz to miękki materiał: `SOFT` w zestawie, `firm` zostawia je poza ziemią i kontrolą przecięć); sonda `human_probe.py [--set plate|leather|robe] [--tier N]` na scenie z `--blend`, bez przebudowy modelu: `check` klipy, `poke` gdzie ciało, ubranie albo rękawica wychodzi przez blachę w pozie, `layers` która blacha leży na której i gdzie kolejność się odwraca w klipach, `shot` zbliżenia pozy (także wycelowane w kość); podgląd w grze: `tools/probe/hero_swap.sh on <glb>` + `tools/probe/shot.sh`, potem `off`; referencje `concept-art/referencje/ref_czlowiek_cialo_a/b.jpg`, `ref_czlowiek_plyty_a/b.jpg`, `ref_czlowiek_skora_a/b.jpg`, `ref_czlowiek_szata_a/b.jpg`; porównanie `concept-art/models/czlowiek_bohater_arkusz.jpg`, `czlowiek_bohater_w_grze.jpg`, `czlowiek_bohater_skora_arkusz.jpg`, `czlowiek_bohater_skora_w_grze.jpg`, `czlowiek_bohater_szata_arkusz.jpg`, `czlowiek_bohater_szata_w_grze.jpg`, drabinki tierów `czlowiek_bohater_szata_tiery.jpg`, `czlowiek_bohater_plyty_tiery.jpg`, `czlowiek_bohater_skora_tiery.jpg`) | Ciało w proporcjach heroicznych budowane w pozie z arkusza (obrys nakłada się wprost na rysunek), poza spoczynkowa T z odwrotnego skinowania. Części jak w `player.glb`: `Body`, `Undercloth` (koszula z długim rękawem i spodnie), `Hair`, `<Slot>_<zestaw>_t<N>` (kształt od tieru N do następnego kształtu slotu) i `_x<N>` (dodatek tylko w tierze N), np. `Chest_robe_t1`, `Chest_robe_x6` (D-399). Każda ściana zbroi ma w UV.x numer wyglądu (`human_plates.LOOKS`), shader gry mnoży kolor przez paletę tieru z `armor_tiers.json`. Blacha = siatka promieni; każdy punkt leży na `max(kształt, powierzchnia pod spodem + odstęp)`. Sztywne płyty omijają skórę także w postoju, chodzie i biegu (`WORN`), tabard, folgi i nakolanniki biorą wagi od najbliższej skóry. Blachy dłoni i stopy kładą się na rękawicy i bucie (drzewa `gloved`, `booted`), nie na skórze. Wagi skóry z automatu poprawione regułami (biodra z miednicą, tułów bez udziału ramion): bez tego udo wychodziło przez folgi, a plecy przez naplecznik. Kolory wypalone pod krzywą tonalną gry, podgląd w „Raw”. Sama bryła buduje się ok. 10 s (z arkuszem i porównaniem ok. 1 min), z `--game --check` i arkuszami klipów kilka minut | 14 930 z trzema kompletami (ciało 1209, ubranie 1718, włosy 286; płyty: hełm 360, tors 1630, ręce 980, nogi 842; skóra: kaptur 480, tors 1554, ręce 840, nogi 876; szata T4: kapelusz 456, tors 2444, ręce 616, nogi 660; kształty niższych tierów szaty: czapka 240, kapelusik 384, tunika ok. 1870, płaszcz z kapturem 2504, trzewiki 220; dodatki T5 64, T6 ok. 364); kształty T1–T2 płyt: hełm 252, przeszywanica 1306, rękawice 520, buty 500, napierśnik z przeszywanicą 1458, karwasze 488, nagolenniki 842, grzebień T6 28; skóry: kamizelka 656, owijki 160, trzewiki 220, kaftan 1034, karwasze 400, buty 500, zapinki T5–T6 po 64; plik 28 328, w jednym komplecie i tierze rysuje się ok. 4800–7400 |
| goblin – w grze od D-321 (`--game game/assets/animals` zapisuje kopię ze szkieletem i klipami z `humanoid_rig.py` / `humanoid_clips.py`, `--anims arkusz.png` rysuje klatki klipów; D-322) (`gen_humanoids.py -- <katalog> [--only goblin] [--render arkusz.png] [--heads glowy.png] [--compare katalog] [--plain]`, referencje `concept-art/referencje/ref_humanoid_goblin_a.jpg` ubrany, `_b.jpg` ciało, `_c.jpg` zbliżenia; podgląd `concept-art/models/goblin_proba.jpg`; D-313, D-315, D-316, D-317, D-318, D-319, D-320; od D-320 po 3 warianty na slot + 3 bronie jako osobne węzły, tabela `slots`, podgląd `concept-art/models/goblin_ubior.jpg`) | Humanoid z tabeli (`goblin_spec`) w T-pozie: ciało z arkusza B, twarz jako jedna siatka z arkusza C (oceniana fragmentami: `--compare` zapisuje `goblin_face_diff.png`; pancerz tak samo: `goblin_gear_diff.png`), kolory próbkowane z arkuszy, dłoń-rękawiczka z kciukiem. Pancerz to nazwane części nałożone na pierścienie ciała; `goblin.glb` ma je jako osobne węzły (Body, Loincloth, Jerkin, Belt, Skirt, Cap, Pauldrons, Bracers, Wraps) | ciało ~3060, ubrany ~4440 po przycięciu `trim` (D-326) |
| `game/assets/nature/plants/Yarrow_1-3.glb`, `Yarrow_Half_1-3.glb`, `Yarrow_Empty_1-3.glb` (`gen_node_plants.py`, zioło T5, referencja `concept-art/referencje/ref_ziolo_t5_krwawnik_ksiezycowy.jpg`, podgląd `concept-art/models/krwawnik_ksiezycowy_arkusz.png`) | ciemne pierzaste liście i blade tarcze kwiatów o świecących środkach (materiał „Glow”); w połowie ścięty; pieńki i leżąca tarcza | ~710 / ~460 / ~260 |
| `game/assets/nature/plants/DragonFlower_1-3.glb`, `DragonFlower_Half_1-3.glb`, `DragonFlower_Empty_1-3.glb` (`gen_node_plants.py`, zioło T6, referencja `concept-art/referencje/ref_ziolo_t6_smoczy_kwiat.jpg`, podgląd `concept-art/models/smoczy_kwiat_arkusz.png`) | wielki płomienisty kwiat na łuskowatej łodydze ze świecącym sercem (materiał „Glow”); w połowie ścięty; niski pieniek z kołnierzem liści | ~880 / ~600 / ~235 |
| `game/assets/nature/stones/Limestone_1-3.glb`, `Limestone_Half_1-3.glb`, `Limestone_Empty_1-3.glb` (`gen_node_stones.py`, kamień T1, referencja `concept-art/referencje/ref_kamien_t1_wapien.jpg`, podgląd `concept-art/models/wapien_arkusz.png`) | schodkowy stos kremowych płyt z amonitami; trzy dolne warstwy; spękana płyta z gruzem | ~700 / ~500–570 / ~450 |
| `game/assets/nature/stones/Sandstone_1-3.glb`, `Sandstone_Half_1-3.glb`, `Sandstone_Empty_1-3.glb` (`gen_node_stones.py`, kamień T2, referencja `concept-art/referencje/ref_kamien_t2_piaskowiec.jpg`, podgląd `concept-art/models/piaskowiec_arkusz.png`) | grzybowata skałka z pasiastych warstw i stosik obok; trzy dolne warstwy; jedna warstwa z blokami | ~910 / ~590 / ~320 |
| `game/assets/nature/stones/Granite_1-3.glb`, `Granite_Half_1-3.glb`, `Granite_Empty_1-3.glb` (`gen_node_stones.py`, kamień T3, referencja `concept-art/referencje/ref_kamien_t3_granit.jpg`, podgląd `concept-art/models/granit_arkusz.png`) | kostka 2×2×2 z bloków o ściętych krawędziach, plamki, odłamki wokół; dolna czwórka i jeden blok; cztery pieńki | ~1560–1650 / ~1380–1450 / ~1310–1440 |
| `game/assets/nature/stones/Basalt_1-3.glb`, `Basalt_Half_1-3.glb`, `Basalt_Empty_1-3.glb` (`gen_node_stones.py`, kamień T4, referencja `concept-art/referencje/ref_kamien_t4_bazalt.jpg`, podgląd `concept-art/models/bazalt_arkusz.png`) | wiązka sześciokątnych słupów; nisko przycięte; sześciokątny bruk | ~1150–1350 / ~810–880 / ~1080–1200 |
| `game/assets/nature/stones/Marble_1-3.glb`, `Marble_Half_1-3.glb`, `Marble_Empty_1-3.glb` (`gen_node_stones.py`, kamień T5, referencja `concept-art/referencje/ref_kamien_t5_marmur.jpg`, podgląd `concept-art/models/marmur_arkusz.png`) | pochylone białe bloki z szarymi i złotymi żyłkami na szarym cokole; niskie przycięte bloki; biała posadzka | ~1630 / ~1400 / ~1040 |
| `game/assets/nature/stones/Obsidian_1-3.glb`, `Obsidian_Half_1-3.glb`, `Obsidian_Empty_1-3.glb` (`gen_node_stones.py`, kamień T6, referencja `concept-art/referencje/ref_kamien_t6_obsydian.jpg`, podgląd `concept-art/models/obsydian_arkusz.png`) | wachlarz czarnych kryształów na cokole z żarzącymi się pęknięciami (materiał „Glow”); ułamane pieńki; sieć pęknięć | ~1650–1800 / ~1100–1200 / ~1170–1260 |
| `game/assets/nature/details/Wildflowers_1-2.glb` (`gen_biome_details.py`, detal polan, referencja `concept-art/referencje/ref_detale_polany.jpg`, podgląd `concept-art/models/detale_polany_arkusz.png`) | kępa polnych kwiatów: maki, chabry i dzwonki w trawie | ~290 |
| `game/assets/nature/details/BerryBush_1-2.glb` (`gen_biome_details.py`, detal polan, referencja `concept-art/referencje/ref_detale_polany.jpg`, podgląd `concept-art/models/detale_polany_arkusz.png`) | okrągły krzak oblepiony liśćmi, grona czerwonych jagód | ~1400 |
| `game/assets/nature/details/Beehive_1-2.glb` (`gen_biome_details.py`, detal polan, referencja `concept-art/referencje/ref_detale_polany.jpg`, podgląd `concept-art/models/detale_polany_arkusz.png`) | słomiany ul z wejściem na pniu z korzeniami | ~420 |
| `game/assets/nature/details/HaySheaf_1-2.glb` (`gen_biome_details.py`, detal polan, referencja `concept-art/referencje/ref_detale_polany.jpg`, podgląd `concept-art/models/detale_polany_arkusz.png`) | snopek przewiązany sznurkiem, luźne źdźbła | ~790 |
| `game/assets/nature/details/MossBoulder_1-2.glb` (`gen_biome_details.py`, detal polan, referencja `concept-art/referencje/ref_detale_polany.jpg`, podgląd `concept-art/models/detale_polany_arkusz.png`) | szary głaz z poduszkami mchu, mniejszy kamień, dwie stokrotki | ~280 |
| `game/assets/nature/details/HollowLog_1-2.glb` (`gen_biome_details.py`, detal lasu, referencja `concept-art/referencje/ref_detale_las.jpg`, podgląd `concept-art/models/detale_las_arkusz.png`) | pusty leżący pień: ułamana gałąź, mech, huby | ~360 |
| `game/assets/nature/details/Toadstools_1-2.glb` (`gen_biome_details.py`, detal lasu, referencja `concept-art/referencje/ref_detale_las.jpg`, podgląd `concept-art/models/detale_las_arkusz.png`) | krąg czerwonych muchomorów na łacie mchu i ziemi | ~900 |
| `game/assets/nature/details/Roots_1-2.glb` (`gen_biome_details.py`, detal lasu, referencja `concept-art/referencje/ref_detale_las.jpg`, podgląd `concept-art/models/detale_las_arkusz.png`) | grube łukowate korzenie z rozwidleniami i mchem | ~450 |
| `game/assets/nature/details/Anthill_1-2.glb` (`gen_biome_details.py`, detal lasu, referencja `concept-art/referencje/ref_detale_las.jpg`, podgląd `concept-art/models/detale_las_arkusz.png`) | obły kopiec z igliwia z wejściami | ~520 |
| `game/assets/nature/details/Bramble_1-2.glb` (`gen_biome_details.py`, detal lasu, referencja `concept-art/referencje/ref_detale_las.jpg`, podgląd `concept-art/models/detale_las_arkusz.png`) | krzak jeżyn: łukowate pędy, duże liście, grona jeżyn | ~520 |
| `game/assets/nature/details/Cattails_1-2.glb` (`gen_biome_details.py`, detal bagien, referencja `concept-art/referencje/ref_detale_bagna.jpg`, podgląd `concept-art/models/detale_bagna_arkusz.png`) | pałki wodne na łacie błota | ~400 |
| `game/assets/nature/details/Snag_1-2.glb` (`gen_biome_details.py`, detal bagien, referencja `concept-art/referencje/ref_detale_bagna.jpg`, podgląd `concept-art/models/detale_bagna_arkusz.png`) | martwe drzewo: skręcony pień, konary, wiszący mech | ~330 |
| `game/assets/nature/details/GlowStump_1-2.glb` (`gen_biome_details.py`, detal bagien, referencja `concept-art/referencje/ref_detale_bagna.jpg`, podgląd `concept-art/models/detale_bagna_arkusz.png`) | zbutwiały pniak obrośnięty turkusowymi grzybami; kapelusze świecą (materiał `Glow`, D-405) | ~1100 |
| `game/assets/nature/details/Tussock_1-2.glb` (`gen_biome_details.py`, detal bagien, referencja `concept-art/referencje/ref_detale_bagna.jpg`, podgląd `concept-art/models/detale_bagna_arkusz.png`) | kępa opadającej turzycy z kaczeńcami | ~430 |
| `game/assets/nature/details/MarshPlant_1-2.glb` (`gen_biome_details.py`, detal bagien, referencja `concept-art/referencje/ref_detale_bagna.jpg`, podgląd `concept-art/models/detale_bagna_arkusz.png`) | sercowate liście wokół fioletowego kwiatu | ~190 |
| `game/assets/nature/details/SnowBoulder_1-2.glb` (`gen_biome_details.py`, detal śniegu, referencja `concept-art/referencje/ref_detale_snieg.jpg`, podgląd `concept-art/models/detale_snieg_arkusz.png`) | głaz z czapą śniegu i soplami | ~220 |
| `game/assets/nature/details/FrozenBush_1-2.glb` (`gen_biome_details.py`, detal śniegu, referencja `concept-art/referencje/ref_detale_snieg.jpg`, podgląd `concept-art/models/detale_snieg_arkusz.png`) | gołe gałązki ze śniegiem i jarzębiną | ~550 |
| `game/assets/nature/details/IceShards_1-2.glb` (`gen_biome_details.py`, detal śniegu, referencja `concept-art/referencje/ref_detale_snieg.jpg`, podgląd `concept-art/models/detale_snieg_arkusz.png`) | lodowe szpikulce w kopczyku śniegu | ~260 |
| `game/assets/nature/details/Snowdrift_1-2.glb` (`gen_biome_details.py`, detal śniegu, referencja `concept-art/referencje/ref_detale_snieg.jpg`, podgląd `concept-art/models/detale_snieg_arkusz.png`) | zaspa z kępkami suchej trawy | ~140 |
| `game/assets/nature/details/Cairn_1-2.glb` (`gen_biome_details.py`, detal śniegu, referencja `concept-art/referencje/ref_detale_snieg.jpg`, podgląd `concept-art/models/detale_snieg_arkusz.png`) | kopczyk z płaskich kamieni ze śniegiem | ~390 |
| `game/assets/nature/details/Heather_1-2.glb` (`gen_biome_details.py`, detal wyżyn, referencja `concept-art/referencje/ref_detale_wyzyny.jpg`, podgląd `concept-art/models/detale_wyzyny_arkusz.png`) | poduszka wrzosu z fioletowymi kłosami | ~1240 |
| `game/assets/nature/details/StandingStone_1-2.glb` (`gen_biome_details.py`, detal wyżyn, referencja `concept-art/referencje/ref_detale_wyzyny.jpg`, podgląd `concept-art/models/detale_wyzyny_arkusz.png`) | pochylony stojący głaz z porostami | ~230 |
| `game/assets/nature/details/Thistle_1-2.glb` (`gen_biome_details.py`, detal wyżyn, referencja `concept-art/referencje/ref_detale_wyzyny.jpg`, podgląd `concept-art/models/detale_wyzyny_arkusz.png`) | oset: kolczasta rozeta i fioletowe główki | ~370 |
| `game/assets/nature/details/DwarfPine_1-2.glb` (`gen_biome_details.py`, detal wyżyn, referencja `concept-art/referencje/ref_detale_wyzyny.jpg`, podgląd `concept-art/models/detale_wyzyny_arkusz.png`) | karłowata sosna przygięta wiatrem | ~960 |
| `game/assets/nature/details/Scree_1-2.glb` (`gen_biome_details.py`, detal wyżyn, referencja `concept-art/referencje/ref_detale_wyzyny.jpg`, podgląd `concept-art/models/detale_wyzyny_arkusz.png`) | rumowisko kanciastych kamieni z suchą trawą | ~200 |
| `game/assets/nature/details/Bones_1-2.glb` (`gen_biome_details.py`, detal pustyni, referencja `concept-art/referencje/ref_detale_pustynia.jpg`, podgląd `concept-art/models/detale_pustynia_arkusz.png`) | rogata czaszka i żebra w piasku | ~340 |
| `game/assets/nature/details/Agave_1-2.glb` (`gen_biome_details.py`, detal pustyni, referencja `concept-art/referencje/ref_detale_pustynia.jpg`, podgląd `concept-art/models/detale_pustynia_arkusz.png`) | agawa z pędem żółtych kwiatów | ~380 |
| `game/assets/nature/details/PricklyPear_1-2.glb` (`gen_biome_details.py`, detal pustyni, referencja `concept-art/referencje/ref_detale_pustynia.jpg`, podgląd `concept-art/models/detale_pustynia_arkusz.png`) | opuncja z różowymi owocami | ~500 |
| `game/assets/nature/details/Amphora_1-2.glb` (`gen_biome_details.py`, detal pustyni, referencja `concept-art/referencje/ref_detale_pustynia.jpg`, podgląd `concept-art/models/detale_pustynia_arkusz.png`) | rozbita gliniana amfora w piasku | ~250 |
| `game/assets/nature/details/Hoodoo_1-2.glb` (`gen_biome_details.py`, detal pustyni, referencja `concept-art/referencje/ref_detale_pustynia.jpg`, podgląd `concept-art/models/detale_pustynia_arkusz.png`) | pasiasta skała z szyjką i czapą | ~580 |
| `game/assets/nature/details/GlowShrooms_1-2.glb` (`gen_biome_details.py`, detal bagien i lasu, bez referencji autora: wg `concept-art/biomy/`, w grze `concept-art/models/detale_g3_w_grze.jpg`; D-405) | gromadka turkusowych grzybów na łacie mchu; kapelusze świecą (materiał `Glow`) | ~580 |
| `game/assets/nature/details/IceCrystal_1-2.glb` (`gen_biome_details.py`, detal śniegu, bez referencji autora: wg `concept-art/biomy/`, w grze `concept-art/models/detale_g3_w_grze.jpg`; D-405) | skupisko wysokich błękitnych kryształów lodu w kopczyku śniegu; kryształy lekko świecą (materiał `Glow`) | ~250 |
| `game/assets/nature/details/RuneStone_1-2.glb` (`gen_biome_details.py`, detal wyżyn (kamienne kręgi), bez referencji autora: wg `concept-art/biomy/`, w grze `concept-art/models/detale_g3_w_grze.jpg`; D-405) | menhir z płaskim licem (−Y) i trzema runami, które świecą (materiał `Glow`); mech i kamyki u stóp | ~200 |
| `game/assets/nature/details/LeafLitter_1-2.glb` (`gen_biome_details.py`, detal lasu, bez referencji autora: wg `concept-art/biomy/`, w grze `concept-art/models/detale_g3_w_grze.jpg`; D-405) | garść opadłych liści na ziemi (rude, żółte, brązowe) | ~56 |
| `game/assets/nature/rocks_big/<Boulder,Cluster,Crag,Ledge,Ridge>[_Moss,_Snow,_Sand]_1-2.glb` (`gen_big_rocks.py`, referencja `concept-art/referencje/ref_duze_skaly.jpg`, podgląd `concept-art/models/duze_skaly_arkusz.png`; sylwetkę sprawdza `fit_silhouette.py`) | duże formacje skalne: głaz, skupisko, iglica, półka, grzbiet; szare, omszałe, ośnieżone, piaskowiec | ~400–1200 |
| `game/assets/models/buildings/forge.glb` (`gen_buildings.py -- forge`, plan `tools/models/buildings/forge.json`, referencje `concept-art/referencje/ref_kuznia_a.jpg` i `_b.jpg`, arkusz `concept-art/models/kuznia_arkusz.jpg`, w grze `kuznia_w_grze.jpg`; D-400) | Kuźnia (stacja `armory`): siatka `Forge` (materiały `Painted` i `Glow`), puste węzły `Anchor_door/sign/fire/smoke`, `Solid_0-1`. Opis narzędzia niżej: „Budynki miast” | ~18 020 (obły kamień, D-403; bez wiaty, decyzja autora); `Forge_Far` i `Forge_Shadow` po ~2 120 |
| `game/assets/models/buildings/market.glb` (`gen_buildings.py -- market`, plan `tools/models/buildings/market.json`, referencje `concept-art/referencje/ref_rynek_a.jpg` i `_b.jpg`, arkusz `concept-art/models/rynek_arkusz.jpg`, w grze `rynek_w_grze.jpg`; D-408) | Hala targowa (stacja `market`): siatka `Market`, puste węzły `Anchor_door/sign`, `Solid_0`. Dach dwuspadowy z łupka, szczyty z ryglem, wieżyczka, markizy, lada i towary | ~18 540; `Market_Far` i `Market_Shadow` po ~1 760 |
| `game/assets/models/buildings/smelter.glb` (`gen_buildings.py -- smelter`, plan `tools/models/buildings/smelter.json`, części z arkuszy zestawu `concept-art/referencje/ref_miasto_*.jpg`, porównanie części `concept-art/models/stanowiska_czesci_arkusz.jpg`, w grze `huta_w_grze.jpg`; D-409, D-410) | Huta (stacja `smelter`): siatka `Smelter`, `Anchor_door/sign/fire/smoke`, `Solid_0-1`. Kamienny dom ze szczytami z belek i dachem z łupka, piec hutniczy z żarem, kopce rudy i węgla | ~16 360; `Smelter_Far` i `Smelter_Shadow` po 88 |
| `game/assets/models/buildings/{stonemason,sawmill,workbench,bank,loom,tannery,alchemy,stable}.glb` (`gen_buildings.py -- <nazwa>`, plany `tools/models/buildings/<nazwa>.json`, te same części co huta, w grze `concept-art/models/stanowiska_w_grze.jpg`; D-411) | Pozostałe stanowiska: kamieniarz, tartak, warsztat stolarski, bank, krosno, garbarnia, alchemik (świecący kocioł, światło, dym), stajnia; każde z `Anchor_door/sign`, `Solid_*` | 5 300 (tartak) – 15 600 (bank); `_Far` / `_Shadow` 68–108 |
| `game/assets/models/buildings/{houses,tavern,warehouse,craft_guild}.glb` (`gen_buildings.py -- <nazwa>`, plany `tools/models/buildings/<nazwa>.json`, nowe części `joists` i `dormer` w `building_house.py`, `hoist` w `building_trades.py`, w grze `concept-art/models/domy_w_grze.jpg`; D-413) | Budynki projektów rozwoju na wolnych działkach: dwa domy z szachulca, karczma, magazyn z wyciągiem, gildia rzemieślników z wieżyczką | 8 600 (magazyn) – 18 700 (gildia); domy 17 300 za parę |

Konwencje: płaskie cieniowanie, kolory w kolorach wierzchołków (atrybut `Col`, bez UV i tekstur),
jeden materiał na obiekt (`Rock` / `Ore`) – w grze materiały i tak podmienia kod.
Wyjątek: ściany z drugim materiałem `Glow` świecą własnym światłem (grzyby, kryształy, runy; siła w `visuals.json` →
`decor_models.<rodzaj>.glow`). Kolory takich ścian trzymaj nasycone: blade przepalają się w grze do bieli.

## Budynki miast (`gen_buildings.py`, D-394, D-395, D-400)

Budynek = plan (`tools/models/buildings/<nazwa>.json`) + zestaw części → jeden `.glb` w `game/assets/models/buildings/`.
Arkusze referencyjne służą do **pomiaru** (prompty: `concept-art/prompty_referencji.md`, rozdz. 4k): rzuty proste na
magentowym tle, przy każdym szary manekin 1,8 m, osobno widoki z kamery gry.

| Plik | Co robi |
|---|---|
| `building_ref.py` | skaner arkusza: wycina rzuty, bierze skalę z manekina, obrysy w metrach, kładzie model na rysunek |
| `building_kit.py` | zestaw: mur z kamieni (domyślnie obłe, `stone_style="round"`, D-403; `"dressed"` = ciosane bloki), belki, tynk, łupek, posadzka, schody, okucia; `PALETTE` = barwy arkusza; ton na ścianę, cień na rogach, AO z promieni |
| `building_house.py` | części domów z arkuszy zestawu (D-409): kondygnacja z kamienia z otworami (`stone_storey`), szachulec z przęsłami (`frame_storey`), drzwi, okna (szkło, okiennice, krata), kominy |
| `buildings/kit/*.json` | plany zestawu: części ułożone jak na arkuszach `ref_miasto_*`, każda z `tag`; sędzia (`building_check.py -- kit/walls`) porównuje panel po panelu. Generator ich nie eksportuje |
| `building_parts.py`, `building_props.py` | części budynku (ściany, słupy, belki, zastrzały, palenisko, wiata, schody; od rynku: podest `plinth`, dach dwuspadowy `gable_roof`, szczyt z ryglem `gable_end`, wieżyczka `cupola`, markiza `awning`, szyld `hanging_sign`) i wyposażenie (kowadło, koryto, miechy, stojaki, sztaby; od rynku: lada, kramy, stół, skrzynki z towarem, worki, beczki, garnki, chleb, waga, kosze) |
| `building_trades.py` | wyposażenie stanowisk rzemiosł (D-411): krosno, linka z płótnami, kadź z cieczą, skóra w ramie, skóry na drągu, kocioł alchemika, butelki, grządka ziół, siano, płot, skrzynia z okuciami; w `building_props.py` od D-411 także kłody, deski, kozioł z piłą, pieniek, koło wozu, ciosy, ława kamieniarza, trójnóg |
| `gen_buildings.py` | plan → `.glb`: siatka, wersja daleka `_Far`, siatka cieniowa `_Shadow`, `Anchor_*` (drzwi, szyld, ogień, dym), `Solid_*` (pudła kolizji) |
| `building_check.py` | sędzia: model na rysunkach, liczby i nakładki; dopasowanie wymiarów planu |
| `building_colours.py`, `.sh`, `.json` | tablica barw: barwy arkusza przeliczone na kolory, które światło gry pokaże tak samo |

Tok pracy nad budynkiem (wszystko `blender -b -P tools/models/<skrypt> -- ...`):
1. Arkusze od autora: `concept-art/referencje/ref_<nazwa>_a.jpg`, `_b.jpg`. Plan: `dims` (wymiary w metrach; liczba albo
   `"=wyrażenie"` z wymiarów wyżej), `parts`, `anchors`, `solids`, `reference.views` (który rysunek arkusza jest którym
   rzutem; widoki z kamery gry mają `"judge": true` i nie biorą udziału w dopasowaniu), `fit` (wymiary, które wolno ruszać).
2. Bryła i konstrukcja: `building_check.py -- <nazwa> --fit massing`, potem `--fit structure` (poprawia `dims` w planie
   pod obrysy rzutów; wymiarów, których żaden obrys nie pokazuje, nie da się dopasować).
3. Powierzchnia i wyposażenie: `building_check.py -- <nazwa> --out <katalog>` pisze `<nazwa>_<rzut>.png`
   (rysunek | model | różnice: czerwone brakuje, niebieskie za dużo) i tabelę: `fixed` = pokrycie obrysów w skali manekina
   (próg 0,90), `edge` = odległość konturów w cm. Przydatne: `--pose` (bez szukania ułożenia, sekundy zamiast minuty;
   `fixed` powtarza wtedy liczbę z ostatniego pełnego przebiegu, więc po zmianie bryły uruchom bez `--pose`),
   `--views a,b`, `--look obrót,pochylenie[,szerokość,x,y,z]` (model z dowolnej strony: dziury, odwrócone ściany),
   `--palette` (barwy materiałów czytane z rysunków obok barw modelu; wiarygodne są liczby widoku głównego).
4. Sprzeczne miejsca arkuszy (generator obrazków nie trzyma spójności między rzutami): pudło `ignore` z opisem `_ignore`
   w widoku; każdy wymiar ma jeden rzut-wzorzec.
5. Do gry: `gen_buildings.py -- <nazwa>`, `godot --headless --path game --import`, wpis w `game/data/visuals.json` →
   `station_models`, zrzuty `tools/probe/shot.sh <katalog> "tpcity dawnhold|goto armory|cam 15 315 40 5.5 0"`
   (`cam ... dx dz` celuje kamerą obok gracza; w innych miastach układ jest obrócony). Podmiana bez restartu:
   `buildings model <stacja> <plik.glb|none>`, `buildings greybox|models`.

**Kolory.** `PALETTE` w `building_kit.py` to barwy **arkusza**: sędzia maluje nimi model obok rysunków. Nie stroi się ich po
wyglądzie w grze. Eksport przelicza każdy namalowany kolor przez `building_colours.json`, a tę tablicę liczy
`GODOT=<godot> tools/models/building_colours.sh [rundy=4] [godzina=12]`: stawia w grze tablicę barw w miejscu kuźni, robi
zrzut na rendererze telefonu, czyta go i poprawia kolory, aż ekran pokazuje cel (zwykle 2–3 rundy). Cel to barwa arkusza
× 1,1 na ścianie w pełnym słońcu. Uruchom **po każdej zmianie światła, tonemappingu lub korekcji kolorów** oraz po dodaniu
materiału do `PALETTE`, potem wyeksportuj budynki od nowa. `gen_buildings.py --sheet-colours` zostawia barwy arkusza
(podgląd poza grą).

**Budżet.** Budynek ważny (kuźnia, rynek) do ok. 18 tys. trójkątów, stanowisko z podwórzem ok. 16 tys., zwykły dom do ok. 6 tys. Kuźnia ma 18,0 tys., rynek 18,5 tys., huta 16,4 tys., pozostałe stanowiska 5,3–15,6 tys. (plan z `"lean": true`: obły kamień bez dolnego skosu, D-409);
w grze to ok. +18 tys. trójkątów na klatkę na jakości niskiej, +20 tys. na średniej i +24 tys. na wysokiej (D-403, D-408).
Generator zapisuje też `<Nazwa>_Far` (bryła z poziomu 0 + belkowanie, od 45 m od kamery) i `<Nazwa>_Shadow` (to samo, tylko
do cieni, D-402). Automatyczne LOD-y Godota nie upraszczają muru z osobnych kamieni, więc stąd własne wersje. Części, które
w obu mają zostać pełne: `SHADOW_KINDS` w `gen_buildings.py`.

## Eksperyment: postać modułowa (poza grą)

```
blender -b -P tools/models/gen_character.py -- concept-art/models/character_modular.glb \
  --render concept-art/models/character_modular_sheet.png
```

Wynik leży w `concept-art/models/` (celowo poza `game/`, nie trafia do APK). Jeden szkielet (17 kości),
ciało w strefach (`Body_Head`, `_Hair`, `_Torso`, `_Arms`, `_Hands`, `_Legs`, `_Feet`), które gra może chować pod
ekwipunkiem (hełm chowa włosy), oraz moduły: strój startowy `T1_*` i zbroja płytowa `Plate_*`. Wszystkie części powstają
z tych samych przekrojów ciała („pierścieni”) odsuniętych na zewnątrz, więc każdy moduł pasuje do ciała.
Dłonie „rękawiczkowe”: palce w jednym bloku, kciuk osobno. Przekroje to superelipsy z lokalnymi wypukłościami (mięśnie, szczęka, kości policzkowe, łuki brwiowe,
oczodoły). Trójkąty: ciało ~2000, ze strojem T1 ~3400, w zbroi płytowej ~3900.

## Eksperyment: postać z Tripo (`concept-art/models/tripo/`)

Postać startowa wygenerowana w Tripo Studio z trzech widoków referencji Gemini (przód, bok, tył):
- `starter_adventurer_base.glb`: siatka ~7600 trójkątów, UV i tekstura 2048² (JPEG), A-poza.
- `starter_adventurer_rigged.glb`: ta sama siatka ze szkieletem bipeda Tripo (78 kości, z palcami i kośćmi skrętu).
- `starter_adventurer_parts.glb`: automatyczny podział na 43 części (głowa, włosy, tors, rękawy, dłonie, spodnie, buty, pas, sakwy, plecak…), każda z własną małą teksturą.

Pliki z Tripo są kompresowane meshoptem, którego Blender 4.0 nie czyta; zapisane tu wersje są zdekodowane
(`npx @gltf-transform/cli copy in.glb out.glb`). Postać w Tripo patrzy w stronę +X.
Podgląd: `blender -b -P tools/models/render_tripo.py -- <katalog z dec_base/dec_rigged/dec_parts.glb> out.png`.
Nie jest używana w grze.

### Wersja low-poly bez plecaka (`adventurer_lowpoly_*`)

Nowa referencja bez plecaka; z widoku z przodu usunięto filtrem medianowym narysowaną siatkę (wireframe),
żeby nie trafiła do tekstury. Proces w Tripo: `multiview_to_model` (Smart Mesh, bez tekstury, limit 3500 trójkątów)
→ `uv_unwrap` (UV z narzędzia Tripo) → `texture_model` z trzech widoków (2048²) → `rig_model` (biped) i
`segment_model` (simple, 6 części).
- `adventurer_lowpoly_base.glb`: 3720 trójkątów (stara wersja: 7602), tekstura 2048².
- `adventurer_lowpoly_rigged.glb`: ten sam szkielet 78 kości.
- `adventurer_lowpoly_parts.glb`: 6 części (głowa, tors, ręce, spodnie, buty, pas z sakwą).
- Porównanie: `compare_lowpoly_sheet.png`, `compare_lowpoly_closeup.png`, `compare_uv_atlas.png` (po lewej stary atlas, po prawej nowy).
  Render: `blender -b -P tools/models/render_tripo_compare.py -- <katalog> out.png` (pliki `dec_base.glb`, `lp_*.glb`).

### Zakładanie i zdejmowanie zbroi (`armor_swap/`)

Dwie referencje Gemini (ciało w bieliźnie, ta sama postać w płytowej zbroi), z każdej Tripo wygenerowało
widoki z czterech stron (`tripo_multiview.png`), potem: siatka low-poly → `uv_unwrap` → tekstura z 4 widoków → rig (biped).
- `body_rigged.glb`: ciało, 3197 trójkątów; `plate_character_rigged.glb`: postać w zbroi, 4958 trójkątów (obie 78 kości Tripo).
- `tools/models/fit_armor.py` (`blender -b -P fit_armor.py -- body.glb armor.glb out.glb [--helmet helmet.glb] [--blend out.blend]`):
  ustawia każdą kość zbroi w pozycji i kierunku kości ciała (bez skrętu wokół osi kości: Tripo nadaje go
  w każdym modelu inaczej, np. prawy obojczyk różnił się o ~100°, co gniotło prawy naramiennik), wypieka to w siatkę zbroi i podpina ją pod szkielet ciała
  (te same nazwy kości = te same wagi), usuwa głowę zbroi i tnie zbroję oraz ciało płaszczyznami prostopadłymi
  do kończyn (łokieć: początek przedramienia, kolano: 3,5 cm nad łydką), więc granice slotów są proste i identyczne
  na zbroi i na ciele: `Armor_Torso`, `Armor_Gloves` (przedramiona + dłonie), `Armor_Boots` (kolana, łydki, stopy).
  Naramienniki są usztywnione: wierzchołki ramienia blisko stawu barkowego dostają do 90% wagi obojczyka
  (`PAULDRON_R`, `PAULDRON_KEEP`), więc przy ruchach ręki prawie się nie wyginają. Hełm
  (`plate_helmet.glb`, Tripo text-to-model) jest skalowany do głowy i przypięty w 100% do kości `Head`.
  Ciało dzielone raycastem na `Body_Visible` i `Body_Under_<Slot>` (twarz pod otwartym hełmem zostaje widoczna).
- W grze: widać `Body_Visible`; dla każdego slotu albo `Armor_<Slot>` (założony), albo `Body_Under_<Slot>` (pusty).
- `body_armor_slots.glb`: ciało z referencji; `adventurer_armor_slots.glb`: ta sama zbroja na bohaterze w koszuli;
  `dwarf_armor_slots.glb`: na krępej sylwetce z `make_body_variant.py` (`-- body.glb out.glb dwarf|tall`,
  przeskalowane kości wypieczone jako nowa poza spoczynkowa). Żadna z tych wersji nie wymagała nowej generacji.
- Podgląd kombinacji slotów: `blender -b out.blend -P tools/models/render_armor_slots.py -- out.png`
  (`slots_sheet.png`, `slots_on_adventurer.png`, `slots_on_dwarf.png`); z `--poses` zbroja w pozach chodu i
  unoszenia rąk (`slots_poses.png`). `pauldron_before_after.png`: naramienniki przed (góra) i po usztywnieniu (dół);
  `pauldron_roll_fix.png`: prawy naramiennik przed (góra) i po (dół) poprawce skrętu kości.

### Animacje zwierząt (D-314)

Zwierzęta z `gen_animals.py` dostają szkielet i klipy przy eksporcie, jeśli mają wpis w `animal_clips.CLIPS`
(na razie zając). `animal_rig.py` buduje szkielet z miejsc, w których generator dzieli skórę na kości, liczy wagi
i wypieka klipy (klucz na każdej klatce, każda kość w każdym klipie, stopy stawiane na ziemi). Klipy to tabele
w `animal_clips.py`: `(czas 0..1, (pochylenie, skręt, przechył))` w stopniach, w osiach modelu; opis znaków na
górze obu plików. Podgląd: `--only hare --anims arkusz.png` (wiersz na klip, osiem chwil; drugi plik `_game`
z kamery gry) albo `--only hare --movie katalog`, potem `tools/models/animal_movie.sh katalog nazwa` (mp4).
W grze nazwy klipów wpisuje się w `visuals.json` → `monster_models.<kształt>.anims`.

**Sprawdzanie ruchu (D-315):** `python3 tools/models/animal_check.py hare [katalog]` wypieka klipy, mierzy każdą
klatkę i wypisuje OK / UWAGA / BŁĄD: kontakt stóp z ziemią, poślizg względem prędkości zwierzęcia w grze, faza
lotu, długość kroku, wyprost i odchylenie nóg, stawy zginane w złą stronę, rozciągnięcie skóry, szarpnięcia.
Cele gatunku: `animal_clips.EXPECT`. Dla klipów z ruchem zapisuje `<zwierzę>_<klip>_check.png` (przebieg po
ziemi w prawdziwych odległościach, wykres chodu, krzywe). Praca nad klipem: zmiana w `animal_clips.py` →
`animal_check.py` → poprawka wskazanej klatki. `stance` w klipie przypina stopy do ziemi na czas podporu
(noga sama dobiera kąty), więc klucze nóg opisują tylko przenoszenie w powietrzu.
Nowe zwierzę: tabela klipów + wpis w `CLIPS`, kierunek zginania stawów w `BEND` (łapa albo noga kopytna,
D-323), cele w `EXPECT`. Klip `special` (atak z czasem rzucania) gra raz od początku rzucania; sekundę ciosu wpisz w `visuals.json` → `special_strike` (D-337). Pętla `alert` (gracz w `alert_range`) i klipy z `idle_extra` grane co jakiś czas w postoju też są w `visuals.json` (D-341). Zrobione wszystkie sześć: zając, jeleń, wilk, żubr (D-334), niedźwiedź (chodzi na całej stopie: `SOLE_WALKERS`, `SOLE_PIN`, `SOFT_LEGS`, D-330; `PLANT_DEBUG=1` pokazuje, co wchodzi pod ziemię), dzik (noga z dwóch części, `SOFT_NECK` dla grubego karku, D-325).

### Animacje (`animations/`)

Klipy Tripo nałożone (retarget) na szkielet ciała `body_rigged.glb`, każdy jako osobny plik w `clips/`
(sam szkielet, bez siatki):
- z gotowych presetów Tripo: `idle`, `walk`, `run`, `hit` (`hit_to_body_01`), `death` (`fall`), `spell` (`cast_a_spell`);
- wygenerowane z opisu (Tripo text-to-motion), bo presety `slash`/`chop`/`dig` to w praktyce schylanie się:
  `attack` (cięcie mieczem), `gather` (zbieranie roślin z ziemi);
- ułożone ręcznie skryptem `tools/models/make_tool_anims.py` (`blender -b -P make_tool_anims.py -- body.glb mine|woodcut out.glb [--preview out.png]`),
  bo text-to-motion nie daje powtarzalnych ruchów z narzędziem: `mine` (kilof znad głowy w dół, ruda i kamień)
  i `woodcut` (ścinanie stojącego drzewa: szeroki rozkrok bokiem do pnia, siekiera zza prawego barku poziomo w pień na wysokości pasa; klip ma własne ustawienie stóp `stance`, obrót ostrza `roll`, obrót i przesunięcie bioder w kluczach; `upper_hand` wybiera dłoń bliżej ostrza). Obie dłonie trzymają wirtualny trzonek: IK
  (ramię + przedramię) prowadzi nadgarstek, a dłoń ustawia się w poprzek trzonka tak, żeby przechodził on przez
  środek zaciśniętej pięści (palce z jednej strony, kciuk obejmuje z drugiej). Każda dłoń ma jeden stały chwyt
  na cały klip, dobrany tak, by nadgarstek zginał się i skręcał jak najmniej, zawsze kciukiem w stronę głowicy
  narzędzia (`THUMB_UP`). Łokcie celują w dół i na zewnątrz (`ELBOW_POLE`, bieguny IK jadą z klatką piersiową;
  kąt bieguna dobierany osobno dla każdej ręki, bo kości Tripo nie są lustrzane). Skrypt wypisuje największy
  skręt dłoni względem przedramienia: powyżej ok. 90° poza jest nienaturalna i trzeba poprawić klucze (np. trzonek
  nie może być równoległy do przedramion); zgięcie jest ograniczone
  (`WRIST_BEND`), a skręt dłoni rozkłada się na kości skrętne przedramienia, więc skóra się nie rwie. Stopy
  przypięte, tułów się pochyla, biodra opadają przy uderzeniu. Pętle 1,25–1,33 s. Kości dłoni Tripo nie są
  lustrzane: wnętrze dłoni to +Z prawej i −Z lewej. IK nie może obejmować kości dłoni (nadpisuje jej obrót).
  Zbliżenie chwytu: `tool_grip_closeup.jpg`.
- Narzędzia w dłoniach (`concept-art/models/tripo/tools/`): `axe.glb` i `pickaxe.glb` wygenerowane w Tripo z opisu
  (Smart Mesh, ok. 800 trójkątów, malowana tekstura w stylu postaci; podgląd `tools_sheet.jpg`).
  `tools/models/prepare_tool.py` (`blender -b -P prepare_tool.py -- in.glb out.glb --length 0.56 --head-length 0.44
  [--grip 0.22] [--flip-edge]`) ustawia model w przestrzeni uchwytu: trzonek wzdłuż +Y (głowica na końcu +Y),
  ostrze w stronę −Z, początek układu w środku chwytu oburącz; `--head-length` zostawia rozmiar głowicy i wydłuża
  sam trzonek, `--flip-edge` wybiera drugą stronę głowicy jako roboczą (kilof uderza długim grotem).
  Klipy `mine` i `woodcut` animują dodatkową kość `Tool` (dziecko `R_Hand`), która idzie dokładnie za trzonkiem;
  `add_animations.py --tools Tool_Axe=axe.glb,Tool_Pickaxe=pickaxe.glb` dodaje tę kość postaci i przypina do niej
  narzędzia jako osobne siatki (gra pokazuje tę, której używa; w pozostałych klipach kość leży w prawej pięści).
  Podgląd: `animations/tools_in_hands.jpg`, `animations/tools_preview.mp4`.
- `tools/models/add_animations.py` (`blender -b fitted.blend -P add_animations.py -- out.glb clips/*.glb [--in-place walk,run] [--blend out.blend]`)
  dokłada klipy do postaci z `fit_armor.py` (jedna ścieżka NLA na klip = osobne animacje w glb). `--in-place`
  usuwa przesunięcie biodra w chodzie i biegu (w grze ruchem steruje nawigacja). Gdy szkielet postaci ma inną
  pozę spoczynkową niż klip (inny rig Tripo, np. bohater w koszuli), klip jest przeliczany klatka po klatce
  przez orientacje kości w przestrzeni szkieletu; dla ciała i wariantów z `make_body_variant.py` idzie bez zmian.
- `body_armor_animated.glb`, `dwarf_armor_animated.glb`, `adventurer_armor_animated.glb`: postać ze zbroją w slotach
  i 10 animacjami (sprawdzone importem w Godot 4.7: 10 animacji, 9 części postaci + `Tool_Axe` i `Tool_Pickaxe`).
- Podgląd: `blender -b out.blend -P tools/models/render_animations.py -- out.png [--frames 6]` (wiersz = klip):
  `animations_sheet.jpg`, `animations_on_dwarf.jpg`, `animations_on_adventurer.jpg`; film `animations_preview.mp4`
  (starsza wersja rąbania i kopania); `tools_preview.mp4`: nowe `mine` i `woodcut` z narzędziem w dłoniach.

### Kolejne komplety: skórzana zbroja i szata (`armor_sets/`)

Dwa kolejne stroje na to samo ciało, zrobione tą samą drogą co zbroja płytowa: rysunek z przodu →
cztery widoki w Tripo (`*_tripo_multiview.jpg`) → siatka low-poly (ok. 5000 trójkątów) → tekstura z
widoków → szkielet → `fit_armor.py` na `armor_swap/body_rigged.glb` (bez hełmu) → `add_animations.py`
z klipami i narzędziami.

- `leather_*`: skórzana zbroja z ćwiekami, `robe_*`: niebiesko-beżowa szata z kapturem na ramionach.
- `*_character_rigged.glb`: surowy model z Tripo (cała postać w stroju, ze szkieletem).
- `*_slots.glb`: strój na naszym ciele, podzielony na `Armor_Torso`, `Armor_Gloves`, `Armor_Boots`
  oraz `Body_Visible` i `Body_Under_<Slot>` (bez `Armor_Helmet`: głowa zostaje odkryta).
- `*_animated.glb`: to samo z 10 animacjami oraz `Tool_Axe` i `Tool_Pickaxe`.
- `*_sheet.jpg` (pięć widoków) i `*_poses.jpg` (pozy z animacji) to podglądy.

Sloty mają te same nazwy i te same cięcia (łokieć, kolano) co w zbroi płytowej, więc części z różnych
kompletów da się mieszać na jednym szkielecie. Nic z tego nie jest jeszcze w grze.

### Zbroja mieszana (`armor_sets/mixed_*`)

`tools/models/mix_armor.py` ubiera jedno ciało w sloty wzięte z różnych kompletów:

```
blender -b -P tools/models/mix_armor.py -- out.glb base_animated.glb \
    Helmet=plate.glb Torso=leather.glb Gloves=robe.glb Boots=leather.glb [--blend out.blend] [--preview out.png]
```

Zestaw bazowy daje szkielet, animacje, narzędzia i ciało. Skóra pod slotem znika tak, jak w komplecie,
z którego ten slot pochodzi (trójkąty dopasowane po środkach). Pominięty slot zostaje pusty.
`mixed_sheet.jpg` pokazuje cztery zestawienia, a `mixed_example_animated.glb` to pierwsze z nich (hełm płytowy,
skórzany tors i buty, bandaże z szaty).

`fit_armor.py` przenosi teraz luźny materiał odcięty na kolanie (dół tuniki szaty) ze slotu butów do torsu,
żeby buty z szaty założone pod inny tors nie ciągnęły za sobą strzępów materiału.

### Dawny model postaci (`human.glb`, zastąpiony przez `player.glb` z `gen_humanoids.py`, patrz tabela wyżej)

Opis poniżej dotyczy modelu z Tripo, którego gra już nie używa; skrypty zostają jako archiwum.

```
A=concept-art/models/tripo
blender -b -P tools/models/build_character_asset.py -- game/assets/characters/human.glb \
    $A/animations/body_armor_animated.glb plate=$A/animations/body_armor_animated.glb \
    leather=$A/armor_sets/leather_animated.glb cloth=$A/armor_sets/robe_animated.glb
```

Skrypt bierze z pierwszego zestawu szkielet, animacje, narzędzia i ciało, a ze wszystkich zestawów ich części
zbroi (`Armor__<slot>-<typ>`, sloty jak w grze: head, chest, hands, feet). Ciało tnie na kawałki według tego,
pod którymi częściami się chowają (`Body__chest-cloth__chest-leather__...`). Zmniejsza tekstury do 512 px
i scala powtórzone. Po przebudowie usuń stare `human_*.jpg` i uruchom import Godota. Grę obsługują
`game/world/characters/outfit.gd` (co widać, jaka animacja) i `character_model.gd` (model).

### Animacje z Mixamo (`retarget_mixamo.py`)

```
blender -b -P tools/models/retarget_mixamo.py -- body.glb anim.fbx clips/idle.glb [--preview out.png]
```

Przenosi klip z Mixamo (FBX, szkielet `mixamorig`) na nasz szkielet Tripo i zapisuje go jako klip dla
`add_animations.py`. Mixamo patrzy w −Y i stoi w pozie T, a nasza postać patrzy w +X i stoi w pozie A.
Tułów, nogi i głowa dostają obrót względem pozy spoczynkowej. Ręce i palce są najpierw obracane, aż ich kości
wskazują tam, gdzie nasze, więc opuszczone ręce źródła są opuszczone i u nas. Biodra przesuwają się
proporcjonalnie do wysokości bioder. Tak powstał `clips/idle.glb` (Breathing Idle). Po podmianie klipu
przebuduj komplety (`add_animations.py`) i model gry (`build_character_asset.py`).
