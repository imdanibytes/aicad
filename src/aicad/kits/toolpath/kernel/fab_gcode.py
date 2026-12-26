"""A part's G-code written out: `aicad export --format gcode`, and the fab pack's `gcode/` (`pack_of`). A file is written only
where all that `toolpath.gcode_ok` checks holds of it, worked out again here on the very text that is written: a part whose
G-code fails is a gap of the pack, and the export refuses it."""
import math
from types import SimpleNamespace

import numpy as np

from aicad.checks import declared_by
from aicad.core.graph import walk
from aicad.errors import AicadError
from aicad.fab.gaps import FabGap
from aicad.fab.pack import KitPack
from aicad.kernel.common import find_node
from aicad.kernel.export import BAD_ARGS_CODE, blocked, file_tail, out_root, write_file
from aicad.kits.making.route import SawnBlock, ScrewedDown, Vise
from aicad.kits.toolpath.gcode_ok import GcodeMakes
from aicad.kits.toolpath.kernel.gcode_checks import bent_off, forces, gcode_run_of, off_part, too_hard, unsafe

DIR = "gcode"
SHEET = "SETUPS.md"
NO_CHECKS = "--format gcode writes only G-code that passes its checks: export without --no-checks"


def declared(result) -> list:
    """`[(the node that says it, its GcodeMakes)]` of the whole build."""
    return [(n, d) for n in walk(result.built) for d in declared_by(n.part) if isinstance(d, GcodeMakes)]


def wrong_with(run, decl) -> list:
    """All that `gcode_ok` would fail this G-code for."""
    names = [s.name for s in decl.route.setups]
    out = [w for w, _ in off_part(run)] + [f"{n}: {w}" for n in names for w in unsafe(run, n)]
    return out or [w for w, _ in bent_off(run, decl.kc)] + [f"{n}: {w}" for n in names for w in too_hard(forces(run, n, decl.kc))]


def _held(stage, origin) -> str:
    """How the setup holds the part, its clamps where the simulation had them, in the file's own axes."""
    hold = stage.setup.hold
    if isinstance(hold, Vise):
        return f"in a vise, {hold.grip:g}mm of it between the jaws, {hold.width:g}mm wide, at {hold.force / 1000:g}kN"
    spots = [stage.turn @ np.asarray(p, float) - origin for p in hold.at]
    at = " and ".join(f"X{x:.1f} Y{y:.1f}" for x, y, _ in spots)
    under = f", standing {hold.raised:g}mm off the plate" if hold.raised else ""
    if isinstance(hold, ScrewedDown):
        seat = f" on a spacer {hold.seat:g}mm across" if hold.raised and math.isfinite(hold.seat) else ""
        return (f"by a screw through it at {at}, under a washer {hold.washer:g}mm across, screw and washer at most {hold.head:g}mm "
                f"high, at {hold.force / 1000:g}kN each{under}{seat}")
    return f"by straps {hold.width:g}mm wide, their feet at {at}, at {hold.force / 1000:g}kN each{under}"


def setup_sheet(run, decl) -> str:
    """What whoever runs the files must know of each setup."""
    route, control = decl.route, run.control
    out = [f"# {run.run.piece.node.part.path}: setups", "",
           f"G-code for {control.named}, written by FreeCAD and run by aicad in simulation only. **It has never cut metal.** "
           "Check each zero and tool length, and run every file in the air above the work first.", "",
           "Not checked: the machine's own limits and offsets, the clamps' real places, chatter, heat, chips, tool wear, and "
           "how far the part, the holder and the machine give under the cut.", ""]
    for s in run.setups:
        setup, plan = s.plan.stage.setup, s.plan
        out += [f"## {setup.name}: {setup.way} up", "", f"- Held {_held(s.plan.stage, plan.origin)}.",
                f"- Zero: {plan.zero}.", f"- About {s.minutes:.0f} minutes of cutting.",
                f"- Files, in order: {', '.join(f'`{name}.nc`' for name in s.files)}.", "",
                "| Tool | What | Out of its holder | Speed | Feed |", "|---|---|---|---|---|"]
        out += [f"| T{n} | {c.tool.name} | {c.tool.tool.out:g}mm | {c.rpm:.0f}rpm | {c.feed:.0f}mm/min |"
                for n, c in sorted(plan.numbers.items())]
        out.append("")
        if not control.changes:
            out += ["One file for each tool: change it between them, and set Z0 again on what the part stands on.", ""]
    size = np.ptp(run.raw.reshape(-1, 3), axis=0)
    what = "a sawn block" if isinstance(route.blank, SawnBlock) else "it is formed or welded, its stock still on it"
    out.append(f"The part starts as {what}: {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f}mm along its own x, y and z.")
    return "\n".join(out) + "\n"


def written(result) -> tuple:
    """`([(path under gcode/, text)], [FabGap])` of every part whose checks ask for G-code."""
    files, gaps = [], []
    for node, decl in declared(result):
        part = find_node(node, decl.part).part
        try:
            run = gcode_run_of(node, decl, SimpleNamespace(profile=result.profile))
            wrong = wrong_with(run, decl)
        except AicadError as err:
            wrong = [str(err)]
        if wrong:
            gaps.append(FabGap(part.path, f"no G-code: {wrong[0]}" + (f", and {len(wrong) - 1} more" if len(wrong) > 1 else ""),
                               "fix what toolpath.gcode_ok says of it (aicad build --level heavy)"))
            continue
        files += [(f"{part.path}/{name}.nc", text) for s in run.setups for name, text in s.files.items()]
        files.append((f"{part.path}/{SHEET}", setup_sheet(run, decl)))
    return files, gaps


class GcodePack(KitPack):
    """The fab pack's `gcode/`."""

    def __init__(self, result):
        self.files, self.found = written(result)

    def write(self, folder, write) -> None:
        for path, text in self.files:
            write(folder / DIR / path, text.encode())

    def gaps(self) -> list:
        return self.found

    def readme(self) -> tuple:
        return ([(f"{DIR}/", "each routed part's G-code and setup sheet: checked in simulation, never cut on a machine")]
                if self.files else []), []


def pack_of(result) -> GcodePack | None:
    return GcodePack(result) if declared(result) else None


def export_gcode(result, part=None, out_dir=None, profile=None, each: bool = False) -> dict:
    """`aicad export --format gcode`: every routed part's files and setup sheet under `<out_dir>/gcode/`."""
    if part is not None or each:
        raise AicadError("--format gcode writes the whole model's G-code: drop --part and --each", code=BAD_ARGS_CODE)
    if getattr(result, "checked", True) is False:
        raise AicadError(NO_CHECKS, code=BAD_ARGS_CODE)
    blocked(result)
    if not declared(result):
        raise AicadError("no part's checks() ask for G-code: yield from toolpath.gcode_ok(self, route, ...)", code=BAD_ARGS_CODE)
    texts, gaps = written(result)
    if gaps:
        raise AicadError("; ".join(f"{g.where}: {g.what}" for g in gaps), code="export-failed")
    out, files = out_root(result, out_dir), []
    for path, text in texts:
        data = text.encode()
        write_file(out / DIR / path, data)
        files.append({"path": str(out / DIR / path), "bytes": len(data), "format": "gcode", "part": path.split("/")[0]})
    return file_tail(result, {"format": "gcode", "files": files})


export_gcode.needs_checks = NO_CHECKS
