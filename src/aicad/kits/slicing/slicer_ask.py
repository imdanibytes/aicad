"""PrusaSlicer asked to slice one part (`PRUSASLICER`, an outside program: `aicad.analysis.program`), and its file read back and held
against the part (`sliced`). The program says that all is well when a part runs off the bed, spans thin air or is left out where it
is too thin, so none of that is taken from it: the file itself is read (`laid_layers`, `laid_reading`).

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import dataclasses
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from aicad.analysis.program import Answer, Program, ProgramRun, Settled
from aicad.kits.slicing.laid_layers import CellGrid, bead_layers, picture_layers, read_gcode, read_pictures
from aicad.kits.slicing.laid_reading import LaidFound, PrintRules, read_laid
from aicad.kits.slicing.printer_profiles import PrinterConfig

PRUSASLICER = Program(
    "PrusaSlicer", "prusa-slicer", asks=("--help",), says=r"PrusaSlicer-(\d+(?:\.\d+)+)", tried=("2.7.2",),
    install="Ubuntu: apt install prusa-slicer; others: https://www.prusa3d.com/prusaslicer, with prusa-slicer on the PATH",
    failed=r"[^\n]*(?:is not valid|exceeds the maximum build volume|[Ee]rror:)[^\n]*")
MARGIN = 15.0  # mm round the part that its supports may stand in
STANDS = {"support_object_elevation": "5", "pad_wall_thickness": "2", "pad_wall_height": "0"}  # mm: what lifts a supported resin
# part off the bed, by the program's own keys and its defaults
SPENT, OUTSIDE = 0.01, 0.02  # shares: the filament or resin not accounted for, and what is laid as the part outside it
SUPPORTS = {"auto": "grid", "tree": "organic"}  # `prints_ok(supports=)`: the program's own style, for filament


@dataclass(frozen=True, eq=False)
class SliceAsk:
    """One part to slice, the way it prints: `mesh`, its triangles (n, 3, 3), standing at height 0 round the origin; `sections`, a
    function of a list of heights to the part's own section at each; `config`, `resin` or filament; `supports`, "auto", "tree" or
    "none"; `overhang`, the degrees from upright past which filament is supported; `rules`."""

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


@dataclass(frozen=True, eq=False)
class SlicedPart:
    """A part sliced: the file's `data` and `suffix`; what was `found` in it; the `seconds` and `filament` or resin it takes (mm³), and
    how much of that is its supports; `off_bed` (mm), how far it runs past what the printer reaches; `bridged`, whether the
    supports leave the gaps the slicer trusts filament to span; the program's `inputs`."""

    data: bytes
    suffix: str
    found: LaidFound
    seconds: float
    solid: float
    support: float
    off_bed: float
    bridged: bool
    inputs: tuple = ()


def stl_of(mesh: np.ndarray) -> bytes:
    """The triangles as a binary STL."""
    rows = np.zeros(len(mesh), np.dtype([("n", "<f4", 3), ("p", "<f4", (3, 3)), ("a", "<u2")]))
    rows["p"] = mesh
    return b"aicad".ljust(80) + np.uint32(len(mesh)).tobytes() + rows.tobytes()


def _keys(ask: SliceAsk, bridged: bool) -> dict:
    if ask.resin:
        on = int(ask.supports != "none")
        return {"supports_enable": on, "pad_enable": on, "support_tree_type": "branching" if ask.supports == "tree" else "default",
                "pad_around_object": 0,
                "branchingsupport_object_elevation": ask.config.keys.get("support_object_elevation", STANDS["support_object_elevation"])}
    # the program counts an overhang from level, and leaves alone what is as steep as its threshold
    return {"support_material": int(ask.supports != "none"), "support_material_auto": 1, "support_material_buildplate_only": 0,
            "support_material_threshold": round(90 - ask.overhang), "support_material_style": SUPPORTS.get(ask.supports, "grid"),
            "dont_support_bridges": int(bridged), "raft_layers": 0}


def _run(run: ProgramRun, ask: SliceAsk, config: PrinterConfig, suffix: str) -> bytes:
    (run.folder / "part.stl").write_bytes(stl_of(ask.mesh))
    (run.folder / "with.ini").write_text(config.text())
    x, y = config.middle
    run.do("prusa-slicer", "--datadir", str(run.folder), "--load", "with.ini", "--dont-arrange", "--center", f"{x:g},{y:g}",
           "--export-sla" if ask.resin else "--export-gcode", "part.stl", "--output", f"sliced.{suffix}")
    return (run.folder / f"sliced.{suffix}").read_bytes()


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


def _filament(ask: SliceAsk, data: bytes, bridged: bool) -> tuple:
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
    return SlicedPart(data, "gcode", found, read.seconds, read.part + read.support, read.support, float(off), bridged), signs


def _resin(ask: SliceAsk, data: bytes) -> tuple:
    read, tally, lift = read_pictures(data), [], ask.lift
    tops = [(k + 0.5) * read.layer for k in range(len(read.names))]
    x, y = ask.config.middle  # a bed's corner need not be its screen's
    found = _read(ask, picture_layers(read, _grid(ask), (-x, -y), tally), tops, read.layer, lift)
    cured = sum(tally) * read.layer
    (x0, y0), (x1, y1) = ask.config.bed
    room = min(x - x0, x, read.size[0] - x), min(y - y0, y, read.size[1] - y)
    off = max(ask.size[0] / 2 - room[0], ask.size[1] / 2 - room[1], len(read.names) * read.layer - ask.config.height, 0.0)
    signs = (Settled("the share of the resin its pictures don't account for:", abs(cured - read.said) / max(read.said, 1e-9), SPENT),
             Settled("mm of the part above its last layer:",
                    max(lift + float(ask.size[2]) - len(read.names) * read.layer, 0.0), read.layer))
    return SlicedPart(data, "sl1", found, read.seconds, cured, max(cured - found.part, 0.0) if ask.supports != "none" else 0.0,
                      float(off), False), signs


def sliced(ask: SliceAsk, timeout: float = 1800.0) -> SlicedPart:
    """`ask`'s part sliced and read back. A gap the slicer trusts filament to span, and `rules.reach` does not, gets supports."""
    def work(run: ProgramRun) -> Answer:
        if ask.resin:  # read in PrusaSlicer's own form, whatever its printer takes
            got = _resin(ask, _run(run, ask, ask.config.but(**_keys(ask, False), sla_archive_format="SL1"), "sl1"))
        else:
            got = _filament(ask, _run(run, ask, ask.config.but(**_keys(ask, True)), "gcode"), True)
            if ask.supports != "none" and got[0].found.reaching.at is not None:
                got = _filament(ask, _run(run, ask, ask.config.but(**_keys(ask, False)), "gcode"), False)
        return Answer(*got)
    answer = PRUSASLICER.ask(work, timeout=timeout)
    return dataclasses.replace(answer.value, inputs=answer.inputs)


def printer_file(ask: SliceAsk, part: SlicedPart, timeout: float = 1800.0) -> tuple:
    """`(data, suffix)` in the form the printer takes: `part`'s own file, or for a resin printer with a form of its own the same slice
    written again in that one, which aicad can't read back."""
    form = ask.config.keys.get("sla_archive_format", "SL1")
    if not ask.resin or form == "SL1":
        return part.data, part.suffix

    def work(run: ProgramRun) -> Answer:
        data = _run(run, ask, ask.config.but(**_keys(ask, False)), form)
        return Answer((data, form), (Settled("empty files:", float(not data), 0.0),))
    return PRUSASLICER.ask(work, timeout=timeout).value


__all__ = ["PRUSASLICER", "SliceAsk", "SlicedPart", "printer_file", "sliced", "stl_of"]
