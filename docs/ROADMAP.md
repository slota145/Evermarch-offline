# Roadmapa Evermarch

Zasada: **małe kroki, zawsze grywalnie.** Najpierw greybox (szare bryły, placeholdery), potem
stopniowe pogłębianie systemów, a grafika i szlif na końcu każdego obszaru.
Każdy punkt `- [ ]` to porcja pracy na jedną sesję lub mniej. Po zrobieniu odhaczamy `- [x]`.

Legenda: 🟦 fundament techniczny · 🟩 rozgrywka · 🟨 gospodarka · 🟥 symulowani gracze · 🟪 świat

---

## M0: Fundament projektu 🟦
Cel: pusty, ale poprawnie skonfigurowany projekt, który buduje się na Androida i PC.

- [x] Repo: README, CLAUDE.md, GDD, roadmapa, decyzje, pytania otwarte, grafiki koncepcyjne
- [x] Projekt Godot 4.7 w `game/` (renderer Mobile, struktura folderów z CLAUDE.md)
- [x] Ustawienia okna: obsługa pionu i poziomu (`sensor` orientation), skalowanie UI (`ScreenLayout`)
- [x] Framework testów (własny, lekki runner) + pierwsze testy
- [x] CI (GitHub Actions): testy headless przy każdym pushu
- [x] CI: eksport APK (debug) i build Windows/Linux jako artefakty
- [x] Wersjonowanie (`version` w projekcie + numer buildu z CI)
- [x] Szkielet autoloadów: `EventBus`, `GameClock`, `Log`, `BuildInfo`, `ScreenLayout`
- [x] Szkielet trybu deweloperskiego: nakładka FPS + konsola (help, version, timescale, pause, fps, clear, quit)
- [x] Scena startowa (greybox) do sprawdzenia renderowania i orientacji na telefonie

## M1: Greybox, chodzenie po świecie 🟩
Cel: postać chodzi po szarym terenie na telefonie i PC.

- [x] Scena testowa: płaski teren 120×120 m, ~140 drzew i skał, miasto z murami i bramą (kostki)
- [x] Postać-kapsuła: ruch WSAD + klik/przytrzymanie, by iść (navmesh wypiekany w locie, `PathFollower`)
- [x] Wirtualny joystick na dotyk (wbudowany `VirtualJoystick` z Godota 4.7) + tap, by iść, przeciąganie = obrót, szczypanie = zoom
- [x] Kamera z góry 3/4: zoom (kółko, +/-, szczypanie), obrót (Q/E, PPM, przeciąganie), płynne podążanie; kąt w ustawieniach
- [x] HUD-szkielet w dwóch układach (pion / poziom) przełączanych w locie, z bezpiecznym obszarem (notch)
- [x] Menu główne: Nowa gra / Kontynuuj (od M2) / Ustawienia / Wyjście
- [x] Menu pauzy (Esc / ☰) i ustawienia: język PL/EN, skala UI, kąt kamery, joystick
- [x] Tłumaczenia PL/EN (`game/i18n/strings.csv`), zapis ustawień w `user://settings.cfg`
- [x] Komendy dev: `tp`, `speed`, `pos`

## M2: Pierwsza pętla, zbieraj → przetwarzaj → wytwarzaj 🟨
- [x] System przedmiotów oparty na danych (`ItemDef`: id, tier, waga, stack, kategoria) – `game/data/*.json`
- [x] Torba (30 slotów, waga, udźwig 120 kg; przeciążenie spowalnia do 30%)
- [x] Węzły surowców (drzewo, skała, ruda; T1–T3, wyższe tiery dalej od miasta): zbieranie z paskiem postępu, wyczerpanie, odnawianie
- [x] Pływające napisy „+1 Ruda żelaza T1”
- [x] Rafinacja w budynkach (huta, tartak, kamieniarz; T2+ wymaga materiału niższego tieru) i warsztat z narzędziami
- [x] Narzędzia zbierackie T1–T3 jako wymóg tieru surowca (lepsze narzędzie = szybciej)
- [x] Zapis/odczyt świata (wersjonowany JSON, migracje, autozapis co 60 s, przy menu, wyjściu i zejściu aplikacji w tło)
- [x] Tryb dev: `give`, `items`, `clearbag`, `resetnodes`, `save`, `wipesave`
- [x] Klikalne menu deweloperskie (przycisk DEV): przedmioty, narzędzia, teleporty, czas, zapis; konsola tekstowa jako opcja

## M3: Auto-aktualizacja i testy na telefonie 🟦
Wcześnie, bo ułatwia testowanie każdego następnego etapu na telefonie.
- [x] Pipeline wydań: każdy push do `main` buduje APK podpisany stałym kluczem i publikuje GitHub Release `b<N>` (APK, Windows, Linux, `latest.json`); trzymamy 10 ostatnich
- [x] Ekran „Aktualizacje” w menu: sprawdź wersję → pobierz (postęp, SHA-256) → zainstaluj; kropka przy przycisku, gdy jest nowa wersja
- [x] Instalacja bez pluginu: `OS.shell_open` + wbudowany FileProvider Godota; uprawnienie `REQUEST_INSTALL_PACKAGES` w presecie
- [x] Changelog w grze (lista commitów od poprzedniego wydania)

## M4: Rynek (bez symulowanych graczy) 🟨 ✅
- [x] Księga zleceń per miasto: kupno/sprzedaż, dopasowywanie, prowizja, wygasanie
- [x] UI rynku (mobile-friendly): szybka sprzedaż, zlecenia, historia cen
- [x] „Fałszywi” uczestnicy rynku (generator zleceń) jako tymczasowa płynność
- [x] Tryb dev: podgląd księgi zleceń i wykres cen

## M5: Symulowani gracze v1 🟥
- [ ] Model agenta (profil, archetyp, cechy, majątek, ekwipunek, specjalizacje)
- [ ] Utility AI: wybór celu (zbieraj / sprzedaj / crafting / odpocznij)
- [ ] Agenci 3D w pobliżu gracza: chodzą, zbierają z tych samych węzłów, wracają do miasta
- [ ] Agenci składają zlecenia na rynku, więc ceny zaczynają żyć (zastępują generator z M4)
- [ ] LOD symulacji: pełny / uproszczony / statystyczny
- [ ] Symulacja „w tle” przy przyspieszonym czasie (headless test ekonomii: 30 dni w kilka sekund)
- [ ] Tryb dev: inspektor agenta (cel, ekwipunek, portfel), lista agentów, przyspieszenie czasu

## M6: Postacie i sloty 🟩 ✅
- [x] Kreator postaci (greybox: imię, kolor, prosta sylwetka)
- [x] Wiele slotów postaci w jednym świecie (4 sloty, wspólne srebro i magazyn)
- [x] Nieaktywne postaci gracza jako agenci w świecie (ustawienie zajęcia: odpoczywa / drewno / kamień / ruda; urobek do magazynu na rynku)
- [x] System party: zapraszanie agentów (za darmo lub za srebro/h) i własnych postaci, podążanie, wspólne zbieranie obok lidera, przejmowanie/kupno z ich toreb
- [ ] Później: wspólne cele bojowe w party (M7), więcej ustawień zachowania (handel, wytwarzanie)

## M7a: Walka 🟩 ✅
- [x] Statystyki, obrażenia, leczenie, efekty (dane: `combat.json`)
- [x] Ekwipunek: broń + głowa/tułów/stopy; 4 bronie (miecz, łuk, kostur ognia, kostur światła) i 3 typy zbroi (płyty, skóra, szata), T1–T3, wytwarzane w zbrojowni
- [x] Umiejętności z broni (wybór skilli na slot Q/W), E i umiejętności zbroi, cooldowny, energia, przyciski dotykowe (tap = auto-cel, przeciągnięcie = celowanie), klawisze 1–6 celują myszką
- [x] Telegrafy ataków obszarowych (kręgi/stożki/linie na ziemi)
- [x] Potwory PvE: wilk, dzik, bandyta (greybox, T1–T3), respawn, loot (skóry, tkaniny, srebro)
- [x] Śmierć i odrodzenie w mieście (bez kar do czasu stref)

## M7b: Śmierć, strefy i walczący agenci 🟩
- [x] Specjalizacje bojowe rozwijane przez używanie broni/zbroi
- [x] Strefy (niebieska/żółta/czerwona/czarna), utrata przedmiotów, wytrzymałość i naprawy
- [x] Agenci walczą z mobami (i są widoczni dla potworów); członkowie drużyny walczą razem z graczem
- [x] PK agentów + przełącznik „bez PK” w ustawieniach świata (3 tryby)

## M7c: Efekty umiejętności 🟩🎨 ✅
- [x] Efekty wizualne każdej umiejętności (pociski, wybuchy, smugi cięć, aury, leczenie, tarcze), zapisane w danych (`combat.json`)
- [x] Efekty stanów i trafień: ogłuszenie, spowolnienie, podpalenie, krwawienie, błysk trafienia, śmierć
- [x] Budżet na telefon (cząsteczki CPU, proste materiały bez oświetlenia) + ustawienie jakości efektów

## M8a: Otwarty świat – sektory, teren, biomy 🟪 ✅
- [x] Świat 8×8 sektorów (najpierw po 80 m, po M8a+ po 160 m); układ biomów, dróg i miast w danych (`world.json`), detale z ziarna świata
- [x] Teren proceduralny: łagodne wzgórza, góry i woda nie do przejścia, drogi, wyrównany teren wokół miast
- [x] Biomy: **śnieżne góry, wyżyny, lasy, bagna, polany, pustynie** – własne kolory, dekoracje i bogactwo surowców (proporcje drewno/kamień/ruda w danych)
- [x] Generator: węzły surowców w każdym sektorze (tier rośnie z odległością od miasta) i dzikie obozy potworów (potwory zależne od biomu)
- [x] Streaming sektorów: ładowanie w tle (wątki), zwalnianie dalekich, bez nawigacji z navmesh (ścieżki po siatce A*)
- [x] Agenci, potwory i gracz omijają wodę i góry; daleko od ludzi potwory „śpią” (oszczędność na telefonie)
- [x] Strefy w nowej skali (po M8a+ zależne od tieru sektora)
- [x] Minimapa (obraca się z kamerą) i mapa świata (sektory, biomy, strefy, surowce; teleport w trybie dev)
- [x] Poprawki po teście (M8a+): sektory 160 m (świat 1280 m), biomy skupione w regionach z rozrzutem, **tier T1–T6 każdego sektora wyznacza strefę** (T1–2 niebieska, T3–4 żółta, T5 czerwona, T6 czarna), teren z **płaskowyży, klifów i ramp** (więcej pięter w górach), siatka ścieżek w pamięci podręcznej
- [x] Przewijanie list palcem na telefonie; wybór przedmiotu w menu deweloperskim po kategoriach i podkategoriach

## M8b: Tiery T1–T6 i nowe surowce ✅
- [x] Nowe surowce: **włókno** (sierp → tkalnia → tkanina), **skóry surowe** z potworów i zwierzyny łownej (garbarnia → skóra garbowana, z niej zbroje skórzane), **zioła** (sierp; na razie na sprzedaż, pod alchemię)
- [x] Skórowanie: zabite zwierzę leży jako truchło, skóry zdejmuje nóż do skórowania T1–T6 (nowe narzędzie, także dla symulowanych myśliwych) (D-345)
- [x] Model noża do skórowania T1–T6 w dłoni, z arkusza ikon (D-350)
- [x] Biomy dostają nowe surowce i zwierzynę: polany i bagna → włókno, zioła, jelenie; lasy → zioła, jelenie, niedźwiedzie; góry/śnieg → niedźwiedzie; pustynia → rzadkie zioła, hersztowie bandytów
- [x] **Tiery T1–T6**: surowce, półprodukty, narzędzia (z nowym sierpem), bronie i zbroje z generatora `tools/gen_items.py`; potwory T4–T6 (obozy do T6), niedźwiedź od T4, herszt bandytów od T5, uciekający jeleń; wymagania specjalizacji rozłożone na 6 tierów (poziomy 0/10/30/50/70/90)
- [x] Agenci: zbieracze włókna, zielarze, tkacze, garbarze; część agentów od razu na T4–T6; miasto kupuje półprodukty T1–T6 i zioła

## M8c: Miasta i handel ✅
- [x] 4 miasta w różnych biomach (na końcach dróg): Świtogród, Ciernigaj, Mroźny Szczyt, Bagnowiec; osobne rynki, ceny, popyt, obozy i agenci
- [x] Osobny bank w każdym mieście (zakładka „Bank” na rynku: odbierz / odłóż)
- [x] Udźwig i wierzchowce: koń (szybki) i wół (udźwig) T1–T6 ze stajni i sklepu, slot „Wierzch.”, dosiadanie z przygotowaniem, zrzucenie przy trafieniu, utrata przy śmierci w strefie czerwonej/czarnej
- [x] Handel między miastami: agenci-kupcy wożą towary tam, gdzie płacą więcej; hodowcy w stajniach
- [x] Tryb dev: teleport do miasta, wierzchowiec od ręki, lista karawan

## G1: Grafika tymczasowa – paczki CC0 i grafika z kodu 🎨
Cel: gra wygląda spójnie i „ładnie” bez kosztownych modeli docelowych.
- [x] Wybór jednej rodziny darmowych paczek CC0 (Quaternius, D-185), plik `ASSETS.md` ze źródłami i licencjami
- [ ] Postacie gracza i agentów z animacjami (chód, bieg, atak, zbieranie, śmierć), potwory
  - [x] Wilk i jeleń/łania: animowane modele CC0 (spoczynek, chód, bieg, atak, reakcja na trafienie)
  - [x] Gracz i agenci: model człowieka z Tripo z animacjami (spoczynek, chód, bieg, cios, czar, zbieranie, kopanie, rąbanie, trafienie, śmierć), D-191
  - [ ] Zwierzęta T1–T6 własne, z kodu w Blenderze (D-299): modele z referencji, potem kości i animacje, potem przemalowania na biomy i przypisanie do tierów
    - [x] Zając T1: model (`tools/models/gen_animals.py`), w grze na polanach i w lesie, na razie bez animacji
    - [x] Narzędzie dopasowania do referencji (D-307): kontury z rzutów, dogęszczanie pierścieni, rzutowanie kolorów, raport pokrycia; zając przerobiony jako próba
    - [x] Narzędzie v2 (D-308): ciągła skóra tułów–szyja–głowa i nogi, gęsty skan głowy, elipsa oka, kolory strefami, sprawdzian w rzucie 55°; zając przerobiony ponownie
    - [x] Jeleń T2 (D-309): model z porożem, zastępuje jelenia i łanię Quaternius, na razie bez animacji
    - [x] Narzędzie: przepis na czworonoga z tabeli, pierwszy pomiar arkusza (`animal_propose.py`), arkusz paczki (`--pack`) (D-311)
    - [x] Dzik T3, wilk T4, niedźwiedź T5, żubr T6 (D-311, D-312): modele w grze, żubr jako nowy potwór od T5; na razie bez animacji
    - [x] Goblin (D-313…D-321): humanoid z kodu (`gen_humanoids.py`), 3 warianty ubioru na slot i 3 bronie losowane dla każdego potwora, obozy w lesie i na bagnach; na razie bez animacji
    - [x] Goblin: szkielet humanoida i animacje z tabel (`humanoid_rig.py`, `humanoid_clips.py`): postój, chód, bieg, cios, trafienie, śmierć (D-322)
    - [x] Goblin: ostrze od ciała, palce zaciśnięte na broni, tkanina idąca za nogami, ciemniejszy w grze (D-324)
    - [x] Goblin: przycięcie trójkątów do budżetu 5000 (D-326)
    - [x] Goblin: stopy przypięte do ziemi w chodzie i biegu (D-329)
    - [x] Postać gracza z kodu, próba: ciało, włosy i trzy komplety zbroi po 4 części (skóra, płyty, szata), postój, chód, bieg (D-331)
- [x] Narzędzie postaci: porównanie zbroi z referencją w tej samej pozie, z pomiarem w centymetrach (D-335)
- [x] Narzędzie postaci: hełm, rękawica i but porównywane z rysunkami pojedynczych części (D-336)
- [x] Narzędzie postaci: biblioteka kształtów zbroi (daszek, kołnierz karkowy, nauszniki) (D-338)
- [x] Narzędzie postaci: hełm i kaptur wycinane wprost z rysunków przodu i boku (D-339)
- [x] Narzędzie postaci: czepiec i buty trzech zestawów wycinane z rysunków, równe obszycie kaptura (D-342)
- [x] Narzędzie postaci: kolory hełmów i butów brane z rysunków części, pierścienie na granicach kolorów (D-344)
- [x] Narzędzie postaci: kolory korpusów i rękawic z arkuszy całej zbroi, wygładzane między ściankami (D-346)
- [x] Narzędzie postaci: sędzia twarzy dla człowieka (oko, brew, usta ze zbliżenia), usta gracza przesunięte na miejsce z rysunku (D-348)
- [x] Próbna postać: klipy ataku, trafienia, śmierci, ścinania, kopania, zbierania, skórowania, łuku i czaru; narzędzie `--check` sprawdza wcinanie kończyn i naturalność ruchu (D-353)
- [x] Próbna postać: narzędzia w dłoniach obrócone ostrzem od postaci, cięciwa łuku po stronie postaci; `--check` mierzy to wskaźnikiem `edge` (D-355)
- [x] Nowa postać w grze (gracz, symulowani gracze, ekran postaci) i bandyci z tym samym modelem w czarnych pancerzach (D-359)
- [x] Poprawki postaci w grze: kostur i włócznia pionowo, klip kuszy, jaśniejsza skóra, usterki klipów (D-366)
- [ ] Ładniejsi ludzie i zbroje (D-380)
  - [x] Próbka: ciało ze wzorca w kodzie (proporcje w stylu Albion) + komplet płytowy ze sztywnych części z fazą, porównanie z obecnym (`tools/models/gen_human.py`, `concept-art/models/czlowiek_probka_*.jpg`; klipy gracza do dostrojenia pod nowe proporcje: 7 z 18 przechodzi kontrolę)
  - [x] Decyzja autora po próbce: metoda tak, proporcje nie; styl heroiczny (D-382)
  - [x] Referencje od autora wg `prompty_referencji.md` rozdz. 4j: ciało, zbliżenia, komplet płytowy, części (`ref_czlowiek_cialo_a/b.jpg`, `ref_czlowiek_plyty_a/b.jpg`)
  - [x] Ciało w proporcjach heroicznych mierzone z arkusza, płytówka z arkusza, klipy dostrojone (D-385; `gen_human.py`, `human_plates.py`, `human_set_plate.py`; porównanie: `concept-art/models/czlowiek_bohater_arkusz.jpg`, `czlowiek_bohater_w_grze.jpg`). Jeszcze nie w grze. Zgodność obrysu z arkuszem 0,92 / 0,88 / 0,92; 16 z 18 klipów przechodzi kontrolę (jazda „wisi” z założenia); cieniowanie zostało płaskie, jak w reszcie gry
  - [x] Ocena autora: bohater w płytach obok obecnej postaci – zatwierdzony; dolny brzeg napierśnika zachodzi na blachę brzucha (D-386)
  - [x] Komplet skórzany z arkuszy (D-396; `human_set_leather.py`; porównanie: `concept-art/models/czlowiek_bohater_skora_arkusz.jpg`, `czlowiek_bohater_skora_w_grze.jpg`). Zgodność obrysu 0,89 / 0,91 / 0,89; 16 z 18 klipów jak płyty
  - [x] Referencje szaty od autora wg rozdz. 4m (`ref_czlowiek_szata_a/b.jpg`, drabinka `ref_czlowiek_szata_tiery.jpg` na później)
  - [x] Szata maga z arkuszy (D-397; `human_set_robe.py`; porównanie: `concept-art/models/czlowiek_bohater_szata_arkusz.jpg`, `czlowiek_bohater_szata_w_grze.jpg`). Zgodność obrysu 0,90 / 0,88 / 0,90; 15 z 18 klipów (poza jazdą: brzeg pelerynki pod rękawem przy skórowaniu, zakryty); poły i kapelusz miękkie dla ziemi
  - [x] Bohater w grze zamiast dotychczasowej postaci: gracz, symulowani gracze i bandyci (D-398; pozycje broni z `tools/probe/hero_swap.sh`)
  - [x] Drabinka tierów szaty T1–T6: 3 kształty + 6 palet (D-399; porównanie `concept-art/models/czlowiek_bohater_szata_tiery.jpg`)
  - [x] Drabinki tierów płyt i skóry T1–T6: 3 kształty + 6 palet (D-401; porównanie `concept-art/models/czlowiek_bohater_plyty_tiery.jpg`, `czlowiek_bohater_skora_tiery.jpg`)
- [x] Wierzchowce z kodu: koń i wół, tier po rzędzie i maści (D-373)
  - [x] Prompty referencji A/B/C (`prompty_referencji.md`, rozdz. 4i)
  - [x] Referencje od autora: `ref_wierzchowiec_kon_a/b/c.jpg`, `ref_wierzchowiec_wol_a/b/c.jpg`
  - [x] Koń: model (`gen_animals.py`), rząd T1–T6 jako osobne siatki (`horse_tack.py`), 6 maści; wybór wg tieru z danych (D-374)
  - [x] Wół: model, rząd T1–T6 (`ox_tack.py`), 6 maści (D-378)
  - [x] Koń: szkielet i klipy (postój, kłus, galop, trafienie, skubanie, stawanie dęba), `animal_check.py` bez błędów (D-374)
  - [x] Wół: szkielet i klipy (z konia), `animal_check.py` bez błędów; w grze zamiast brył (D-378)
  - [x] Koń w grze zamiast szarych brył (`MountView`, `visuals.json` → `mount_models`) (D-374)
  - [x] Postać siedząca w siodle: klipy `ride` / `ride_run`, jeździec na kości grzbietu konia (D-377)
    - [ ] Postać gracza z kodu w grze zamiast dotychczasowego modelu (decyzja autora po próbie)
    - [ ] Wspólny szkielet czworonoga i animacje (spoczynek, chód, bieg, atak, trafienie, śmierć)
      - [x] Szkielet z generatora i klipy z tabel (`animal_rig.py`, `animal_clips.py`), zając T1: postój, kicanie, bieg, trafienie, śmierć; zabite zwierzę leży 6 s (D-314)
      - [x] Narzędzie sprawdzania animacji (`animal_check.py`: kontakt stóp, poślizg, wyprost nóg, stawy, skóra) i przypinanie stóp do ziemi; bieg i kicanie zająca poprawione (D-315)
      - [x] Zając: słupek jako czujność i skubanie trawy (D-341)
      - [x] Jeleń T2: postój, kłus, galop, trafienie, śmierć; kierunek zginania nóg kopytnych w danych (D-323)
      - [x] Dzik T3: postój z ryciem, kłus, galop, atak szablami, trafienie, śmierć; nogi z dwóch części i miękki kark w narzędziu (D-325)
      - [x] Wilk T4: postój z węszeniem, kłus, galop, ugryzienie z szarpaniem, trafienie, śmierć (D-328)
      - [x] Niedźwiedź T5: postój z węszeniem, inochód, bujany galop, cios łapą, trafienie, śmierć; chodzenie na całej stopie w narzędziu (D-330)
      - [x] Żubr T6: postój z parskaniem, kłus, galop z ogonem w górze, cios rogami, trafienie, śmierć; przypięcie podeszwy także dla racic (D-334)
      - [x] Druga tura, ataki specjalne: szarża dzika, skok wilka, miażdżący cios niedźwiedzia i szarża żubra z zamachem, podpięte pod czas rzucania; naprawione tempo wszystkich klipów (D-337)
      - [x] Druga tura, czujność i warianty postoju: każde zwierzę patrzy na gracza, gdy ten podejdzie (zając staje słupka), i co jakiś czas skubie, wietrzy, wyje albo się otrząsa (D-341)
- [ ] Drzewa, skały, żyły rudy, budynki miasta i stanowiska
  - [x] Ozdoby CC0: skały (zwykłe, z mchem, śnieżne, pustynne), kamyki, powalone kłody, pniaki, krzewy, kwiaty, paprocie, grzyby, kaktusy, lilie wodne; pałki wodne z kodu przy brzegu bagien
  - [x] Drzewa z modeli CC0 (liściaste, sosny, ośnieżone sosny, martwe drzewa) zamiast brył; kora odchudzona w Blenderze (D-189)
  - [x] Dąb z kodu według referencji autora; **wszystkie drzewa są węzłami do ścinania** z pniakiem, drzewa CC0 usunięte (D-257–D-262). Kolejne gatunki (sosna, brzoza, wierzba) po referencjach
  - [ ] **Drzewa do ścinania wg tieru** (D-263), referencja → model z kodu → zrzut z telefonu:
    - [x] T1 brzoza (`gen_node_trees.py`)
    - [x] T2 sosna (`gen_node_trees.py`)
    - [x] T3 dąb (zostaje dzisiejszy dąb z `gen_trees.py`, decyzja autora)
    - [x] T4 cis (`gen_node_trees.py`)
    - [x] T5 żelazodrzew (`gen_node_trees.py`)
    - [x] T6 srebrny jesion (`gen_node_trees.py`)
  - [x] Drzewa wyłączne dla biomów jako wygląd drewna T1: palma (pustynia, tylko ona), wierzba płacząca (bagna), sosna wichrowa (wyżyny), wyłysiały świerk (śnieg) (`gen_biome_trees.py`, D-352)
  - [x] Żyła rudy żelaza: model low-poly z Blendera (3 rozmiary wg tieru, 3 stany wydobycia), generator `tools/models/gen_ore_node.py`
  - [x] Nazwane materiały T1–T6 (miedź…mythril, brzoza…srebrny jesion itd.), żyła barwiona kolorem metalu (D-173); żyła mythrilu świeci i pulsuje (D-190)
  - [x] **Rudy wg tieru** (D-268), referencja → model z kodu (`gen_node_ores.py`, 3 stany) → zrzut:
    - [x] T1 miedź
    - [x] T2 żelazo
    - [x] T3 kobalt
    - [x] Kratery wszystkich rud: nieregularne kamienie różnej wysokości bez szczelin (`crater_ring`)
    - [x] T4 srebrzyt · [x] T5 gwiezdne żelazo (D-272) · [x] T6 mythril (D-273, świeci i pulsuje)
  - [x] **Rośliny włókniste wg tieru** (D-274), referencja → model z kodu (`gen_node_plants.py`, 3 stany) → zrzut:
    - [x] T1 len · [x] T2 konopie (D-275) · [x] T3 bawełna (D-276) · [x] T4 srebrna pokrzywa (D-281) · [x] T5 nocny jedwab (D-282) · [x] T6 gwiezdny len (D-285, serca kwiatów świecą)
  - [x] **Zioła wg tieru** (`herb_t1..t6`), ten sam tok co włókna:
    - [x] T1 rumianek (D-289) · [x] T2 szałwia (D-294) · [x] T3 dziurawiec (D-298) · [x] T4 arnika (D-306) · [x] T5 krwawnik księżycowy (D-303) · [x] T6 smoczy kwiat (D-310, serce świeci)
  - [x] **Kamień wg tieru** (`rock_t1..t6`), ten sam tok: referencja → model z kodu (3 stany) → zrzut:
    - [x] T1 wapień · [x] T2 piaskowiec · [x] T3 granit · [x] T4 bazalt · [x] T5 marmur · [x] T6 obsydian (D-327, pęknięcia obsydianu świecą)
  - [x] **Duże formacje skalne** (D-354): pięć kształtów w czterech wersjach biomowych, `gen_big_rocks.py`. Złoża przy klifach i dużych skałach: osobny krok generowania świata.
  - [x] **Detale dekoracyjne biomów** (D-340), arkusz z pięcioma detalami na biom → modele z kodu (`gen_biome_details.py`) → zrzut:
    - [x] polany · [x] las (D-343) · [x] bagna · [x] śnieg (D-349) · [x] wyżyny · [x] pustynia (D-351)
  - [ ] **Własny model dla każdego materiału** (D-175): 6 metali, 6 drzew, 6 skał, 6 roślin włóknistych, 6 ziół
- [ ] Założony ekwipunek widoczny na postaci (broń i tarcza w dłoniach, części zbroi, rękawice, peleryna/plecak; kolor/zdobienia wg tieru) – też u agentów
  - [x] Zbroja płytowa, skórzana i materiałowa (tors, rękawice, buty; hełm płytowy), części z różnych kompletów da się mieszać; siekiera i kilof w dłoniach przy pracy; agenci też (D-191, D-192)
  - [ ] Hełmy skórzany i materiałowy, broń i tarcza w dłoniach, peleryna/plecak, kolor/zdobienia wg tieru (D-193)
  - [ ] **Narzędzia i bronie wg ikonek** (D-277, D-278), model z kodu (`gen_held_items.py`) → zrzut:
    - [x] Siekiera i kilof T1–T6 w dłoniach (gracz: najlepsze narzędzie z torby, agenci: ich tier)
    - [x] Sierp T1–T6 (przy zbieraniu włókien i ziół) · [x] miecz i sztylet w dłoni w walce, u pasa poza nią (lewe / prawe biodro) · [x] zaczepienie na plecach (z bronią dwuręczną, D-290) · [x] tarcza, pochodnia, księga (lewa ręka; tarcza na plecach, księga u pasa poza walką, D-284)
    - [x] Topór bojowy, młot, włócznia (D-290) · [x] łuk i kusza (D-293) · [x] 4 kostury ze świecącymi kryształami (D-297)
- [x] Z kodu: shader terenu, woda, niebo i oświetlenie (pora dnia), trawa, mgła/klimat stref; tryb dev `gfx`
  - [ ] Później: latarnie i światła w mieście nocą, deszcz/śnieg, ustawienie jakości (trawa, cienie) w opcjach
- [ ] Ikony przedmiotów (malowane w Gemini, D-194) i odświeżony styl UI; **każdy materiał T1–T6 ma własną ikonę** (D-175)
  - [x] Potok ikon: prompty (`docs/ICON_PROMPTS.md`), cięcie arkuszy (`tools/icons/slice_sheet.py`), ikony w slotach, na rynku i w craftingu (D-195)
  - [x] Wszystkie 50 zestawów gotowe: 300 ikon, każdy przedmiot z `items.json` ma własną
  - [ ] Odświeżony styl UI wg `concept-art/ui/` (drewno, pergamin, złoto; prompty: `docs/UI_PROMPTS.md`)
    - [x] Elementy UI z Gemini (ramki, przyciski, sloty, zakładki) jako 9-slice w globalnym motywie (D-205–D-208)
    - [x] Menu główne w nowym stylu: malowane tło, złoty tytuł, kamienny panel, „Kontynuuj” z portretem ostatniej postaci (D-228)
    - [x] Własne tło menu z Gemini (prompty 24–25)
    - [x] Malowane logo i ikona aplikacji z herbem (D-240)
    - [x] Ekran wyboru i tworzenia postaci z menu (lista, postać 3D na podeście w karczmie, ekwipunek; D-209)
    - [x] Lista postaci w grze (menu pauzy) w tym samym stylu: ten sam ekran z karczmą, zajęcia i usuwanie postaci (D-242)
    - [x] HUD wg `concept-art/ui/hud_reference.jpg`: ramka postaci z paskami, banner strefy, minimapa w ramie kompasu, pasek umiejętności, przyciski z ikonami (D-213)
    - [x] Ustawienie wielkości minimapy (70–160%) i równa rama paska umiejętności w pionie (D-216)
    - [x] Portrety postaci: 12 do wyboru w kreatorze, na kartach i w HUD (D-214)
    - [x] Ikony umiejętności: 75 ikon z 13 arkuszy (kolejność w `tools/ui/skill_sheets.json`); każda umiejętność gracza ma ikonę, część czeka na swoje bronie (topór, sztylet, włócznia, kusza, mróz, natura, młot)
    - [ ] Ikony umiejętności potworów (do podglądu celu), jeśli będą potrzebne
    - [x] Pasek skrótów pod minimapą: mapa (M), umiejętności (K), moje zlecenia (J), menu (D-244)
    - [x] Okno drużyny (P): członkowie z portretem, zajęciem, zapłatą i torbą + gracze w pobliżu do zaproszenia (D-245)
    - [ ] Ikony rynku, budowy, ustawień i craftingu czekają na swoje ekrany (rynek/warsztat/budowa celowo tylko przy stanowiskach)

## G2: Biomy jak na grafikach koncepcyjnych 🏞️
Cel: każdy biom wygląda „z tej samej rodziny” co grafiki w `concept-art/biomy/` (10–15), w budżecie telefonu.
Analiza różnic: `concept-art/README.md` („Biomy: co dzieli grę od tych grafik”). Kolejność wg wpływu na wygląd:

- [x] **1. Tekstury terenu per biom**: 8 kafelkowych tekstur 512 px generowanych kodem
  (`tools/textures/gen_ground.py`): trawa, ścieżka, skała, piasek z falami, spękana glina, śnieg, błoto, mech.
  Shader miesza je wg biomu (`world.json` → `layers`), drogi, błota i nachylenia (D-196…D-198).
  Dev: `gfx ground` (wł./wył.). Do poprawy później: podmiana na malowane referencje `ref_tex_*`, lód (z wodą w p. 2)
- [x] **2. Woda per biom** (ten sam shader, wygląd wg `water_look` biomu w `world.json`):
  - [x] góry: lód ze spękaniami, szron przy brzegu i w plamach (kra: do rozważenia później)
  - [x] bagna: ciemnozielona mętna woda z rzęsą, gęstszą przy brzegu (lilie już są)
  - [x] las/polany/wyżyny: kamienie w wodzie (`water_rock`); piana przy brzegu była już w G1
  - [x] pustynia: oaza (turkusowa płycizna); palmy wokół przyjdą z drzewami biomów (p. 6)
- [x] **3. Klify i duże skały z modeli**: segmenty ściany klifu wg referencji (`ref_klif_wyzyny_*.jpg`):
  kolumny, półki, głazy, czapa z nawisem w kolorze gruntu biomu; kanion warstwowy (pustynia), ośnieżona ściana
  z soplami (góry). Modele z `tools/models/gen_rocks.py`, stawiane ciasno wzdłuż krawędzi (flaga `cliff`).
  Wierzch klifu to sam teren: stok podniesiony do poziomu płaskowyżu, segmenty wzdłuż uskoku, na górze tylko
  rąbek darni (D-217…D-219).
  Narożniki zamknięte (segmenty dopasowane do długości odcinka), rąbek w kolorze trawy (D-220, D-221).
  Skarpa z trzech rzędów kamieni (pochylona jak w referencji), grunt płaskowyżu do samej krawędzi,
  rąbek z teksturą gruntu (D-222…D-224).
  Lita skała za kamieniami (bez prześwitów), ściana nie wyższa niż uskok (D-225…D-227).
  Ściana przy każdym klifie (limit 1200, wąskie modele na krótkie odcinki, grupy 4×4), pustynia w kolorach
  referencji `ref_pustynia.jpg` (D-229…D-232).
  Kanion z warstw zaokrąglonych bloków piaskowca wg referencji (D-241).
  Do poprawy później: referencja śniegu, większe formacje
  **Kolizje**: ściana stoi dokładnie tam, gdzie symulacja blokuje przejście (uskok środkiem pasa klifu);
  pnie drzew, głazy, kaktusy i pniaki zatrzymują gracza. Liście bez cieni własnych (czarne plamy na telefonie)
  (D-246…D-249). Bez rąbka darni: goła skała u góry, zatwierdzone przez autora (D-250).
- [x] **4. Gęstość i układ ozdób** (D-365): kępy zamiast losowego rozrzutu; „magnesy” – brzeg drogi, stopa klifu,
  pień drzewa, skała; 2–3× więcej drobnicy; ozdoby w grupach 40 m odrzucanych poza kadrem.
  Liście na ziemi w lesie i osobne kępy przy brzegu wody: zrobione w G3 p. 3 (D-406)
- [ ] **5. Rzeczy zrobione przez ludzi**: płoty, mostki i kładki tam, gdzie droga przecina wodę, drogowskazy
  na rozstajach, ruiny i łuki, obozy z ogniskiem i namiotem, palisady i wieże przy obozach bandytów, wozy,
  czaszki na pustyni, menhiry z runami na wyżynach
  - [x] model: zestaw płotów (`game/assets/models/fences.glb`, `tools/models/gen_fences.py`)
  - [x] płoty rozstawione wzdłuż dróg: krótkie ciągi, częstość per biom, gracz na nie wpada (D-287, D-288)
  - [x] drogowskazy na rozstajach i przy wyjazdach z miast, latarnie nad drogą (D-291, D-292)
  - [x] obozy bandytów (ognisko, namioty, skrzynie, palisada z wieżą i chorągwią) i legowiska wilków
    i niedźwiedzi (jaskinia, gniazdo, kości) (D-295, D-296)
  - [x] ruiny i łuki: rzadkie skupiska (brama, świątynia, dom) we wszystkich biomach, wersje ze śniegiem
    i z piaskowca (D-300, D-301)
  - [x] wozy przy drogach (kryty, z sianem, towar, koło) i wywrócony wóz przy obozach bandytów (D-304, D-305)
  - [x] czaszki na pustyni (detal `bones`, D-351) i menhiry z runami: kamienne kręgi na wyżynach (D-406)
  - [ ] mostki i kładki tam, gdzie droga przecina wodę: wymagają wsparcia w symulacji, osobny krok (D-407, G3 p. 3a)
- [x] **6. Drzewa charakterystyczne dla biomu** (zrobione: dąb D-257…D-260, drzewa biomów D-352): wierzby płaczące z korzeniami (bagna), brzozy (polany),
  grube dęby z korzeniami (las), palmy (oazy), sosny w śnieżnych czapach (góry); z paczek CC0, Tripo albo
  modele autora
  - Plan (D-283): wszystkie drzewa biomów to warianty **drewna T1** (ten sam `log_t1`, wygląd per biom w
    `node_models.tree_t1`, każdy z pniakami). Przy wdrożeniu: nazwy kłody i deski T1 niezależne od gatunku
    i nowe ikonki `log_t1` / `plank_t1`
- [x] **7. Światło i postprocess**: zrobione jako G3 p. 1 (D-388…D-392)
- [x] Szczegóły biomów z grafik: kryształy lodu i sople (góry), świecące grzyby (bagna), motyle (polany),
  spadające płatki śniegu i pył na pustyni (cząsteczki): zrobione jako G3 p. 3 (D-404…D-406)

## G3: Plan zbliżenia do referencji (przegląd z 2026-12-14) 🎨
Co zostało, żeby gra wyglądała jak `concept-art/` (szczegóły w G1 i G2 wyżej). Kolejność ustalona z autorem:
każdy krok osobno grywalny, zrzut z telefonu (`tools/probe/shot.sh`) przed i po.
- [x] **1. Światło i postprocess** (G2 p. 7, D-388…D-392): ciepłe, niższe słońce; tonemapping filmic i korekcja
  kolorów per biom (`visuals.json` → `light`, `biomes`); miękkie cienie; AO wypiekane w terenie (zagłębienia,
  stopy klifów, wokół pni i skał), SSAO na jakości wysokiej; mgła w głębi w kolorze biomu i mgiełka przy ziemi
  (las, bagna); promienie słońca w lesie i na bagnach. Opcja „Grafika świata”: niska / średnia (telefon) / wysoka;
  w trybie dev `gfx quality|ao|ssao|shafts|grade|tonemap|exposure|soft`
  - [ ] Później: kolory gruntu polan (dalej za „kwaśna” zieleń względem `14_biom_polany.jpg`) poprawić razem
    z malowanymi teksturami terenu (p. 5); trawa nie ciemnieje od AO przy pniach
  - [ ] Sprawdzić na prawdziwym telefonie koszt jakości średniej i wysokiej (pomiary z lavapipe są tylko porównawcze)
- [ ] **2. Miasta**: budynki i stanowiska zamiast brył, wg `08_miasto.jpg` i `05_kuznia.jpg`. Tok jak przy drzewach:
  prompt referencji → referencja od autora → model z kodu → zrzut. Najpierw rynek i jeden warsztat (kuźnia),
  potem pozostałe stanowiska, domy, mury i bramy, fontanna, kramy; poziomy rozbudowy miasta (M10) widoczne na budynkach
  - [x] Sposób budowy: zestaw części + generator z planów w danych, jedna siatka na budynek (D-394)
  - [x] Prompty referencji jako arkusze do pomiaru: kuźnia A/B, części (ściany, otwory, dachy), rynek A/B, rekwizyty
    (`prompty_referencji.md`, rozdz. 4k; D-395)
  - [x] Narzędzie: skaner arkusza, generator z planów (bryła → konstrukcja → powierzchnia), sędzia z nakładkami,
    tablica barw liczona przez renderer gry (D-395, D-400; `tools/models/README.md` → „Budynki miast”)
  - [x] Kuźnia (zbrojownia w każdym z sześciu miast) z arkuszy autora w grze: model, kolizje, światło i dym paleniska (D-400;
    `concept-art/models/kuznia_arkusz.jpg`, `kuznia_w_grze.jpg`). Rzuty miernicze: pokrycie obrysów średnio 0,948
    (próg 0,90). W trybie dev `buildings [models|greybox|model <stacja> <plik>]`, `cam <odległość> [obrót] [pochylenie] [dx dz]`
  - [x] Wersja daleka i siatka cieniowa z generatora (D-402): kuźnia na jakości wysokiej +18 tys. trójkątów na klatkę
    zamiast +48 tys., na średniej +14 tys. zamiast +24 tys.
  - [x] Kamień jak na arkuszach (D-403): obłe, nieregularne kamienie zamiast ciosanych bloków w całym zestawie części
    (mur, komin, palenisko, posadzka, korona muru); kuźnia 18,0 tys. trójkątów
  - [ ] Palenisko kuźni: większy łuk i mocniejszy żar, sztaby w piramidę
  - [x] Rynek (hala targowa) z arkuszy `ref_rynek_a/b` (D-408)
  - [x] Części z arkuszy zestawu (`ref_miasto_sciany/otwory/dachy`): mur z otworami, szachulec, okna, drzwi, dachy z łupka
    i dachówki, kominy; sędzia porównuje każdą część z jej panelem (D-409)
  - [x] Huta z części zestawu: kamienny dom, piec hutniczy z żarem i dymem, kopce rudy i węgla (D-410)
  - [x] Pozostałe stanowiska z części: kamieniarz, tartak, warsztat, bank, krosno, garbarnia, alchemik, stajnia (D-411);
    dekoracje świata nie rosną już w murach miasta (D-412)
  - [x] Budynki na wolnych działkach (D-413): domy (para kamienic z szachulca), karczma, magazyn z wyciągiem i gildia
    rzemieślników; dach z dachówki lub łupka, lukarny, piętro wysunięte nad parter na belkach. Stają, gdy miasto ukończy
    projekt rozwoju; działki bez projektu zostają puste
  - [ ] Rekwizyty i fontanna (`ref_miasto_rekwizyty`), mury i bramy
  - [ ] Wnętrze kuźni, do którego się wchodzi (kolizje per ściana), mniejszy szyld nad budynkiem z modelem
- [x] **3. Cząsteczki i detale biomów** (D-404…D-407)
  - [x] Cząsteczki w powietrzu, per biom i pora doby (D-404): płatki śniegu (góry), smugi pyłu na wietrze (pustynia),
    motyle i pyłki (polany), spadające liście i świetliki nocą (las), pyłki (wyżyny), świecące zarodniki i świetliki
    nocą (bagna). Płynne przejście na granicy biomów, liczba zależna od jakości grafiki. W trybie dev
    `gfx particles [efekt 0-1|clear]` i przycisk w menu deweloperskim
  - [x] Świecące detale (D-405): gromadki turkusowych grzybów (bagna, rzadziej las), świecące kapelusze na pniakach,
    skupiska kryształów lodu (góry), runy na menhirach. Sople były już na ośnieżonych głazach i ścianach
  - [x] Detale na ziemi i przy wodzie (D-406): opadłe liście pod drzewami (las), pałki, turzyce i otoczaki przy brzegach
    (polany, las), trzciny przy oazach (pustynia), kamienne kręgi z runami (wyżyny). Czaszki na pustyni były już jako `bones` (D-351). W trybie dev `tpdecor <rodzaj>`, `tpruin circle`
  - [ ] **3a. Mostki i kładki nad wodą**: odłożone do osobnego kroku (D-407). Siatka ścieżek ma oczka 4 m, a droga
    przez wodę to dziś grobla szeroka ok. 13 m; prawdziwy wąski most wymaga pasa „chodliwego nad wodą” w symulacji
    (ścieżki gracza, agentów i potworów, kolizje barierek), dopiero potem model
- [ ] **4. Sprzęt widoczny na postaci** (D-193), po nowym ciele z „Ładniejsi ludzie i zbroje” (inaczej dopasowanie
  dwa razy): hełmy skórzany i materiałowy, peleryna i plecak, kolory i zdobienia wg tieru
- [ ] **5. Drobniejsze**: latarnie i światła w mieście nocą, deszcz i śnieg, malowane tekstury terenu (`ref_tex_*`)
  zamiast proceduralnych, ikony rynku, budowy i ustawień
- Równolegle (inna sesja): ludzie i zbroje w stylu heroicznym (D-380, D-382)

## W1: Większy świat i złoża przy skałach 🟪
Ustalenia autora z 2026-12-12 (D-356…D-358, D-360…D-362). Kroki, każdy osobno grywalny:
- [x] **1. Chunki i sektory 320 m**: `WorldMap` rozdziela sektor (gra) od chunka 160 m (budowanie i ładowanie
  terenu); miasta, drogi i odległości w danych przeskalowane; surowce i obozy ok. 2× na sektor
- [x] **1b. Pierścień miast i surowce według biomu** (D-360…D-362): sześć miast w kole, każde w swoim biomie, drogi w pierścień
  i trzy skróty przez niebezpieczne serce świata (T5–T6); ścisła tabela surowców i zwierzyny na biom; dwa nowe miasta
- [x] **2. Złoża przy skale** (D-363): rudy i kamień przy klifach (góra i stopa), duże formacje skalne stawiane przez
  symulację w obszarach dalekich od klifów; skaliste podłoże pod głazami i złożami
- [x] **3. Las ze skupisk** (D-364): gęste kępy drzew, między nimi polany i ścieżki
- [x] **3b. Surowce w skupiskach** (D-367): skupiska 4–10 węzłów jednego rodzaju, ciągi złóż wzdłuż klifów,
  jedna żyła na formację; tier najczęściej −1 lub tier sektora, rzadko +1; ciemniejsza ziemia pod polami roślin
- [ ] **Do zrobienia później (prośba autora, 2026-12-12):**
  - [x] **Testy ekonomii po W1**: przyspieszona symulacja (np. 30 dni) na nowej mapie; czy symulowani gracze radzą sobie
    z dwa razy większymi odległościami i brakiem surowców przy mieście (łańcuchy wytwarzania, ceny, handel między miastami)
    oraz wpływ gracza (wykup i zrzut dużych ilości). Narzędzie `tools/econ_report.sh`, wyniki w `docs/ECONOMY_REPORT.md`
  - [ ] **Poprawki ekonomii po raporcie** (ankieta: D-368):
    - [x] biomy w zbieraniu poza ekranem: wyprawy do prawdziwych węzłów, zbieracze tego, co rośnie przy mieście
    - [x] skarbiec miasta: skup płacony z podatków, opłat i utrzymania zamiast dodruku srebra (D-369)
    - [x] ceny surowców: symulowani gracze zmieniają zawód, gdy praca się nie opłaca (D-370)
    - [x] skóra, włókno, T4–T6, pułapka biedy rzemieślników (D-371)
    - [x] rynek narzędzi, T5–T6, zalegający towar (D-372)
    - [x] za mało skór: szybsze łowy i obozy zwierzyny w każdym biomie (D-381)
    - [x] tkanina nie wypada z przeciwników, tylko z krosna (D-383)
    - [ ] zostało: włókno T1 wciąż tanie w części miast, biedni alchemicy
    - wpływ gracza na rynek: zostaje jak jest (autor)
  - [ ] **Wirtualni gracze „innych sesji”** (ankieta: D-375):
    - [x] grupy zbieraczy, myśliwych i rzemieślników w każdym mieście, handel przez księgi zleceń, zmiana zawodu
    - [x] wirtualni poszukiwacze przygód (popyt na broń, zbroje, mikstury) i zawód płatnerza (D-376)
    - [x] odpływ srebra: opłata 5% za warsztat, ćwierć podatku znika, nadwyżka skarbca ubywa (D-379)
    - [ ] wirtualni kupcy między miastami
  - [ ] **Główne ujścia srebra na później** (plan autora, D-379): instancjonowane siedziby gracza i gildii
    z rozbudową (M11), budowa okrętów (M13), kolonizacja drugiego kontynentu (bogatego w surowce, niebezpiecznego),
    luksusy i prestiż (domy, dekoracje, tytuły)
  - [x] **Wybór startu**: gracz przy tworzeniu postaci wybiera miasto (a więc biom i dostępne surowce), w którym zaczyna (D-384)

## M9a: Nowe bronie ✅
- [x] 7 nowych typów broni (topór bojowy, sztylet, włócznia, kusza, kostur mrozu, kostur natury, młot) z własnymi umiejętnościami i specjalizacjami, T1–T6
- [x] Oznaczenie broni dwuręcznych (łuk, topór bojowy, włócznia, kusza, młot)
- [x] Receptury w zbrojowni, sklep T1, agenci-myśliwi i rozbójnicy z nowymi broniami; tryb dev: zestawy z nowymi broniami

## M9b: Ręka pomocnicza i nowe sloty ✅
- [x] Ręka pomocnicza (tarcza, księga, pochodnia) ze statystykami pasywnymi; dwuręczne bronie ją blokują
- [x] Nowe sloty: **rękawice** oraz **plecy** (peleryna albo plecak – plecak zwiększa udźwig i torbę)
- [x] Receptury (zbrojownia, tkalnia, garbarnia), sklep miejski T1; agenci-wojownicy noszą rękawice; tryb dev: `wear <przedmiot>`

## M9c: Alchemia ✅
- [x] Stół alchemika: 6 mikstur T1–T6 (leczenie, energia, odporność, siła, szybkość, oczyszczenie) z ziół
- [x] Dwa sloty mikstur na HUD (7/8) z odnowieniem; agenci-alchemicy, popyt miast na leczenie, sklep T1; tryb dev: `potion`

## M10: Miasta, które rosną 🟨🟪
### M10a: Nowy układ miast ✅
- [x] Miasta 64×64 m, 4 bramy z wieżami, plac targowy, ulice, kwartały, bank jako budynek
- [x] Układ w danych (`town_layouts.json`, obrót o 90° na miasto), wolne działki pod rozwój
- [x] Chodzenie po mieście wokół budynków (siatka + A*), wyjście najbliższą bramą; minimapa z budynkami; tryb dev: `goto`, `town`
### M10b: Poziomy miast i projekty rozbudowy ✅
- [x] Poziom miasta 1–5, projekty rozbudowy z zapotrzebowaniem na towary (dostawy gracza i agentów za srebro)
- [x] Nowe budynki na działkach wraz z poziomem: Domy, Karczma, Magazyn, Cech rzemieślników (plac budowy z postępem)
- [x] Tryb dev: `growth`, `build [miasto] [all]`, `goto site`
### M10c: Zlecenia miejskie ✅
- [x] Tablica zleceń na placu ze złotym „!” / „?” (świat i minimapa); dostawy i polowania, 3 przyjęte naraz, 24 h
- [x] Mieszkańcy wykonują nieprzyjęte zlecenia (dostawy to realny popyt na rynku); tryb dev: `contracts`, `contractsrefresh`, `contractdone`
- [x] (z M10b) Wpływ rozwoju na usługi i populację: nowi mieszkańcy, opłaty, leczenie, zwrot surowców
### M10d: Ulepszenia warsztatów ✅
- [x] Czas wytwarzania z paskiem postępu (gracz i agenci)
- [x] Cech rzemieślników: +10% zwrotu i odblokowanie ulepszeń; warsztaty poziomy 1→3 (budowa jak budynki): krótszy czas i większy zwrot
- [x] Tryb dev: `upgrade <warsztat> [poziom]`, poziomy warsztatów w `growth`

## M11: Gildie 🟥🟨
### M11a: Gildie i gildia gracza ✅
- [x] 12 gildii symulowanych graczy (2 na miasto, dane w `guilds.json`), około połowa mieszkańców zostaje wolna;
  gildie same uzupełniają skład, awansują członków i tracą ich przy zbyt wysokiej składce (D-420…D-423)
- [x] Gildia gracza: założenie w mieście za 5000 srebra (nazwa + skrót) albo dołączenie do gildii miasta i awans
  w niej (rekrut → członek → oficer); odejście, rozwiązanie albo przekazanie gildii
- [x] Skarbiec: składka od zarobku na rynku (domyślnie 3%, mistrz ustawia 0–10%) + dobrowolne wpłaty;
  mistrz może odebrać tylko własny wkład
- [x] Rekrutacja: zaproszenie zależy od renomy gildii (skarbiec, liczba i poziom członków, wiek) i poziomu zapraszanego
- [x] Okno gildii (pion i poziom; przycisk w oknie drużyny, klawisz G), skrót gildii nad głowami, karta symulowanego
  gracza z gildią i zaproszeniem; członkowie gildii idą do drużyny za pół stawki
- [x] Tryb dev: `guilds`, `guild [panel|card|found|join|leave|disband|invite|dues|silver|day]`; zapis v7
- [ ] Skrót gildii na HUD-zie (potrzebna malowana ikona `icon_guild` od autora)

### M11b: Siedziba i budynki gildii ✅
- [x] Instancjonowana siedziba gildii (greybox: dziedziniec z działkami, magazynem i bramą wyjściową); wejście stoi
  w świecie: przy zakładaniu gildii poza miastem od razu tam, gdzie stoi gracz, później mistrz stawia albo przenosi je
  (2000 srebra ze skarbca); gildie symulowane mają wejścia pod bramami swoich miast (D-427, D-428)
- [x] Szybka podróż do wejścia: odnowienie 10 min gry, z lekką torbą (do 15 kg) za darmo, za ładunek opłata
  według wagi, wartości i odległości (D-429)
- [x] Budynki jako wieloetapowe projekty: poziom kosztuje srebro ze skarbca i dużo surowców z magazynu, potem trwa
  budowa (4–48 h gry). Sala gildii (limit członków 12 → 30), Kwatery (tańsi członkowie w drużynie, leczenie
  w siedzibie), Brama podróżna (krótsze odnowienie i niższa opłata za podróż); dane w `guild_buildings.json` (D-430)
- [x] Magazyn gildii jako skład na budowę: gracz wkłada surowce w siedzibie, symulowani członkowie oddają 12% towaru
  potrzebnego do budowy, zanim sprzedadzą resztę; gildie symulowane budują same (D-431)
- [x] Okno gildii z zakładkami Przegląd / Siedziba / Członkowie; wejście własnej gildii na minimapie i mapie świata
- [x] Tryb dev: `seat [enter|exit|place|travel|tp|fill|build|finish|level|give]`, przyciski w menu dev; testy `test_guild_seats`

### M11c: Zlecenia i warsztaty gildii
- [ ] Zlecenia gildyjne (dostawy i polowania dla gildii, nagrody ze skarbca; skup brakujących surowców za srebro skarbca)
- [ ] Warsztaty w siedzibie (stanowiska z premią), wspólny schowek na rzeczy jako osobny budynek
- [ ] Korzyści z rang; symulowani członkowie widoczni w siedzibie; modele budynków i wejścia w miejsce greyboxu

## M12: Terytoria i bitwy o sektory 🟪
- [ ] Własność sektorów (miasto/gildia), korzyści z posiadania (podatki, dostęp do surowców)
- [ ] Mapa świata: właściciele sektorów (przeniesione z M8d)
- [ ] Bitwy o sektory (zapowiadane), uczestnictwo agentów
- [ ] Machiny oblężnicze (taran, balista) jako wymagające surowców przedmioty
- [ ] Fortyfikacje

## M13: Woda i żegluga 🟪🟨
- [ ] Woda (rzeki, jeziora, morze) i pływanie łodzi; kamera „wodna”
- [ ] Wędkowanie (łódka wiosłowa)
- [ ] Stocznie i budowa: łódź rzeczna → żaglowiec → okręt (komponenty, wiele surowców)
- [ ] Transport towarów statkami, walka morska (działa, abordaż później)

## M14: Lochy i bossowie 🟩
- [ ] Wejścia do lochów, instancje, boss z mechanikami (golem z grafiki)
- [ ] Rzadkie surowce i esencje jako nagrody

## G2: Grafika docelowa i dźwięk 🎨
Stopniowo, po kawałku (generowanie modeli np. w Tripo jest kosztowne), równolegle z innymi etapami:
najpierw to, co widać najczęściej (postacie, potwory), potem budynki, unikalne obiekty, bossowie.
- [ ] Wytyczne stylu (paleta, shadery, oświetlenie) na podstawie `concept-art/`
- [ ] Wymiana modeli z G1 na docelowe, partiami, z kontrolą budżetu
- [ ] Muzyka i efekty dźwiękowe
- [ ] Optymalizacja pod telefony (LOD modeli, batching, budżety)

## M9d (później, decyzja autora): Unikatowe umiejętności broni, potem więcej broni 🟩
- [ ] Bardziej unikatowe umiejętności broni: nowe mechaniki zamiast samych liczb (np. leczenie sojuszników, odepchnięcie, przyciągnięcie, pułapki, stosy efektów, przemiany, kombinacje), żeby każda broń grała inaczej
- [ ] Dopiero potem kolejne typy broni (np. miecz dwuręczny, buzdygan, rękawice bojowe, kostur klątw, kostur tajemny)

## Później / pomysły
- **Osobny model kobiecy** postaci (sylwetka, animacje, ubrania i zbroje dopasowane do niego); wybór w kreatorze obok portretu (pomysł autora, na bardzo daleko)
- Latające wierzchowce (zmiana kamery, szybka podróż)
- **Ubrania profesji** (np. fartuch kowala, rękawice garbarza): jeszcze szybsze wytwarzanie i zbieranie, większy zwrot (pomysł autora po M10d)
- Rolnictwo i hodowla, domy graczy
- Wydarzenia świata (inwazje, karawany, sezony)
- Wiele światów / ustawienia generowania świata
- iOS (jeśli kiedyś)
