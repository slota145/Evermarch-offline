# Assety z zewnątrz: źródła i licencje

Wszystkie gotowe modele w grze mają licencję **CC0 1.0** (domena publiczna): wolno je używać,
zmieniać i rozpowszechniać, także komercyjnie, bez podawania autora. Mimo to zapisujemy źródła,
żeby było wiadomo, skąd co pochodzi i co zmieniliśmy.

| Folder w `game/` | Paczka | Autor | Licencja | Źródło | Zmiany |
|---|---|---|---|---|---|
| `assets/nature/megakit/` | Stylized Nature MegaKit (Standard) | Quaternius | CC0 1.0 | https://quaternius.itch.io/stylized-nature-megakit | Wybrane modele (skały, kamyki, krzewy, kwiaty, paprocie, grzyby); tekstury zmniejszone do 512 px (grzyby i kamyki do 256 px), przezroczyste piksele liści i kwiatów wypełnione ich kolorem |
| `assets/nature/lowpoly/` | Ultimate Nature Pack | Quaternius | CC0 1.0 | https://quaternius.com/packs/ultimatenature.html | Wybrane modele OBJ (kaktusy, kłody, pniaki, skały z mchem / śniegiem, lilie wodne); usunięte linie `Ka` z plików `.mtl` |

Własne modele (nie z paczek):
- `assets/animals/hare.glb`: zając, generator `tools/models/gen_animals.py` (referencja autora `concept-art/referencje/ref_zwierze_t1_zajac_a.jpg`, `_b.jpg`); szkielet i animacje z kodu: `animal_rig.py`, `animal_clips.py` (D-314).
- `assets/animals/boar.glb`, `wolf.glb`, `bear.glb`, `wisent.glb`: dzik, wilk, niedźwiedź, żubr, generator `tools/models/gen_animals.py` (referencje autora `concept-art/referencje/ref_zwierze_t3..t6_*_a.jpg`, `_b.jpg`; D-312). Wilk z paczki Quaternius (Ultimate Animated Animal Pack) został usunięty: w `assets/animals/` nie ma już cudzych modeli. Dzik, wilk, niedźwiedź i żubr mają szkielet i animacje z kodu (D-325, D-328, D-330, D-334).
- `assets/animals/goblin.glb`: goblin z częściami ubioru i broniami jako osobne węzły, generator `tools/models/gen_humanoids.py --game`, szkielet i animacje z kodu: `humanoid_rig.py`, `humanoid_clips.py` (D-322) (referencje autora `concept-art/referencje/ref_humanoid_goblin_a.jpg`, `_b.jpg`, `_c.jpg`; warianty ubioru i bronie bez referencji, D-320, D-321).
- `assets/animals/horse.glb`: koń (wierzchowiec) z 6 maściami i rzędem T1–T6, generator `tools/models/gen_animals.py` + `horse_tack.py` (referencje autora `concept-art/referencje/ref_wierzchowiec_kon_a/b/c.jpg`); szkielet i animacje z kodu (D-374).
- `assets/animals/ox.glb`: wół juczny (wierzchowiec) z 6 maściami i rzędem T1–T6, generator `tools/models/gen_animals.py` + `ox_tack.py` (referencje autora `concept-art/referencje/ref_wierzchowiec_wol_a/b/c.jpg`); szkielet i animacje z kodu (D-378).
- `assets/animals/deer.glb`: jeleń, generator `tools/models/gen_animals.py` (referencja autora `concept-art/referencje/ref_zwierze_t2_jelen_a.jpg`, `_b.jpg`); szkielet i animacje z kodu jak u zająca (D-323).
- `assets/models/ore_node.glb`: żyła rudy, generator `tools/models/gen_ore_node.py`.
- `assets/models/buildings/forge.glb`: kuźnia (zbrojownia miast), generator `tools/models/gen_buildings.py` z planu `tools/models/buildings/forge.json` (referencje autora `concept-art/referencje/ref_kuznia_a.jpg`, `_b.jpg`; D-400). Praca własna projektu.
- `assets/models/buildings/market.glb`: hala targowa (rynek miast), generator `tools/models/gen_buildings.py` z planu `tools/models/buildings/market.json` (referencje autora `concept-art/referencje/ref_rynek_a.jpg`, `_b.jpg`; D-408). Praca własna projektu.
- `assets/models/buildings/smelter.glb`: huta (stanowisko miast), generator `tools/models/gen_buildings.py` z planu `tools/models/buildings/smelter.json` z części mierzonych na arkuszach autora `concept-art/referencje/ref_miasto_sciany/otwory/dachy.jpg` (D-409, D-410). Praca własna projektu.
- `assets/models/buildings/{stonemason,sawmill,workbench,bank,loom,tannery,alchemy,stable}.glb`: pozostałe stanowiska miast, ten sam generator z planów `tools/models/buildings/<nazwa>.json` i te same części (D-411). Praca własna projektu.
- `assets/models/buildings/{houses,tavern,warehouse,craft_guild}.glb`: budynki projektów rozwoju miast (domy, karczma, magazyn, gildia), ten sam generator i części (D-413). Praca własna projektu.
- `assets/models/held_items.glb`: siekiery, kilofy, sierpy, miecze, sztylety, noże do skórowania, tarcze, pochodnie, księgi, topory bojowe, młoty, włócznie, łuki i kusze T1–T6 w dłoniach postaci, generator `tools/models/gen_held_items.py`
  (praca własna projektu, wzorowana na naszych ikonkach przedmiotów). Trzymane w miejscach z `CharacterModel.PLACES`.
- `assets/characters/player.glb`: postać gracza, symulowanych graczy i bandytów (D-398): bohater w proporcjach
  heroicznych (ciało, koszula i spodnie, komplety płytowy, skórzany i szata maga po cztery części, każdy komplet w trzech kształtach tierów z dodatkami T5–T6 (D-399, D-401), szkielet,
  18 animacji). Praca własna projektu: zbudowana z kodu `tools/models/gen_human.py <out.glb> --game`
  (+ `human_plates.py`, `human_set_plate.py`, `human_set_leather.py`, `human_set_robe.py`) według arkuszy autora
  `concept-art/referencje/ref_czlowiek_cialo_a/b.jpg`, `ref_czlowiek_plyty_a/b.jpg`, `ref_czlowiek_skora_a/b.jpg`
  i `ref_czlowiek_szata_a/b.jpg` (wygenerowanych przez autora w Gemini z naszych promptów,
  `concept-art/prompty_referencji.md` rozdz. 4j, 4l, 4m); animacje z `humanoid_clips.py`. Zastąpiła wcześniejszą
  postać z `tools/models/gen_humanoids.py --only player` (D-331), a tamta `human.glb` (siatki z Tripo, klip
  spoczynku z Mixamo).
- Pałki wodne (trzcina na bagnach) budowane w kodzie: `SectorBuilder._cattail_mesh`.

## Tekstury gruntu (własne)
`game/assets/terrain/*.png` (trawa, ścieżka, skała, piasek, glina, śnieg, błoto, mech) generuje
`tools/textures/gen_ground.py` (praca własna projektu, bez zewnętrznych źródeł). Po zmianie skryptu:
`python3 tools/textures/gen_ground.py game/assets/terrain [--sheet podglad.png]`.
Maski wody (`water_detail.png`: spękania lodu, szron, rzęsa): `python3 tools/textures/gen_water.py game/assets/terrain/water_detail.png`.

## Skały klifowe (własne)
`game/assets/nature/rocks/*.glb` generuje `tools/models/gen_rocks.py` (Blender, praca własna projektu).

## Zasady
- Tylko licencje **CC0** (lub własne prace). Inna licencja wymaga wpisu w `docs/DECISIONS.md`.
- Każda nowa paczka dostaje wiersz w tej tabeli.
- Do repo trafiają tylko modele, których gra używa. Tekstury maks. 512 px (budżet telefonu).
- Które modele rysują który rodzaj dekoracji lub potwora, decydują dane:
  `game/data/visuals.json` (`decor_models`, `monster_models`).
