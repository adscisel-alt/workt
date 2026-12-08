# Tripo 3D → Blender → Godot

## Stan faktyczny

- W repozytorium **nie ma modeli z Tripo 3D**. Wszystkie modele w grze pochodzą z generatora
  proceduralnego w Blenderze (`tools/blender`).
- Skrypt `tools/tripo/tripo_generate.py` **nie był uruchamiany wobec prawdziwego API**: w środowisku,
  w którym powstawał, host `api.tripo3d.ai` był niedostępny i nie było klucza. Adres i pola żądań
  odtworzono z pamięci dokumentacji Tripo OpenAPI v2 — **przed pierwszym użyciem porównaj je
  z aktualną dokumentacją** (https://platform.tripo3d.ai/docs). Sprawdzono jedynie tryb `--dry-run`.
- Skrypt `tools/tripo/normalize.py` sprawdzono na pliku zastępczym (model z zestawu celowo
  przeskalowany i przesunięty) — poprawnie przywrócił wymiary i punkt zaczepienia. Na prawdziwym
  pliku z Tripo nie był testowany; wariant dla postaci ze szkieletem nie był testowany wcale.
- Podmiana `assets/tripo/<nazwa>.glb` → gniazdo w grze jest zaimplementowana (`scripts/world/kit.gd`);
  podmiana postaci (`assets/tripo/postacie/<wygląd>.glb`) jest zaimplementowana, ale nietestowana.

## Zasada

Każdy model ma nazwane gniazdo (`obelisk`, `sphinx_human`, `colossus_seated`…). Plik
`assets/tripo/<nazwa>.glb` zastępuje `assets/kit/<nazwa>.glb`. Model z Tripo zachowuje własne
tekstury; modele z zestawu dostają materiały gry (`scripts/world/materials.gd`).

Konwencja modelu (zapewnia ją `normalize.py`): metry, początek układu w środku podstawy na
poziomie gruntu, przód zwrócony ku −Y w Blenderze (+Z w Godocie), jeden obiekt.

## Krok 1 — generowanie

Lista modeli i promptów: `tools/tripo/manifest.json` (34 pozycje: rzeźby, kolumny, łodzie,
rośliny, rekwizyty, 8 postaci). Prompty można dowolnie poprawiać.

**Wariant A — interfejs API** (wymaga klucza API z panelu Tripo; zużywa kredyty):

```bash
export TRIPO_API_KEY=...
```

```bash
python3 tools/tripo/tripo_generate.py --dry-run obelisk
```

```bash
python3 tools/tripo/tripo_generate.py sphinx_human statue_sekhmet colossus_seated
```

Pliki trafiają do `tools/tripo/_raw/` (katalog poza repozytorium). Klucza nie wpisuj do żadnego
pliku w repozytorium.

**Wariant B — ręcznie, przez stronę Tripo** (nie wymaga API): wygeneruj model z promptu
z manifestu, pobierz jako GLB i zapisz jako `tools/tripo/_raw/<nazwa>.glb`.

## Krok 2 — normalizacja w Blenderze

```bash
blender --background --python tools/tripo/normalize.py -- sphinx_human statue_sekhmet
```

Skrypt skaluje model do wymiaru odpowiednika z zestawu (pole `fit`: wysokość / długość /
szerokość), ustawia punkt zaczepienia, ewentualnie obraca (`yaw_fix`) i redukuje siatkę
(`face_limit`), po czym zapisuje `assets/tripo/<nazwa>.glb`. Bez nazw przetwarza wszystko,
co znajdzie w `_raw/`.

Jeżeli model stoi tyłem lub bokiem: ustaw w manifeście `yaw_fix` (90, 180, −90) i uruchom ponownie.

## Krok 3 — Godot

Otwórz projekt (Godot zaimportuje nowe pliki) i uruchom grę. Kontrola wizualna:

```bash
godot --rendering-driver opengl3 --path . -- --scenario=egipt_poselstwo --skip_intro --run=res://tools/test/tour.gd --out=/tmp/zrzuty
```

Powrót do modelu proceduralnego = usunięcie pliku z `assets/tripo/`.

## Uwagi

- Kolizje budowli są w większości zdefiniowane w skrypcie świata jako proste bryły, więc podmiana
  modelu ich nie zmienia. Wyjątek: modele z kolizją liczoną z siatki (`barque_station`,
  `ramp_mudbrick`) — po podmianie uruchom test `walkthrough.gd`.
- `throne_dais` ma siedziska w ustalonych miejscach (kotwice `malkata_tron_*`); po podmianie trzeba
  sprawdzić pozycje króla i królowej.
- Postacie: gra szuka w pliku animacji o nazwach zawierających `walk`, `run`, `idle`. Bez nich
  postać będzie się przesuwać bez animacji.
- Modele generowane przez AI **nie są rekonstrukcją naukową**. Jeżeli gra ma służyć nauczaniu,
  każdy model warto porównać z dokumentacją zabytku i opisać w `docs/RZETELNOSC.md` jako
  wizualizację poglądową.
- Przed publikacją gry sprawdź w regulaminie swojego planu Tripo zasady licencjonowania
  wygenerowanych modeli (nie weryfikowano).
