"""The cabinet kit, `from aicad.kits import cabinet` (the 2026-11-16 enclosure spec, §3): enclosures of any size from bent
sheet, with a door, a window, cable entries and vents, and the checks that hold them closed. A domain kit,
registered as the `cabinet` kit (`KIT`): no facets, its help topic and its codes.

    SPEC = cabinet.shell((400*mm, 300*mm, 350*mm), door=cabinet.door(window=cabinet.window((200*mm, 150*mm))),
                         openings=[cabinet.entry("bottom", (-100*mm, 60*mm), cabinet.GLAND_M16, name="feed"),
                                   cabinet.vent("right", (40*mm, -60*mm), cabinet.FAN_120, name="fan"),
                                   cabinet.vent("left", (-40*mm, 60*mm), cabinet.GRILLE_120, name="outlet")])
    self.shell = cabinet.Cabinet(spec=SPEC, door_angle=self.door_angle)
    yield cabinet.sealed_ok(self.shell)
    yield cabinet.entries_ok(self.shell)
    yield cabinet.vents_ok(self.shell)

- `shell(...)`, `door(...)`, `window(...)`, `entry(...)`, `vent(...)`: the specs (`aicad.kits.cabinet.spec`),
  checked at the user's line (`bad-cabinet`).
- `Cabinet` and its parts (`aicad.kits.cabinet.bodies`): `Carcass`, `DoorFrame`, `Door` (`DoorLeaf`, `Gasket`, `Window`
  with its `Pane`, `Handle`, `DoorHinge`), `BodyHinge`, `CableEntry` (a `CableGland` or a `Brush` plate), `FilterVent`.
- The rows (`aicad.kits.cabinet.rows`): `DOOR_GASKET`, `WINDOW_GASKET`, `GLAND_M16`, `BRUSH_100`, `FAN_120`,
  `GRILLE_120`, `SLEEVE_PET_10` (a bundle's sleeve for a gland: `entry(..., sleeve=, lanes=)`).
- `sealed_ok`, `entries_ok`, `vents_ok`: measured in `aicad.kits.cabinet.kernel.measure`.

The page is `aicad help cabinet` (`aicad.kits.cabinet.help`). Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.analysis.kits import AnalysisKit, Code, Topic, register
from aicad.checks import Declaration, Measured, declares
from aicad.core.declaration import check_part, short_name
from aicad.core.graph import ModelError
from aicad.errors import caller_source
from aicad.kits.cabinet.bodies import (
    BlankingPlug,
    BodyHinge,
    Brush,
    CableEntry,
    Carcass,
    Door,
    DoorFrame,
    DoorHinge,
    DoorLeaf,
    Cabinet,
    FilterVent,
    Gasket,
    Handle,
    Pane,
    Window,
)
from aicad.kits.cabinet.rows import (
    BRUSH_100,
    DOOR_GASKET,
    FAN_120,
    GLAND_M16,
    GRILLE_120,
    SLEEVE_PET_10,
    WINDOW_GASKET,
    BrushRow,
    FanRow,
    GasketRow,
    GlandRow,
    SleeveRow,
    bundle,
    clamps,
    compression,
)
from aicad.kits.cabinet.spec import (
    PANELS,
    CabinetError,
    DoorSpec,
    EntrySpec,
    ShellSpec,
    VentSpec,
    WindowSpec,
    door,
    entry,
    shell,
    vent,
    window,
)

_KERNEL = "aicad.kits.cabinet.kernel.measure"


def _shell(value, what: str, source) -> Cabinet:
    part = check_part(value, what, source)
    if not isinstance(part, Cabinet):
        raise ModelError(f"{what} takes a cabinet.Cabinet (self.shell), got {short_name(part)}", code="bad-check-args",
                         source=source)
    return part


@dataclass(frozen=True, eq=False)
class SealedOk(Declaration):
    """`cabinet.sealed_ok(shell)`'s declaration (`aicad.kits.cabinet.kernel.measure.measure_sealed`)."""

    measured_by = Measured(f"{_KERNEL}:measure_sealed")
    shell: object = field(default=None, compare=False)

    def default_name(self) -> str:
        return f"{short_name(self.shell)} sealed"


@dataclass(frozen=True, eq=False)
class EntriesOk(Declaration):
    """`cabinet.entries_ok(shell)`'s declaration (`measure_entries`)."""

    measured_by = Measured(f"{_KERNEL}:measure_entries")
    shell: object = field(default=None, compare=False)

    def default_name(self) -> str:
        return f"{short_name(self.shell)} entries"


@dataclass(frozen=True, eq=False)
class VentsOk(Declaration):
    """`cabinet.vents_ok(shell)`'s declaration (`measure_vents`)."""

    measured_by = Measured(f"{_KERNEL}:measure_vents")
    shell: object = field(default=None, compare=False)

    def default_name(self) -> str:
        return f"{short_name(self.shell)} vents"


@declares
def sealed_ok(shell, *, name: str | None = None) -> SealedOk:
    """Every opening of `shell` (a `cabinet.Cabinet`) closed: the door on its gasket and the window on its own, each
    compressed within its row's range (read shut, along lines round it to the face it bears on); each gland on a
    cable or plugged; each vent filtered; each housing over its cut-out by its gasket and touching the panel; the
    door frame on the walls; the corners welded or sealed. A failure (`cabinet-open`) names the opening and how a
    chip gets in."""
    source = caller_source()
    return SealedOk(_shell(shell, "cabinet.sealed_ok", source), name=name, source=source)


@declares
def entries_ok(shell, *, name: str | None = None) -> EntriesOk:
    """Every cable below the checking assembly whose solved path crosses `shell`'s outside crosses it inside an
    entry (a gland's bore, a brush plate's slot) that holds it: a gland one cable within its clamping range, a
    brush plate a bundle (70% fill) within its slot. A failure (`cabinet-entry`) names the cable and where it
    crosses."""
    source = caller_source()
    return EntriesOk(_shell(shell, "cabinet.entries_ok", source), name=name, source=source)


@declares
def vents_ok(shell, *, name: str | None = None) -> VentsOk:
    """`shell`'s fans blowing in have outlets (its vents blowing out) of at least their free area together, and
    its fans blowing out inlets; every vent has its filter mat (`cabinet-vent`). Airflow and air temperature are
    not modelled."""
    source = caller_source()
    return VentsOk(_shell(shell, "cabinet.vents_ok", source), name=name, source=source)


KIT = register(AnalysisKit(
    name="cabinet", module=__name__,
    summary="sheet-metal cabinets: a door, a window, cable entries and vents, checked closed",
    codes=(Code("cabinet-open", "cabinet.sealed_ok: an opening of the shell not closed (a door or window gasket "
                                "missing or out of its range, a gland with no cable, a vent with no filter, a "
                                "housing short of its cut-out, an open corner)", analysis_only=False),
           Code("cabinet-entry", "cabinet.entries_ok: a cable crossing the shell outside an entry, or an entry that "
                                 "does not hold its cable or bundle", analysis_only=False),
           Code("cabinet-vent", "cabinet.vents_ok: a fan with no outlet of its free area, or a vent with no filter",
                analysis_only=False),
           Code("bad-cabinet", "a cabinet spec refused at its line (cabinet.shell, door, window, entry, vent)",
                analysis_only=False)),
    topic=Topic("cabinet", "aicad.kits.cabinet.help:cabinet_text",
                "sheet-metal cabinets: cabinet.shell, door, window, entry, vent; sealed_ok, entries_ok, vents_ok",
                "the cabinet kit: a sheet-metal shell with a door, window, cable entries and vents, and the checks "
                "that hold it closed (the text of aicad help cabinet)"),
))

__all__ = [
    "BRUSH_100",
    "DOOR_GASKET",
    "FAN_120",
    "GLAND_M16",
    "GRILLE_120",
    "SLEEVE_PET_10",
    "KIT",
    "PANELS",
    "WINDOW_GASKET",
    "BlankingPlug",
    "BodyHinge",
    "Brush",
    "BrushRow",
    "CabinetError",
    "CableEntry",
    "Carcass",
    "Door",
    "DoorFrame",
    "DoorHinge",
    "DoorLeaf",
    "DoorSpec",
    "Cabinet",
    "EntriesOk",
    "EntrySpec",
    "FanRow",
    "FilterVent",
    "Gasket",
    "GasketRow",
    "GlandRow",
    "SleeveRow",
    "Handle",
    "Pane",
    "SealedOk",
    "ShellSpec",
    "VentSpec",
    "VentsOk",
    "Window",
    "WindowSpec",
    "bundle",
    "clamps",
    "compression",
    "door",
    "entries_ok",
    "entry",
    "sealed_ok",
    "shell",
    "vent",
    "vents_ok",
    "window",
]
