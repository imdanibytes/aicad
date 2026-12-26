"""The printers PrusaSlicer knows, read from the profiles that come with it (`Profiles`), and what a part is sliced with
(`filament_config`, `resin_config`): the printer's own configuration, or a plain one, with aicad's `[fdm]` or `[sla]` over it.

Pure Python: never imports OCP or `aicad.kernel`."""
import difflib
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from aicad.core.graph import ModelError
from aicad.errors import AicadError
from aicad.run_context import project_root

HEAD = re.compile(r"\[(\w+):(.*)\]\s*")
OWN = ("inherits", "renamed_from", "compatible_printers", "compatible_printers_condition", "compatible_prints",
       "compatible_prints_condition", "thumbnails")  # a profile's own words, which no slice reads
# a configuration may name programs to run on the file: none is ever run
NEVER = {"post_process": "", "thumbnails": "", "output_filename_format": "sliced"}
FILAMENTS = {"pla": "PLA", "petg": "PETG", "abs": "ABS", "asa": "ASA", "tpu": "FLEX", "nylon": "PA", "pc": "PC"}  # aicad's name: the program's
EXPOSED = ("exposure_time", "initial_exposure_time")
SCREEN = 0.05  # mm: a plain resin printer's dot


def _bad(message: str) -> ModelError:
    return ModelError(message, code="bad-profile", path="slicing")


@dataclass(frozen=True)
class PrinterConfig:
    """What a part is sliced with: `keys`, PrusaSlicer's own; `named`, whose printer it is ("": a plain one, no real printer's);
    `bed` ((x0, y0), (x1, y1)) and `height`, what it can reach (mm)."""

    keys: dict
    named: str
    bed: tuple
    height: float

    @property
    def middle(self) -> tuple:
        (x0, y0), (x1, y1) = self.bed
        return (x0 + x1) / 2, (y0 + y1) / 2

    def but(self, **keys) -> "PrinterConfig":
        return PrinterConfig({**self.keys, **keys}, self.named, self.bed, self.height)

    def text(self) -> str:
        return "".join(f"{k} = {v}\n" for k, v in self.keys.items())


def _pairs(lines) -> dict:
    split = (line.split("=", 1) for line in lines if "=" in line and line.lstrip()[:1] not in ("#", ";", "["))
    return {k.strip(): v.strip() for k, v in split}


class Profiles:
    """Every profile in the folder PrusaSlicer brings: `found("printer", name)`, with all it inherits laid under it."""

    def __init__(self, folder: Path):
        self.kinds: dict = {}
        for path in sorted(folder.glob("*.ini")):
            head, lines = None, []
            for line in [*path.read_text(encoding="utf-8", errors="replace").splitlines(), "[]"]:
                if not line.startswith("["):
                    lines.append(line)
                    continue
                if head is not None:
                    self.kinds.setdefault(head[1], {}).setdefault(head[2], {})[path.stem] = _pairs(lines)
                head, lines = HEAD.fullmatch(line), []

    def found(self, kind: str, name: str, maker: str | None = None) -> tuple:
        """`(the maker's file, its keys)`; refused with the nearest names where there is none."""
        name = name.strip().strip('"')
        given = self.kinds.get(kind, {}).get(name)
        if not given or maker is not None and maker not in given:
            names = [n for n, by in self.kinds.get(kind, {}).items() if not n.startswith("*") and (maker is None or maker in by)]
            near = difflib.get_close_matches(name, names, 3, 0.3)
            raise _bad(f"PrusaSlicer has no {kind.replace('_', ' ')} profile {name!r}" + (f" among {maker}'s" if maker else "")
                       + (f": {', '.join(map(repr, near))}?" if near else ""))
        maker = maker or next(iter(given))
        keys: dict = {}
        for under in filter(None, (p.strip() for p in given[maker].get("inherits", "").split(";"))):
            keys.update(self.found(kind, under, maker)[1])
        return maker, {**keys, **given[maker]}

    def of_type(self, filament: str, maker: str) -> list:
        """The names of `maker`'s generic filament profiles for that type."""
        return [n for n, by in self.kinds.get("filament", {}).items() if maker in by and n.startswith(f"Generic {filament}")]


@lru_cache(maxsize=4)
def profiles_of(program: str) -> Profiles:
    """The profiles that come with the program at that path."""
    at = Path(program).resolve().parent
    places = (at.parent / "share/PrusaSlicer/profiles", at.parent / "Resources/profiles", at / "resources/profiles")
    folder = next((p for p in places if p.is_dir()), None)
    if folder is None:
        raise _bad("PrusaSlicer's own profiles are not beside it on this machine: give [slicing] a configuration exported from it, "
                   "\"my-printer.ini\"")
    return Profiles(folder)


def _of(printer: str, names: dict, folder: Path | None, program: str) -> dict:
    """The whole configuration of `printer`; `names`, `{kind: (the name given, the printer's key for its default)}`."""
    if printer.lower().endswith(".ini"):
        from aicad import read_project_file  # it loads the kernel

        token = project_root.set(Path(folder or "."))
        try:  # as a project file, so that a kept result holds only while it reads the same
            return _right_kind(_pairs(read_project_file(printer).splitlines()), printer, names)
        except AicadError as err:
            raise _bad(f"the configuration {printer!r} {err.message}: export it from PrusaSlicer (File, Export, Export Config) beside "
                       "project.toml") from None
        finally:
            project_root.reset(token)
    every = profiles_of(program)
    maker, keys = every.found("printer", printer)
    _right_kind(keys, printer, names)
    out = {}
    for kind, (name, default) in names.items():
        if not name and not keys.get(default):
            raise _bad(f"{printer!r} has no {kind.replace('_', ' ')} profile of its own: name one in [slicing]")
        out.update(every.found(kind, name or keys[default], maker)[1])
    return {k: v for k, v in {**out, **keys}.items() if k not in OWN and not k.startswith("default_")}


def _right_kind(keys: dict, named: str, names: dict) -> dict:
    resin = keys.get("printer_technology", "FFF") == "SLA"
    if resin is not ("sla_print" in names):
        raise _bad(f"{named!r} is a {'resin' if resin else 'filament'} printer: it goes in [slicing] {'resin_printer' if resin else 'printer'}")
    return keys


def _reach(keys: dict) -> tuple:
    corners = [tuple(float(v) for v in p.split("x")) for p in keys["bed_shape"].split(",")]
    return (min(x for x, _ in corners), min(y for _, y in corners)), (max(x for x, _ in corners), max(y for _, y in corners))


def _whole(keys: dict, named: str) -> PrinterConfig:
    if "bed_shape" not in keys or "max_print_height" not in keys:
        raise _bad(f"{named!r} does not say its bed_shape and max_print_height: export the whole configuration from PrusaSlicer")
    return PrinterConfig({**keys, **NEVER}, named, _reach(keys), float(keys["max_print_height"]))


def _bed(x: float, y: float) -> str:
    return f"0x0,{x:g}x0,{x:g}x{y:g},0x{y:g}"


def filament_config(asked, fdm, material: str, density: float, folder, program: str) -> PrinterConfig:
    """What a filament part of `material` is sliced with: the printer `asked` (`[slicing]`) names, or a plain one of `[fdm]`'s size;
    over it `[fdm]`'s layers, walls, infill and skins."""
    x, y, z = (v.value for v in fdm.build_volume)
    if asked.printer:
        keys = _of(asked.printer, {"print": (asked.print_profile, "default_print_profile"),
                                   "filament": (asked.filament, "default_filament_profile")}, folder, program)
        nozzle = float(keys.get("nozzle_diameter", "0.4").split(",")[0])
        if abs(nozzle - fdm.nozzle.value) > 1e-6:
            raise _bad(f"{asked.printer!r} has a {nozzle:g}mm nozzle and [fdm] nozzle is {fdm.nozzle}: say one of them of both")
        _same_plastic(asked, keys, material, program)
    else:
        keys = {"bed_shape": _bed(x, y), "max_print_height": f"{z:g}", "nozzle_diameter": f"{fdm.nozzle.value:g}",
                "first_layer_height": f"{fdm.layer_height.value:g}", "filament_diameter": "1.75",
                "skirts": "0"}  # a line round the part, which a plain printer has no need of
    skins = f"{max(1, math.ceil(fdm.skin.value / fdm.layer_height.value - 1e-6))}"
    keys |= {"layer_height": f"{fdm.layer_height.value:g}", "perimeters": f"{fdm.walls}", "fill_density": f"{100 * fdm.infill:g}%",
             "top_solid_layers": skins, "bottom_solid_layers": skins, "filament_density": f"{density:g}",
             "spiral_vase": "0", "arc_fitting": "disabled", "binary_gcode": "0"}  # a file that can be read back
    if fdm.infill == 1:
        keys["fill_pattern"] = "rectilinear"  # the program refuses most others when solid
    return _whole(keys, asked.printer)


def _same_plastic(asked, keys: dict, material: str, program: str) -> None:
    """Refuses a filament profile of another plastic than the part's: its heat would be another's."""
    wants, has = FILAMENTS.get(material), keys.get("filament_type", "").split(";")[0].strip('"')
    if wants is None or has.startswith(wants):
        return
    others = [] if asked.printer.lower().endswith(".ini") else profiles_of(program).of_type(
        wants, profiles_of(program).found("printer", asked.printer)[0])
    raise _bad(f"the part is {material}, and {asked.filament or asked.printer + chr(39) + 's own filament'!r} is {has or 'not said'}: name "
               f"[slicing] filament" + (f", like {', '.join(map(repr, others[:4]))}" if others else ""))


def resin_config(asked, sla, density: float, folder, program: str) -> PrinterConfig:
    """What a resin part is sliced with: the printer `asked` names, or a plain one of `[sla]`'s size; over it `[sla]`'s layer."""
    x, y, z = (v.value for v in sla.build_volume)
    layer = sla.layer_height.value
    if asked.resin_printer:
        keys = _of(asked.resin_printer, {"sla_print": (asked.resin_profile, "default_sla_print_profile"),
                                         "sla_material": (asked.resin, "default_sla_material_profile")}, folder, program)
        if not all(float(keys.get(k, "0")) > 0 for k in EXPOSED):  # the program would take its own printer's, far too long or short
            raise _bad(f"{asked.resin_printer!r} does not say how long this resin is exposed: give it {' and '.join(EXPOSED)} (s), from "
                       "a print of this resin on this printer that came out right")
        theirs = float(keys.get("layer_height", layer))
        if abs(theirs - layer) > 1e-6:  # a resin's exposure is for one thickness
            raise _bad(f"{asked.resin_printer!r} is set for layers of {theirs:g}mm and [sla] layer_height is {sla.layer_height}: say one "
                       f"of them of both, as the resin's exposure is for its own layer")
    else:
        keys = {"printer_technology": "SLA", "bed_shape": _bed(x, y), "max_print_height": f"{z:g}", "display_width": f"{x:g}",
                "display_height": f"{y:g}", "display_pixels_x": f"{round(x / SCREEN)}", "display_pixels_y": f"{round(y / SCREEN)}",
                "layer_height": f"{layer:g}"}
    keys |= {"initial_layer_height": f"{layer:g}", "material_density": f"{density:g}"}
    return _whole(keys, asked.resin_printer)


__all__ = ["PrinterConfig", "Profiles", "filament_config", "profiles_of", "resin_config"]
