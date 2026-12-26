"""The toolpath kit's checks measured (`aicad.kits.toolpath.gcode_ok`), each off one run of the files (`gcode_run_of`). What is
wrong is worked out apart from the check that says it (`off_part`, `unsafe`, `too_hard`), so that what writes the files out
(`fab_gcode`) holds them to the same."""
import math

import numpy as np

from aicad.checks import FAIL, PASS
from aicad.core.graph import ModelError
from aicad.core.units import N, mm
from aicad.kernel.common import find_node
from aicad.kernel.measure.base import check_result
from aicad.kits.cnc.cutting import CUT_MATERIALS, cutting_force
from aicad.kits.cnc.tool_data import EndMillSpec
from aicad.kits.making.kernel.route_checks import run_of
from aicad.kits.toolpath.kernel.gcode_run import GcodeRun
from aicad.process import material_of

SHOWN = 3  # faults a message tells apart
RADIAL = 0.5  # x the force along the cut: the force square to it (0.3 to 0.5, typical)
RUNS_INTO = {"rapid": "a rapid move runs {deep:.2f}mm into the metal",
             "holder": "the tool's shank or holder runs {deep:.2f}mm into the metal",
             "clamp": "the tool or its holder runs {deep:.2f}mm into a clamp",
             "flute": "the cut is {deep:.2f}mm deeper than the tool's flutes",
             "blind": "after a tool change it comes down {deep:.2f}mm into what stands there before its way across is known"}
SIMULATED = "simulated from the files, never cut on a machine"


def gcode_run_of(node, decl, call) -> GcodeRun:
    """The route's G-code and its run, once per build."""
    built = find_node(node, decl.part)
    memo = built.__dict__.setdefault("_toolpath_runs", {})
    key = decl.shares()
    if key not in memo:
        cuts = {id(t): next(c for c in decl.cuts if c.tool == t) for s in decl.route.setups for t in s.tools}
        memo[key] = GcodeRun(run_of(node, decl, call), decl.machine, cuts, decl.within, dict(decl.zero))
    return memo[key]


def _setup(run: GcodeRun, name: str):
    return next(s for s in run.setups if s.plan.stage.setup.name == name)


def off_part(run: GcodeRun) -> list:
    """`[(what is wrong, a point of it or None)]`: faces the files leave metal on or cut into."""
    piece, out = run.run.piece, []
    plans = [s.plan for s in run.setups]
    unplanned = {i: why for p in plans for i, why in p.unplanned.items()
                 if all(i in q.unplanned for q in plans if i in q.stage.mine)}  # else another setup makes it
    for i in sorted(unplanned):
        out.append((f"{piece.name(i)} {unplanned[i]}", None))
    for i, bad in run.gouged().items():
        out.append((f"{piece.name(i)} is cut into{_by(run, bad, False, len(out))}", run.marks.p[bad[0]]))
    for i, bad in run.left().items():
        if i not in unplanned:
            share = len(bad) / max((run.marks.on == i).sum(), 1)
            out.append((f"{piece.name(i)} has metal left on {max(share, 0.01):.0%} of it{_by(run, bad, True, len(out))}",
                        run.marks.p[bad[0]]))
    return out


def _by(run, bad, outside: bool, said: int) -> str:
    """How deep, for the first few: each is another run of the files."""
    if said >= SHOWN:
        return ""
    deep = run.depth_of(bad, outside)
    return f", over {deep / 2:.2g}mm deep" if deep >= 50 else f", {deep / 2:.2g} to {deep:.2g}mm deep"


def unread(run: GcodeRun) -> list:
    """The faces the route cuts that are too narrow to put a mark on."""
    return [i for i in sorted(run.run.needed) if not (run.marks.on == i).any()]


def unsafe(run: GcodeRun, name: str) -> list:
    """What the setup's files would do that they must not, in words."""
    s, m = _setup(run, name), run.machine
    out = [f"its hold is wrong: {w}" for w in s.plan.stage.wrong]
    if not s.files:
        out.append("no tool of it has anything to cut")
    for file, read in s.reads.items():
        out += [f"{file} line {line}: {words}" for line, words in read.faults]
        points = [p for move in read.moves for p in (move.path if not move.blind else move.path[-1:])]
        if points:
            size = np.ptp(np.array(points), axis=0)
            out += [f"{file} goes {far:.0f}mm along {axis}, past the machine's {most:g}mm"
                    for axis, far, most in zip("xyz", size, m.travel) if far > most]
    for kind, met in s.record.met.items():
        out.append(f"{RUNS_INTO[kind].format(deep=met.deep)} (line {met.line}, {met.count} moves)")
    for number, c in s.plan.numbers.items():
        cuts = [move for read in s.reads.values() for move in read.moves if move.tool == number and not move.rapid]
        for rpm in sorted({move.rpm for move in cuts if move.rpm > 0}):
            if not m.speeds[0] <= rpm <= m.speeds[1]:
                out.append(f"the {c.tool.name} turns at {rpm:g}rpm, and the machine from {m.speeds[0]:g} to {m.speeds[1]:g}")
        slip = next((move for move in cuts if move.taps and abs(move.feed - move.rpm * c.pitch) > 0.01 * move.feed), None)
        if slip is not None:
            out.append(f"the {c.tool.name} goes {slip.feed / max(slip.rpm, 1e-9):.3g}mm a turn and its thread {c.pitch:g} (line {slip.line})")
    return out


def material(run: GcodeRun) -> str:
    piece = run.run.piece
    return str(material_of(piece.bodies[0].node.part, piece.profile).value)  # a weldment is of one metal


def forces(run: GcodeRun, name: str, kc) -> list:
    """`[(ToolCut, the most it pushes (N), its Heaviest)]` of the setup's mills, each at its heaviest cut in the files."""
    s, out = _setup(run, name), []
    for number, h in sorted(s.record.heaviest.items()):
        c = s.plan.numbers[number]
        t = c.tool.tool
        if t.kind != "mill" or h.deep <= 0:
            continue
        spec = EndMillSpec(t.name, t.d * mm, t.d * mm, t.flute * mm, t.out * mm, c.flutes)
        got = cutting_force(material(run), spec, fz=h.feed / h.rpm / c.flutes * mm, ap=min(h.deep, t.flute) * mm,
                            ae=min(h.wide, t.d) * mm, kc=None if kc is None else kc * N / mm ** 2)
        out.append((c, float(got.peak.value) * math.hypot(1, RADIAL), h))
    return out


def too_hard(found: list) -> list:
    return [f"the {c.tool.name} pushes about {f:.0f}N at its heaviest cut ({h.deep:.2g}mm deep, {h.wide:.2g}mm "
            f"wide), and the route says {c.tool.force:g}N at most"
            for c, f, h in found if f > c.tool.force]


# --- the checks -----------------------------------------------------------------------------------------------------


def _inputs(run: GcodeRun) -> tuple:
    return next((s.inputs for s in run.setups if s.inputs), ())


def _failed(node, decl, run, said: list, code: str, expected: str, at=None):
    more = f"; and {len(said) - SHOWN} more" if len(said) > SHOWN else ""
    return check_result(node, decl, FAIL, f"{decl.label}: {'; '.join(said[:SHOWN])}{more}", measured=f"{len(said)} wrong",
                        expected=expected, code=code, inputs=_inputs(run),
                        location=None if at is None else run.run.piece.node.to_world(tuple(at)))


def gcode_makes(node, decl, call):
    run = gcode_run_of(node, decl, call)
    wrong = off_part(run)
    if wrong:
        return _failed(node, decl, run, [w for w, _ in wrong], "gcode-off", f"every face within {decl.within:g}mm",
                       next((p for _, p in wrong if p is not None), None))
    narrow = [run.run.piece.name(i) for i in unread(run)]
    files = sum(len(s.files) for s in run.setups)
    text = (f"{decl.label}: {files} file{'s' * (files > 1)}, {sum(s.minutes for s in run.setups):.0f} minutes of cutting, leave "
            f"every face within {decl.within:g}mm at {len(run.marks.p)} points ({SIMULATED})")
    if narrow:
        text += f"; too narrow to read: {', '.join(narrow[:SHOWN])}" + (f" and {len(narrow) - SHOWN} more" if len(narrow) > SHOWN else "")
    return check_result(node, decl, PASS, text, warns="gcode-unread" if narrow else None, inputs=_inputs(run))


def gcode_clear(node, decl, call):
    run = gcode_run_of(node, decl, call)
    wrong = unsafe(run, decl.setup)
    if wrong:
        return _failed(node, decl, run, wrong, "gcode-unsafe", "every line read, every move clear")
    s = _setup(run, decl.setup)
    moves = sum(len(r.moves) for r in s.reads.values())
    return check_result(node, decl, PASS, f"{decl.label}: {moves} moves in {len(s.files)} file{'s' * (len(s.files) > 1)} for "
                        f"{run.control.named}, none into the part, the stock or a clamp ({SIMULATED})", inputs=_inputs(run))


def gcode_force(node, decl, call):
    run = gcode_run_of(node, decl, call)
    if decl.kc is None and material(run) not in CUT_MATERIALS:
        return _failed(node, decl, run, [f"aicad has no cutting force for {material(run)}: give gcode_ok kc=, its force for each mm² of "
                                         f"chip (N/mm**2) from the tool maker's table"], "gcode-force", "a force for each cut")
    try:
        found = forces(run, decl.setup, decl.kc)
    except ModelError as err:
        return _failed(node, decl, run, [str(err)], "gcode-force", "a force for each cut")
    wrong = too_hard(found)
    if wrong:
        return _failed(node, decl, run, wrong, "gcode-force", "the route's force at most")
    said = ", ".join(f"{c.tool.name} {f:.0f}N of {c.tool.force:g}N" for c, f, _ in found) or "no mill cuts in it"
    return check_result(node, decl, PASS, f"{decl.label}: {said}; drills and taps aren't read", inputs=_inputs(run))
