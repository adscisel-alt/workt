# Tripo 3D → Blender → Godot

## Stan faktyczny

- W repozytorium **nie ma jeszcze modeli z Tripo 3D**. Wszystkie modele w grze pochodzą z generatora
  proceduralnego w Blenderze (`tools/blender`).
- Przyjęta ścieżka: **ręczna, przez stronę Tripo** (bez klucza API) — opisana niżej.
- `tools/tripo/normalize.py` i `tools/test/model_check.gd` sprawdzono na **pliku próbnym** (model
  z zestawu celowo pomniejszony, przesunięty i obrócony o 90°): skala i punkt zaczepienia zostały
  przywrócone, obrót wykryty, a błędny zwrot przód–tył było widać w gablocie i dał się poprawić
  polem `yaw_fix`. **Na prawdziwym pliku z Tripo żaden z tych kroków nie był jeszcze wykonany.**
- Skrypty uruchamiano modułem `bpy` 5.3 w Pythonie, nie samodzielnym programem Blender.
- Podmiana postaci (`assets/tripo/postacie/<wygląd>.glb`) jest zaimplementowana, ale nietestowana.
- Wariant z API (`tools/tripo/tripo_generate.py`) pozostaje w repozytorium jako opcja; nie był
  uruchamiany wobec prawdziwej usługi (opis na końcu).

## Zasada

Każdy model ma nazwane gniazdo (`obelisk`, `sphinx_human`, `colossus_seated`…). Plik
`assets/tripo/<nazwa>.glb` zastępuje `assets/kit/<nazwa>.glb` w całej grze — bez zmian w kodzie
i scenariuszach. Model z Tripo zachowuje własne tekstury.

Konwencja modelu (zapewnia ją `normalize.py`): metry, początek układu w środku podstawy na
poziomie gruntu, przód zwrócony ku −Y w Blenderze (+Z w Godocie), jeden obiekt.

## Ścieżka ręczna krok po kroku

### 1. Zacznij od pilotażu (3 modele)

`docs/TRIPO_PROMPTY.md` zawiera 34 gotowe prompty podzielone na etapy. **Najpierw tylko etap 1**:
`sphinx_human`, `statue_sekhmet`, `colossus_seated`. Dopiero gdy te trzy przejdą całą drogę do gry,
warto wydawać kredyty na resztę — ta ścieżka nie była jeszcze sprawdzona na prawdziwych plikach.

### 2. Wygeneruj model na stronie Tripo

Układ strony Tripo nie był tu weryfikowany (serwis był niedostępny z miejsca, w którym powstawał
projekt), więc nazwy przycisków mogą się różnić. Potrzebne są cztery rzeczy:

1. tryb **tekst → model 3D**; wklej prompt z `docs/TRIPO_PROMPTY.md` (i prompt negatywny, jeśli
   formularz ma na niego pole);
2. model **z teksturą**;
3. jeśli jest wybór gęstości siatki lub retopologii — ustaw liczbę trójkątów w pobliżu limitu
   podanego przy prompcie (kolumn i sfinksów jest w scenie wiele);
4. pobranie w formacie **GLB**.

Zamiast tekstu można dać Tripo obraz wzorcowy (tryb obraz → model). Dla rzeźb daje to zwykle
wynik bliższy zabytkowi niż sam opis — pod warunkiem użycia własnego zdjęcia albo obrazu, do
którego masz prawa.

### 3. Nazwij plik i włóż do skrzynki

Zapisz pobrany plik jako `tools/tripo/wejscie/<nazwa>.glb`, np. `tools/tripo/wejscie/sphinx_human.glb`
(postacie: `tools/tripo/wejscie/postacie/pisarz.glb`). Nazwa musi być dokładnie nazwą gniazda.

### 4. Normalizacja w Blenderze

Z katalogu `szlaki-historii`:

```bash
blender --background --python tools/tripo/normalize.py
```

Skrypt przetwarza wszystko ze skrzynki, dopasowuje skalę do modelu zastępczego, ustawia punkt
zaczepienia, w razie potrzeby redukuje siatkę i zapisuje `assets/tripo/<nazwa>.glb`. Wypisuje
wymiary każdego modelu — porównaj je z wymiarami podanymi przy prompcie.

Tylko wybrane modele:

```bash
blender --background --python tools/tripo/normalize.py -- sphinx_human statue_sekhmet
```

### 5. Kontrola w gablocie

```bash
godot --path . --import --headless
```

```bash
godot --path . -- --no_menu --run=res://tools/test/model_check.gd --out=/tmp/gablota
```

Dla każdego modelu powstaje obraz: po lewej model zastępczy, po prawej model z Tripo, między nimi
postać 1,72 m jako wzorzec skali. Czerwona strzałka na ziemi wskazuje **przód**.

![Gablota — przykład na pliku próbnym](zrzuty/gablota_przyklad.jpg)

*Przykład wykonany na pliku próbnym (nie na modelu z Tripo; stąd brak tekstur). Po lewej: model
stoi tyłem do strzałki. Po prawej: ten sam model po dopisaniu `"yaw_fix": -90`.*

Jeśli model patrzy w złą stronę, dopisz w `tools/tripo/manifest.json` przy tej pozycji
`"yaw_fix": 180` (albo `90` / `-90`) i powtórz krok 4. Skrypt sam obraca o 90° modele leżące
w poprzek wzorca i mówi o tym w komunikacie, ale zwrotu przód–tył nie potrafi rozpoznać.

### 6. Gra i test

Uruchom grę i obejrzyj model na miejscu. Po większych podmianach:

```bash
godot --headless --path . -- --scenario=egipt_poselstwo --skip_intro --run=res://tools/test/walkthrough.gd
```

Powrót do modelu proceduralnego = usunięcie pliku z `assets/tripo/`.

### Wariant: normalizacja zdalna

Jeżeli nie chcesz uruchamiać Blendera u siebie: wgraj surowe pliki GLB do
`szlaki-historii/tools/tripo/wejscie/` na gałęzi roboczej (na GitHubie: *Add file → Upload files*;
limit przeglądarki to 25 MB na plik). Kroki 4–6 można wtedy wykonać w sesji zdalnej, a wynik
zapisać w repozytorium.

## Uwagi

- **Modele powtarzane** (kolumny, sfinksy, palmy) są rysowane wielokrotnie — ciężki model obniży
  płynność. Trzymaj się limitów trójkątów z listy promptów.
- **Kolizje** budowli są w większości zdefiniowane w skrypcie świata jako proste bryły, więc
  podmiana modelu ich nie zmienia. Wyjątek: `barque_station` i `ramp_mudbrick` (kolizja liczona
  z siatki) — po ich podmianie uruchom test przejścia.
- **`throne_dais`** ma siedziska w ustalonych miejscach (kotwice `malkata_tron_*`); po podmianie
  trzeba sprawdzić pozycje króla i królowej.
- **Postacie** (etap 5): potrzebny szkielet i animacje o nazwach zawierających `idle`, `walk`,
  `run`; bez nich postać będzie się przesuwać bez animacji. Ta część jest nietestowana — warto
  zacząć od jednej postaci pobocznej.
- Modele generowane przez AI **nie są rekonstrukcją naukową**. Każdy podmieniony model warto
  porównać z dokumentacją zabytku i opisać w `docs/RZETELNOSC.md` jako wizualizację poglądową.
- Zasady licencjonowania wygenerowanych modeli w Twoim planie Tripo nie były weryfikowane —
  sprawdź je przed publikacją gry.

## Wariant z API (opcjonalny, nieuruchamiany)

`tools/tripo/tripo_generate.py` zleca te same prompty przez interfejs API i zapisuje pliki do
`tools/tripo/_raw/`; dalej kroki 4–6 są identyczne. Adres i pola żądań odtworzono z pamięci
dokumentacji Tripo OpenAPI v2 — przed użyciem porównaj je z aktualną dokumentacją. Sprawdzono
jedynie tryb `--dry-run`. Wymaga klucza API w zmiennej `TRIPO_API_KEY`; klucza nie wpisuj do
plików repozytorium.
