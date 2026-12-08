"""Buduje zestaw modeli GLB do gry (assets/kit).

  /opt/tools/bpyenv/bin/python tools/blender/build_kit.py            # wszystko
  /opt/tools/bpyenv/bin/python tools/blender/build_kit.py obelisk --preview

W zwykłym Blenderze:  blender -b -P tools/blender/build_kit.py -- [nazwa ...] [--preview]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if "--" in sys.argv:          # wywołanie przez `blender -b -P ... -- args`
    sys.argv = [sys.argv[0]] + sys.argv[sys.argv.index("--") + 1:]

import kit_common  # noqa: E402

for module in ("kit_demo", "kit_architecture", "kit_props"):
    try:
        __import__(module)
    except ModuleNotFoundError as e:
        if e.name != module:
            raise

if __name__ == "__main__":
    kit_common.main()
