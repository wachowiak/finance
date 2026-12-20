# Momentum GPW: raport końcowy z testów strategii (październik 2026)

Stan na 5.10.2026. Materiał edukacyjny, a nie rekomendacja inwestycyjna. Przed jakąkolwiek decyzją wymaga weryfikacji przez człowieka.

---

## 1. Najważniejsze w pięciu punktach

1. **Przewaga strategii prawdopodobnie istnieje, ale jest mniejsza, niż pokazuje backtest.** We wszystkich testach strategia wyraźnie bije uniwersum, także na historycznych składach indeksów: CAGR 26,6% wobec 11,4%. Wynik z backtestu (30% CAGR, Sharpe 1,66) to jednak górna granica, a nie oczekiwanie.
2. **Realistyczne oczekiwania nie zmieniają się względem SPEC.** Wszystkie trzy wartości to szacunki agentów:
   - CAGR **15–20%** (środek około 17–18%);
   - Sharpe **0,9–1,1**;
   - **dzienne obsunięcie −30…−37%**, czyli głębsze niż −19% z backtestu.
3. **Obsunięcie −19% to szczęśliwy dzień kalendarza.** Gdyby decyzję podejmować 1–20 sesji wcześniej, dzienne obsunięcie wynosi prawie zawsze −27…−37% (mediana −33,5%). W 10 z 12 przypadków jest to krach COVID z marca 2020, przez który dzień z SPEC przeszedł bez głębokiego spadku. Stopa zwrotu jest natomiast stabilna (26–31%).
4. **Backtest point-in-time dał wynik NIEJEDNOZNACZNY**, bo pokrycie cenami wynosi 84,4% przy wymaganych 90%. Brakujących notowań spółek wycofanych z giełdy nie da się zdobyć bezpłatnie, więc ten werdykt jest praktycznie trwały. O strategii rozstrzygnie forward-test.
5. **Konsensus trzech agentów: nie zmieniać żadnego parametru** (3:0). Jedyne zmiany dotyczą pomiaru i raportowania. Następny punkt decyzji to monitor obsunięcia (−25% i −35%) albo przegląd po około 24 miesiącach forward-testu, czyli jesienią 2028.

---

## 2. Co zostało zrobione

| Etap | Wynik |
|---|---|
| Debata nr 1 i decyzje D1–D11 | Wdrożone w skryptach: limit 20% z nadwyżką do gotówki, sektory SPEC, dziennik rebalansów, monitor obsunięcia, wariant papierowy N=10, polityka zdarzeń korporacyjnych, status PILOT/OFFICIAL |
| Poprawka danych w Skrypcie A | CCC jest pobierane jako MDV (Modivo), SPL jako EBP (Erste). CMR (Comarch) oznaczony jako wycofany. Uniwersum ma 116 spółek. |
| Testy odporności (`robustness.py`) | C1: Sharpe skorygowany o liczbę testów. C2: wrażliwość na dzień rebalansu. C5: wynik bez najlepszych pozycji. |
| Backtest point-in-time (`pit/`) | Składy z 47 rewizji GPW Benchmark (03.2014–09.2025): 283 spółki, dokładnie 140 w indeksach w każdym miesiącu. Mapa tickerów zweryfikowana w Yahoo. |
| Debata nr 2 (3 agenty) | Konsensus co do oczekiwań i tabela rekomendacji R1–R7 |

---

## 3. Wyniki

### 3.1 Backtest na obecnych składach (Skrypt A, 2013-06 – 2026-09)

| | CAGR | Zmienność | Sharpe | MaxDD miesięczny | MaxDD dzienny |
|---|---|---|---|---|---|
| Strategia | **30,3%** | 16,9% | **1,66** | −11,9% | −18,6% |

**Koszty wykonania.** Dodatkowy koszt wykonania obniża CAGR i Sharpe:

| Dodatkowy koszt | CAGR | Sharpe |
|---|---|---|
| 0,5% | 28% | 1,56 |
| **1% (najbardziej realistyczny wariant)** | **26%** | **1,46** |
| 2% | 22% | 1,25 |

Strategia wykonuje około 32 transakcji rocznie.

**Skąd bierze się wynik.** Stopę zwrotu daje głównie selekcja: sama selekcja osiąga 30% CAGR, a uniwersum kupione i trzymane 18%. Filtr trendu ogranicza ryzyko: bez niego dzienne obsunięcie wynosi −27%, z nim −19%.

| Wariant | CAGR | Sharpe | MaxDD miesięczny |
|---|---|---|---|
| Uniwersum (kup i trzymaj) | 18% | 1,09 | −24% |
| Sam filtr trendu | 17% | 1,32 | −13% |
| Sama selekcja | 30% | 1,45 | −22% |
| Pełna strategia | 30% | 1,66 | −12% |

**Pozostałe parametry:**
- **Podatek:** na IKE/IKZE CAGR wynosi 30,0%, na zwykłym rachunku byłby 25,4%.
- **Pojemność:** około 0,5 mln zł przy płynności 5% średniego obrotu przez 3 sesje. To tyle, ile wynosi Twój kapitał referencyjny.

### 3.2 Testy odporności

**C1, Sharpe skorygowany o liczbę testów.**
- Próg dla najlepszej z N przypadkowych strategii wynosi 0,50, 0,57 i 0,64 odpowiednio dla 20, 40 i 80 prób. Zmierzony Sharpe 1,66 jest daleko powyżej, a prawdopodobieństwo, że to przypadek, jest bliskie zera.
- **Zastrzeżenie:** założenie testu jest łagodne, a faktycznie przetestowanych wariantów było więcej niż 80.
- Bootstrap blokowy daje Sharpe od 1,19 do 2,05 (przedział 90%). To tylko szum próbkowania. Bootstrap nie uwzględnia ryzyka, że parametry dobrano do historii.

**C2, wrażliwość na dzień rebalansu.**

| Dzień decyzji | CAGR | Sharpe | MaxDD dzienny |
|---|---|---|---|
| koniec miesiąca (SPEC) | 30,3% | **1,66** | **−18,6%** |
| 1 sesja wcześniej | 27,9% | 1,65 | −28,9% |
| 2 sesje | 25,9% | 1,40 | −35,6% |
| 3 sesje | 28,8% | 1,44 | −36,7% |
| 4 sesje | 30,0% | 1,55 | −33,9% |
| 5 sesji | 31,1% | 1,46 | −33,9% |
| 7 sesji | 28,4% | 1,33 | −35,9% |
| 10 sesji | 28,7% | 1,39 | −27,2% |
| 12 sesji | 26,2% | 1,26 | −33,8% |
| 15 sesji | 29,9% | 1,53 | −18,0% |
| 18 sesji | 28,3% | 1,54 | −33,2% |
| 20 sesji | 26,5% | 1,44 | −33,0% |

Dzień z SPEC daje najlepszy Sharpe i niemal najpłytsze obsunięcie spośród 12 wariantów. Mediana dla wszystkich dni decyzji to CAGR 28,6%, Sharpe 1,45 i dzienne obsunięcie −33,5% (najgorsze −36,7%).

**Hipoteza COVID jest potwierdzona (R3, `robustness.py` z 5.10.2026).** Przy 10 z 12 dni decyzji najgłębszy spadek przypada na krach z lutego–kwietnia 2020: szczyt 24.02–20.03, dołek 13.03–9.04, a dla 12 sesji wcześniej dopiero 1.06. Tylko dzień z SPEC i wariant 15 sesji wcześniej przeszły przez krach płycej. Ich najgłębszy spadek to dopiero korekta z jesieni 2020 (−18%). Najbardziej prawdopodobna przyczyna przy dniu z SPEC to wyjście filtra trendu do gotówki na koniec lutego 2020, po pierwszym tygodniu spadków. Raport podaje daty, ale nie poziom ekspozycji, więc samego mechanizmu bezpośrednio nie sprawdzono.

Co z tego wynika:
- **Obsunięcie −19% z backtestu to efekt jednego szczęśliwego wyjścia, a nie cecha strategii.** Realistyczne dzienne obsunięcie przy gwałtownym krachu to −30…−37%.
- **Filtr trendu jest miesięczny i nie zareaguje w trakcie miesiąca.** Krach trwający 2–3 tygodnie strategia przejdzie w pełnej ekspozycji, jeśli zacznie się po dniu decyzji. Prędzej czy później tak się stanie. Nie jest to argument za zmianą filtra: szybszy filtr przetestowano w SPEC i odrzucono, a zmiana na podstawie tej samej próbki łamałaby §13.4. Jest to argument za psychicznym i finansowym przygotowaniem na spadek rzędu −35%, zgodnie z progami monitora M1.
- **Cała historia zawiera jeden taki krach,** więc nawet rozkład z 12 dni decyzji opiera się w praktyce na jednym zdarzeniu.

**C5, wynik bez najlepszych pozycji.**

| Usunięte najlepsze pary spółka–miesiąc | CAGR | Sharpe | Nadwyżka nad uniwersum |
|---|---|---|---|
| 0 | 30,3% | 1,66 | +12,2 p.p. |
| 1 | 28,9% | 1,63 | +11,1 p.p. |
| 3 | 27,2% | 1,60 | +9,7 p.p. |
| 5 | 25,6% | 1,60 | +8,4 p.p. |
| 10 | 22,3% | 1,48 | **+5,7 p.p.** |

Dziesięć największych wkładów:
- ASB 2021-03 (+13,5%), 2026-09 (+6,8%) i 2021-02 (+6,0%);
- XTB 2020-07 (+8,4%) i 2020-06 (+6,5%);
- JSW 2016-08 (+9,1%), SNT 2024-02 (+8,4%), SCW 2026-01 (+8,2%), ELT 2024-05 (+6,7%), 11B 2017-02 (+6,1%).

Wynik ma „gruby ogon”, co jest typowe dla momentum. Ostatnie 12 miesięcy jest mocno zawyżone dwoma takimi trafieniami (SCW i ASB), więc należy się spodziewać, że kolejne lata wypadną bliżej średniej.

### 3.3 Backtest point-in-time: historyczne składy indeksów

| | Obecne składy | Historyczne składy (PIT) | Różnica |
|---|---|---|---|
| CAGR strategii | 30,3% | **26,6%** | −3,7 p.p. |
| Sharpe | 1,66 | 1,51 | −0,15 |
| MaxDD dzienny | −18,6% | −19,3% | ≈ |
| CAGR uniwersum (równe wagi) | 18,1% | **11,4%** | −6,7 p.p. |
| MaxDD miesięczny uniwersum | – | −36,1% | |
| **Przewaga nad uniwersum** | +12,2 p.p. | **+15,2 p.p.** | |

**Ponowny przebieg z mapowaniem sektorów (R2, 5.10.2026).** Spółki historyczne mają już własne sektory SPEC zamiast wspólnego sektora „inne”.

| | PIT, sektor „inne” | PIT z sektorami |
|---|---|---|
| CAGR strategii | 26,6% | **26,7%** |
| Sharpe | 1,51 | 1,50 |
| MaxDD miesięczny | −14,2% | −14,2% |
| MaxDD dzienny | −19,3% | −21,1% |
| Przewaga nad uniwersum | +15,2 p.p. | **+15,2 p.p.** |

Limit „3 spółek w sektorze inne” praktycznie nie wpływał na wynik. Zmiana mieści się w zaokrągleniu, więc wynik PIT jest stabilny.

**Werdykt według progów zatwierdzonych przed testem: NIEJEDNOZNACZNE.** Pokrycie cenami wynosi 84,4% par spółka–miesiąc przy wymaganych 90%.

Jak to czytać:
- **Zawyżenie istnieje, ale w strategii jest umiarkowane.** Wynikało głównie z tego, że w benchmarku brakowało spółek, które później spadły. Momentum w dużej mierze takich spółek unikał.
- **Najmocniejszy dowód to ryzyko, nie stopa zwrotu.** Strategia traci miesięcznie najwyżej 14%, a uniwersum 36%. Tego nie tłumaczy sam słabszy benchmark.
- **Przewaga +15,2 p.p. jest liczbą zawyżoną.** Kierunek wpływu brakujących danych jest nieznany: upadłości obciążyłyby bardziej benchmark, przejęcia pomogłyby obu stronom.
- **Pierwszy przebieg miał ograniczenie.** Spółki spoza listy SPEC (~150) trafiały do jednego sektora „inne”, więc strategia mogła trzymać najwyżej 3 z nich naraz. Ponowny przebieg z mapowaniem sektorów dał niemal identyczny wynik (powyżej).
- **Wniosek:** PIT potwierdza, że przewaga istnieje, ale nie mówi, jak jest duża.

**Brakujące notowania** to około 90 spółek, głównie wycofanych z giełdy:
- upadłości: GetBack, Getin Noble, Idea Bank, Elektrobudowa, Rafako, Kopex, Ursus, Hawe i inne;
- przejęcia: Lotos, PGNiG, Comarch, Ciech, Orbis, Netia, Play i inne.

Stooq usuwa symbole wycofanych spółek, a archiwum GPW blokuje automatyczne pobieranie. Notowania dałoby się uzupełnić z płatnej bazy albo z platformy brokera. Gdybyś je zdobył, wczytuje się je skryptem `pit/convert_prices.py`, a kolejność jest w `pit/prices_TODO.csv`. Do progu 90% wystarczy 13 największych.

---

## 4. Debata nr 2: trzy agenty

Autor broni strategii, Krytyk szuka jej słabości, a Mediator rozstrzyga spory. Debata trwała dwie rundy wymiany stanowisk i rundę rozstrzygającą. Każda rola działała na innym modelu.

### 4.1 Jak zmieniały się stanowiska

| | Autor | Krytyk | Mediator (konsensus) |
|---|---|---|---|
| CAGR (szacunek) | runda 1: 18–23%, runda 2: **16–22%** | 15–20% (środek 17–18%) | **15–20%, środek 17–18%** |
| Sharpe | 1,0–1,3, potem **0,9–1,2** | 0,8–1,1, potem **0,9–1,1** | **0,9–1,1** |
| MaxDD dzienny | −30…−37% | −30…−40% | **−30…−37%** |
| MaxDD miesięczny | −20…−30% | −20…−30% | **−20…−30%** |
| SPEC (dla porównania) | | | CAGR 15–20%, Sharpe 0,8–1,1, MaxDD −25…−35% |

Najważniejsze zmiany stanowisk:
- **Autor** przyznał, że Sharpe skorygowany o liczbę testów (C1) niewiele mówi, że wyniki należy raportować medianą z C2 i że realistyczny jest wariant z kosztem 1%. Wycofał dwie propozycje: przycięcie ASB (limit 20% jest już wdrożony) oraz papierowe transze rebalansu (każdy dodatkowy wariant zwiększa ryzyko dopasowania do historii).
- **Krytyk** wycofał zarzut o braku dywidend, bo obie serie liczone są ze zwrotem całkowitym. Przyznał, że zawyżenie dotyczyło głównie benchmarku. Utrzymał jednak, że to dowód na istnienie przewagi, a nie na jej rozmiar.

### 4.2 Czy dane zmieniają ocenę strategii?

**Częściowo.** Oczekiwany wynik się nie zmienia, bo SPEC był już ostrożny. Zmienia się natomiast stopień pewności:
- **rośnie** pewność, że przewaga istnieje (PIT, różnica obsunięć, dolna granica bootstrapu wyraźnie nad progiem);
- **spada** wiarygodność 30% jako punktu odniesienia, bo to górny kraniec rozkładu;
- **ryzyko ogona rośnie**: realne obsunięcie dzienne to −30…−37%.

### 4.3 Czy warto coś poprawiać w strategii?

**Nie** (3:0). SPEC §13.4 nie pozwala zmieniać parametrów na podstawie tej samej próbki, a C2 i C5 pochodzą właśnie z niej. PIT jest niejednoznaczny, a pokrycia danych nie da się realnie podnieść. Dane nie wskazują też błędu w konstrukcji strategii. Ryzyko leży w realizacji: poślizgu cen, pojemności równej kapitałowi i koncentracji pozycji. Te rzeczy się mierzy, a nie dostraja parametrami.

### 4.4 Rekomendacje i głosy

| Nr | Rekomendacja | Uzasadnienie | Kategoria | Siła | Wpływ | Głosy (A / K / M) | Status |
|---|---|---|---|---|---|---|---|
| **R1** | Bez zmian parametrów. Forward-test od sygnału 2026-10 (wykonanie 2.11.2026), kapitał bez zmian. | SPEC §13.4. Dane nie dają podstaw do zmian. | operacyjne | 5 | 5 | ZA / ZA / ZA, **3:0** | już obowiązuje (D1–D11) |
| **R2** | Jeden ponowny przebieg PIT z mapowaniem sektorów. Wynik podany jako przedział, werdykt pozostaje NIEJEDNOZNACZNE. | Usuwa sztuczny limit 3 spółek w sektorze „inne”. Nie prowadzi do decyzji o portfelu. | raportowe | 4 | 2 | ZA / ZA / ZA, **3:0** | **wykonane 5.10.2026**: CAGR 26,7%, Sharpe 1,50, przewaga +15,2 p.p. Werdykt bez zmian. |
| **R3** | Sprawdzić hipotezę COVID datami. Raportować C2 jako medianę i najgorszy przypadek, a nie punkt z SPEC. | Punkt z SPEC to najlepszy z 12 wyników. Oczekiwania trzeba opierać na rozkładzie. | raportowe | 4 | 2 | ZA / ZA / ZA, **3:0** | **wykonane 5.10.2026**: 10 z 12 dołków w okresie COVID, mediana MaxDD −33,5% |
| **R4** | Kwartalnie porównywać faktyczny poślizg z dziennika rebalansów z założeniem 1%. Nie zwiększać kapitału ponad 0,5 mln zł w czasie forward-testu. | Pojemność strategii równa się kapitałowi. Wariant z kosztem 1% jest realistyczny. | operacyjne | 4 | 4 | ZA / ZA / ZA, **3:0** | **wymaga Twojej zgody** |
| **R5** | Zapisać kryteria oceny forward-testu przed 2.11.2026. Nie wyciągać wniosków przed upływem około 24 miesięcy. Monitor obsunięcia działa cały czas: przy −35% przegląd decyzyjny także wcześniej. Wariant N=10 tylko jako obserwacja. | Chroni przed dopasowywaniem wniosków do wyniku. | operacyjne | 5 | 3 | ZA / ZA / ZA, **3:0** | **wymaga Twojej zgody** (projekt kryteriów niżej) |
| R6 | Limit 20% dla ASB | Już wdrożony. Zadziała przy sygnale 2026-10. | operacyjne | – | – | bezprzedmiotowe | wdrożone |
| **R7** | Papierowy wariant transz: rebalans w 3 równych transzach w dniach ustalonych z góry. Kryterium sukcesu: mniejszy rozrzut wyników, a nie wyższy CAGR. Bez kapitału, przegląd po około 24 miesiącach. | C2 pokazuje, jak ryzyko zależy od dnia decyzji. Transze to sprawdzą na nowych danych. Nie może to jednak stać się furtką do zmiany parametrów. | papierowe | 3 | 1 | WSTRZYMUJĘ SIĘ / WSTRZYMUJĘ SIĘ (ZA warunkowo) / ZA, **1:0:2** | **wymaga Twojej zgody**. Brak wyraźnej większości; to opcja, nie zalecenie. |

### 4.5 Projekt kryteriów forward-testu (do R5, do Twojej akceptacji)

Kryteria zaproponowałem jako moderator na podstawie stanowisk agentów:
- **Porównanie:** strategia na rachunku realnym wobec uniwersum o równych wagach (WIG20 + mWIG40 + sWIG80) i wobec WIG, licząc od 2.11.2026.
- **Ocena po 24 miesiącach** (jesień 2028):
  - nadwyżka nad uniwersum **≥ +5 p.p. rocznie** oznacza, że strategia działa;
  - nadwyżka **< 0** oznacza przegląd decyzyjny strategii;
  - wynik pomiędzy oznacza kontynuację bez zwiększania kapitału.
- **Wcześniejsze przeglądy:** przy obsunięciu −25% przegląd wdrożenia, przy −35% przegląd decyzyjny (bez automatycznej sprzedaży).
- **Koszty:** jeśli średni faktyczny poślizg przekroczy 1%, zrobić przegląd płynności i wielkości pozycji.

---

## 5. Co robić, a czego nie

**Teraz:**
- wykonać sygnał 2026-10 (2.11.2026) bez zmian;
- przed tą datą zatwierdzić R4 i R5;
- wpisać faktyczne wagi i wartość rachunku do `output/actual_monthly.json`, żeby limit 20%, monitor obsunięcia i filtr płynności liczyły się od realnego rachunku.

**Nie robić:**
- nie zmieniać żadnego parametru;
- nie zwiększać kapitału ponad 0,5 mln zł;
- nie wyciągać wniosków z ostatnich 12 miesięcy, które zawyżyły SCW i ASB.

**Następna decyzja:** monitor obsunięcia (w każdej chwili) albo przegląd forward-testu jesienią 2028.

---

## 6. Pliki i polecenia

Nowe i zmienione pliki są w paczce `gpw-momentum_2026-10.zip`.

| Plik | Co nowego |
|---|---|
| `pit/sectors_pit.json` | **Nowy.** Sektory SPEC dla 149 spółek historycznych. To moja propozycja na podstawie profilu działalności, do Twojej weryfikacji. |
| `pit/pit_backtest.py` | Wczytuje sektory z `sectors_spec.json` i `sectors_pit.json`. Sektorów spółek z listy SPEC nie zmienia. Plik w `pit/prices/` ma pierwszeństwo przed danymi z Yahoo. |
| `robustness.py` | C2 podaje teraz medianę, najgorszy przypadek, daty najgłębszego obsunięcia dla każdego dnia decyzji i liczbę dołków w okresie COVID (02–06.2020). |
| `skrypt_a_backtest.py` | Aliasy CCC→MDV i SPL→EBP, lista spółek wycofanych z obrotu, poprawione nagłówki wydruku |
| `pit/build_membership.py`, `pit/ticker_map.csv`, `pit/try_tickers.py`, `pit/convert_prices.py`, `pit/prices_TODO.csv` | Budowa historycznych składów, weryfikacja tickerów i import cen |

Polecenia dla R2 i R3:

```bash
venv/bin/python3 pit/pit_backtest.py        # R2: PIT z mapowaniem sektorów (wykonane 5.10.2026)
venv/bin/python3 robustness.py              # R3: daty obsunięć i mediana C2 (wykonane 5.10.2026; powtarzać kwartalnie)
```

---

## 7. Ograniczenia

- Wszystkie wyniki pochodzą z historii, z której wybrano też parametry. Prawdziwym testem jest dopiero forward-test.
- PIT ma 84,4% pokrycia cenami. Sektory spółek historycznych to moja propozycja, ale ich wpływ na wynik okazał się pomijalny.
- Realny portfel działa od 07.2026, czyli 3 miesiące. To za mało, żeby cokolwiek ocenić.
- Oczekiwania z punktów 1 i 4 to szacunki agentów, a nie wyniki obliczeń.

_Materiał edukacyjny, nie rekomendacja inwestycyjna. Wymaga weryfikacji przez człowieka. Żadne zlecenia nie zostały złożone ani zaproponowane w imieniu użytkownika._
