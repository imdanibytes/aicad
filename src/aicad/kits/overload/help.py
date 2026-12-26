"""`aicad help overload`: the overload kit's page (`aicad.kits.overload`). Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad help overload: a part loaded past its elastic limit (from aicad.kits import overload)",
    "",
    "It needs CalculiX on this machine (the command ccx; Ubuntu: apt install calculix-ccx), run as a separate program, and",
    "pip install 'aicad[solid]' for the mesh. Without them the check fails and says so.",
    "",
    "    from aicad import MPa, N, Sim, given, mm",
    "    from aicad.kits import overload",
    "    def sims(self):                                         # what happens, once, for every analysis",
    "        yield Sim(\"dropped\", given(self.hook.eye, force=(0 * N, 0 * N, -9000 * N)))",
    "    def checks(self):",
    "        yield overload.carries_ok(self.hook, held=[self.hook.foot], margin=1.5, strain=0.05, sets=0.5 * mm)",
    "",
    "overload.carries_ok(part, held=, strain=, margin=1.5, curve=, moves=, sets=): one part, held fast by face ports. In each",
    "settled state of the assembly's sims() its loads are put on, taken off, then put on margin= times over, and the part is",
    "followed as it bends and yields:",
    "  strain=   the plastic strain the metal may take anywhere at margin= times the load: 0.05 is 5%, what EN 1993-1-5",
    "            recommends for structural steel. A brittle metal bears far less; one over its elongation is refused",
    "  moves=    the furthest any point may go under the loads themselves",
    "  sets=     the furthest any point may stay out once they are taken off",
    "  curve=    how the metal hardens, true stress at plastic strain: ((250 * MPa, 0), (400 * MPa, 0.15)). Without it the",
    "            metal carries its yield_strength and never more, which is less than any real metal does",
    "",
    "A part that must not yield is solid.strong_ok's, which is quicker. Loads are given as they are there: a face port's",
    "pressure= (it turns with the face as the part bends) or force=(x, y, z) (it keeps its direction), a part's temperature=.",
    "",
    "Never a pass: a load CalculiX could not follow the part up to (program-unsettled, which says how far it got: often the",
    "part gives way there), holds that do not carry what was put on (the same code), a strain two meshes disagree on by enough",
    "to matter, or one at a sharp inside corner (strain-unresolved: draw its fillet).",
    "",
    "Not read: several parts pressing on each other, a part that moves with a linkage, tearing, impact, creep, repeated",
    "yielding, a metal that softens as it warms: one over its max_service_temp fails, and a print is refused. The strain at the edge of a held face is left out, as solid.strong_ok does.",
    "Heavy alone: aicad build --level heavy.",
)


def overload_text() -> str:
    return "\n".join(_LINES)
