"""The hole vocabulary (M6a): `from aicad import hole`, then `hole.clearance(M3_FLAT, seat="countersink")`,
`hole.tapped(M5)`, `hole.pilot(M3, kind="forming")`, `hole.insert(M3_HEATSET)`, `hole.bore(D_SHAFT_6)`,
`hole.panel(PANEL_M8)`, `hole.nut_trap(M3)` (D1), `hole.belt_clamp()` (G2b, a GT2 belt's end),
`hole.dowel(pin, fit="press")` (hardware spec §3; `hole.clearance` and `hole.pilot` take a `WoodScrew` too) or
`hole.clinch("CLS-M3-1")` (a PEM clinch nut's or standoff's hole in a sheet, hardware spec §5): each a
`HoleSpec`, which `Holes(spec, at=...).through(face)` cuts at the size the part's process builds, with its own checks.
`spec.explain(process="fdm")` says how each number came about for a part of that process; `aicad help holes` has the rest.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.hole.help import holes_text
from aicad.hole.make import (CLAMP_DEPTH, CLAMP_PLAIN, DEFAULT_RECESS, FIT_ALIASES, PILOT_KINDS, belt_clamp, bore,
                             clamp_pitch_offset, clearance, clinch, clinch_thread, designation, insert, nut_trap, panel, pilot, tap_drill,
                             tapped)
from aicad.hole.fixings import DOWEL_FITS, dowel
from aicad.hole.spec import (BORE_FITS, CheckSpec, HoleError, HoleSpec, Resolved, ResolvedSegment, Segment,
                             note_profile_reads)

__all__ = ["BORE_FITS", "CLAMP_DEPTH", "CLAMP_PLAIN", "DEFAULT_RECESS", "DOWEL_FITS", "FIT_ALIASES", "PILOT_KINDS",
           "CheckSpec", "HoleError", "HoleSpec", "Resolved", "ResolvedSegment", "Segment", "belt_clamp", "bore",
           "clamp_pitch_offset", "clearance", "clinch", "clinch_thread", "designation", "dowel", "holes_text", "insert",
           "note_profile_reads", "nut_trap", "panel", "pilot", "tap_drill", "tapped"]
