"""E6's test rigs (`tests/structure/test_e6_stiffness.py`, `test_fuzz_e6_stiffness.py`): structures with no tool in
them for `structure.stiffness_ok`.

- `cantilever(...)`: a rectangular bar bonded at its root to a block (a `joint()` between parts that touch: rigid,
  named), its free end's port loaded. The bar stands 0.04mm off the block's face, inside the 0.05mm a joint() reads
  as touching and past the planar contact's reach (a contact alone is no link), so the loop is the joint's tie and the
  bar sliced into beams: a textbook cantilever of length `length` + 0.04 from the tie, δ = F L³ / (3 E I) across it
  (plus Timoshenko's shear, F L / (κ G A), a fraction of a percent here), F L / (E A) along it.
- `corner(...)`: a 2040 beam on a 2040 post joined by a corner bracket on T-nuts (the R3 T-nut corner's rig,
  tests/mech/test_r3_tnut_corner.py), the beam's end loaded against the post: a loop with a banded term (the
  bracket's row), so its stiff and soft ends differ.
"""
from aicad import M5, Assembly, Box, Datum, Part, deg, joint, mm, screw_fits
from aicad.core.units import N
from aicad.kits.cnc import Bracket, Extrusion, TNut
from aicad.kits.cnc import frame_data as fd
from aicad import structure

GAP = 0.04  # mm: the bar's root off the block's face (the module's docstring)


def cantilever(length=200.0, b=10.0, h=20.0, material="aluminium_6061", load=10 * N, within=1 * mm, check=None):
    """An assembly class: a `b` (y) x `h` (z) bar `length` long along +x of `material` (ports `end` and `mid`), its
    root bonded to a steel block (its port `side`, on the block itself), `stiffness_ok(bar.end, base, load=load,
    within=within)`, or `check(self)`'s declaration."""

    class Bar(Part):
        process = "cnc"

        def build(self):
            self.body = Box(length * mm, b * mm, h * mm).at(length / 2 * mm, 0 * mm, -h / 2 * mm)
            self.end_at = Datum.frame(at=(length * mm, 0 * mm, 0 * mm), normal="+x")
            self.port("end", self.end_at)
            self.mid_at = Datum.frame(at=(length / 2 * mm, 0 * mm, 0 * mm), normal="+x")
            self.port("mid", self.mid_at)
            self.root_at = Datum.frame(at=(-GAP * mm, 0 * mm, 0 * mm), normal="-x")
            self.port("root", self.root_at)

    Bar.material = material

    class Base(Part):
        process = "cnc"
        material = "steel"

        def build(self):
            self.body = Box(60 * mm, 60 * mm, 60 * mm).at(-30 * mm, 0 * mm, -30 * mm)
            self.face_at = Datum.frame(normal="+x")
            self.port("face", self.face_at)
            self.side_at = Datum.frame(at=(-30 * mm, 0 * mm, 30 * mm), normal="+z")
            self.port("side", self.side_at)

    class Cantilever(Assembly):
        def build(self):
            self.base = Base()
            self.bar = Bar()
            joint(self.base.face, self.bar.root)

        def checks(self):
            if check is not None:
                yield check(self)
                return
            yield structure.stiffness_ok(self.bar.end, self.base, load=load, within=within)

    return Cantilever


def bonded_block():
    """An assembly class: a 20mm steel cube (a block: rigid, not priced) bonded to a steel base as the cantilever's bar
    is, `stiffness_ok(cube.top, base)`: nothing between them gives."""

    class Cube(Part):
        process = "cnc"
        material = "steel"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 20 * mm).at(10 * mm, 0 * mm, -10 * mm)
            self.top_at = Datum.frame(at=(20 * mm, 0 * mm, 0 * mm), normal="+x")
            self.port("top", self.top_at)
            self.root_at = Datum.frame(at=(-GAP * mm, 0 * mm, 0 * mm), normal="-x")
            self.port("root", self.root_at)

    class Base(Part):
        process = "cnc"
        material = "steel"

        def build(self):
            self.body = Box(60 * mm, 60 * mm, 60 * mm).at(-30 * mm, 0 * mm, -30 * mm)
            self.face_at = Datum.frame(normal="+x")
            self.port("face", self.face_at)

    class Bonded(Assembly):
        def build(self):
            self.base = Base()
            self.cube = Cube()
            joint(self.base.face, self.cube.root)

        def checks(self):
            yield structure.stiffness_ok(self.cube.top, self.base, load=10 * N, within=1 * mm)

    return Bonded


class _Beam(Extrusion):
    def build(self):
        super().build()
        self.end_frame = Datum.frame(at=(0 * mm, 0 * mm, self.length), normal="+z")
        self.port("end", self.end_frame)


def corner(load=10 * N, tool=False):
    """An assembly class: the T-nut corner, `stiffness_ok(beam.end, post, load=load, within=1mm)`, or `tip_ok`'s
    when `tool` (the same loop: no cutter on it)."""

    class Corner(Assembly):
        def build(self):
            self.post = Extrusion("HFS5-2040", length=200 * mm)
            self.beam = _Beam("HFS5-2040", length=300 * mm).at(10 * mm, 0 * mm, 190 * mm, axis="+x", turn=90 * deg)
            self.br = Bracket(spec=fd.BRACKET_2028)
            joint(self.beam.slot_nx0, self.br.face_a, offset=(0 * mm, -140 * mm, 0 * mm), turn=90 * deg)
            self.na = TNut("HNTT5-5").on(self.beam.slot_nx0, offset=(0 * mm, -140 * mm))
            self.nb = TNut("HNTT5-5").on(self.post.slot_x1, offset=(0 * mm, 70 * mm))

        def checks(self):
            yield screw_fits(M5, 10 * mm, through=self.br.holes_a, into=self.na.thread)
            yield screw_fits(M5, 10 * mm, through=self.br.holes_b, into=self.nb.thread)
            if tool:
                from aicad.kits import cnc

                yield cnc.tip_ok(self.beam.end, self.post, load=load, within=1 * mm)
            else:
                yield structure.stiffness_ok(self.beam.end, self.post, load=load, within=1 * mm)

    return Corner
