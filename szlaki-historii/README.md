# Szlaki Historii

Edukacyjna gra eksploracyjna (widok z trzeciej osoby) z **silnikiem scenariuszy**: zwiedzasz
zrekonstruowane miejsce, rozmawiasz z postaciami, czytasz „stacje wiedzy" i wykonujesz misję.
Scenariusze są zwykłymi plikami JSON — można je pisać bez programowania.

Gra jest **projektem oryginalnym** (własna nazwa, postacie, interfejs, modele i tekstury).
Z gier historycznych z trybem edukacyjnym przejmuje wyłącznie ogólną formułę gatunku:
swobodne zwiedzanie, punkty z wiedzą, misje fabularne.

Pierwszy scenariusz: **„Bogini w podróży"** — Teby, 36. rok panowania Amenhotepa III.
Jako pisarz-tłumacz prowadzisz poselstwo króla Mitanni przez Ipet-resyt (Luksor), drogę
procesyjną i Ipet-isut (Karnak) do pałacu „Dom Radości" (Malkata). Osnową jest autentyczny
list amarneński EA 23. Granica między faktem a fikcją: `docs/RZETELNOSC.md`.

![Przystań](docs/zrzuty/przystan.jpg)
![Dziedziniec słoneczny](docs/zrzuty/dziedziniec.jpg)
![Sala audiencyjna](docs/zrzuty/audiencja.jpg)

## Uruchomienie

Wymagany **Godot 4.4** (wersja standardowa, nie .NET).

1. Otwórz Godota → *Importuj* → wskaż `szlaki-historii/project.godot`.
2. Poczekaj na import zasobów (pierwsze otwarcie trwa dłużej) i naciśnij **F5**.

Z wiersza poleceń:

```bash
godot --path szlaki-historii
```

Od razu do scenariusza, z pominięciem menu i kart wstępu:

```bash
godot --path szlaki-historii -- --scenario=egipt_poselstwo --skip_intro
```

Tryb swobodnego zwiedzania: dodaj `--free`.

## Sterowanie

| Klawisz | Działanie |
|---|---|
| W A S D / strzałki | ruch |
| Shift | bieg |
| mysz / prawa gałka pada | kamera |
| kółko myszy | przybliżenie kamery |
| E / Enter | interakcja, dalej w rozmowie |
| 1–4 | wybór odpowiedzi |
| Tab | kodeks (odkrycia, słowniczek, fakty a fikcja, źródła) |
| G | włącz/wyłącz złoty szlak do celu |
| P | tryb foto (ukrywa interfejs) |
| Esc | pauza |

## Układ projektu

```
scenarios/<id>/scenario.json   scenariusze (treść, dialogi, cele)           → docs/SCENARIUSZE.md
worlds/<miejsce>/              świat: budowle, kotwice, ścieżki, strefy
scripts/core                   stan gry, flagi, punkty, wczytywanie i walidacja scenariuszy
scripts/world                  gracz, postacie, stacje wiedzy, przeprawy, materiały, modele
scripts/ui                     interfejs (HUD, dialogi, karty, kodeks, menu)
assets/kit                     44 modele proceduralne (GLB) wygenerowane w Blenderze
assets/tripo                   gniazdo na modele z Tripo 3D — zastępują modele z kit   → docs/TRIPO.md
assets/textures, audio, fonts  tekstury i dźwięki proceduralne; kroje Cinzel i Alegreya (OFL)
tools/blender                  generator modeli (bpy)
tools/textures, tools/audio    generatory tekstur i dźwięków
tools/tripo                    potok Tripo 3D → Blender → Godot (prompty: docs/TRIPO_PROMPTY.md)
tools/test                     testy automatyczne
tools/validate_scenario.py     kontrola scenariusza bez uruchamiania gry
```

## Potok zasobów: Tripo 3D → Blender → Godot

Każdy model w grze ma **nazwane gniazdo**. Domyślnie wypełnia je model proceduralny z Blendera
(`assets/kit/<nazwa>.glb`). Jeśli istnieje `assets/tripo/<nazwa>.glb`, gra użyje jego — bez zmian
w kodzie i scenariuszach. Szczegóły i stan tego potoku: `docs/TRIPO.md`.

Przebudowa modeli proceduralnych (wymaga modułu `bpy` albo Blendera):

```bash
python tools/blender/build_kit.py            # wszystkie
```

```bash
python tools/blender/build_kit.py obelisk sphinx_human --preview
```

## Testy

Kontrola scenariusza (odwołania, flagi, kotwice, punkty):

```bash
python3 tools/validate_scenario.py scenarios/egipt_poselstwo/scenario.json
```

Automatyczne przejście misji — bot fizycznie idzie po świecie, rozmawia i odwiedza wszystkie
stacje; wykrywa m.in. niedrożne przejścia:

```bash
godot --headless --path . -- --scenario=egipt_poselstwo --skip_intro --run=res://tools/test/walkthrough.gd
```

Zrzuty ekranu z kluczowych miejsc (wymaga okna; na serwerze: `xvfb-run`):

```bash
godot --rendering-driver opengl3 --path . -- --scenario=egipt_poselstwo --skip_intro --run=res://tools/test/tour.gd --out=/tmp/zrzuty
```

## Stan i ograniczenia

- Testowano w Godot 4.4.1 na Linuksie, **wyłącznie z programowym renderowaniem OpenGL**
  (renderer *Compatibility*). Nie testowano na karcie graficznej, w Windows/macOS, z padem
  ani w rendererze Forward+.
- Dźwięki są syntetyczne i **nie były odsłuchiwane** (środowisko bez karty dźwiękowej).
- Postacie to proste figury z brył z proceduralną animacją chodu — najsłabszy wizualnie element;
  w pierwszej kolejności warto je zastąpić modelami z Tripo.
- W repozytorium **nie ma żadnego modelu z Tripo 3D** — patrz `docs/TRIPO.md`.
- Treść historyczna była sprawdzana tylko w anglojęzycznej Wikipedii i nie była recenzowana
  przez egiptologa — patrz `docs/RZETELNOSC.md`.
