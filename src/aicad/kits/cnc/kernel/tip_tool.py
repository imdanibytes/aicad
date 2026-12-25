"""`tip_ok`'s tool end (engine spec §2.6, E6): what `cnc.tip_ok` adds to the generic stiffness loop
(`aicad.kits.structure.kernel.stiffness_loops`, `structure.stiffness_ok`) at a machine's tool tip. The cutter is a part of
its own on the loop ("tool"), held by its spindle (the block it is jointed to); its tip is a node of its own, joined
to the spindle by the cutter's spring, read at its cut's peak (`_peaked`); the spindle's nose a spring at its nut
(given, or read from its shaft and bearings at the check's force), else omitted with its break-even; a dial at the
collet (tip=<head>.nut) reads the nose too. In the report: the cutter's fix read from the cutter fitted and its cut,
the cutter's peak in a direction's head, the nose's and the collet's break-evens; `measured=` dials fitted to the
joints (`tip_calibrate`).

The generic loop asks its `end` (`StiffnessOk.end`) for each of these; `ToolEnd` answers for `TipOk`."""
import math

import numpy as np

from aicad.checks import Input
from aicad.core.part import port_origin
from aicad.core.part_fields import optional
from aicad.kits.cnc.kernel import tip_calibrate as tc
from aicad.strength import springs as sp
from aicad.kits.cnc import tip_data as td
from aicad.kits.cnc import tool_springs as ts
from aicad.strength.frame import Tie
from aicad.kits.structure.kernel.plate_measured import PlateAttachment
from aicad.kits.structure.kernel.stiffness_loops import LoopError, PointEnd, PoseSpring, Term, loop_kind
from aicad.kits.structure.kernel.stiffness_report import placed_load, n_um_short
from aicad.traits import has


def tool_kind(part) -> str:
    """What a loop part is on a tip's loop: "tool" (an end mill) beside the generic kinds (`stiffness_loops.loop_kind`)."""
    kind = loop_kind(part)
    return "tool" if kind not in ("skip", "carriage", "rail") and has(part, "cutter") else kind


def _nose_term(key: str, band) -> Term:
    return Term(key, band.kind, band.model, cls="nose", short=band.model, uncertain=band.stiff != band.soft)


def _nose_spring(i, j, rows, band, key: str, spindle, stickout: float, terms: dict) -> PoseSpring:
    """The nose's spring: a given stiffness as it is; one read from the shaft left to `bind`, which reads it at the
    check's own force (the balls' contact stiffens with load) `stickout` mm past the nut, the loop's geometry shared
    between checks."""
    if band.kind == "given":
        terms[key] = _nose_term(key, band)
        return PoseSpring(i, j, rows, band, key)
    terms[key] = None
    return PoseSpring(i, j, rows, None, key, extra={"bind": "nose", "spindle": spindle, "stickout": stickout})


def _nose_band(spindle, decl, stickout: float):
    """The spindle's nose as a spring (fab gaps 2026-11-08): its `stiffness=` (given), else read from its spec's shaft
    and bearings at the check's load, `stickout` mm past its nut (`tool_springs.nose_from_shaft`, typical, the collet
    apart), else None (omitted)."""
    given = getattr(spindle, "stiffness", None)
    if given is not None:
        return ts.nose(given.value)
    shaft = getattr(getattr(spindle, "spec", None), "shaft", None)
    if shaft is not None:
        return ts.nose_from_shaft(shaft, float(decl.force), stickout)
    return None


def _holder(tip_u: str, adj: dict, loop, role: dict) -> str | None:
    """What holds the tool `tip_u` on the loop: of its neighbours there, a block (the spindle it is jointed to) before
    a member, then by name (`next` over a set followed string hashing, so a cutter linking two parts
    could be held by either, run to run); None when nothing on the loop holds it."""
    found = [nb for nb in adj[tip_u] if nb in loop and role.get(nb) in ("block", "member")]
    return min(found, key=lambda nb: (role[nb] != "block", nb), default=None)


def _peaked(band, peak: tuple) -> tuple:
    """`(band, words)`: the cutter's band read at its cut's peak, its spring divided by `peak` (along the
    tool, across it; rows: along, across, across, then its rotations, which a force at its tip leaves unloaded): its
    part of the tip's motion times the factors, exact for the series spring at the tip. Unchanged with no factors."""
    if not peak or all(f == 1.0 for f in peak):
        return band, ""
    along, across = peak
    scale = (along, across, across, 1.0, 1.0, 1.0)
    ends = [tuple(k / f for k, f in zip(band.at(end), scale)) for end in ("stiff", "centre", "soft")]
    words = f"; read at the cut's peak, x{across:.3g} across the tool" + (f", x{along:.3g} along it" if along > 1
                                                                         else "")
    return sp.Band(*ends, band.kind, band.model + words, band.sources), words


def _load_words(decl, is_tool: bool) -> str:
    """The load line: what the cutter and the loop are each held at, the cutter's peak first;
    with no cutter on the loop, the loop's alone."""
    if is_tool:
        return decl.peak_text
    held = next((part for part in decl.peak_text.split("; ") if part.startswith("the loop")), decl.peak_text)
    return held + "; no cutter in the loop to carry the cut's peak (the tip is no tool's)"


class ToolEnd(PointEnd):
    """`tip_ok`'s end: a cutter's tip through its cutter and its spindle's nose, a collet's nut through the nose
    (the module's docstring)."""

    def kind(self, part) -> str:
        return tool_kind(part)

    def place(self, node, tip_u: str, adj: dict, loop, role: dict, tip_point, axis, add) -> tuple[bool, str]:
        decl = self.decl
        is_tool = role[tip_u] == "tool"
        holder = _holder(tip_u, adj, loop, role) if is_tool else tip_u
        if holder is None:
            raise LoopError(f"tip_ok: {tip_u} is held by nothing on the loop: joint it into its spindle")
        self.spindle = node.children[holder].part
        self.tool = node.children[tip_u].part
        # R3 after-probe: a dial at the collet (tip=<head>.nut) reads the nose too: it stands between the spindle's
        # body and the nut, a spring there when stated, else omitted with its break-even (as a cutter's tip)
        self.at_nut = not is_tool and has(self.spindle, "tool-holder") and port_origin(decl.point).name == "nut"
        add(holder, tip_point, PlateAttachment("point", (), self.voice.point))
        self.nut_point = None
        # fab gaps 2026-11-08: given, else from its shaft and bearings, else None
        self.stickout = float(self.tool.stickout.value) if is_tool else 0.0
        self.nose_band = _nose_band(self.spindle, decl, self.stickout)
        if is_tool and self.nose_band is not None:
            self.nut_point = tip_point + axis * self.stickout
            add(holder, self.nut_point, PlateAttachment("point", (), "the spindle's nut"))
        self.is_tool = is_tool
        return is_tool, holder

    def springs(self, frame, at, tip_u: str, holder: str, tip_point, axis, terms: dict, omitted: list) -> tuple:
        from aicad.kernel.frame_model import axes_across

        is_tool, at_nut, nose_band, spindle = self.is_tool, self.at_nut, self.nose_band, self.spindle
        # the tool end: the spindle's side at the tip (through its nose's spring when stated) and the tip's node
        side = at(holder, tip_point)
        tip = frame.node(tip_point) if is_tool or (at_nut and nose_band is not None) else side
        tool_springs, nn = [], None
        if at_nut and nose_band is not None:  # the nose between the body and the collet's nut, the tip
            tool_springs.append(_nose_spring(side, tip, axes_across(axis), nose_band, f"{holder}'s nose", spindle,
                                             self.stickout, terms))
        elif at_nut:
            omitted.append((f"{holder}'s nose", "no stiffness given: Spindle(..., stiffness=)"))
        if is_tool and self.nut_point is not None:
            ns, nn = at(holder, self.nut_point), frame.node(self.nut_point)
            tool_springs.append(_nose_spring(ns, nn, axes_across(axis), nose_band, f"{holder}'s nose", spindle,
                                             self.stickout, terms))
            side = frame.node(tip_point)
            frame.ties.append(Tie(nn, side, arm=True, tag=("arm", "nose")))
        elif is_tool:
            omitted.append((f"{holder}'s nose", "no stiffness given: Spindle(..., stiffness=)"))
        if nose_band is not None and nose_band.kind != "given" and (is_tool or at_nut):
            omitted.append((f"{holder}'s collet", "no source rates it: its nose's band is the shaft and bearings alone; "
                                                  "Spindle(..., stiffness=), measured at the nut, takes it in"))
        if is_tool:  # read at its cut's peak, the check's own (`bind`)
            tool = self.tool
            cutter = ts.cutter(tool.spec, float(tool.stickout.value))
            terms[tip_u] = None
            tool_springs.append(PoseSpring(side, tip, axes_across(axis), None, tip_u,
                                           extra={"own": cutter, "bind": "cutter",
                                                  "short": ts.cutter_short(tool.spec, float(tool.stickout.value))}))
        return tip, (tip, side) + ((nn,) if self.nut_point is not None else ()), tool_springs

    def bind(self, s: PoseSpring, decl, terms: dict) -> PoseSpring:
        if s.extra["bind"] == "cutter":
            cutter = s.extra["own"]
            band, at_peak = _peaked(cutter, getattr(decl, "peak", ()))
            terms[s.term] = Term(s.term, cutter.kind, f"{s.term}: {cutter.model}{at_peak}", cls="cutter",
                                 uncertain=True, short=f"{s.term}: {s.extra['short']}{at_peak}")
            return PoseSpring(s.i, s.j, s.rows, band, s.term, extra={"own": cutter})
        # the nose (fab gaps 2026-11-08): read from its shaft at this check's force
        band = _nose_band(s.extra["spindle"], decl, s.extra["stickout"])
        terms[s.term] = _nose_term(s.term, band)
        return PoseSpring(s.i, s.j, s.rows, band, s.term, extra={"spindle": s.extra["spindle"]})

    def load_inputs(self, decl, shape) -> list:
        return ([Input("load", _load_words(decl, shape.is_tool), "declared")] if decl.peak_text else []) + \
            ([Input("the cut's teeth", *decl.teeth_text)] if decl.teeth_text else [])

    def fix(self, node, decl, loop, key) -> tuple[str, str]:
        """A term's (fix, test); a cutter's fix read from the cutter fitted and its cut (`tip_data.cutter_fix`)."""
        fix, test = super().fix(node, decl, loop, key)
        cls = loop.terms[key].cls if key in loop.terms else "member"
        part = node.children[key].part if cls == "cutter" and key in node.children else None
        if part is None or optional(part, "spec") is None or not hasattr(part, "collet"):
            return fix, test
        from aicad.kits.cnc.tool_data import END_MILLS, stickout

        spec, out = part.spec, float(part.stickout.value)
        shorter = sorted(((e.name, float(stickout(e, part.collet).value)) for e in END_MILLS.values()
                          if abs(e.d.value - spec.d.value) < 1e-6 and part.collet.holds(e.shank)
                          and e.name != spec.name), key=lambda c: c[1])
        shorter = [c for c in shorter if c[1] < out - 1e-6]
        return td.cutter_fix(spec.name, spec.d.value, out, spec.flutes, shorter, decl.teeth, decl.runout), test

    def peak_words(self, node, decl, loop, c: int, f: float) -> str:
        """", the cutter at its cut's <N> peak" in a direction's head where the cutter is read above the load: its
        factor across the tool, or along it for a load along the tool; else ""."""
        if not loop.is_tool or not decl.peak:
            return ""
        along, across = decl.peak
        factor = along if abs(float(placed_load(node, decl, c) @ np.asarray(loop.axis, float))) >= 0.5 else across
        return f", the cutter at its cut's {factor * f:.3g}N peak" if factor > 1 else ""

    def breakeven(self, loop, what: str, why: str, d, f: float, margin: float, holds: str) -> str | None:
        if "nose" in what or "collet" in what:
            across = math.sqrt(max(0.0, 1 - float(d @ loop.axis) ** 2))
            if across < 0.5:
                return f"{what} (radial: it does not move the tip along the tool)"
            if margin <= 0:
                return f"{what} (no stiffness would: the rest already uses the allowance)"
            return f"{what} ({holds} only if it is over {n_um_short(f / margin)}: Spindle(..., stiffness=))"
        return super().breakeven(loop, what, why, d, f, margin, holds)

    def calibrate(self, node, loop, decl) -> tuple[dict, tuple | None]:
        """R3 (spec §5): each `measured=` dial's fit, its direction read on its own loop; a dial it can't take is
        `(message, code)`."""
        calibrated = {}
        for dial in decl.measured:
            try:
                got = tc.fit(node, loop, decl, dial)
            except tc.CalibrationError as err:
                return {}, (err.message, err.code)
            calibrated[got.direction] = (tc.calibrated(loop, got), got)
        return calibrated, None
