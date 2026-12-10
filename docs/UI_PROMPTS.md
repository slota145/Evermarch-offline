# Prompty do elementów UI (Gemini)

Styl wg `concept-art/ui/ui_kit_reference.jpg` i `concept-art/ui/character_select_reference.jpg`:
ciepłe drewno, pergamin, kute okucia, złote zdobienia, ciemny kamień.

Jak używać:
- Każdy prompt daje arkusz 3 × 2 elementów na magentowym tle (jak ikony przedmiotów).
- Elementy są puste (bez napisów i ikon), proste i symetryczne, bo gra rozciąga je jako 9-slice
  (rogi zostają, boki i środek się rozciągają).
- Arkusz zapisz w `concept-art/ui-sheets/<nazwa>.jpg`, potnij `python3 tools/ui/slice_ui.py <arkusz> <nazwa>`
  (nazwy elementów w `SHEETS` skryptu), potem `godot --headless --path game -s ../tools/ui/build_theme.gd`.

## 1. ui_frames · Ramki okien i paneli

```
Game UI asset sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, warm wood, parchment, forged iron and gold trim, thin dark outline, soft light from the top-left. Exactly 6 separate UI elements arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2, each element centered in its cell with a clear gap around it. Every element is seen perfectly straight from the front (orthographic, no perspective, no tilt), perfectly symmetric left-right and top-bottom, with straight edges, empty: no text, no letters, no numbers, no icons, no symbols. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no drop shadow, no grid lines, no frames around the cells.
Elements, top row left to right: 1) a large square window frame: thick dark wooden border with forged iron corner brackets and rivets, the inside filled with plain light parchment; 2) a large square panel: dark grey carved stone border with small gold corner ornaments, the inside filled with plain dark slate; 3) a large square card: plain light parchment with a thin gold border and small gold corner flourishes.
Bottom row left to right: 4) a wide horizontal title plaque: dark wood with an iron rim and small gold end caps, empty; 5) a small square tooltip box: very dark brown inside with a thin gold border; 6) a small round close button: red enamel disc in an iron ring with a white X cross.
```

## 2. ui_buttons · Przyciski

```
Game UI asset sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, warm wood, parchment, forged iron and gold trim, thin dark outline, soft light from the top-left. Exactly 6 separate UI elements arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2, each element centered in its cell with a clear gap around it. Every element is seen perfectly straight from the front (orthographic, no perspective, no tilt), perfectly symmetric left-right and top-bottom, with straight edges, empty: no text, no letters, no numbers, no icons, no symbols. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no drop shadow, no grid lines, no frames around the cells.
Each element is the same wide rectangular game button (about 4 times wider than tall) with slightly cut corners, a raised bevelled face and a metal rim; all 6 have exactly the same shape and size, only the material changes. Top row left to right: 1) polished gold face with a darker gold rim; 2) warm brown wood face with a bronze rim; 3) emerald green enamel face with a gold rim. Bottom row left to right: 4) deep red enamel face with an iron rim; 5) grey stone face with an iron rim; 6) dark steel-blue face with a silver rim.
```

## 3. ui_slots · Sloty, zakładki, paski

```
Game UI asset sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, warm wood, parchment, forged iron and gold trim, thin dark outline, soft light from the top-left. Exactly 6 separate UI elements arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2, each element centered in its cell with a clear gap around it. Every element is seen perfectly straight from the front (orthographic, no perspective, no tilt), perfectly symmetric left-right and top-bottom, with straight edges, empty: no text, no letters, no numbers, no icons, no symbols. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no drop shadow, no grid lines, no frames around the cells.
Top row left to right: 1) an empty square inventory slot: grey stone frame with a bevel, darker recessed inside; 2) the same square inventory slot but with a glowing gold frame (selected state); 3) a round empty medallion: bronze ring with rivets around a dark recessed center, for a round icon button.
Bottom row left to right: 4) a menu tab, active state: parchment-colored tab with rounded top corners and a gold rim, flat bottom edge; 5) the same menu tab, inactive state: darker brown-grey with an iron rim; 6) a long empty horizontal progress bar frame: iron rim with small rivets and a dark recessed groove inside, about 8 times wider than tall.
```

## 4. bg_tavern_landscape · Tło ekranu postaci (poziom)

Pełny obraz (bez magenty). Postać 3D gra stawia na środku podestu, panele UI zasłaniają boki.

```
Background illustration for the character selection screen of a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich but not oversaturated colors, wide landscape format 16:9. Interior of a cozy medieval tavern seen straight from the front at eye level, symmetric composition: a large stone fireplace with a warm crackling fire in the back center, a wooden mantel with a few mugs and candles, dark timber beams and a plank ceiling, iron candle chandeliers, red heraldic banners hanging on both sides of the fireplace, round wooden shields on the walls, barrels, tables and stools pushed to the far left and right edges. In the lower center: an empty round stone podium with two low steps, lit warmly by the fire, standing on worn wooden floorboards with a dark red rug. The podium is completely empty, no character, no people, no creatures anywhere. The left third and right third of the image are calmer and slightly darker (UI panels will cover them); the center is the brightest part. Soft warm firelight, gentle depth of field on the far background. No text, no letters, no logos, no UI, no frames.
```

## 5. bg_tavern_portrait · Tło ekranu postaci (pion)

```
Background illustration for the character selection screen of a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich but not oversaturated colors, tall portrait format 9:16. Interior of a cozy medieval tavern seen straight from the front at eye level, symmetric composition: a large stone fireplace with a warm crackling fire in the upper center, a wooden mantel with a few mugs and candles, dark timber beams, an iron candle chandelier at the top, red heraldic banners on both sides of the fireplace, barrels and stools at the edges. In the middle of the image: an empty round stone podium with two low steps, lit warmly by the fire, on worn wooden floorboards with a dark red rug. The podium is completely empty, no character, no people, no creatures anywhere. The bottom third of the image is calmer and darker floor (UI panels will cover it); the center is the brightest part. Soft warm firelight, gentle depth of field on the far background. No text, no letters, no logos, no UI, no frames.
```
