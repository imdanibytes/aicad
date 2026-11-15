"""Names kept for a while after a rename (the design audit's phase 5: every check ends in `_ok`; and each public
class name names one class, so `flex.Design` is `flex.FlexDesign`). Reading an old name from its namespace warns (`DeprecationWarning`) and gives the new name's value: `mech.turns` is
`mech.turns_ok`, `aicad.holds` is `aicad.holds_ok`, `mech.Pin` is `mech.LinkPin`. The old names are not in any `__all__` and not defined in their
modules, so a kit's names never shadow `aicad`'s (`mech.holds`, a linkage's catches, is now `mech.catches_ok`).

Pure Python: never imports OCP or `aicad.kernel`."""
import sys
import warnings

_MECH = {"holds": "catches_ok", "folds": "folds_ok", "transmission": "transmission_ok", "covers": "covers_ok",
         "drives": "drives_ok", "lifts": "lifts_ok", "sag": "sag_ok", "meshes": "meshes_ok", "turns": "turns_ok",
         "stands": "stands_ok", "trips": "trips_ok", "split_bores": "split_bores_ok",
         # a kit's class named like one of aicad's: a linkage's pin is not a wiring `aicad.Pin`
         "Pin": "LinkPin", "Shaft": "ShaftLoads",
         # a stack of bearings a belt wraps is not a bought `aicad.parts.Idler`
         "Idler": "IdlerStack"}

RENAMED = {  # namespace -> {old name: new name}
    "aicad": {"holds": "holds_ok", "grip": "grip_ok", "grips": "grips_ok"},
    "aicad.structure": {"holds": "holds_ok"},
    "aicad.parts": {"grip": "grip_ok", "grips": "grips_ok"},
    "aicad.kits.mech": _MECH,
    "aicad.kits.fluid": {"passages": "passages_ok", "walls": "walls_ok", "seated": "seated_ok",
                         "thread_holds": "thread_holds_ok",
                         # a hose washer is not a bought `aicad.parts.Washer`
                         "Washer": "SealWasher", "WasherSpec": "SealWasherSpec"},
    "aicad.kits.wood": {"movement": "movement_ok"},
    "aicad.kits.framing": {"span": "span_ok", "uplift": "uplift_ok", "nails_hold": "nails_hold_ok",
                           "racking": "racking_ok", "Load": "TimberLoad",
                           "Board": "SheetPanel"},  # a sheet-goods panel is not a controller `aicad.parts.Board`
    "aicad.kits.weld": {"Load": "FrameLoad"},
    "aicad.kits.composite": {"Cylinder": "VesselCylinder"},
    "aicad.kits.fdm": {"Split": "PrintSplit"},
    # a class named like another of aicad's (each public class name names one class)
    "aicad.kits.flex": {"Design": "FlexDesign"},
}


def renamed(namespace: str, name: str) -> str | None:
    """`name`'s new name in `namespace`, warning that the old one is deprecated; None if it was never renamed."""
    new = RENAMED.get(namespace, {}).get(name)
    if new is not None:
        why = "every check ends in _ok" if new.endswith("_ok") else "each public class name names one class"
        warnings.warn(f"{namespace}.{name} is now {namespace}.{new} ({why}); the old name will go",
                      DeprecationWarning, stacklevel=3)
    return new


def module_getattr(namespace: str):
    """A module `__getattr__` for `namespace` that reads its renamed names."""
    def __getattr__(name: str):
        new = renamed(namespace, name)
        if new is None:
            raise AttributeError(f"module '{namespace}' has no attribute '{name}'")  # builtin-ok: the attribute protocol
        return getattr(sys.modules[namespace], new)

    return __getattr__


def moved_names(namespace: str, names: dict[str, str], then=None, modules=()):
    """A module `__getattr__` for `namespace` that reads `names` (name -> the module it moved to, engine spec §2.7:
    the CNC layer moved into `aicad.kits.cnc`), imported on first use, so `from <namespace> import <name>` keeps
    working and the namespace never imports the module it moved to; `modules` its old submodules, each now an alias
    of the module it moved to (`aicad.parts.tools` is `aicad.kits.cnc.tools`), so `<namespace>.<module>` reads as it
    did once the package is imported; any other name is `then`'s (another module `__getattr__`, `module_getattr`'s
    renamed names), else missing.

    A moved name is read from its new module, never stored on the old one: patching it on the old module
    (`monkeypatch.setattr(springs, "cutter", ...)`, `trips.SEEK_SPEED`, `circuits.GRBL_PULL_UP`) sets a new attribute
    there that the running code, which reads the new module, never sees. Patch the name where it lives now
    (`aicad.kits.cnc.tool_springs.cutter`, `aicad.kits.cnc.homing.GRBL`, `aicad.electrics.circuits.PULL_UP`)."""
    from importlib import import_module

    def __getattr__(name: str):
        if name in names:
            return getattr(import_module(names[name]), name)
        if name in modules:
            return import_module(f"{namespace}.{name}")  # the alias file, which is the moved module
        if then is not None:
            return then(name)
        raise AttributeError(f"module '{namespace}' has no attribute '{name}'")  # builtin-ok: the attribute protocol

    return __getattr__


def old_function(namespace: str, old: str, new):
    """`new` under its old name where a module of that name sits in the package (`aicad.kits.mech.stands`, the
    module, was shadowed by `mech.stands`, the check): calling it warns, then runs `new`."""
    def call(*args, **kwargs):
        warnings.warn(f"{namespace}.{old} is now {namespace}.{new.__name__} (every check ends in _ok); the old name "
                      f"will go", DeprecationWarning, stacklevel=2)
        return new(*args, **kwargs)

    call.__name__, call.__qualname__, call.__doc__, call.__wrapped__ = old, old, new.__doc__, new
    return call
