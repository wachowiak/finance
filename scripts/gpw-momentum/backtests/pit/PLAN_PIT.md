# Plan: backtest na historycznych składach indeksów (A5 / D10)

**Cel.** Usunąć zawyżenie wyników przez spółki, które przetrwały do dziś (survivorship bias). To główna nierozwiązana wada strategii (SPEC §12.2, §13.3).

Materiał edukacyjny, nie rekomendacja inwestycyjna.

## Zatwierdzone progi decyzji

Plik `pit_config.json` zatwierdzono 2026-10-04, przed pierwszym uruchomieniem. **Progów nie wolno później zmieniać.**

| Wynik | Warunek | Decyzja |
|---|---|---|
| POTWIERDZONE | premia ≥ 5 p.p. i pokrycie danych ≥ 90% | strategia kontynuowana; decyzja o kapitale według protokołu M1 |
| ODRZUCONE | premia < 2 p.p. i pokrycie ≥ 90% | wstrzymać zwiększanie kapitału, przegląd decyzyjny (bez automatycznej sprzedaży) |
| NIEJEDNOZNACZNE | wynik pomiędzy progami albo pokrycie < 90% | dalszy forward-test bez zwiększania kapitału; uzupełnić dane i powtórzyć |

Premia to CAGR strategii minus CAGR uniwersum równoważonego (oba liczone na historycznych składach, w tym samym okresie).

## Kroki

1. **Historyczne składy indeksów 2014–2026: plik `pit/index_membership.csv`** (wzór w `index_membership_TEMPLATE.csv`).
   - **Źródło:** GPW Benchmark (gpwbenchmark.pl), czyli komunikaty o rewizjach rocznych (marzec) i kwartalnych (czerwiec, wrzesień, grudzień) dla WIG20, mWIG40 i sWIG80, oraz komunikaty o zmianach nadzwyczajnych (wykluczenia po wezwaniach i delistingach).
   - Jeden wiersz to jeden okres członkostwa: `ticker,index,date_from,date_to,source`.
   - Spółki, które zmieniły ticker, zapisz pod tickerem używanym przez Yahoo, a dawny ticker umieść w kolumnie `source`.
   - Szacunkowy nakład pracy: kilkadziesiąt rewizji, czyli kilka wieczorów. To najbardziej pracochłonny krok.
2. **Ceny spółek wycofanych z obrotu: `pit/prices/<TICKER>.csv`** z kolumnami `Date,Open,Close,Adj Close,Volume`.
   - Yahoo zwykle nie ma takich spółek.
   - **Źródła:** archiwum notowań GPW (gpw.pl, „Archiwum notowań”: dzienne pliki z kursami wszystkich spółek, także wycofanych), stooq.pl, bossa.pl (pliki historyczne).
   - Kurs skorygowany o dywidendy (`Adj Close`): jeśli źródło go nie podaje, wpisz kurs nominalny i zaznacz to w `source`. Zaniża to nieco wynik tych spółek, więc działa konserwatywnie.
   - **Ostatnia cena przed wycofaniem jest kluczowa.** Przy przejęciu to cena wezwania, przy upadłości ostatni kurs albo 0. Brak tej ceny najsilniej zawyża wynik.
3. **Kontrola pokrycia.** Skrypt liczy odsetek par (spółka, miesiąc członkostwa), dla których są ceny, i wypisuje spółki bez cen. Poniżej 90% wynik jest automatycznie niejednoznaczny.
4. **Uruchomienie** z katalogu skryptów: `venv/bin/python3 pit/pit_backtest.py`. Wynik trafia do `output/pit_backtest_YYYY-MM-DD.md` i stamtąd na Drive.
5. **Wynik ocenia się raz,** według tabeli powyżej. Na tej podstawie nie wolno stroić parametrów strategii (SPEC §13.4). Wycofane hipotezy B1, B3 i B4 można sprawdzić na tych samych danych dopiero po rozstrzygnięciu A5, jako osobne, zarejestrowane próby (rejestr C1).

## Ograniczenia, które zostają

- Filtr trendu w backteście korzysta z indeksu zbudowanego z tego samego uniwersum, więc po przejściu na historyczne składy też będzie bez zawyżenia — o ile dane będą kompletne.
- Data snooping, czyli dobór parametrów na tej samej próbce, pozostaje. Historyczne składy usuwają tylko zawyżenie przez spółki, które przetrwały.

## Automatyczne składy indeksów (dodane 2026-10-04)

Krok 1 robi skrypt `pit/build_membership.py`. Pobiera on z gpwbenchmark.pl historyczne portfele WIG20, mWIG40 i sWIG80 (pliki PDF z każdej rewizji od 2014 r.) i na ich podstawie zapisuje `pit/index_membership.csv`.

GPW podaje w tych plikach nazwy skrócone, np. INGBSK. Na tickery z Yahoo, np. ING, zamienia je plik `pit/ticker_map.csv`.

Przejrzyj `pit/membership_review.csv`:
- dla spółek oznaczonych `mapped=NO`, które nadal są notowane, dopisz ticker do `ticker_map.csv`;
- spółki wycofane z obrotu dostają ceny w pliku `pit/prices/<NAZWA>.csv`.
