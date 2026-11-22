# Layout B: one file per part, in a tree

This project keeps every part and every sub-assembly in a file of its own, in folders that mirror the assembly tree.
Follow these rules exactly; a linter checks them.

```
project.toml
parts/
  <object>.py         the main assembly, and the only file in parts/
model/
  __init__.py         empty
  <sub>/              one folder per sub-assembly (nested sub-assemblies in sub-folders)
    __init__.py       empty
    assembly.py       the sub-assembly class only: imports its children and places them
    dims.py           dimensions shared by more than one file in this folder or below (optional)
    <part>.py         one part class per file, named after the part
```

1. `parts/<object>.py` defines only the main assembly class: it imports the sub-assemblies from `model/` and places
   them. It defines no `Part` classes.
2. Every part class is in its own file, `model/<sub>/<part>.py`, named after the part (`model/base/base_plate.py`
   holds `BasePlate`). One class per file; small helper functions for that class may sit beside it.
3. Every sub-assembly is `model/<sub>/assembly.py`, holding only that `Assembly` class: it imports its parts and
   nested sub-assemblies and places them. A nested sub-assembly is a sub-folder with its own `assembly.py`.
4. **Dimensions**: a dimension used by one part is a parameter or a constant in that part's file. A dimension shared
   by several files goes in `dims.py` of the nearest folder that contains all of them (or `model/dims.py` for the
   whole object), imported by each (`from model.base.dims import PLATE_T`). Never repeat a number that is the same
   dimension in two places.
5. Imports go from the project root: `from model.shoulder.assembly import Shoulder`.
6. `model/` files are not build targets; build and test the main file: `aicad build parts/<object>.py`.
