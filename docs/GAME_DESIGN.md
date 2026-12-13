# Evermarch: dokument projektowy (GDD)

> Dokument żywy. Zmienia się razem z grą. Decyzje i ich uzasadnienia: `DECISIONS.md`.

## 1. Wizja

**Offline'owe MMO z symulowanymi graczami.** Świat ma sprawiać wrażenie zaludnionego serwera MMO:
inni „gracze” biegają, zbierają surowce, wytwarzają przedmioty, handlują, walczą z potworami,
napadają na siebie i na nas. Wszyscy są symulowani lokalnie, gra działa w pełni offline.

**Symulator życia w świecie fantasy** z gospodarką w centrum. Gracz ma *chcieć* gromadzić surowce,
bo widzi wiele miejsc, gdzie są potrzebne, a nie *musieć* grindować. Zawsze może też kupić to,
czego potrzebuje, na symulowanym rynku.

Filary:

1. **Gospodarka, która żyje**: ceny wynikają z podaży i popytu symulowanych graczy, miast i gildii.
2. **Wiele warstw zbytu surowców**: crafting, rynek, rozwój miast, gildie, statki, machiny oblężnicze.
3. **Świat, który się zmienia**: miasta rosną, terytoria zmieniają właścicieli, ceny i szlaki się przesuwają.
4. **Spokój albo ryzyko, wybór gracza**: PK można wyłączyć; strefy ryzyka dają lepsze nagrody.

## 2. Platformy i sterowanie

- **Android** (APK, orientacja pionowa i pozioma, przełączanie w locie) oraz **PC** (Windows, Linux).
- **Sterowanie hybrydowe**:
  - telefon: wirtualny joystick + przyciski umiejętności + tap na obiekty (zbieranie, interakcja);
  - PC: WSAD lub klik, by iść; skille pod klawiszami 1–6 / Q-E-R; mysz do celowania.
- **Kamera**: domyślnie z góry (3/4, ok. 50°), z ustawieniami (odległość, kąt, obrót).
  Tryby kamery zmieniają się kontekstowo: łódka/statek (dalej, niżej, widać horyzont),
  latający wierzchowiec (wysoko, szeroko), wnętrza/lochy (bliżej).
- **UI responsywne**: dwa układy (pion/poziom), duże cele dotykowe, skalowanie interfejsu.

## 3. Postać i progresja

- **Bez klas. Jesteś tym, co nosisz.** Broń daje zestaw umiejętności (np. topór: 3 do wyboru na slot),
  zbroja i hełm dają kolejne. Zmiana ekwipunku = zmiana roli (tank, healer, DPS, zbieracz).
- **Uczysz się przez robienie.** Każda czynność rozwija osobną gałąź drzewka specjalizacji:
  walka danym typem broni, noszenie danego typu zbroi, zbieranie danego surowca,
  przetwarzanie, crafting konkretnych linii przedmiotów, żegluga, budownictwo.
- **Tiery (T1–T8)** przedmiotów i surowców. Wyższy tier wymaga wyższej specjalizacji. Każdy tier surowca to inny, nazwany materiał (np. miedź, żelazo, kobalt… w metalach; pełna lista w D-173), z własnym modelem i ikoną.
- **Wiele slotów postaci** w jednym świecie (wspólny zapis świata). Nieaktywne postaci gracza
  **żyją dalej w świecie jako symulowani gracze** (wg prostych ustawień zachowania),
  można je spotkać, handlować z nimi i **zaprosić do party**.

## 4. Gospodarka (serce gry)

### Łańcuch wartości
`surowiec (zbieranie)` → `przetworzony materiał (rafinacja)` → `przedmiot / komponent (crafting)` →
`użycie, zużycie, utrata` → popyt na nowe surowce.

### Źródła surowców
Drewno, kamień, ruda, włókno (bawełna/len), skóry (łowiectwo), ryby, zioła, uprawy (później),
rzadkie surowce (kryształy, esencje) z lochów i stref ryzyka.

### Ujścia surowców (warstwy zbytu)
1. **Crafting**: broń, zbroje, narzędzia, mikstury, jedzenie, torby, wierzchowce (siodła).
2. **Rynek**: sprzedaż symulowanym graczom (zlecenia kupna/sprzedaży, księga zleceń per miasto).
3. **Rozwój miast**: miasta same potrzebują surowców, by rosnąć (zlecenia miejskie, budowy).
4. **Gildie**: budowa i rozbudowa budynków gildii (siedziba, warsztaty, magazyn, przystań).
5. **Żegluga**: łódki → małe żaglowce → okręty; wieloczęściowe projekty budowlane.
6. **Wojna**: machiny oblężnicze, fortyfikacje, wyposażenie na bitwy o sektory.
7. **Utrzymanie**: naprawy ekwipunku, paliwo do warsztatów, podatki/czynsze, jedzenie (buffy).

### Ujścia srebra
Srebro też musi znikać, inaczej ceny rosną bez końca. Dziś (D-378): opłata za warsztat (5% wartości produktu),
ćwierć podatku od sprzedaży, nadwyżka skarbców miast. Główne ujścia docelowo: **instancjonowane siedziby gracza
i gildii** z rozbudową i mechanikami, **budowa okrętów**, **kolonizacja drugiego kontynentu** (bogatego w surowce
i niebezpiecznego), luksusy i prestiż.

### Rynek
- Każde miasto ma **osobny rynek** (brak globalnego), więc różnice cen między miastami tworzą handel.
- Zlecenia kupna i sprzedaży z cenami, ilościami, czasem wygaśnięcia; prowizja i podatek miasta.
- Symulowani gracze składają zlecenia według swoich potrzeb i oceny cen.
- Transport towarów jest fizyczny (udźwig, zwierzęta juczne, wozy, łodzie) i ryzykowny w strefach PvP.

### Zużycie i utrata (żeby gospodarka nie stanęła)
- Wytrzymałość ekwipunku i naprawy.
- Utrata przedmiotów przy śmierci w strefach ryzyka (patrz §6).
- Konsumpcja: jedzenie, mikstury, amunicja do machin, materiały eksploatacyjne statków.

## 5. Świat

- **Otwarty świat podzielony na sektory**, wczytywane płynnie (streaming). Sektor = jednostka
  terytorium, którą można przejąć. Granice sektorów są niewidoczne podczas eksploracji.
- **Kilka miast**, każde w innym biomie i z innym dostępem do surowców (np. miasto leśne: drewno i skóry,
  górskie: ruda i kamień, nadmorskie: ryby i żegluga, stepowe: włókno i uprawy). Handel między nimi to
  naturalna potrzeba.
- **Strefy bezpieczeństwa** (kolory jak w Albionie): niebieska, żółta, czerwona, czarna.
- **Woda**: rzeki, jeziora, morze, żegluga jako sposób transportu i osobna gałąź gry.
- **Lochy** (instancje i otwarte) z bossami, mechaniki obszarowe (telegrafy na ziemi).

## 6. Walka, śmierć i PvP

- Walka akcji z umiejętnościami z ekwipunku, telegrafy ataków obszarowych, party do 5 osób (później więcej).
- **Śmierć według strefy**:
  - niebieska: brak lootu, brak PK;
  - żółta: brak full lootu (np. utrata wytrzymałości / części zawartości torby), PK możliwe za karą;
  - czerwona: full loot przy śmierci z ręki gracza; PK dozwolone;
  - czarna: full loot zawsze, najlepsze surowce.
- **Przełącznik PK** w ustawieniach świata: można całkowicie wyłączyć napaści symulowanych graczy
  na gracza (tryb spokojny). Napady między symulowanymi graczami mogą nadal się dziać (do ustalenia).

## 7. Symulowani gracze

- Każdy ma **profil**: archetyp (zbieracz, rzemieślnik, handlarz, wojownik, PK-owiec, odkrywca),
  cechy (chciwość, odwaga, lojalność), specjalizacje, majątek, gildię, miasto domowe.
- Działają według **celów i potrzeb** (utility AI): zarobić, ulepszyć ekwipunek, zrobić zlecenie
  gildii, sprzedać towar, odwiedzić loch, zemścić się.
- **Poziomy szczegółowości symulacji (LOD)**:
  - blisko gracza: pełne agenty 3D, widoczne animacje i walka;
  - w załadowanych sektorach poza kadrem: uproszczona symulacja;
  - w dalekim świecie: symulacja statystyczna (abstrakcyjne wyniki: „zebrał 40 rudy, sprzedał…”).
- Imiona, gildie, czat symulowany (krótkie wiadomości, ogłoszenia handlowe), lista znajomych.

## 8. Miasta, gildie i terytoria

- **Miasta** mają poziom rozwoju, budynki (warsztaty, rynek, bank, przystań), zapotrzebowanie
  na surowce i zlecenia dla graczy. Rosną lub podupadają.
- **Każde miasto ma terytorium** (sektory). Sektory można przejmować w bitwach.
- **Gildie** (gracza i symulowane): członkowie, skarbiec, budynki, wojny o sektory.
- Gracz może założyć gildię, rekrutować symulowanych graczy i własne postaci z innych slotów.

## 9. Pojazdy i wierzchowce

- Wierzchowce lądowe (koń, muł juczny, wół do wozu): szybkość vs udźwig.
- Wierzchowce latające (późny etap): zmiana kamery, szybkie podróże, ograniczenia (strefy, lądowanie).
- Woda: łódka wiosłowa (wędkowanie) → łódź rzeczna (handel) → żaglowiec → okręt wojenny (działa, załoga).
- Budowa łodzi i statków w stoczniach z dużej ilości surowców i komponentów.
- Machiny oblężnicze (taran, balista, trebusz) do bitew o sektory.

## 10. Zapis i aktualizacje

- Zapis świata lokalnie, wiele slotów postaci w jednym świecie, opcjonalnie kilka światów.
- **Auto-aktualizacja APK z menu gry**: gra sprawdza najnowszą wersję, pobiera APK i uruchamia instalator Androida.

## 11. Tryb deweloperski

Konsola i panel (np. ukryty gest / klawisz `~`): teleport, spawn przedmiotów/surowców/potworów,
przyspieszanie czasu, podgląd i edycja rynków, podgląd celów symulowanych graczy, przełączanie LOD,
nakładki debug (granice sektorów, nawigacja, wydajność), szybki zapis/odczyt stanów testowych.

## 12. Kierunek artystyczny

Patrz `concept-art/README.md`: stylizowany, malarski realizm, kamera 3/4 z góry, ciepłe światło,
czytelność rozgrywki ponad detal. Start: greybox (proste bryły), grafika docelowa później.
