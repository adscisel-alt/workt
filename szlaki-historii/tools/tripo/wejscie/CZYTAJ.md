# Skrzynka na pliki pobrane z Tripo 3D

Tu trafiają **surowe pliki GLB** pobrane ze strony Tripo, nazwane tak jak gniazdo w grze:
`sphinx_human.glb`, `statue_sekhmet.glb`, `postacie/pisarz.glb` itd. (nazwy i prompty: `docs/TRIPO_PROMPTY.md`).

Potem:

```bash
blender --background --python tools/tripo/normalize.py
```

Skrypt dopasuje skalę i punkt zaczepienia i zapisze gotowe modele do `assets/tripo/`.

Plik `.gdignore` sprawia, że Godot nie importuje surowych plików z tego katalogu.

Pliki z tego katalogu są śledzone przez git — można je wgrać przez stronę GitHuba
(*Add file → Upload files*; limit przeglądarki to 25 MB na plik) i zlecić normalizację zdalnie.
Po normalizacji surowe pliki można usunąć.
