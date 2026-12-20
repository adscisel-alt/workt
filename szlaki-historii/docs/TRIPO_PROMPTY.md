# Prompty do Tripo 3D (ścieżka bez API)

Plik generowany z `tools/tripo/manifest.json` poleceniem `python3 tools/tripo/make_prompt_sheet.py` —
poprawki promptów wprowadzaj w manifeście. Instrukcja krok po kroku: `docs/TRIPO.md`.

Dla każdej pozycji: wklej prompt na stronie Tripo (tekst → model), wygeneruj, pobierz jako **GLB**
i zapisz pod podaną nazwą w `tools/tripo/wejscie/`.

Jeśli formularz ma pole promptu negatywnego, wklej tam:

```
modern objects, fantasy, sci-fi, people, text, watermark, ground plane, multiple objects
```

## Etap 1 — Pilotaż — trzy rzeźby; sprawdzają cały potok, zanim wydasz więcej kredytów

### `colossus_seated`

- plik: `tools/tripo/wejscie/colossus_seated.glb`
- model w grze: 8.0 × 11.0 × 18.0 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 40000

```
colossal seated statue of an Egyptian pharaoh on a cubic throne, hands resting flat on knees, nemes headdress, weathered reddish-brown quartzite, small standing female figures beside the legs, tall plain rectangular pedestal, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `sphinx_human`

- plik: `tools/tripo/wejscie/sphinx_human.glb`
- model w grze: 1.8 × 5.0 × 2.9 m (szer. × dł. × wys.); skala dopasowywana wg: długość
- zalecany limit trójkątów: do ok. 20000

```
Egyptian sphinx statue, recumbent lion body with human king's head wearing nemes headdress, sandstone, on a low rectangular plinth, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `statue_sekhmet`

- plik: `tools/tripo/wejscie/statue_sekhmet.glb`
- model w grze: 0.6 × 1.0 × 2.1 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
seated statue of the Egyptian goddess Sekhmet, lioness head with sun disc, hands on knees, holding ankh, polished black granodiorite, cubic throne, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

## Etap 2 — Rzeźby, obeliski, łodzie i obiekty kultu — największy zysk wizualny

### `sphinx_ram`

- plik: `tools/tripo/wejscie/sphinx_ram.glb`
- model w grze: 1.8 × 5.0 × 2.9 m (szer. × dł. × wys.); skala dopasowywana wg: długość
- zalecany limit trójkątów: do ok. 20000

```
Egyptian criosphinx statue, recumbent lion body with ram head with curled horns, small standing king figure between the front paws, sandstone, low rectangular plinth, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `obelisk`

- plik: `tools/tripo/wejscie/obelisk.glb`
- model w grze: 3.2 × 3.2 × 20.0 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
single Egyptian obelisk of pink Aswan granite, one column of hieroglyphs on each face, gilded pyramidion tip, square stepped base, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `stela`

- plik: `tools/tripo/wejscie/stela.glb`
- model w grze: 1.5 × 0.7 × 2.4 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
round-topped Egyptian stone stela with carved hieroglyphic text and a winged sun disc in the lunette, limestone, standing on a low base, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `sacred_barque`

- plik: `tools/tripo/wejscie/sacred_barque.glb`
- model w grze: 1.4 × 4.7 × 2.6 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
Egyptian sacred processional barque of the god Amun, small gilded wooden boat with ram-head prow and stern finials, veiled cabin shrine in the centre, resting on long wooden carrying poles, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `shrine_portable`

- plik: `tools/tripo/wejscie/shrine_portable.glb`
- model w grze: 1.1 × 3.2 × 2.1 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
portable ancient Near Eastern wooden shrine chest on carrying poles, closed double doors, draped with red and blue embroidered cloth, gilded fittings, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `boat_river`

- plik: `tools/tripo/wejscie/boat_river.glb`
- model w grze: 5.4 × 16.1 × 9.7 m (szer. × dł. × wys.); skala dopasowywana wg: długość
- zalecany limit trójkątów: do ok. 20000

```
ancient Egyptian wooden river ship of the New Kingdom, curved hull with upturned papyrus-shaped stem and stern, central deck cabin with chequered pattern, single mast with furled sail on a lowered yard, two large steering oars at the stern, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `boat_skiff`

- plik: `tools/tripo/wejscie/boat_skiff.glb`
- model w grze: 0.9 × 5.0 × 1.0 m (szer. × dł. × wys.); skala dopasowywana wg: długość
- zalecany limit trójkątów: do ok. 20000

```
small ancient Egyptian papyrus reed skiff, bundled reeds tied with rope, upturned ends, one paddle, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

## Etap 3 — Kolumny i podwyższenie tronowe — powtarzane wiele razy, więc pilnuj liczby trójkątów

### `column_papyrus_open`

- plik: `tools/tripo/wejscie/column_papyrus_open.glb`
- model w grze: 5.2 × 5.2 × 16.0 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 30000

```
monumental Egyptian sandstone column with open papyrus umbel capital, painted blue green and yellow capital, shaft covered with carved hieroglyphs, round base, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `column_papyrus_bud`

- plik: `tools/tripo/wejscie/column_papyrus_bud.glb`
- model w grze: 2.6 × 2.6 × 10.0 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 30000

```
Egyptian sandstone papyrus-bundle column with closed bud capital, clustered stems tied with five bands, square abacus, round base, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `column_palace`

- plik: `tools/tripo/wejscie/column_palace.glb`
- model w grze: 1.0 × 1.0 × 6.0 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
slender painted wooden palace column in ancient Egyptian style, red shaft, lily-shaped capital painted blue green and yellow, white limestone base, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `throne_dais`

- plik: `tools/tripo/wejscie/throne_dais.glb`
- model w grze: 6.0 × 6.5 × 6.3 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 40000
- uwaga: Model z gry ma siedziska na określonych współrzędnych (kotwice malkata_tron_*). Po podmianie sprawdź pozycje postaci.

```
ancient Egyptian royal throne dais, stepped platform with two gilded thrones side by side under a wooden canopy kiosk with slender lotus columns and a cavetto cornice with a frieze of uraeus cobras, painted red blue and gold, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

## Etap 4 — Roślinność i drobne rekwizyty

### `palm_date_a`

- plik: `tools/tripo/wejscie/palm_date_a.glb`
- model w grze: 6.9 × 7.4 × 9.6 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
tall date palm tree with slightly leaning trunk and full crown of fronds, stylized low-poly game asset, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `palm_date_b`

- plik: `tools/tripo/wejscie/palm_date_b.glb`
- model w grze: 7.2 × 7.1 × 7.6 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
medium date palm tree with curved trunk and dense crown, hanging date clusters, stylized low-poly game asset, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `tree_sycamore`

- plik: `tools/tripo/wejscie/tree_sycamore.glb`
- model w grze: 8.0 × 8.4 × 7.2 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
old sycamore fig tree with thick short trunk, wide spreading branches and broad dense crown, stylized game asset, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `papyrus_clump`

- plik: `tools/tripo/wejscie/papyrus_clump.glb`
- model w grze: 1.7 × 1.7 × 2.6 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
clump of papyrus plants with tall green stems and feathery umbels, stylized game asset, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `market_stall`

- plik: `tools/tripo/wejscie/market_stall.glb`
- model w grze: 3.2 × 2.2 × 2.4 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
ancient Egyptian market stall, wooden poles with striped linen awning, low wooden table and reed mats with baskets and pottery, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `offering_table`

- plik: `tools/tripo/wejscie/offering_table.glb`
- model w grze: 1.4 × 0.9 × 1.3 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
ancient Egyptian stone offering table piled with bread loaves, fruit, a duck, vessels and lotus flowers, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `brazier`

- plik: `tools/tripo/wejscie/brazier.glb`
- model w grze: 0.6 × 0.6 × 1.2 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
ancient Egyptian bronze brazier, shallow bowl with glowing embers on a tall three-legged stand, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `chest_gifts`

- plik: `tools/tripo/wejscie/chest_gifts.glb`
- model w grze: 1.0 × 1.0 × 1.1 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
open wooden chest with ebony and ivory inlay in ancient Near Eastern style, filled with gold jewellery, lapis lazuli beads and folded textiles, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `jar_amphora`

- plik: `tools/tripo/wejscie/jar_amphora.glb`
- model w grze: 0.4 × 0.3 × 0.8 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
ancient Egyptian wine amphora, two handles, pointed base, clay stopper sealed with mud, on a ring stand, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `jar_storage`

- plik: `tools/tripo/wejscie/jar_storage.glb`
- model w grze: 0.6 × 0.6 × 0.9 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
large ancient Egyptian pottery storage jar, red-brown clay with painted blue lotus band, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `basket_fruit`

- plik: `tools/tripo/wejscie/basket_fruit.glb`
- model w grze: 0.6 × 0.5 × 0.3 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
shallow woven reed basket filled with figs, dates and pomegranates, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `clay_tablet`

- plik: `tools/tripo/wejscie/clay_tablet.glb`
- model w grze: 0.1 × 0.0 × 0.2 m (szer. × dł. × wys.); skala dopasowywana wg: wysokość
- zalecany limit trójkątów: do ok. 20000

```
small rectangular clay tablet densely covered with impressed cuneiform wedges, pillow-shaped, reddish-brown fired clay, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

## Etap 5 — Postacie — wymagają szkieletu i animacji; podmiana postaci w grze nie była testowana

### `postacie/pisarz`

- plik: `tools/tripo/wejscie/postacie/pisarz.glb`
- wysokość postaci 1.72 m
- zalecany limit trójkątów: do ok. 20000
- potrzebny szkielet i animacje o nazwach zawierających `idle`, `walk`, `run`

```
young ancient Egyptian scribe, shaved head with short black wig, white linen kilt, sash across the chest, scribe palette in hand, sandals, standing in A-pose, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `postacie/urzednik`

- plik: `tools/tripo/wejscie/postacie/urzednik.glb`
- wysokość postaci 1.74 m
- zalecany limit trójkątów: do ok. 20000
- potrzebny szkielet i animacje o nazwach zawierających `idle`, `walk`, `run`

```
ancient Egyptian court official of the 18th dynasty, shoulder-length black wig, long pleated white linen robe, broad bead collar, standing in A-pose, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `postacie/mitanni`

- plik: `tools/tripo/wejscie/postacie/mitanni.glb`
- wysokość postaci 1.78 m
- zalecany limit trójkątów: do ok. 20000
- potrzebny szkielet i animacje o nazwach zawierających `idle`, `walk`, `run`

```
Bronze Age envoy from Mitanni in northern Syria, bearded man, long wrapped woollen robe with coloured fringed borders, conical cap, standing in A-pose, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `postacie/kaplan`

- plik: `tools/tripo/wejscie/postacie/kaplan.glb`
- wysokość postaci 1.72 m
- zalecany limit trójkątów: do ok. 20000
- potrzebny szkielet i animacje o nazwach zawierających `idle`, `walk`, `run`

```
ancient Egyptian priest, completely shaved head, long white linen kilt, leopard skin draped over one shoulder, standing in A-pose, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `postacie/wezyr`

- plik: `tools/tripo/wejscie/postacie/wezyr.glb`
- wysokość postaci 1.74 m
- zalecany limit trójkątów: do ok. 20000
- potrzebny szkielet i animacje o nazwach zawierających `idle`, `walk`, `run`

```
ancient Egyptian vizier, elderly man, long white robe reaching from chest to ankles held by neck straps, short wig, staff of office, standing in A-pose, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `postacie/zolnierz`

- plik: `tools/tripo/wejscie/postacie/zolnierz.glb`
- wysokość postaci 1.78 m
- zalecany limit trójkątów: do ok. 20000
- potrzebny szkielet i animacje o nazwach zawierających `idle`, `walk`, `run`

```
ancient Egyptian palace guard, short white kilt with leather apron, striped headcloth, spear and cowhide shield, standing in A-pose, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `postacie/faraon`

- plik: `tools/tripo/wejscie/postacie/faraon.glb`
- wysokość postaci 1.76 m
- zalecany limit trójkątów: do ok. 20000
- potrzebny szkielet i animacje o nazwach zawierających `idle`, `walk`, `run`

```
Egyptian pharaoh of the 18th dynasty, blue khepresh crown with uraeus, broad gold collar, pleated white linen kilt, crook and flail, standing in A-pose, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```

### `postacie/krolowa`

- plik: `tools/tripo/wejscie/postacie/krolowa.glb`
- wysokość postaci 1.66 m
- zalecany limit trójkątów: do ok. 20000
- potrzebny szkielet i animacje o nazwach zawierających `idle`, `walk`, `run`

```
Egyptian great royal wife of the 18th dynasty, long black wig with vulture headdress and double plume crown, long pleated white linen dress, broad collar, standing in A-pose, ancient Egypt, New Kingdom, 18th dynasty, historically grounded, clean game asset, single object, neutral lighting, no text
```
