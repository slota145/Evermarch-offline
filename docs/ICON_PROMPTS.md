# Prompty do ikon (Gemini)

Każdy prompt daje **jeden arkusz 6 ikon jednego przedmiotu (T1–T6)** w siatce 3×2:
górny rząd T1 T2 T3, dolny T4 T5 T6. Tło jest jednolicie magentowe (#FF00FF), żeby dało się je
automatycznie wyciąć. Numerów tieru nie ma na ikonach, gra rysuje je sama.

**Jak używać**
- Kopiuj prompty po kolei, każdy w osobnej wiadomości (albo w nowym czacie, jeśli styl zacznie się rozjeżdżać).
- Jeśli Gemini da inny układ niż 3×2, dopisz: `Keep exactly 6 icons in a 3 x 2 grid.`
- Gotowe arkusze wrzuć do sesji (albo do `concept-art/icon-sheets/<id>.jpg`). Cięcie:
  `python3 tools/icons/slice_sheet.py concept-art/icon-sheets/ore.jpg ore` (id to nazwa z nagłówka
  zestawu bez `_t1–t6`), potem `godot --headless --path game --import`. Gra sama pokaże ikonę (D-195).
- Gotowe: zestawy 1–50 (300 ikon); do zrobienia 51 (noże do skórowania). Peleryny z wariantu rozłożonego płasko; nowe przedmioty dopisuj jako kolejne zestawy w tym samym stylu.
- Kostury z mocną poświatą (ogień, mróz, świętość) skrypt tnie w trybie `--glow` (lista `GLOW_SHEETS` w skrypcie, także dla pojedynczych tierów, np. mythrilowe T6 zbroi płytowej); dopisz tam nowy zestaw, jeśli jego poświata wyjdzie różowa lub fioletowa.
- Mikstury z przezroczystym szkłem (lista `GLASS_SHEETS`) mają usuwany różowy odcień, który zostawia prześwitująca magenta.
- Najpierw wygeneruj 2–3 zestawy na próbę (np. ruda, miecz, mikstura leczenia) i sprawdź, czy styl pasuje.

Kolejność metali w tierach: miedź, żelazo, kobalt, srebrzyt, gwiezdne żelazo, mythril.
Drewno: brzoza, sosna, dąb, cis, żelazodrzew, srebrny jesion.

## Surowce

### 1. log_t1–t6 · Kłody

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A short chopped tree log lying on its side, with visible bark and cut rings. The 6 tiers, in order: birch (pale white wood), pine (light yellow wood), oak (warm brown), yew (reddish-brown), ironwood (dark grey-brown, very dense), silver ash (pale silver-grey wood with a faint shimmer); bark color matches each wood.
```

### 2. stone_t1–t6 · Kamień

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A rough chunk of raw quarried stone. The 6 tiers, in order: limestone (pale cream), sandstone (warm sandy orange, layered), granite (speckled grey-pink), basalt (dark grey, columnar), marble (white with grey veins, polished spots), obsidian (glossy black volcanic glass with sharp edges).
```

### 3. ore_t1–t6 · Ruda

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A chunk of grey rock with metal ore crystals growing out of it. The 6 tiers, in order: copper ore (orange-brown crystals), iron ore (dull grey crystals), cobalt ore (deep blue crystals), silverite ore (bright silver crystals), stariron ore (violet-blue crystals with tiny star sparkles), mythril ore (pale silvery-blue crystals glowing softly from inside).
```

### 4. fiber_t1–t6 · Włókno

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A tied bundle of harvested fiber plant stalks. The 6 tiers, in order: flax (pale yellow-green stalks with small blue flowers), hemp (green-beige stalks), cotton (stems with fluffy white bolls), silver nettle (silvery-green serrated leaves), nightsilk (dark blue stalks with a silky sheen), starflax (white stalks with tiny glowing star-like flowers).
```

### 5. herb_t1–t6 · Zioła

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A small freshly picked bunch of a medicinal herb with flowers. The 6 tiers, in order: chamomile (white petals, yellow centers), sage (soft grey-green leaves), St John's wort (bright yellow star flowers), arnica (orange-yellow daisy flowers), moon yarrow (pale silver-white flower clusters glowing faintly), dragonbloom (fiery red-orange flower with ember-like petals).
```

### 6. hide_t1–t6 · Skóry surowe

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A folded raw animal hide with fur on one side, untanned, rough edges. The 6 tiers, in order: thin pale hide, light hide, medium brown hide, thick dark hide, tough hide with coarse fur, armored hide with hard scale-like patches.
```

## Materiały przetworzone

### 7. plank_t1–t6 · Deski

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A neat stack of three sawn wooden planks tied with a cord. The 6 tiers, in order: birch (pale white wood), pine (light yellow wood), oak (warm brown), yew (reddish-brown), ironwood (dark grey-brown, very dense), silver ash (pale silver-grey wood with a faint shimmer).
```

### 8. block_t1–t6 · Bloki kamienne

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A single cleanly cut rectangular building stone block. The 6 tiers, in order: limestone (pale cream), sandstone (warm sandy orange), granite (speckled grey-pink), basalt (dark grey), marble (polished white with grey veins), obsidian (glossy black glass block).
```

### 9. bar_t1–t6 · Sztabki

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A single smelted metal ingot (trapezoid bar) with a slight shine. The 6 tiers, in order: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly).
```

### 10. cloth_t1–t6 · Tkaniny

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A neatly rolled bolt of woven fabric. The 6 tiers, in order: linen (off-white), hemp cloth (coarse beige), cotton (clean white), nettle cloth (grey-green), nightsilk (deep midnight blue with a sheen), starlinen (white with tiny glowing star specks).
```

### 11. leather_t1–t6 · Skóra garbowana

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A rolled and tied piece of tanned leather. The 6 tiers, in order: thin pale leather, light tan leather, medium brown leather, thick dark brown leather, tough black-brown leather, armored leather with scale-like plates.
```

## Narzędzia

### 12. axe_t1–t6 · Siekiery

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A woodcutting axe, single blade, wooden handle, shown diagonally. The 6 tiers, in order: blade metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly); handles from plain wood to finely carved wood with metal fittings.
```

### 13. pickaxe_t1–t6 · Kilofy

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A mining pickaxe with a wooden handle, shown diagonally. The 6 tiers, in order: head metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly); handles from plain wood to carved wood with metal fittings.
```

### 14. sickle_t1–t6 · Sierpy

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A harvesting sickle with a curved blade and short wooden handle. The 6 tiers, in order: blade metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly).
```

### 51. skinning_knife_t1–t6 · Noże do skórowania

Dopisany po zestawach 1–50 (D-345). Arkusz posłuży też jako referencja do modeli noży w dłoni
(`tools/models/gen_held_items.py`), dlatego ostrze leży płasko do kamery i widać cały jego obrys. Cięcie:
`python3 tools/icons/slice_sheet.py concept-art/icon-sheets/skinning_knife.jpg skinning_knife`.

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A hunter's skinning knife, shown diagonally with the tip pointing to the upper right and the flat of the blade facing the viewer, so the whole outline of the blade is visible. It is a work tool, not a weapon: a short, wide, single-edged blade with a deep curved belly and an upswept tip, a straight thick spine with a small notch for the thumb, no crossguard (only a small metal bolster), and a stout handle a little longer than the blade, ending in a rounded pommel with a hole for a leather thong. The blade must look clearly different from a dagger: wider, curved, one edge only. The 6 tiers, in order, blade metal and handle wood: copper blade (warm orange-brown) with a plain pale birch handle; iron blade (dull grey) with a light yellow pine handle; cobalt blade (deep blue) with a warm brown oak handle and a leather thong; silverite blade (bright silver) with a reddish-brown yew handle and brass rivets; stariron blade (dark violet-blue metal with tiny star sparkles) with a dark grey-brown ironwood handle and engraved fittings; mythril blade (pale silvery-blue that glows softly) with a pale silver ash handle, fine carved runes and a small gem in the pommel.
```

## Broń

### 15. sword_t1–t6 · Miecze

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A one-handed sword, shown diagonally, blade pointing up-right. The 6 tiers, in order: blade and guard metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly); hilts get more ornate with each tier.
```

### 16. battleaxe_t1–t6 · Topory bojowe

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A two-handed double-headed battleaxe with two large crescent blades, much bigger and more warlike than a woodcutting axe, shown diagonally. The 6 tiers, in order: head metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly); long wooden haft gets more ornate with each tier.
```

### 17. hammer_t1–t6 · Młoty bojowe

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A heavy two-handed war hammer, shown diagonally. The 6 tiers, in order: head metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly).
```

### 18. dagger_t1–t6 · Sztylety

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A short dagger, shown diagonally. The 6 tiers, in order: blade metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly); leather-wrapped grip.
```

### 19. spear_t1–t6 · Włócznie

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A long spear with a leaf-shaped spearhead, shown diagonally across the cell. The 6 tiers, in order: spearhead metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly); shaft wood from plain to carved.
```

### 20. bow_t1–t6 · Łuki

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A recurve longbow with a string, shown vertically slightly tilted. The 6 tiers, in order: birch (pale white wood), pine (light yellow wood), oak (warm brown), yew (reddish-brown), ironwood (dark grey-brown, very dense), silver ash (pale silver-grey wood with a faint shimmer); later tiers have metal tips and engravings.
```

### 21. crossbow_t1–t6 · Kusze

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A crossbow seen from a three-quarter top view, loaded with a bolt. The 6 tiers, in order: stock wood: birch (pale white wood), pine (light yellow wood), oak (warm brown), yew (reddish-brown), ironwood (dark grey-brown, very dense), silver ash (pale silver-grey wood with a faint shimmer); metal parts go from copper to glowing mythril.
```

### 22. fire_staff_t1–t6 · Kostury ognia

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A wooden mage staff topped with a fire crystal and a small flame. The 6 tiers, in order: from a plain branch with a tiny ember to an ornate staff with a blazing orange-red crystal and swirling flames.
```

### 23. frost_staff_t1–t6 · Kostury mrozu

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A mage staff topped with an ice crystal and frost mist. The 6 tiers, in order: from a plain branch with a small ice shard to an ornate staff with a large glowing icy-blue crystal and snowflakes.
```

### 24. holy_staff_t1–t6 · Kostury świętości

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A holy mage staff topped with a golden sun emblem and soft light. The 6 tiers, in order: from a plain wooden staff with a small brass symbol to an ornate white-gold staff with a radiant halo.
```

### 25. nature_staff_t1–t6 · Kostury natury

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A living wooden druid staff with leaves and a green crystal. The 6 tiers, in order: from a twisted branch with a few leaves to an ornate living staff with flowers, vines and a glowing emerald crystal.
```

## Zbroje płytowe

### 26. plate_head_t1–t6 · Hełmy płytowe

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A plate armor knight helmet. The 6 tiers, in order: metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly); from a simple open helmet to an ornate closed helm with crest.
```

### 27. plate_chest_t1–t6 · Napierśniki płytowe

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A plate armor breastplate (chest piece) with shoulder plates. The 6 tiers, in order: metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly).
```

### 28. plate_hands_t1–t6 · Rękawice płytowe

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A pair of plate armor gauntlets. The 6 tiers, in order: metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly).
```

### 29. plate_feet_t1–t6 · Buty płytowe

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A pair of plate armor boots (sabatons with greaves). The 6 tiers, in order: metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly).
```

## Zbroje skórzane

### 30. leather_head_t1–t6 · Kaptury skórzane

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A leather hunter's hood. The 6 tiers, in order: thin pale leather, light tan leather, medium brown leather, thick dark brown leather, tough black-brown leather, armored leather with scale-like plates.
```

### 31. leather_chest_t1–t6 · Kurtki skórzane

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A leather armor jacket with straps and buckles. The 6 tiers, in order: thin pale leather, light tan leather, medium brown leather, thick dark brown leather, tough black-brown leather, armored leather with scale-like plates.
```

### 32. leather_hands_t1–t6 · Rękawice skórzane

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A pair of leather gloves. The 6 tiers, in order: thin pale leather, light tan leather, medium brown leather, thick dark brown leather, tough black-brown leather, armored leather with scale-like plates.
```

### 33. leather_feet_t1–t6 · Buty skórzane

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A pair of medieval fantasy leather boots, ankle to mid-calf high, soft hand-stitched leather with a folded cuff, closed with wrapped leather straps or toggles. Medieval, not modern: no shoelaces, no metal eyelets, no rubber or chunky soles, thin flat leather sole. The 6 tiers, in order: thin pale leather, light tan leather, medium brown leather, thick dark brown leather, tough black-brown leather, armored leather with scale-like plates.
```

## Szaty maga

### 34. cloth_head_t1–t6 · Kaptury maga

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A soft cloth mage cowl with a long pointed tip and embroidered edges, clearly woven fabric, not leather. The 6 tiers, in order: linen (off-white), hemp cloth (coarse beige), cotton (clean white), nettle cloth (grey-green), nightsilk (deep midnight blue with a sheen), starlinen (white with tiny glowing star specks); embroidery grows richer with each tier.
```

### 35. cloth_chest_t1–t6 · Szaty maga

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A long mage robe. The 6 tiers, in order: linen (off-white), hemp cloth (coarse beige), cotton (clean white), nettle cloth (grey-green), nightsilk (deep midnight blue with a sheen), starlinen (white with tiny glowing star specks); embroidery and trims grow richer with each tier.
```

### 36. cloth_hands_t1–t6 · Rękawice maga

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A pair of cloth mage gloves. The 6 tiers, in order: linen (off-white), hemp cloth (coarse beige), cotton (clean white), nettle cloth (grey-green), nightsilk (deep midnight blue with a sheen), starlinen (white with tiny glowing star specks).
```

### 37. cloth_feet_t1–t6 · Sandały maga

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A pair of mage sandals with cloth wraps. The 6 tiers, in order: linen (off-white), hemp cloth (coarse beige), cotton (clean white), nettle cloth (grey-green), nightsilk (deep midnight blue with a sheen), starlinen (white with tiny glowing star specks).
```

## Druga ręka i plecy

### 38. shield_t1–t6 · Tarcze

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A round-topped heater shield, front view, slightly turned. The 6 tiers, in order: from a plain wooden shield with copper rim to an ornate mythril shield; metal: copper (warm orange-brown), iron (dull grey), cobalt (deep blue), silverite (bright silver), stariron (dark violet-blue metal with tiny star sparkles), mythril (pale silvery-blue that glows softly).
```

### 39. book_t1–t6 · Księgi

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A closed magic tome. The 6 tiers, in order: from a plain leather-bound book to an ornate grimoire with metal corners, gems and faint glowing runes.
```

### 40. torch_t1–t6 · Pochodnie

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A burning hand torch, shown upright. The 6 tiers, in order: from a simple stick with cloth wrap to an ornate metal-bound torch with a bright magical flame.
```

### 41. cape_t1–t6 · Peleryny

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A neatly folded cloak lying flat as a single stacked bundle of fabric, the round metal clasp and a short piece of chain resting on top of the fold; it is an empty piece of cloth, not worn: no body, no mannequin, no dress, no robe, no sleeves, no hood shape, nothing inside it. The 6 tiers, in order: linen (off-white), hemp cloth (coarse beige), cotton (clean white), nettle cloth (grey-green), nightsilk (deep midnight blue with a sheen), starlinen (white with tiny glowing star specks); clasps and trims grow richer each tier.
```

Wariant: peleryna rozłożona płasko, widok z góry (zamiast złożonej). Wstaw tę linię zamiast linii `Item:` powyżej:

```
Item: A cloak laid out completely flat on the ground, seen from directly above (top-down view, not three-quarter), spread open as one wide half-circle of fabric, the clasp with a short chain at the top center of the straight edge, the hood laid flat and empty above it; it is an empty piece of cloth, not worn: no body, no mannequin, no dress, no robe, no sleeves, no shoulders, nothing inside it, no fabric folded over the front. The 6 tiers, in order: linen (off-white), hemp cloth (coarse beige), cotton (clean white), nettle cloth (grey-green), nightsilk (deep midnight blue with a sheen), starlinen (white with tiny glowing star specks); clasps and trims grow richer each tier.
```

### 42. backpack_t1–t6 · Plecaki

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A travel backpack with straps and a bedroll. The 6 tiers, in order: thin pale leather, light tan leather, medium brown leather, thick dark brown leather, tough black-brown leather, armored leather with scale-like plates; more pockets and metal buckles each tier.
```

## Mikstury

### 43. potion_heal_t1–t6 · Mikstury leczenia

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A glass potion bottle filled with glowing red liquid, cork stopper. The 6 tiers, in order: from a small plain vial to a large ornate crystal flask with metal filigree; the liquid glows brighter each tier.
```

### 44. potion_energy_t1–t6 · Mikstury energii

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A glass potion bottle filled with glowing blue liquid, cork stopper. The 6 tiers, in order: from a small plain vial to a large ornate crystal flask; the liquid glows brighter each tier.
```

### 45. potion_resist_t1–t6 · Mikstury odporności

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A glass potion bottle filled with glowing amber-gold liquid. The 6 tiers, in order: from a small plain vial to a large ornate crystal flask; brighter each tier.
```

### 46. potion_might_t1–t6 · Mikstury siły

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A glass potion bottle filled with glowing deep orange liquid. The 6 tiers, in order: from a small plain vial to a large ornate crystal flask; brighter each tier.
```

### 47. potion_swift_t1–t6 · Mikstury szybkości

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A glass potion bottle filled with glowing bright green liquid with small bubbles. The 6 tiers, in order: from a small plain vial to a large ornate crystal flask; brighter each tier.
```

### 48. potion_cleanse_t1–t6 · Mikstury oczyszczenia

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A glass potion bottle filled with glowing clear white-cyan liquid. The 6 tiers, in order: from a small plain vial to a large ornate crystal flask; brighter each tier.
```

## Wierzchowce

### 49. horse_t1–t6 · Konie

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A riding horse with a saddle, side three-quarter view, whole animal visible. The 6 tiers, in order: a plain brown farm horse with a simple saddle, then better horses with richer tack and barding, up to a majestic white warhorse with mythril barding that glows softly.
```

### 50. ox_t1–t6 · Woły

```
Game item icon sheet for a stylized fantasy MMO with a crafting economy. Exactly 6 separate icons arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2. Order: top row left to right = tier 1, 2, 3; bottom row left to right = tier 4, 5, 6. Each icon: one single object, centered, filling about 80% of its cell, three-quarter view, hand-painted stylized look with a slightly low-poly feel, bold readable silhouette, thin dark outline, soft light from the top-left, rich but not oversaturated colors. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no shadow on the background, no frames, no borders, no grid lines, no text, no numbers, no letters. All 6 icons share the same style, camera angle, scale and lighting. Higher tiers look clearly more valuable: tier 1 plain and simple, tier 6 ornate, precious and magical.
Item: A pack ox carrying bags, side three-quarter view, whole animal visible. The 6 tiers, in order: a plain ox with one sack, then bigger oxen with more bags and better harness, up to a huge armored ox with ornate mythril-trimmed harness.
```
