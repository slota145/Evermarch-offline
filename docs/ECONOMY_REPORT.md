# Raport ekonomii (2026-12-12, mapa W1 z 6 miastami)

Narzędzie: `GODOT=<ścieżka> tools/econ_report.sh [days=30] [after=7] [units=600] [cache=<plik>]`
(skrypt `game/tests/econ_report.gd`, nie trafia do eksportu). Świat seed 1, 30 dni w trybie abstrakcyjnym
(gracz daleko), ok. 2 minuty; każdy scenariusz gracza ok. 1 minuty (porównanie z kopią kontrolną tego samego świata).

## 1. Stan gospodarki po 30 dniach

| dzień | agenci | srebro agentów | transakcje | miasta zapłaciły | zebrane | wytworzone | przewiezione | utrzymanie |
|---|---|---|---|---|---|---|---|---|
| 1  | 200 | 3,1 mln  | 7,5 tys.  | 3,7 mln   | 107 tys.  | 23 tys.  | 10 tys.  | 0 |
| 10 | 248 | 21,1 mln | 84 tys.   | 37,1 mln  | 619 tys.  | 230 tys. | 53 tys.  | 5,2 mln |
| 30 | 248 | 49,6 mln | 223 tys.  | 128,3 mln | 1,53 mln  | 622 tys. | 147 tys. | 42,7 mln |

Cena (średnia z 3 dni) jako ułamek ceny bazowej miasta, przykładowo Dawnhold:

| linia | T1 | T2 | T3 | T4 |
|---|---|---|---|---|
| kłoda | 0,68 | 0,49 | – | – |
| kamień | 0,48 | 0,35 | 0,24 | 0,14 |
| ruda | 0,50 | 0,35 | 0,28 | 0,18 |
| włókno | 0,26 | – | – | – |
| skóra surowa | 3,89 | 0,17 | – | – |
| deski / bloki / sztabki / tkanina | ~1,4 | ~1,4 | ~1,4 | ~1,1–1,4 |
| skóra wyprawiona | 3,66 | 1,40 | – | – |

Wnioski:
1. **Inflacja.** Miasta drukują ok. 4,3 mln srebra dziennie, utrzymanie zabiera ok. 1,4 mln; srebro agentów rośnie
   o ok. 1 mln dziennie (średnio 200 tys. na agenta po 30 dniach) i nie stabilizuje się.
2. **Półprodukty stoją na suficie skupu miasta (1,4×).** Popyt miast (np. 800 desek/dzień) nie jest zaspokajany,
   więc skup ciągle podnosi cenę do maksimum. Wąskim gardłem są rzemieślnicy, nie surowce.
3. **Surowce są tanie (0,2–0,5×), a wyższe tiery tańsze od niższych.** Nadmiar surowców; na T3+ prawie nikt nie kupuje
   (zrzut 600 rudy T3 w Stonewatch: przez dobę sprzedało się 46 sztuk).
4. **Skóra T1 brakuje (3–4×), włókna jest za dużo (0,15×).** W Sunreach, Mirefen i Stonewatch skóra i skóra wyprawiona
   nie są w ogóle handlowane.
5. **Bogaci i biedni:** hutnicy (śr. 619 tys.), tracze (453 tys.), kamieniarze (385 tys.); narzędziowcy (143),
   alchemicy (44), hodowcy (883) i rozbójnicy (0) są praktycznie bez grosza.
6. **Biomy nie działają poza ekranem.** Zbieracze w trybie abstrakcyjnym „zbierają” każdy kształt węzła przy każdym
   mieście (`_start_trip` bierze dystans z `cities.json`, nie z mapy), więc ruda jest w Dawnhold, a drewno w Sunreach.
   Ścisły podział surowców na biomy (D-362) widać tylko w okolicy gracza.

## 2. Ingerencja gracza (od dnia 30, 600 sztuk, cena względem kopii kontrolnej)

Gracz przez godzinę co 10 minut bierze z rynku, co jest (kupno do 2× ceny / sprzedaż od 0,5× ceny), a resztę
wystawia jako zlecenie (kupno po 1,25× / sprzedaż po 0,8×).

| scenariusz | od ręki w godzinę | reszta | efekt na cenę: 6 h / 1 d / 3 d / 7 d |
|---|---|---|---|
| wykup 600 kłód T2 (Dawnhold) | 196 szt., śr. 39 (cena 38) | 404 kupione w dobę; razem 45,6/szt. | +32% / 0% / −5% / −5% |
| wykup 600 rudy T2 (Dawnhold) | 150 szt., śr. 49 (cena 50) | 450 kupione w dobę; razem 60/szt. | +12% / +17% / 0% / +13% |
| zrzut 600 kłód T2 (Dawnhold) | 34 szt. po 29 | 566 sprzedane w dobę; razem 28,8/szt. (0,75×) | −11% / −3% / +8% / +2% |
| zrzut 600 rudy T3 (Stonewatch) | 0 szt. | 46 sprzedane, 554 wróciło | −9% / −9% / +2% / +13% |
| zrzut 600 sztabek T2 (Dawnhold) | 128 szt. po 529 | 472 sprzedane w dobę; razem 468/szt. (0,79×) | −16% / 0% / 0% / 0% |

Wnioski:
1. **Rynek jest płytki od ręki** (ok. 100–200 sztuk T2 w godzinę), ale **bez dna w ciągu doby**: zlecenie na 400–600
   sztuk wypełnia się w dzień, bo symulowani gracze stale wystawiają nowy towar (boty rynkowe FakeTraders są wyłączone).
2. **Wpływ gracza jest mały i krótki:** najwyżej +32% / −16% na kilka godzin, po dobie ceny wracają do normy;
   na sąsiednie miasto i na półprodukty wpływu nie ma. Spekulacja (wykup i czekanie na wzrost) się nie opłaca,
   monopolu zrobić się nie da. Powód: wielu symulowanych graczy szybko odpowiada na wyższą cenę.
3. Zrzut kosztuje gracza ok. 20–25% wartości (sprzedaż poniżej ceny + podatek), wykup ok. +20%.

## 3. Po D-368 (2026-12-13): zbieracze według biomów, raport z mapą

Raport liczy teraz świat z wygenerowaną mapą, tak jak gra (wcześniej bez mapy). Zbieracze w mieście:

| miasto | drwale | kamieniarze-zbieracze | górnicy | zbieracze włókna | zielarze |
|---|---|---|---|---|---|
| Dawnhold (polana) | 12 | 1 | 2 | 6 | 1 |
| Thornwood (las) | 7 | 1 | 1 | 3 | 2 |
| Mirefen (bagno) | 7 | 1 | 1 | 3 | 2 |
| Frostpeak (śnieg) | 4 | 4 | 5 | 0 | 1 |
| Stonewatch (wyżyny) | 4 | 4 | 6 | 0 | 0 |
| Sunreach (pustynia) | 4 | 3 | 5 | 2 | 0 |

- **Przewozy kupców wzrosły o 73%** (254 tys. sztuk w 30 dni wobec 147 tys.), a transakcji jest o 25% więcej.
- Pojawiły się różnice cen między miastami: bloki kamienne w Dawnhold i Mirefen 1,5–1,9× (kamień jest daleko),
  w miastach skalnych 1,4×; kamień T1 w miastach skalnych ok. 1,0×, w leśnych 0,8×.
- Od ręki w Dawnhold da się kupić 533 kłody T2 (miejscowe drewno), ale tylko 92 rudy T2 (rudę trzeba przywieźć).
- Wpływ gracza na ceny jak wcześniej (zgodnie z decyzją autora): kilka do kilkunastu procent, a zmiany kupców
  między miastami dokładają szumu.
- Bez zmian: inflacja (srebro agentów 47 mln po 30 dniach), tanie surowce, brak skóry T1. Następny krok: skarbiec miasta.

## 4. Po D-369 (2026-12-13): skarbiec miasta

| dzień | srebro agentów | skarbce | razem | miasta zapłaciły (narastająco) |
|---|---|---|---|---|
| 1  | 3,0 mln  | 25,6 mln | 28,6 mln | 3,5 mln |
| 10 | 18,5 mln | 12,1 mln | 30,6 mln | 40,5 mln |
| 20 | 21,6 mln | 11,2 mln | 32,8 mln | 90,7 mln |
| 30 | 20,6 mln | 14,3 mln | 34,9 mln | 135,6 mln |

- **Inflacja zatrzymana:** srebro agentów stoi od ok. 15. dnia; razem przybywa ok. 0,2 mln dziennie (dopływ do skarbców + łupy).
- Skarbce Dawnhold, Frostpeak, Stonewatch i Sunreach skupują po pełnej cenie; Mirefen (0,88×) i Thornwood (0,80×) są niżej.
- Pierwsza próba (podatek od luksusu 5%, skarbiec na 1,5 dnia) opróżniała skarbce: miasta skupowały po 0,6–0,74×,
  a sztabki spadły do 0,3–0,5× ceny bazowej.
- Bez zmian zostają: tanie surowce (zwłaszcza wyższe tiery), brak skóry T1 (2,7–3,9×), nadmiar włókna (0,14–0,35×),
  biedni narzędziowcy, alchemicy i rozbójnicy. To następny krok.

## 5. Po D-370 (2026-12-13): zmiana zawodu

160 zmian zawodu w 30 dni. W każdym zawodzie zostaje co najmniej 40% planowanej obsady miasta (bez tego w świecie
bez mapy znikał handel kamieniem). Po 30 dniach: górnicy 20 → 25, hutnicy 19 → 24, tracze 19 → 28, myśliwi 19 → 24,
zielarze 6 → 14; zbieracze włókna 14 → 8, alchemicy 13 → 7, narzędziowcy 14 → 7, garbarze 13 → 7.

Przykładowe ceny w srebrze (średnia z 3 dni; „--” = brak handlu w tym czasie):

| | baza | Dawnhold | Frostpeak | Mirefen | Stonewatch | Sunreach | Thornwood |
|---|---|---|---|---|---|---|---|
| ruda T1 | 40 | 48 | 43 | 49 | 39 | 39 | -- |
| ruda T2 | 120 | 98 | -- | 98 | -- | -- | 102 |
| ruda T3 | 320 | 207 | -- | -- | -- | -- | 70 |
| ruda T4–T6 | 860 / 2300 / 6200 | -- | -- | -- | -- | -- | -- |
| sztabka T1 | 100 | 129 | 106 | 141 | 110 | 116 | 146 |
| sztabka T2 | 380 | 400 | 445 | 395 | 440 | 447 | 460 |
| kilof T1 | 550 (sklep 1100) | 1100 | 1002 | -- | 1100 | 1100 | -- |
| kilof T2 | 4000 (sklep 8000) | 8000 | 8000 | 8000 | 8000 | 8000 | 8000 |
| kilof T3 | 18000 (sklep 32400) | -- | 32400 | -- | -- | -- | -- |
| kilof T4–T6 | 48850 / 134350 / 365700 (sklep ×1,5–1,6) | -- | -- | -- | -- | -- | -- |

- Przed zmianą zawodu (D-369) ruda T2 kosztowała 48–64, a teraz ok. 100 (baza 120); ruda T1 jest przy cenie bazowej,
  sztabki T1–T2 nieco powyżej.
- Zostało: włókno 7–27 srebra (baza 30–90), skóra T1 47–110 (baza 40) przy skórze T2 po 12–49 (baza 110), handel
  towarami T4–T6 praktycznie nie istnieje, a kilofy kupuje się prawie wyłącznie w sklepie miejskim po 2× ceny bazowej
  (narzędziowcy nie zarabiają).

## 6. Po D-371 (2026-12-13): skóra, włókno, T4–T6

Srebro symulowanych graczy ok. 25 mln, skarbce 11 mln, miasta urosły do 248 mieszkańców. Myśliwych 29 (średnio 84 tys.
srebra), garbarzy 9 (32 tys.; wcześniej 7 osób po ok. 100–2400 srebra).

| | baza | Dawnhold | Frostpeak | Mirefen | Stonewatch | Sunreach | Thornwood |
|---|---|---|---|---|---|---|---|
| skóra T1 | 40 | 42 | 95 | 97 | 59 | -- | 62 |
| skóra T2 | 110 | 41 | 171 | 109 | 78 | -- | 96 |
| skóra wyprawiona T1 | 90 | 137 | 201 | 205 | 162 | -- | 158 |
| skóra wyprawiona T2 | 350 | 601 | 582 | 486 | -- | -- | 481 |
| skóra wyprawiona T3 | 1075 | 1477 | 1744 | -- | -- | -- | -- |
| włókno T1 | 30 | 11 | 32 | 11 | 43 | 11 | 16 |
| ruda T1 | 40 | 57 | 15 | 42 | 21 | 26 | 47 |
| ruda T2 | 120 | 67 | 43 | 68 | 52 | 43 | 69 |
| ruda T3 | 320 | 333 | -- | -- | 118 | 36 | 293 |
| kłoda T4 | 680 | 411 | -- | -- | -- | -- | -- |
| kilof T1 | 550 (sklep 1100) | 74 | 1100 | -- | 1100 | 1100 | -- |
| kilof T2 | 4000 (sklep 8000) | 8000 | 8000 | 8000 | 8000 | 8000 | 8000 |
| kilof T3 | 18000 (sklep 32400) | -- | 32400 | -- | 32400 | 32400 | -- |
| kilof T4 | 48850 (sklep 78160) | -- | -- | -- | 78160 | -- | -- |

- Skóra i skóra wyprawiona znowu są w handlu (wcześniej w połowie miast wcale), a towary T4 pojawiają się na rynku.
- Włókno w Dawnhold, Mirefen i Sunreach stoi na dolnej cenie zbieraczy (ok. 11; baza z mnożnikiem miasta), w pozostałych blisko bazy.
- Próba z sufitem skupu 2,5×: skóra jeszcze droższa, ale skarbce wydawały wszystko na skup i miasta przestały rosnąć (200 mieszkańców
  przez 30 dni); zostało 1,8×.
- Zostało: narzędziowcy (średnio ok. 1300 srebra), kilofy T2+ prawie tylko ze sklepu, T5–T6 bez handlu, tanie deski w Dawnhold.

## 7. Po D-372 (2026-12-13): narzędzia, T5–T6, zalegający towar

Srebro symulowanych graczy ok. 23 mln (część przeszła do skarbców: 15 mln). Narzędziowcy średnio 3,7 tys. srebra
(było ok. 600–1300), garbarze 16 tys. (12 osób), myśliwi 70 tys.

| | baza | Dawnhold | Frostpeak | Mirefen | Stonewatch | Sunreach | Thornwood |
|---|---|---|---|---|---|---|---|
| kilof T1 | 550 (sklep 1100) | 311 | 330 | 421 | 488 | 674 | 501 |
| kilof T2 | 4000 (sklep 8000) | 8000 | 3516 | -- | 7323 | 8000 | 5974 |
| kilof T5 | 134350 (sklep 201525) | -- | 201525 | -- | -- | -- | -- |
| deska T1 | 80 | 71 | 37 | 48 | 52 | 118 | 27 |
| deska T2 | 300 | 378 | 273 | 202 | 169 | 289 | 126 |
| deska T5 | 7070 | 10535 | 13060 | 5910 | 7902 | 12163 | 3978 |
| skóra T1 | 40 | 102 | -- | 106 | -- | -- | 61 |
| skóra wyprawiona T1 | 90 | 200 | 236 | 207 | -- | 215 | 294 |
| włókno T1 | 30 | 17 | 44 | 11 | 45 | -- | 15 |

- Kilofy T1 robione przez narzędziowców są tańsze od sklepu, a T2 w połowie miast też już od graczy.
- Deski T5 handlowane we wszystkich miastach; T6 wciąż prawie bez handlu (popyt miasta 2 sztuki dziennie).
- Deski w Dawnhold wróciły do bazy, tanie są teraz w Thornwood (najwięcej drwali).
- Zostało: włókno tanie w trzech miastach (tkanina z bandytów konkuruje z tkaczami), biedni alchemicy (ok. 460 srebra).

## 8. Wirtualni gracze „innych sesji” (D-375, 2026-12-13)

Na każde miasto 100 wirtualnych graczy (zbieracze, myśliwi, rzemieślnicy) w grupach miasto × zawód × tier,
handlujących przez prawdziwe księgi zleceń; popyt miasta ×1,9. Po 30 dniach: transakcji 456 tys. (po D-372: 349 tys.),
srebro widocznych graczy 32 mln, wirtualnych 21 mln, skarbce prawie puste (skup ×0,6). Symulacja 30 dni ok. 385 s
(bez wirtualnych ok. 300 s).

| | baza | Dawnhold | Frostpeak | Mirefen | Stonewatch | Sunreach | Thornwood |
|---|---|---|---|---|---|---|---|
| ruda T1 | 40 | 33 | 16 | 36 | 16 | 15 | 29 |
| ruda T4 | 860 | 376 | 384 | 451 | 310 | 468 | -- |
| deska T1 | 80 | 23 | 74 | 25 | 49 | 34 | 23 |
| deska T5 | 7070 | 8852 | 12853 | 7170 | 12379 | 14553 | 12726 |
| deska T6 | 19300 | 28874 | 28450 | 15878 | -- | 23591 | -- |
| skóra T1 | 40 | 64 | 59 | 55 | 52 | 60 | 50 |
| skóra wyprawiona T2 | 350 | 460 | 500 | 428 | 428 | 415 | 368 |
| kilof T1 | 550 (sklep 1100) | 306 | 290 | 286 | 411 | 506 | 728 |

- Rynek jest głębszy: T5–T6 (deski, sztabki, skóra) w handlu w większości miast, skóra i skóra wyprawiona blisko bazy.
- Surowce (ruda, kłody, włókno) i półprodukty T1–T4 stoją na dolnych cenach: wirtualni produkują, a jedynym
  konsumentem jest skup miasta, ograniczony skarbcem (wszystkie skarbce puste, skup po 0,6×).
- Narzędziowcy znów biedni (widoczni średnio ok. 660 srebra): konkurencja wirtualnych narzędziowców przy tanich składnikach.
- Próby: 150 wirtualnych na miasto z popytem ×4,8 i skarbcem zasilonym na start 3 dniami popytu dawały wyższe ceny,
  ale 4× więcej srebra u graczy; bez zasilenia skarbce pustoszały już po 5 dniach.
- Wniosek: brakuje wirtualnych konsumentów (poszukiwacze przygód zużywający broń, zbroje, mikstury, narzędzia).

## 9. Wirtualni poszukiwacze przygód i płatnerze (D-376, 2026-12-13)

100 poszukiwaczy przygód na miasto zużywa sprzęt (0,2 sztuki części dziennie) i kupuje go na rynku. Po 30 dniach:
transakcji 590 tys., skarbce 43 mln (4 z 6 miast kupują po pełnej cenie), srebro wszystkich 132 mln (start 46 mln).
Monety z przygód 98 mln w 30 dni, zużyty sprzęt 24,6 tys. sztuk.

| | baza | Dawnhold | Frostpeak | Mirefen | Stonewatch | Sunreach | Thornwood |
|---|---|---|---|---|---|---|---|
| ruda T1 | 40 | 72 | 60 | 67 | 63 | 59 | 55 |
| sztabka T1 | 100 | 175 | 153 | 162 | 164 | 167 | 147 |
| sztabka T3 | 1150 | 715 | 689 | 867 | 662 | 1235 | 1403 |
| deska T1 | 80 | 37 | 81 | 77 | 64 | 100 | 46 |
| deska T6 | 19300 | 6702 | 16789 | 22219 | 26855 | 27461 | 23432 |
| skóra wyprawiona T2 | 350 | 839 | 795 | 633 | 717 | 843 | 559 |
| napierśnik płytowy T1 | 750 (sklep 1500) | -- | 808 | 1500 | 840 | 774 | 1493 |
| mikstura leczenia T2 | 138 | 248 | 148 | 20 | 188 | 229 | 48 |

- Popyt na sprzęt podniósł łańcuch metalu: ruda i sztabki T1 powyżej bazy (wcześniej 0,3–0,5×), skarbce znów pełne.
- Skóra wyprawiona droga (1,6–2,7×): zbroje skórzane ją zużywają.
- Do obserwacji: srebro rośnie o ok. 3 mln dziennie (monety z przygód). Część trafia do skarbców (podatek od bogactwa),
  które przy pełnym skupie gromadzą srebro. Jeśli ceny zaczną rosnąć w dłuższych przebiegach, potrzebny będzie odpływ
  (np. naprawy sprzętu lub opłaty za wejście do lochów).
- Narzędziowcy i płatnerze wciąż dość biedni (widoczni ok. 2–10 tys. srebra); deski T1–T3 tanie w Dawnhold i Thornwood.

## 10. Odpływ srebra (D-379, 2026-12-13)

Opłata za warsztat 5% wartości produktu, ćwierć podatku od sprzedaży znika, nadwyżka skarbca ponad 3 dni popytu ubywa
(ok. 26% dziennie). Po 30 dniach: transakcji 574 tys., srebro wszystkich 101 mln (bez odpływu 132 mln), z gry zniknęło
31,6 mln (z tego 24,4 mln opłaty za warsztaty). Przedłużenie do 50 dni: przyrost srebra spada z ok. 3 mln dziennie
do 1,0 mln (dni 30–40) i 0,6 mln (dni 40–50); skarbce zatrzymują się na ok. 28 mln.

| dzień | agenci | wirtualni | skarbce | razem |
|---|---|---|---|---|
| 10 | 31 mln | 29 mln | 3 mln | 62 mln |
| 30 | 46 mln | 39 mln | 16 mln | 101 mln |
| 40 | 45 mln | 39 mln | 28 mln | 111 mln |
| 50 | 49 mln | 43 mln | 26 mln | 118 mln |

Ceny T1 po 30 dniach (× bazy, sześć miast): ruda 0,76–0,99, sztabka 0,82–1,38, deska 0,93–1,35, skóra wyprawiona 1,37–1,88.

- Próba z połową podatku spalaną: srebro 95 mln, ale skarbce puste (miasta kupują po ×0,65–0,7), ruda i sztabki T1 spadły
  do 0,5–0,7×. Za dużo odpływu naraz, stąd 25%.
- Odpływ wyhamowuje wzrost, ale go nie zatrzymuje całkiem; docelowe duże ujścia to siedziby gracza i gildii, okręty
  i kolonizacja drugiego kontynentu (plan autora).

## 11. Więcej skór (D-381, 2026-12-13)

Zwierzyny ze skórą w świecie: 1066 sztuk zamiast 546 (teraz we wszystkich 6 biomach). Wirtualny myśliwy: skóra T1 w 5 s
zamiast 15; widoczny: 4–12 zabitych zwierząt na wyprawę zamiast 2–7. Po 30 dniach wirtualni myśliwi zdobyli 223 tys. skór
(wcześniej 44 tys.), a ich liczba wzrosła przez zmiany zawodu z 31 do 64.

| × bazy (sześć miast) | przed | po |
|---|---|---|
| skóra surowa T1 | 1,46–2,13 | 0,95–1,27 |
| skóra surowa T2 | 1,55–2,33 | 0,46–0,89 |
| skóra wyprawiona T1 | 1,37–1,88 | 0,97–1,59 |
| skóra wyprawiona T2 | 1,80–2,15 | 0,92–1,19 |

- Pierwsza próba (7 s na skórę T1) obniżyła głównie T2; T1 zeszła dopiero przy 5 s.
- Skóra surowa T2 jest teraz tania (0,5–0,9×); jeśli to zostanie, można zwolnić łowy T2 z 7 s do ok. 9 s.
- Włókno dalej tanie (0,2–0,5× w T2): tkanina przychodzi też z bandytów.

## 12. Tkanina tylko z krosna (D-383, 2026-12-13)

Przeciwnicy nie upuszczają tkaniny. Po 30 dniach: włókno T1 0,43–0,89×, T2 0,37–0,70× (wcześniej 0,17–0,50×), tkanina T1–T2
0,83–1,54×. Srebro wszystkich 94 mln, transakcji 515 tys.

## 13. Gildie (D-421, 2026-12-15)

Składki gildii (2–4% przyrostu dochodu netto z rynku, raz na dobę) przenoszą srebro z portfeli symulowanych graczy do
12 skarbców. Po 30 dniach skarbce trzymają 3,7 mln srebra, czyli 3,9% całego srebra świata (95 mln; dzień 10: 1,1 mln,
dzień 20: 2,3 mln). Srebro wszystkich i liczba transakcji (513 tys.) bez zmian względem punktu 12: składka nie hamuje
handlu. Skarbce na razie tylko rosną; wydawać je będą budynki gildii (M11b).

## 14. Siedziby gildii (D-430, D-431, 2026-12-15)

Budynki siedzib (Sala, Kwatery, Brama podróżna) kosztują srebro ze skarbca i surowce z magazynu; symulowani członkowie
oddają 12% towaru potrzebnego do budowy, zanim sprzedadzą resztę. Po 30 dniach 12 gildii symulowanych:

| | pierwsze koszty | po podniesieniu srebra (obecne) |
|---|---|---|
| zbudowane poziomy | 22 | 23 |
| srebro wydane na budowę | 54 tys. | 123 tys. |
| surowce oddane przez członków | 22,5 tys. szt. | 19,0 tys. szt. |
| surowce w magazynach (czekają) | 9,5 tys. szt. | 8,9 tys. szt. |
| skarbce gildii | 3,6 mln | 3,5 mln |
| srebro wszystkich / transakcje | 95,1 mln / 547 tys. | 96,1 mln / 515 tys. |

- Tempo budowy wyznaczają surowce, nie srebro: gildie stawiają ok. 2 poziomy na miesiąc każda, a poziomy 2+ (towar T2,
  500 + 500 + 150 sztuk na salę) zbierają się tygodniami. Tak ma być: siedziba to projekt na długo.
- Darowizny nie szkodzą rynkowi: 19 tys. sztuk to ok. 1% wytworzonego towaru (1,64 mln), ceny i liczba transakcji
  bez zmian względem punktu 13.
- Srebro skarbców dalej prawie tylko rośnie (budowa zjada 3,5% tego, co wpłynęło). Wydawać je będą zlecenia gildyjne
  i skup brakujących surowców ze skarbca (M11c); wtedy budowa przyspieszy, a srebro wróci do obiegu.
