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

## HUD (koncept: `concept-art/ui/hud_reference.jpg`)

### 6. hud_frames · Ramki HUD

```
Game UI asset sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, warm wood, parchment, forged iron and gold trim, thin dark outline, soft light from the top-left. Exactly 6 separate UI elements arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2, each element centered in its cell with a clear gap around it. Every element is seen perfectly straight from the front (orthographic, no perspective, no tilt), perfectly symmetric left-right, empty: no text, no letters, no numbers, no portraits, no maps. Background: flat solid pure magenta (#FF00FF) everywhere, also inside the hollow rings; no gradient, no drop shadow, no grid lines.
Elements, top row left to right: 1) a round portrait frame: thick dark iron ring with gold trim and four small spikes, the hole in the middle is flat magenta; 2) a large round minimap frame like a compass: thick bronze and stone ring with a red gem pointer at the top and three small arrow points at left, right and bottom, the hole in the middle is flat magenta; 3) a small red heraldic shield badge with a gold rim, empty.
Bottom row left to right: 4) a very wide zone title banner: light parchment plaque with pointed gold ends and a small gold diamond on top, empty, about 6 times wider than tall; 5) a very long ornate action bar frame: dark forged iron with curled ends and a small gold diamond on top, the inside is a dark recessed slate strip, about 8 times wider than tall; 6) a small wide name plate: light parchment with a thin gold rim, about 4 times wider than tall.
```

### 7. hud_icons_1 · Ikony przycisków (1)

```
Game UI icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel. Exactly 6 separate symbols arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2, each symbol centered in its cell, filling about 70% of it. Every symbol is a simple, bold, instantly readable emblem carved from pale ivory-beige stone, slightly raised with a soft bevel, a thin dark brown outline and a subtle warm shadow inside the carving, seen straight from the front, all 6 in exactly the same style, size and lighting. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no drop shadow, no square tiles or frames behind the symbols, no grid lines, no text, no letters, no numbers.
Icons, top row left to right: 1) a traveller's backpack (bag); 2) a folded treasure map (world map); 3) a crossed hammer and pickaxe (crafting). Bottom row left to right: 4) a horse head (mount); 5) an open hand reaching to grab (interact); 6) three horizontal bars (main menu).
```

### 8. hud_icons_2 · Ikony przycisków (2)

```
Game UI icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel. Exactly 6 separate symbols arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2, each symbol centered in its cell, filling about 70% of it. Every symbol is a simple, bold, instantly readable emblem carved from pale ivory-beige stone, slightly raised with a soft bevel, a thin dark brown outline and a subtle warm shadow inside the carving, seen straight from the front, all 6 in exactly the same style, size and lighting. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no drop shadow, no square tiles or frames behind the symbols, no grid lines, no text, no letters, no numbers.
Icons, top row left to right: 1) a merchant's balance scale (market); 2) two standing figures side by side (party); 3) a rolled scroll with a wax seal (contracts). Bottom row left to right: 4) a small house with a hammer (construction); 5) an open spell book (skills); 6) a cog wheel (settings).
```

### Ikony umiejętności

Kolejność na arkuszu = kolejność w `data/combat.json` (atak podstawowy, potem Q, W, E, R, F).

### 9. skills_sword · Miecz

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a steel sword swinging in a short bright arc; 2) Slash: a wide glowing slash trail left by a sword; 3) Bleeding cut: a sword cut with red blood drops flying. Bottom row left to right: 4) Charge: an armored knight rushing forward sword first, motion streaks and dust; 5) Whirlwind: a sword spinning in a whirlwind of steel arcs; 6) Cleave: a heavy overhead sword blow splitting the ground.
```

### 10. skills_bow · Łuk

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a wooden bow loosing an arrow; 2) Quick shot: two fast arrows in flight with speed streaks; 3) Poison arrow: an arrow with a dripping green poisoned tip. Bottom row left to right: 4) Leap back: an archer leaping backwards holding a bow, dust cloud; 5) Crippling shot: an arrow trailing heavy iron shackles and chains; 6) Arrow rain: many arrows falling from a dark sky in a dense volley.
```

### 11. skills_fire · Kostur ognia

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a small fire spark shooting from a staff tip; 2) Fire bolt: a blazing fireball flying forward; 3) Ignite: a burning torch-like flame engulfing an armored figure. Bottom row left to right: 4) Ring of fire: a ring of flames burning on the ground; 5) Wall of flames: a tall roaring wall of fire; 6) Meteor: a flaming meteor crashing down from the sky.
```

### 12. skills_holy · Kostur światła

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a small golden orb of light; 2) Heal: an open hand glowing with warm golden healing light; 3) Renew: a golden leaf with soft spiralling light motes (healing over time). Bottom row left to right: 4) Light shield: a translucent golden dome of light; 5) Holy flash: a blinding burst of white-gold light; 6) Great heal: a large radiant star burst with light rays pouring down from above.
```

### 13. skills_battleaxe · Topór bojowy

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a double-headed battle axe swinging; 2) Chop: a heavy downward axe chop with impact sparks; 3) Rend: an axe blade leaving three deep red claw-like gashes. Bottom row left to right: 4) Axe leap: a warrior leaping high with an axe raised overhead; 5) Battle cry: a war horn blasting golden sound waves; 6) Carnage: a furious spinning axe with blood-red trails.
```

### 14. skills_dagger · Sztylet

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a short dagger strike; 2) Stab: a dagger thrust with a bright spark at the tip; 3) Poisoned blade: a dagger dripping green poison. Bottom row left to right: 4) Shadow step: a hooded figure dashing forward in a trail of dark smoke; 5) Vanish: an empty hooded cloak dissolving into black smoke; 6) Flurry: several dagger slashes striking at once, crossing slash marks.
```

### 15. skills_spear · Włócznia

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a spear thrusting forward; 2) Thrust: a spear tip piercing forward with a shockwave ring; 3) Pin: a spear stuck into the ground with iron chains wrapped around it. Bottom row left to right: 4) Vault: a warrior pole-vaulting over a planted spear; 5) Sweep: a spear sweeping in a wide low arc, kicking up dust; 6) Skewer: a long spear piercing through several wooden shields in a line.
```

### 16. skills_crossbow · Kusza

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a crossbow firing a bolt; 2) Heavy bolt: a large iron crossbow bolt with a shock trail; 3) Explosive bolt: a bolt bursting in an explosion of fire and debris. Bottom row left to right: 4) Roll: a cloaked figure rolling sideways in a cloud of dust; 5) Net: a weighted rope net flying wide open; 6) Sniper shot: a bolt flying far with a long straight trail of light toward a distant target.
```

### 17. skills_frost · Kostur mrozu

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a small glowing ice crystal; 2) Ice shard: a sharp ice shard flying forward; 3) Frost spikes: jagged ice spikes erupting from the ground. Bottom row left to right: 4) Frost nova: a ring of frost exploding outward; 5) Ice barrier: a shield of thick blue ice crystals; 6) Blizzard: a swirling storm of snow and ice shards.
```

### 18. skills_nature · Kostur natury

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a glowing green seed shot; 2) Bloom: a white and yellow flower blooming with green healing light; 3) Thorns: a thick thorny vine with sharp spikes. Bottom row left to right: 4) Entangling roots: roots bursting from the ground and twisting upward; 5) Barkskin: a fist covered in tough wooden bark; 6) Rejuvenation: green leaves spiralling around a glowing heart of light.
```

### 19. skills_hammer · Młot bojowy

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) basic attack: a heavy war hammer swinging; 2) Smash: a war hammer smashing down with bright sparks; 3) Quake: the ground cracking open in a shockwave. Bottom row left to right: 4) Ram: a warrior ramming forward shoulder first, motion streaks; 5) Guard: a war hammer held crosswise in front of a glowing blue barrier; 6) Ground slam: a hammer hitting the ground, a circular shockwave of flying rocks.
```

### 20. skills_armor · Zbroja płytowa i skórzana

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 6 separate square icons arranged in a 3 x 2 grid, aspect ratio 3:2; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 6 share the same style, camera distance and lighting.
Icons, top row left to right: 1) Steadfast: a steel helmet glowing with a golden aura of resolve; 2) Shield wall: a large tower shield with a protective wall of light; 3) Rush: armored steel boots charging forward with dust and motion streaks. Bottom row left to right: 4) Focus: a sharp eye with concentric focus rings; 5) Second wind: a swirling gust of green wind around a glowing heart; 6) Sprint: leather boots running fast with wind streaks.
```

### 21. skills_cloth · Szata materiałowa

```
Game skill icon sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich saturated colors, dramatic lighting, bold readable shapes. Exactly 3 separate square icons in one row, aspect ratio 3:1; each icon is a square painting with straight edges and slightly rounded corners, filling about 85% of its cell, and the icons are separated by wide gaps of flat solid pure magenta (#FF00FF). Each icon shows one ability as a dynamic close-up motif on its own dark painted background (deep browns, blues or greens; never magenta or pink inside the icons). No frames, no borders, no text, no letters, no numbers. All 3 share the same style, camera distance and lighting.
Icons left to right: 1) Meditate: a hooded mage head in calm meditation with blue mana swirls; 2) Barrier: a shimmering blue magic sphere; 3) Blink: a figure teleporting between two bursts of blue sparkles.
```

### 22. portraits_1 · Portrety postaci (1)

Do wyboru w kreatorze; trafiają w ramkę portretu w HUD i na karty postaci.

```
Character portrait sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich but not oversaturated colors, warm soft light from the top-left. Exactly 6 separate round portraits arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2; each portrait is a filled circle painting about 85% of its cell, separated by wide gaps of flat solid pure magenta (#FF00FF). Each circle shows one adventurer's head and shoulders, three-quarter view facing slightly left, looking at the viewer, centered, on a dark warm brown painted background inside the circle (never magenta or pink inside). All 6 share exactly the same style, framing, size and lighting, and wear simple medieval traveller clothes (linen shirt, leather collar, plain cloak). No frames, no rings, no borders, no text, no letters, no numbers.
Portraits, top row left to right: 1) a young man with short brown hair and light stubble; 2) a young woman with long auburn hair in a braid; 3) a grizzled older man with a grey beard and a scar over one eyebrow. Bottom row left to right: 4) a woman with dark skin and short black curly hair; 5) a stocky man with a bald head and a thick red beard; 6) a young woman with blond hair tied up and freckles.
```

### 23. portraits_2 · Portrety postaci (2)

```
Character portrait sheet for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich but not oversaturated colors, warm soft light from the top-left. Exactly 6 separate round portraits arranged in a 3 x 2 grid of equal square cells, aspect ratio 3:2; each portrait is a filled circle painting about 85% of its cell, separated by wide gaps of flat solid pure magenta (#FF00FF). Each circle shows one adventurer's head and shoulders, three-quarter view facing slightly left, looking at the viewer, centered, on a dark warm brown painted background inside the circle (never magenta or pink inside). All 6 share exactly the same style, framing, size and lighting, and wear simple medieval traveller clothes (linen shirt, leather collar, plain cloak). No frames, no rings, no borders, no text, no letters, no numbers.
Portraits, top row left to right: 1) a man with dark skin, a shaved head and a short black beard; 2) an older woman with silver hair in a bun and kind eyes; 3) a lean young man with long black hair tied back. Bottom row left to right: 4) a woman with olive skin and wavy dark brown hair; 5) a broad-shouldered young man with messy blond hair; 6) a woman with pale skin, short red hair and a nose ring.
```

### 24. bg_menu_landscape · Tło menu głównego (poziom)

Zapisz jako `bg_menu_landscape.jpg`. Lewa część obrazu jest spokojna, bo tam stoi menu.

```
Wide painted key art for the main menu of a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, warm golden-hour light, soft atmospheric depth, aspect ratio 16:9. A sweeping vista seen from a grassy hilltop: in the middle distance a walled medieval market town with timber-framed houses, red and blue roofs, towers with banners and a stone keep; a river with a stone bridge winds past it; a dirt road with a small merchant caravan of an ox cart and a rider leads toward the town gate; forests, rolling fields and far blue mountains with snowy peaks under a big sky with warm clouds. The left third of the image is calm and darker (the shaded slope of the hill and open sky) with no important details, so a menu can sit on top of it; the town and the most interesting details are in the right two thirds. No characters close to the camera, no text, no letters, no logo, no UI.
```

### 25. bg_menu_portrait · Tło menu głównego (pion)

Zapisz jako `bg_menu_portrait.jpg`. Górna i dolna część są spokojne, bo tam stoją tytuł i menu.

```
Tall painted key art for the main menu of a stylized fantasy MMO on a phone, hand-painted style with a slightly low-poly feel, warm golden-hour light, soft atmospheric depth, aspect ratio 9:16. A vista seen from a grassy hilltop: in the middle of the image a walled medieval market town with timber-framed houses, red and blue roofs, towers with banners and a stone keep, a river with a stone bridge and a dirt road with a small merchant caravan leading to the gate; forests and far blue mountains behind it. The top fifth is calm open sky with warm clouds, and the bottom third is a calm, darker shaded grassy slope with no important details, so a title and a menu can sit on top of them. No characters close to the camera, no text, no letters, no logo, no UI.
```

### 26. logo · Logo „EVERMARCH”

Zapisz jako `logo.jpg`. Tło magentowe, wytniemy je jak elementy UI. Sprawdź pisownię liter: generator czasem je myli.

```
Game logo for a stylized fantasy MMO called EVERMARCH, hand-painted style with a slightly low-poly feel, aspect ratio 16:9. The word "EVERMARCH" in large, bold, slightly flared serif capital letters made of polished warm gold with a forged look, a thick dark brown outline, a subtle bevel and soft light from the top-left; all nine letters clearly spelled E-V-E-R-M-A-R-C-H on one straight line. Above the middle of the word sits a small heraldic crest: a dark steel shield with a gold rim showing a golden castle tower, with a sword and a pickaxe crossed behind the shield. Below the word, a thin gold ornamental line with a small diamond in the middle. The whole logo is centered, seen straight from the front, perfectly symmetric, filling about 80% of the width. Background: flat solid pure magenta (#FF00FF) everywhere, no gradient, no glow, no drop shadow, no other text, no letters other than EVERMARCH.
```

### 27. app_icon · Ikona aplikacji (APK)

Zapisz jako `app_icon.jpg`. Kwadrat z pełnym tłem (bez przezroczystości). Telefon przycina ikonę do koła lub zaokrąglonego kwadratu, więc ważne rzeczy są tylko w środku.

```
Mobile app icon for a stylized fantasy MMO, hand-painted style with a slightly low-poly feel, rich warm colors, square aspect ratio 1:1, full-bleed painting with no transparent areas and no rounded corners. In the center a heraldic crest: a dark steel shield with a thick gold rim showing a golden castle tower with a small red banner on top, with a sword and a pickaxe crossed behind the shield, crisp dark outline, soft light from the top-left, a gentle golden glow around the crest. Background: a warm golden-hour sky fading into soft distant blue mountains and green hills at the bottom, simple and slightly blurred so the crest stands out. The crest, including the sword and pickaxe, fits entirely inside the central 60% of the image; nothing important near the edges. No text, no letters, no frame, no border.
```
