"""Asking FreeCAD's CAM for G-code (`FREECAD`, an outside program: `aicad.analysis.program`). What goes out is a list of
operations: the area each clears, as polygons at a height, and the tool that clears it (`Operation`, worked out in
`aicad.kits.toolpath.kernel.setup_plan`). FreeCAD works out how the tool moves there and writes the file for the control. What
comes back is only text: `aicad.kits.toolpath.gcode_reader` reads it as the machine would.

Pure Python: never imports OCP or `aicad.kernel`."""
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from aicad.analysis.program import Answer, Program, ProgramError, ProgramRun, Settled

FREECAD = Program(
    "FreeCAD", "freecadcmd", says=r"FreeCAD (\d+(?:\.\d+)+)", tried=("26.3.0",),
    install="Version 26.3 or later: conda create -n cam -c conda-forge freecad, and put that environment's bin on the PATH "
            "after your own",
    failed=r"Exception while processing.{0,400}|Traceback.{0,800}")
JOB = Path(__file__).with_name("freecad_job.FCMacro")
SECONDS = 1800


@dataclass(frozen=True)
class Operation:
    """One thing a tool does. `kind`: "rough" clears `area` from `top` down to `bottom`, `over` at a time and `leave` short of its edges, "finish" goes
    round its edges; "chamfer" slopes the edges of the metal `area` that `sharp` marks, ring by ring and side by side, `width`
    across and up to `top`, the tool's tip at `bottom`; "drill" and "tap" go down at each of `at`, `(x, y)`; "curve" runs a ball
    over the faces of the program's `solids` that `spots`, `(x, y, z)`, lie on, and `past` their edges, to and fro at `turned`
    degrees from X. `area`: polygons, `(outer ring, its holes' rings)`. `tool`: its number. `beside`: polygons too, what stands
    beside the stock at that height (a clamp), which FreeCAD is told is stock: it takes all that is outside the stock to be
    free to come down in. Heights and places in the file's own axes, mm."""

    kind: str
    name: str
    tool: int
    top: float
    bottom: float
    area: tuple = ()
    at: tuple = ()
    beside: tuple = ()
    sharp: tuple = ()
    width: float = 0.0
    spots: tuple = ()
    past: float = 0.0
    turned: float = 0.0
    over: float = 0.0


@dataclass(frozen=True)
class CamTool:
    """A tool as FreeCAD is told of it: `toolpath.cut`'s numbers, mm and mm/min."""

    number: int
    name: str
    kind: str
    d: float
    flute: float
    length: float
    rpm: float
    feed: float
    plunge: float
    down: float
    over: float
    leave: float
    finish: float
    peck: float
    pitch: float
    angle: float
    tip: float


@dataclass(frozen=True)
class CamProgram:
    """One file: its `name`, its `operations` in order, and the `notes` at its head. `solids`: the finished part's bodies, where one
    of them runs over its curves: each a STEP file's text and the three rows, `(x, y, z, shift)`, that bring it into the file's axes."""

    name: str
    operations: tuple
    notes: tuple
    solids: tuple = ()


def ask_freecad(programs, tools, stock, safe: float, control: str, blend: float) -> Answer:
    """`{a program's name: its G-code}`. `stock`: `(polygons, bottom, top)` of what is there before the first cut; `safe`: the
    height that clears everything."""
    def work(run: ProgramRun) -> Answer:
        given = {"programs": [asdict(p) for p in programs], "tools": [asdict(t) for t in tools],
                 "stock": {"area": stock[0], "bottom": stock[1], "top": stock[2]}, "safe": safe, "control": control,
                 "blend": blend, "folder": str(run.folder)}
        (run.folder / "given.json").write_text(json.dumps(given), encoding="utf-8")
        (run.folder / "job.py").write_text(JOB.read_text(encoding="utf-8"), encoding="utf-8")
        said = run.do("freecadcmd", "job.py")
        done = run.folder / "done.json"
        if not done.is_file():
            raise ProgramError(f"FreeCAD wrote no G-code: {' '.join(said.split())[-800:]}")
        got = json.loads(done.read_text(encoding="utf-8"))
        out = {p.name: (run.folder / got["files"][p.name]).read_text(encoding="utf-8") for p in programs}
        empty = [name for name, moves in got["moves"].items() if not moves]
        return Answer(out, (Settled("operations it found no path for" + (f" ({', '.join(empty[:4])})" if empty else "") + ":",
                                    len(empty), 0),))
    return FREECAD.ask(work, timeout=SECONDS)


__all__ = ["FREECAD", "CamProgram", "CamTool", "Operation", "ask_freecad"]
