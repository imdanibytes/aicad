"""PrusaSlicer asked to slice one part (`PRUSASLICER`, an outside program: `aicad.analysis.program`), and its file read back and held
against the part (`sliced`). The program says that all is well when a part runs off the bed, spans thin air or is left out where it
is too thin, so none of that is taken from it: the file itself is read (`laid_layers`, `laid_reading`). A resin printer's own form that it can't
write is written by a second program, UVtools (`UVTOOLS`), and read back too. A part that doesn't fit the
printer is told by its size, and never sliced: one version writes a file of it, the next none.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import dataclasses
import re
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from aicad.analysis.program import Answer, Program, ProgramError, ProgramRun, Settled
from aicad.kits.slicing.laid_layers import CellGrid, bead_layers, picture_layers, pictures_apart, read_gcode, read_pictures
from aicad.kits.slicing.laid_reading import LaidFound, PrintRules, read_laid
from aicad.kits.slicing.print_view import with_views
from aicad.kits.slicing.printer_profiles import PrinterConfig

PRUSASLICER = Program(
    "PrusaSlicer", "prusa-slicer", asks=("--help",), says=r"PrusaSlicer-(\d+(?:\.\d+)+)", tried=("2.7.2", "2.9.4"),
    install="Ubuntu: apt install prusa-slicer; others: https://www.prusa3d.com/prusaslicer, with prusa-slicer on the PATH",
    failed=r"[^\n]*(?:is not valid|exceeds the maximum build volume|[Ee]rror:)[^\n]*")
UVTOOLS = Program(
    "UVtools", "UVtoolsCmd", asks=("--core-version",), tried=("7.1.2",),
    install="https://github.com/sn4k3/UVtools, with UVtoolsCmd on the PATH", failed=r"(?:Unable to|Invalid|[Ee]xception)[^\n]*")
FORM = re.compile(r"FILEFORMAT_([\w.]+)")  # in a printer's notes: the form UVtools writes for it, as its own profiles say it
PLAY = 0.01  # mm: a part this much over its bed still fits it
MARGIN = 15.0  # mm round the part that its supports may stand in
STANDS = {"support_object_elevation": "5", "pad_wall_thickness": "2", "pad_wall_height": "0"}  # mm: what lifts a supported resin
# part off the bed, by the program's own keys and its defaults
SPENT, OUTSIDE = 0.01, 0.02  # shares: the filament or resin not accounted for, and what is laid as the part outside it
PLAIN = {"support_material_style": "grid"}
TREE = {"support_material_style": "organic"}
# trees with no flat table on top, whose thin tips alone touch the part: the share of the underside they are drawn over, fewest first
TIPS = tuple((f"trees, their tips over {share}%", {**TREE, "support_material_interface_layers": 0, "support_tree_top_rate": f"{share}%"})
             for share in (5, 10, 15))
USUAL = (("the slicer's usual", PLAIN),)
# `prints_ok(supports=)`: what filament is held by: of each row the first that holds it, and of those the one that touches it least
SUPPORTS = {"none": ((("none", {}),),), "auto": (USUAL,), "tree": ((("trees", TREE),),), "least": (TIPS, USUAL)}


@dataclass(frozen=True, eq=False)
class SliceAsk:
    """One part to slice, the way it prints: `mesh`, its triangles (n, 3, 3), standing at height 0 round the origin; `sections`, a
    function of a list of heights to the part's own section at each; `config`, `resin` or filament; `supports`, a name of `SUPPORTS`;
    `overhang`, the degrees from upright past which it is held up; `rules`."""

    mesh: np.ndarray
    sections: Callable
    config: PrinterConfig
    resin: bool
    supports: str
    overhang: float
    rules: PrintRules

    @property
    def size(self) -> np.ndarray:
        return np.ptp(self.mesh.reshape(-1, 3), axis=0)

    @property
    def lift(self) -> float:
        """How far off the bed (mm) the part stands: a supported resin part, on its pad and its supports' feet."""
        return sum(float(self.config.keys.get(k, usual)) for k, usual in STANDS.items()) if self.resin and self.supports != "none" else 0.0

    @property
    def over(self) -> float:
        """How far (mm) the part itself, in the middle of the bed, runs past what the printer reaches; 0 where it fits."""
        return max(self.past(self.size), 0.0)

    def past(self, size) -> float:
        """`over` of a part of that `size` (x, y, z), below 0 by the room left where it fits."""
        room = []
        for low, high, middle, screen in zip(*self.config.bed, self.config.middle, ("display_width", "display_height")):
            ends = [middle - low, high - middle]
            if self.resin and screen in self.config.keys:  # a bed's corner need not be its screen's
                ends += [middle, float(self.config.keys[screen]) - middle]
            room.append(min(ends))
        x, y, z = size
        return float(max(x / 2 - room[0], y / 2 - room[1], self.lift + z - self.config.height))


@dataclass(frozen=True, eq=False)
class SlicedPart:
    """A part sliced: the file's `data` and `suffix` (empty for a part that doesn't fit, which is not sliced);
    what was `found` in it; the `seconds` it takes; how much it lays (`solid`, mm³), and how much of that is its `support`; `off_bed`
    (mm), how far it and its supports run past what the printer reaches; `cut_off`, whether a resin print is cut off at its screen's
    edge; `held`, by what; the program's `inputs`."""

    data: bytes
    suffix: str
    found: LaidFound
    seconds: float
    solid: float
    support: float
    off_bed: float
    cut_off: bool
    held: str
    inputs: tuple = ()


def stl_of(mesh: np.ndarray) -> bytes:
    """The triangles as a binary STL."""
    rows = np.zeros(len(mesh), np.dtype([("n", "<f4", 3), ("p", "<f4", (3, 3)), ("a", "<u2")]))
    rows["p"] = mesh
    return b"aicad".ljust(80) + np.uint32(len(mesh)).tobytes() + rows.tobytes()


def _resin_keys(ask: SliceAsk) -> dict:
    """How many points hold a resin part, and how thick they are, stay its profile's own: too few and it is torn off in the vat, which
    nothing here can read."""
    on = int(ask.supports != "none")
    return {"supports_enable": on, "pad_enable": on, "support_tree_type": "branching" if ask.supports in ("tree", "least") else "default",
            "pad_around_object": 0,
            "branchingsupport_object_elevation": ask.config.keys.get("support_object_elevation", STANDS["support_object_elevation"])}


def _keys(ask: SliceAsk, bridged: bool, style: dict) -> dict:
    # the program counts an overhang from level, and leaves alone what is as steep as its threshold
    return {"support_material": int(ask.supports != "none"), "support_material_auto": 1, "support_material_buildplate_only": 0,
            "support_material_threshold": round(90 - ask.overhang), "dont_support_bridges": int(bridged), "raft_layers": 0, **style}


def _run(run: ProgramRun, ask: SliceAsk, config: PrinterConfig, suffix: str) -> bytes:
    (run.folder / "part.stl").write_bytes(stl_of(ask.mesh))
    (run.folder / "with.ini").write_text(config.text())
    x, y = config.middle
    said = run.do("prusa-slicer", "--datadir", str(run.folder), "--load", "with.ini", "--dont-arrange", "--center", f"{x:g},{y:g}",
           "--export-sla" if ask.resin else "--export-gcode", "part.stl", "--output", f"sliced.{suffix}")
    file = run.folder / f"sliced.{suffix}"
    if not file.is_file():  # it may end well and write nothing
        raise ProgramError(f"PrusaSlicer wrote no file: {said.strip().splitlines()[-1] if said.strip() else 'it does not say why'}")
    return file.read_bytes()


def _grid(ask: SliceAsk) -> CellGrid:
    points = ask.mesh.reshape(-1, 3)
    return CellGrid.round(points.min(axis=0), points.max(axis=0), 2.0 if ask.supports == "none" else MARGIN)


def _read(ask: SliceAsk, layers, tops, thick: float, lift: float) -> LaidFound:
    tall = float(ask.size[2])
    heights = np.unique(np.round(np.array(tops) - lift, 6))
    regions = ask.sections(heights)

    def section_at(z: float):
        i = min(int(np.searchsorted(heights, z)), len(heights) - 1)
        i = max((k for k in (i - 1, i) if k >= 0), key=lambda k: -abs(heights[k] - z))
        return regions[i] if abs(heights[i] - z) < thick / 4 else ask.sections(np.array([z]))[0]
    return read_laid(layers, section_at, _grid(ask), ask.rules, tall, lift)


def _filament(ask: SliceAsk, data: bytes, held: str) -> tuple:
    read = read_gcode(data.decode("utf-8", "replace"), float(ask.config.keys.get("filament_diameter", "1.75").split(",")[0]))
    x, y = ask.config.middle
    tops = [high - layer.thick / 2 for high, layer in read.heights.items()]
    found = _read(ask, bead_layers(read, _grid(ask), (-x, -y)), tops, min((v.thick for v in read.heights.values()), default=0.1), 0.0)
    (x0, y0), (x1, y1) = ask.config.bed
    low, high = read.reach
    off = max(x0 - low[0], y0 - low[1], high[0] - x1, high[1] - y1, max(read.heights, default=0.0) - ask.config.height, 0.0)
    spent = abs(read.filament - read.said) / max(read.said, 1e-9)
    signs = (Settled("the share of the filament its moves don't account for:", spent, SPENT),
             Settled("the share laid as the part outside of it:", found.past.much / max(read.part, 1e-9), OUTSIDE))
    return SlicedPart(data, "gcode", found, read.seconds, read.part + read.support, read.support, float(off), False, held), signs


def _resin(ask: SliceAsk, data: bytes) -> tuple:
    read, tally, lift = read_pictures(data), [], ask.lift
    tops = [(k + 0.5) * read.layer for k in range(len(read.names))]
    x, y = ask.config.middle  # a bed's corner need not be its screen's
    found = _read(ask, picture_layers(read, _grid(ask), (-x, -y), tally), tops, read.layer, lift)
    cured, cut = sum(area for area, _ in tally) * read.layer, any(at_edge for _, at_edge in tally)
    off = max(len(read.names) * read.layer - ask.config.height, 0.0)
    # what is cut off at the edge is counted by the program and in no picture
    lost = 0.0 if cut else abs(cured - read.said) / max(read.said, 1e-9)
    signs = (Settled("the share of the resin its pictures don't account for:", lost, SPENT),
             Settled("mm of the part above its last layer:",
                    max(lift + float(ask.size[2]) - len(read.names) * read.layer, 0.0), read.layer))
    return SlicedPart(data, "sl1", found, read.seconds, cured, max(cured - found.part, 0.0) if ask.supports != "none" else 0.0,
                      float(off), cut, "none" if ask.supports == "none" else "pillars"), signs


def _first_held(run: ProgramRun, ask: SliceAsk, row: tuple) -> tuple:
    """`(whether it leaves nothing in the air, the part sliced, its signs)` for the first of the `row` that does, else its last. A gap
    the slicer trusts filament to span, and `rules.reach` does not, gets supports too."""
    for held, style in row:
        for bridged in (True, False):
            part, signs = _filament(ask, _run(run, ask, ask.config.but(**_keys(ask, bridged, style)), "gcode"), held)
            holds = part.found.reaching.at is None and part.found.adrift.at is None
            if holds or ask.supports == "none":
                return holds, part, signs
    return holds, part, signs


def _held(run: ProgramRun, ask: SliceAsk) -> tuple:
    """A filament part sliced on its supports, and its signs."""
    _, part, signs = min((_first_held(run, ask, row) for row in SUPPORTS[ask.supports]), key=lambda got: (not got[0], got[1].found.touch))
    return part, signs


def sliced(ask: SliceAsk, timeout: float = 1800.0) -> SlicedPart:
    """`ask`'s part sliced and read back."""
    if ask.over > PLAY:
        return SlicedPart(b"", "", LaidFound(), 0.0, 0.0, 0.0, ask.over, False, "none")

    def work(run: ProgramRun) -> Answer:
        if ask.resin:  # read in PrusaSlicer's own form, whatever its printer takes
            return Answer(*_resin(ask, _run(run, ask, ask.config.but(**_resin_keys(ask), sla_archive_format="SL1"), "sl1")))
        return Answer(*_held(run, ask))
    answer = PRUSASLICER.ask(work, timeout=timeout)
    return dataclasses.replace(answer.value, inputs=answer.inputs)


def printer_file(ask: SliceAsk, part: SlicedPart, timeout: float = 1800.0) -> tuple:
    """`(data, suffix, whether it was read back)` in the form the printer takes: `part`'s own file; for a resin printer whose notes name a
    form, that one written of it by UVtools (`_formed`); for one with another of PrusaSlicer's own, the same slice written again, which
    aicad can't read back."""
    form, named = ask.config.keys.get("sla_archive_format", "SL1"), FORM.search(ask.config.keys.get("printer_notes", ""))
    if ask.resin and named and named[1].upper() != "SL1":
        if ask.config.keys.get("display_orientation") != "landscape":  # UVtools turns those stored on their side, which no picture tells
            raise ProgramError("UVtools' pictures can be held against the slice only where the printer's configuration says "
                               "display_orientation = landscape")
        return UVTOOLS.ask(lambda run: _formed(run, part.data, named[1].lower(), ask.size), timeout=timeout).value
    if not ask.resin or form == "SL1":
        return part.data, part.suffix, True

    def work(run: ProgramRun) -> Answer:
        data = _run(run, ask, ask.config.but(**_resin_keys(ask)), form)
        return Answer((data, form, False), (Settled("empty files:", float(not data), 0.0),))
    return PRUSASLICER.ask(work, timeout=timeout).value


def _formed(run: ProgramRun, data: bytes, form: str, size) -> Answer:
    """The SL1 file `data` in another `form`, "encrypted.ctb", with a picture of the print (its part `size`, mm) on the plate for the
    printer to show, turned back into an SL1 and held against the first."""
    ours = read_pictures(data)
    says = f"part {' x '.join(f'{v:.0f}' for v in size)} mm, lines 10 mm apart"
    (run.folder / "sliced.sl1").write_bytes(with_views(data, ours, says))
    made, back = run.folder / f"sliced.{form}", run.folder / "back.sl1"
    for args in (("sliced.sl1", "auto", made.name), (made.name, "sl1", back.name)):
        said = run.do("UVtoolsCmd", "--no-progress", "convert", *args)
        if not (run.folder / args[2]).is_file():
            raise ProgramError(f"UVtools wrote no {args[2].split('.', 1)[1]}: {said.strip()[-300:]}")
    theirs = read_pictures(back.read_bytes())
    signs = (Settled("layers whose picture is not the one sliced:", float(pictures_apart(ours, theirs)), 0.0),
             Settled("s of exposure lost:", max(abs(a - b) for a, b in zip(ours.exposure, theirs.exposure)), 1e-3))
    return Answer((made.read_bytes(), form.rsplit(".", 1)[-1], True), signs)


__all__ = ["PLAY", "PRUSASLICER", "SUPPORTS", "SliceAsk", "SlicedPart", "UVTOOLS", "printer_file", "sliced", "stl_of"]
