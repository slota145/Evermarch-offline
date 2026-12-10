# Modele generowane skryptem (Blender)

Modele obiektów nieożywionych powstają z kodu: skrypt Blendera jest źródłem, `.glb` w
`game/assets/models/` to wynik (commitowany). Zobacz D-165–D-167 w `docs/DECISIONS.md`.

```
blender -b -P tools/models/gen_ore_node.py -- game/assets/models/ore_node.glb
# z arkuszem podglądu (Cycles CPU, ~20 s):
blender -b -P tools/models/gen_ore_node.py -- game/assets/models/ore_node.glb --render /tmp/ore_sheet.png
```

Po zmianie `.glb` uruchom `godot --headless --path game --import`.

| Plik | Części | Trójkąty |
|---|---|---|
| `ore_node.glb` | `{Small,Medium,Large}_{Base,OreA,OreB,Chips}` | ~480 / ~670 / ~840 |

Konwencje: płaskie cieniowanie, kolory w kolorach wierzchołków (atrybut `Col`, bez UV i tekstur),
jeden materiał na obiekt (`Rock` / `Ore`) – w grze materiały i tak podmienia kod.
