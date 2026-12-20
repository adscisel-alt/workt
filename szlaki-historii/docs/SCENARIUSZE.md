# Jak napisać scenariusz

Scenariusz to jeden plik: `scenarios/<id>/scenario.json`. Gra sama znajdzie go i pokaże w menu.
Nie trzeba programować — wystarczy edytor tekstu.

**Najszybszy start:** skopiuj `docs/szablon_scenariusza.json` do `scenarios/moj_scenariusz/scenario.json`,
zmień `id`, uruchom grę. Szablon jest działającym, minimalnym scenariuszem (sprawdzonym testem).
Pełny przykład: `scenarios/egipt_poselstwo/scenario.json`.

Po każdej zmianie:

```bash
python3 tools/validate_scenario.py scenarios/moj_scenariusz/scenario.json
```

```bash
godot --headless --path . -- --scenario=moj_scenariusz --skip_intro --run=res://tools/test/walkthrough.gd
```

Pierwsze polecenie wyłapuje literówki w odwołaniach, drugie przechodzi scenariusz automatycznie.

## Dwa poziomy: świat i scenariusz

- **Świat** (`worlds/...`) to miejsce: budowle, teren, **kotwice** (nazwane punkty) i ścieżki.
  Jeden świat może obsłużyć wiele scenariuszy. Świat Teb opisuje stan z czasów Amenhotepa III.
- **Scenariusz** to opowieść rozgrywana w świecie: kto gdzie stoi, co mówi, co trzeba zrobić,
  jakie stacje wiedzy są dostępne. Wszystko, co scenariusz umieszcza w świecie, wskazuje kotwicę.

Nowa epoka lub nowe miejsce (np. Rzym, średniowieczny Kraków) wymaga nowego świata — to już
praca w GDScript (wzór: `worlds/thebes/thebes_world.gd`, klasa bazowa `scripts/world/world_base.gd`).

## Logika: flagi

Cała fabuła opiera się na **flagach** — krótkich napisach, które są „ustawione" albo nie.

Flagi ustawiane automatycznie:

| Flaga | Kiedy |
|---|---|
| `started` | po zamknięciu kart wstępu |
| `station:<id>` | gracz otworzył stację wiedzy |
| `quiz:<id>` | gracz odpowiedział na pytanie stacji |
| `reach:<kotwica>` | gracz dotarł w pobliże kotwicy (tylko dla kotwic wskazanych w celu `anchor:` lub na liście `reach`) |
| `travel:<id>` | gracz skorzystał z przeprawy |
| `obj:<id>` | cel został zaliczony |

Własne flagi ustawiają dialogi (`"set": ["nazwa"]`), przeprawy i zaliczone cele.

**Warunki** to listy napisów; wszystkie muszą być spełnione:
`"flaga"`, `"!flaga"` (nieustawiona), `"dyplomacja>=3"` (porównanie punktów: `>= <= == > <`).

## Pola główne

| Pole | Znaczenie |
|---|---|
| `id`, `title`, `subtitle`, `era`, `summary`, `order` | dane do menu (`order` — kolejność) |
| `world` | scena świata, np. `res://worlds/thebes/thebes.tscn` |
| `player` | `name`, `look` (wygląd), `spawn` (kotwica startowa) |
| `scores` | rodzaje punktów: `id`, `name`, `max`. Punkty `wiedza` gra przyznaje sama: +1 za stację, +1 za dobrą odpowiedź |
| `ranks` | progi rangi końcowej liczone z sumy punktów: `min`, `title`, `text` |
| `intro`, `intro_free` | karty przed misją / przed swobodnym zwiedzaniem |
| `objectives` | cele misji |
| `stations` | stacje wiedzy |
| `npcs` | postacie |
| `dialogues` | rozmowy |
| `travel` | przeprawy (teleporty z kartą opisu) |
| `props` | dodatkowe modele ustawione przy kotwicach |
| `ending` | karty zakończenia (wybierane warunkami) |
| `facts_vs_fiction`, `glossary`, `sources` | zakładki kodeksu |

Tekst w kartach, stacjach i kodeksie przyjmuje znaczniki `[b]…[/b]`, `[i]…[/i]`. Pole `text`
może być napisem albo listą akapitów.

## Cele (`objectives`)

```json
{ "id": "pieczec", "title": "Uzyskaj pieczęć wezyra", "text": "Podpowiedź pod tytułem.",
  "target": "npc:wezyr", "done_when": ["seal"] }
```

- Cele główne są wykonywane **po kolei**; scenariusz kończy się, gdy zaliczony jest ostatni.
- `target` — dokąd prowadzi złoty szlak: `npc:<id>`, `station:<id>`, `travel:<id>`, `anchor:<kotwica>`.
- `done_when` — warunki zaliczenia. Dla `anchor:` użyj `["reach:<kotwica>"]`; `reach_radius` — promień w metrach (domyślnie 6).
- `optional: true` — cel poboczny (nie blokuje fabuły); `show_when` — kiedy ma się pojawić na liście.
- `on_complete`: `{ "set": ["flaga"], "score": { "dyplomacja": 1 } }`.

## Stacje wiedzy (`stations`)

```json
{ "id": "targ", "anchor": "targ", "offset": [2, 0, 0], "category": "Życie codzienne",
  "title": "Targ bez monet", "text": ["Akapit 1", "Akapit 2"],
  "fact": "Ciekawostka w ramce.", "note": "Zastrzeżenie: co jest rekonstrukcją.",
  "quiz": { "question": "…?", "answers": ["A", "B", "C"], "correct": 1, "explain": "…" } }
```

`offset` przesuwa znacznik względem kotwicy (metry: wschód, góra, południe). `correct` liczy
się od zera. Stacje są dostępne od początku (nie mają warunków widoczności).

**Zasada rzetelności:** w `text` i `fact` tylko to, co sprawdzono w źródle; wszystko, co jest
domysłem albo wizualizacją — do `note`. Źródła wpisz w `sources`, a rozdział faktu od fikcji
w `facts_vs_fiction`.

## Postacie (`npcs`)

```json
{ "id": "wezyr", "name": "Wezyr Ramose", "look": "wezyr", "anchor": "kancelaria_wezyr",
  "hide_when": ["travel:prom_karnak"],
  "dialogues": [ { "id": "wezyr_po", "if": ["seal"] }, { "id": "wezyr_start" } ] }
```

- `dialogues` — lista sprawdzana **od góry**: wybierany jest pierwszy dialog, którego warunek `if`
  jest spełniony. Ostatni zostaw bez warunku.
- `show_when` / `hide_when` — kiedy postać jest widoczna (np. ta sama osoba w dwóch miejscach).
- `offset`, `heading` (kierunek w stopniach: 0 = północ, 90 = wschód), `pose: "sit"` + `seat_height`,
  `radius` (zasięg rozmowy, domyślnie 3,2 m), `solid: false` (bez kolizji),
  `patrol` (lista kotwic do obchodu), `speed`.
- `look` — nazwa gotowego wyglądu albo słownik: `{ "base": "pisarz", "skin": 2, "collar": "gold", "hold": "staff" }`.
  Pola słownika: `garment` (`kilt_short`, `kilt_mid`, `kilt_royal`, `kilt_long`, `vizier`, `dress`, `robe`),
  `garment_color`, `hair` (`bald`, `short`, `bob`, `long`, `tripartite`, `cap`, `headband`, `khepresh`, `nemes`),
  `collar` (`none`, `gold`, `blue`), `crown` (`plumes`), `beard`, `sash`, `sash_color`, `armlets`,
  `skin` (0–3 albo kolor), `trim` (lista kolorów lamówek szaty `robe`), `sex` (`"f"` — kobieca głowa i tułów),
  `hold`, `hold_left` (rekwizyt w dłoni), `scale`.

Gotowe wyglądy: `pisarz`, `urzednik`, `kaplan`, `arcykaplan`, `wezyr`, `mitanni`, `mitanni_sluga`, `robotnik`, `mieszczanin`, `kupiec`, `kobieta`, `zolnierz`, `wachlarzowy`, `przewoznik`, `faraon`, `krolowa`.

## Rozmowy (`dialogues`)

```json
"wezyr_start": {
  "start": "a",
  "nodes": {
    "a": { "text": "Kwestia postaci.", "next": "q" },
    "q": { "text": "Pytanie?", "choices": [
      { "text": "Odpowiedź 1", "next": "ok", "score": { "dyplomacja": 1 } },
      { "text": "Odpowiedź 2", "next": "zle", "if": ["jakas_flaga"] } ] },
    "ok":  { "text": "…", "set": ["seal"], "end": true },
    "zle": { "speaker": "narrator", "text": "…", "set": ["seal"], "end": true }
  }
}
```

- `speaker`: pominięty = postać, `"player"` = gracz, `"narrator"` = opis kursywą, dowolny inny
  napis = podpis mówiącego (np. `"Królowa Teje"`).
- `next` — następny węzeł; `end: true` — koniec; `choices` — do 4 odpowiedzi (każda może mieć
  `next`, `set`, `score`, `if`).
- `set` / `score` w węźle działają w chwili jego wyświetlenia.
- `branch`: `[{ "if": ["flaga"], "next": "wezel" }]` — przeskok warunkowy przed wyświetleniem węzła.

Dobra praktyka dydaktyczna: błędna odpowiedź nie blokuje gry — postać **prostuje** ją poprawną
informacją, a gracz traci tylko punkt.

## Przeprawy (`travel`) i rekwizyty (`props`)

```json
{ "id": "prom", "anchor": "karnak_przewoznik", "to": "malkata_przystan",
  "prompt": "Przepraw się łodzią", "if": ["seal"], "locked_text": "Komunikat, gdy warunek niespełniony.",
  "set": ["flaga"], "card": { "kicker": "Przeprawa", "title": "…", "text": ["…"] } }
```

```json
{ "model": "shrine_portable", "anchor": "luksor_nabrzeze_dary", "offset": [0, 0, 0], "yaw": 90, "scale": 1.0,
  "show_when": ["flaga"], "hide_when": ["inna_flaga"] }
```

Przeprawa przyjmuje też `show_when` (do tego czasu nie da się jej użyć). W trybie swobodnego
zwiedzania warunek `if` przepraw jest pomijany.

Modele dostępne w `props`: `barque_station`, `basket_fruit`, `boat_river`, `boat_skiff`, `brazier`, `chest_gifts`, `clay_tablet`, `colossus_seated`, `column_palace`, `column_papyrus_bud`, `column_papyrus_open`, `fan_ostrich`, `flagpole`, `gate_palace`, `gold_rings`, `house_a`, `house_b`, `jar_amphora`, `jar_storage`, `market_stall`, `obelisk`, `offering_table`, `palm_date_a`, `palm_date_b`, `papyrus_clump`, `pylon_gate`, `pylon_tower`, `ramp_mudbrick`, `sacred_barque`, `scaffold`, `scribe_palette`, `shield`, `shrine_portable`, `spear`, `sphinx_human`, `sphinx_ram`, `staff`, `statue_sekhmet`, `stela`, `stone_sledge`, `throne_dais`, `tree_sycamore`, `wall_cavetto`, `wall_mudbrick`.

## Zakończenie (`ending`)

`ending.cards` — karty z warunkiem `if` (np. różne epilogi wg punktów). Po nich gra sama dodaje
podsumowanie (punkty, ranga, czas) oraz kartę „Fakty a fikcja".

## Kotwice świata Teb

- **Ipet-resyt (Luksor) i przystań południowa**: `luksor_przystan`, `luksor_statek`, `luksor_nabrzeze_dary`, `luksor_mane`, `luksor_keliya`, `luksor_plac`, `luksor_kolumnada`, `luksor_budowniczy`, `luksor_dziedziniec`, `luksor_kaplan`, `luksor_sanktuarium`, `luksor_stroz`
- **Droga procesyjna**: `droga_sfinksy`, `droga_stacja_barki`, `droga_kaplan_barki`
- **Targ**: `targ`, `targ_kupiec`
- **Ipet-isut (Karnak)**: `karnak_przystan`, `karnak_lodz`, `karnak_przewoznik`, `karnak_pylon`, `karnak_straz`, `karnak_obeliski`, `karnak_kaplan`, `karnak_hatszepsut`, `karnak_pylon_pd`, `karnak_dziedziniec_pd`, `karnak_jezioro`
- **Kancelaria przy świętym jeziorze**: `kancelaria`, `kancelaria_wezyr`, `kancelaria_skarbnik`, `kancelaria_pisarz`
- **Zachodni brzeg**: `kolosy`, `zachod_droga`
- **Pałac Per-Hai (Malkata)**: `malkata_przystan`, `malkata_lodz`, `malkata_przewoznik`, `malkata_brama`, `malkata_straznik`, `malkata_dziedziniec`, `malkata_sala`, `malkata_tron_krol`, `malkata_tron_krolowa`, `malkata_audiencja`, `malkata_wezyr`, `malkata_mane`, `malkata_keliya`, `malkata_kapliczka`, `malkata_malowidla`

Kotwice z końcówkami `_lodz`, `_statek` leżą na wodzie (miejsca na modele łodzi), a `_tron_*`
— na podwyższeniu tronowym.
