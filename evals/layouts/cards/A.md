# Layout A: grouped modules

This project keeps its model code in a few themed modules. Follow these rules exactly; a linter checks them.

```
project.toml
parts/
  <object>.py         the main assembly, and the only file in parts/
lib/
  __init__.py         empty
  <theme>.py          3 to 8 modules, each holding several part and assembly classes
```

1. `parts/<object>.py` defines the main assembly class and places the sub-assemblies. It may also hold small
   placement helpers. It defines no `Part` classes of its own.
2. Every other part and sub-assembly class lives in `lib/`, grouped by theme: for example `lib/motion.py` for
   everything that moves, `lib/frame.py` for the structure, `lib/electrics.py` for the wiring. Choose themes that fit
   the object, between 3 and 8 modules in all. A theme module holds as many classes as belong to its theme.
3. Sub-assemblies are `Assembly` classes in the theme module where most of their parts are.
4. **Dimensions**: a dimension used by one class is a parameter or a constant next to that class. A dimension shared
   by several classes is a module constant at the top of the theme module that uses it most, imported by the others
   (`from lib.frame import PLATE_T`). Never repeat a number that is the same dimension in two places.
5. Imports go from the project root: `from lib.motion import Shoulder`.
6. `lib/` modules are not build targets; build and test the main file: `aicad build parts/<object>.py`.
