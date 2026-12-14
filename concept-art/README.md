# Grafiki koncepcyjne

Grafiki wygenerowane przez AI, przysłane przez autora projektu jako **kierunek artystyczny**.
Nie są to gotowe assety do gry, tylko punkt odniesienia dla stylu, kamery i klimatu.

| Plik | Co pokazuje | Systemy gry, które z tego wynikają |
|---|---|---|
| `01_okret_wojenny.jpg` | Galeon z działami na otwartym morzu, latarnia na skałach | Okręty, walka morska, kamera „morska” (dalsza, niżej) |
| `02_lodz_rzeczna.jpg` | Mała łódź żaglowa na rzece, pomosty, wieża strażnicza | Transport rzeczny, przystanie, łodzie handlowe |
| `03_wedkowanie.jpg` | Wędkowanie z łódki na jeziorze, „+Perch” | Rybołówstwo, łódka wiosłowa, pływające teksty zdobyczy |
| `04_polowanie_skorowanie.jpg` | Myśliwy obdziera jelenia ze skóry, pies, łuk | Łowiectwo, skóry/mięso, zwierzęta towarzyszące |
| `05_kuznia.jpg` | Kuźnia: kowadło, palenisko, sztabki, wózek z rudą | Crafting i przetwórstwo (ruda → sztabka → przedmiot) |
| `06_gornictwo.jpg` | Kopanie żyły rudy żelaza, muł juczny, wagonik | Zbieractwo, pasek postępu „+Iron Ore”, juczne zwierzęta |
| `07_loch_boss.jpg` | Drużyna 5 osób kontra kamienny golem w lochu | Lochy, party, telegrafowane ataki obszarowe (czerwone kręgi) |
| `08_miasto.jpg` | Miasto otoczone murem, rynek, fontanna, kramy | Miasta-huby, marketplace, rozwój miasta |
| `09_las_wycinka_walka.jpg` | Wycinka drzewa obok walki z wilkami | Otwarty świat, zbieranie pod presją, PvE/PvP w terenie |
| `biomy/10_biom_gory_snieg.jpg` | Góry: ośnieżone klify z soplami, zamarznięta rzeka, most linowy, obóz z ogniskiem, kryształy lodu, ruiny | Biom „Snowy mountains”: lód na wodzie, śnieżne czapy na skałach i drzewach |
| `biomy/11_biom_pustynia.jpg` | Pustynia: czerwone kaniony warstwowe, wydmy, spękana ziemia, oaza z palmami i wodospadem, kramy, czaszki | Biom „Desert”: kanion zamiast klifów, oazy, ślady wozów na drodze |
| `biomy/12_biom_wyzyny.jpg` | Wyżyny: szare klify z płyt skalnych, trawiaste płaskowyże, wąwóz z palisadą i wieżami, kamienie z runami, wodospad | Biom „Highlands”: przełęcze, umocnienia (obozy), menhiry |
| `biomy/13_biom_bagna.jpg` | Bagna: wierzby płaczące z korzeniami, ciemna woda z rzęsą i liliami, kładki, łódki, świecące grzyby, pałki | Biom „Swamp”: rzęsa na wodzie, kładki, wierzby |
| `biomy/14_biom_polany.jpg` | Polany: łąka w kwiatach, ścieżki, strumień z kamiennym mostkiem, płoty, brzozy i dęby, łuk ruin, motyle | Biom „Glades”: płoty, mostki, ruiny, gęste kwiaty |
| `biomy/15_biom_las.jpg` | Las: wielkie drzewa z korzeniami, strumień z kładką, paprocie, krzewy z jagodami, grzyby, kłody, kopczyki, drogowskazy | Biom „Forest”: gęsty podszyt, światło przez korony |

## Wspólne cechy stylu (wytyczne)

- **Kamera izometryczna / top-down 3/4**, ok. 45–55° w dół, lekko przybliżona.
- **Stylizowany realizm**: miękkie, malarskie tekstury, czytelne sylwetki, ciepłe światło.
- **Czytelność rozgrywki** ważniejsza niż detal: zasoby świecą, telegrafy ataków są jaskrawe.
- Paleta: nasycona zieleń, ciepłe drewno i kamień, turkusowa woda.
- Efekty UI w świecie: paski zdrowia nad głowami, pływające napisy zdobyczy, paski postępu.

## Biomy: co dzieli grę od tych grafik (stan G1, grudzień 2026)

Co już jest: teren i woda z shaderów, mgła i pora dnia, trawa, ozdoby i drzewa CC0 (Quaternius), pałki, lilie.
Największe różnice, od najważniejszej:

1. **Teren**: grafiki mają *malowane tekstury* (piasek z falami, spękana glina, mech, kamienie ścieżek, śnieg)
   i miękkie przejścia. U nas są kolory wierzchołków i szum. Do zrobienia: tekstury per biom (kafelkowe, mieszane
   „splat mapą”) albo bogatszy shader proceduralny.
2. **Skały i klify**: grafiki budują rzeźbę z *dużych modeli skał* (płyty, kolumny, warstwy kanionu, ośnieżone
   bloki z soplami). U nas klif to stok siatki terenu pomalowany w bloki. Do zrobienia: modele klifów i bloków
   skalnych ustawiane wzdłuż krawędzi płaskowyżów.
3. **Woda per biom**: lód ze spękaniami (góry), zielona woda z rzęsą (bagna), wartki strumień z pianą (las), oaza.
4. **Gęstość i kompozycja**: przy grafikach jest kilka razy więcej detalu na metr: kępy kwiatów, krzewy,
   kamyczki, liście na ziemi, ułożone w grupy przy drogach, skałach i wodzie, a nie losowo.
5. **Rzeczy ludzkie**: płoty, mostki, kładki, ruiny, drogowskazy, obozy, palisady, wozy. Nadają światu historię.
6. **Światło i kolor**: ciepłe słońce, wyraźne, miękkie cienie, lekkie AO, kolorowa mgła w głębi, promienie
   w lesie. Postprocess: tonemapping, korekcja kolorów, SSAO tam, gdzie telefon pozwoli.
   *Zrobione w G3 p. 1 (D-388…D-392); zostaje kolor gruntu polan.*
7. **Drzewa charakterystyczne dla biomu**: wierzby z korzeniami (bagna), brzozy (polany), wielkie dęby z
   korzeniami (las), palmy (oazy), ośnieżone sosny „w czapach” (góry).
