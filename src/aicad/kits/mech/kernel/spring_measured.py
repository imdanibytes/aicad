"""R2 (spec §1, §5): where the catalogue's springs sit in a load path's frame. A carriage on its rail is a guide: a
spring at the block (the centre of its contact with the rail's top), between the carriage and the rail, in place of
their one-way contacts. A ball-screw drive is an axial spring along the screw at its fixed support, between the part
the nut is screwed to and the part the support is (the nut, the screw and the support are the spring: the frame
carries no members for them). `frame_model.build_model` places them for `holds`; the tip check places them per pose.

Each `PlacedSpring` spring carries its band (`aicad.structure.springs`) and what rates it: a block's equivalent static load
against its C0 (Hiwin's static safety), a drive's axial force against its fixed support's permissible axial load
(THK). Working units N, mm, N·mm."""
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.cards._core import Source
from aicad.structure import springs as sp
from aicad.traits import has

# Hiwin's static safety f_s = C0/P: 1.25 to 3.0 normal, 3.0 to 5.0 with jolting and vibration (a router cuts):
# the lower of the vibration range (design choice, the research's linear_guides.md §2: H-ALL24 §2.3.3, Table 2.1)
GUIDE_SAFETY = 3.0
HIWIN_SAFETY = Source("Hiwin linear guideways H-ALL24, §2.3.3, Table 2.1", "static safety f_s = C0/P, 3.0 to 5.0 "
                      "with jolting and vibration", "maker",
                      url="https://www.albeco.com.pl/pl/katalog/preview/hiwin-linear-guideways-accessories.pdf",
                      note="design choice: 3.0, the vibration range's lower end")
EQUIVALENT = Source("R2 research (R1 notes: linear_guides.md §4)", "a block's equivalent static load P ≈ |F radial| + "
                    "|F lateral| + C0·(|MX|/M0X + |MY|/M0Y + |MZ|/M0Z)", "typical",
                    note="the equivalent-factor method other makers publish; inferred, not in Hiwin GmbH's text")


@dataclass(eq=False)
class PlacedSpring:
    """A catalogue spring on a path: its `kind` ("guide" or "drive"), from path part `a`'s side (the rail, the
    support's part) to `b`'s (the carriage, the nut's part), at world `point`, in `rows` (a guide: along its rail,
    radial, lateral; a drive: along its screw), `what` it is in words, its `spec` (a carriage's `CarriageSpec`; a
    drive's `BallScrewSpec`) and `units` (the children it stands for); a guide's `preload`; a drive's `fixed` support
    spec, `coupler` spec, the nut's distance `a_mm` from the fixed support and `length` (fixed–fixed, else None).
    `nodes` are its frame nodes once placed."""

    kind: str
    a: str
    b: str
    point: np.ndarray
    rows: tuple
    what: str
    spec: object
    units: tuple = ()
    preload: str = "Z0"
    fixed: object = None
    coupler: object = None
    a_mm: float = 0.0
    length: float | None = None
    holding: float | None = None
    nodes: tuple = (0, 0)
    play: float = 0.0
    extra: dict = field(default_factory=dict)

    def band(self, fa: float = 1.0) -> sp.Band:
        """Its band; a drive's nut read at the axial force `fa` (N)."""
        if self.kind == "guide":
            return sp.guide(self.spec, self.preload)
        whole = sp.drive(self.spec, self.fixed, self.coupler, self.a_mm, fa, holding=self.holding, length=self.length)
        return whole.times(sp.fixed_share(self.a_mm, self.length))


def _axes(b) -> list:
    from aicad.kernel.members import own_axes

    return own_axes(b)


def guide_of(node, g, a: str, b: str) -> PlacedSpring | None:
    """The guide between children `a` and `b` when one is a `Carriage` and the other the `Rail` it runs on (they
    touch: the block's channel on the rail's top), else None. Its point is their largest contact's centre; its rows
    the rail's own x (along), the carriage's own z (radial: out of the rail's base) and their cross."""
    parts = {a: node.children[a].part, b: node.children[b].part}
    car = next((n for n, p in parts.items() if has(p, "carriage")), None)
    rail = next((n for n, p in parts.items() if has(p, "rail")), None)
    link = g.link(a, b)
    if car is None or rail is None or not link.contacts:
        return None
    point = np.asarray(max(link.contacts, key=lambda c: c.area).centre, float)
    along = _axes(node.children[rail])[0]
    radial = _axes(node.children[car])[2]
    radial = radial - along * float(radial @ along)
    radial /= np.linalg.norm(radial)
    rows = (tuple(along), tuple(radial), tuple(np.cross(along, radial)))
    spec = parts[car].spec
    preload = getattr(parts[car], "preload", "Z0")
    return PlacedSpring("guide", rail, car, point, rows, f"{car} on {rail}", spec, (car, rail), preload)


def pairs_under(part) -> list:
    """The ball-screw pairs the assemblies at and below `part` declare (`self.pair = mech.BallScrewPair(...)`)."""
    from aicad.kits.mech.slide import BallScrewPair

    out, todo = [], [part]
    while todo:
        p = todo.pop()
        out += [v for v in vars(p).values() if isinstance(v, BallScrewPair)]
        todo += list(getattr(p, "_children", {}).values())
    return out


def _holder(node, g, unit: str, on: set) -> str | None:
    """`unit` itself when on the path, else the path part it is joined to (a nut's plate, a support's bed)."""
    if unit in on:
        return unit
    near = [nb for nb in g.neighbours(unit) if nb in on]
    return near[0] if len(near) == 1 else None


def drives_on(node, g, path: list) -> list[PlacedSpring]:
    """The drives whose nut and fixed support stand on the path (each itself a path part, or joined to exactly one):
    an axial spring at the fixed support's centre on the screw's axis, from the support's part to the nut's. Its
    `a_mm` the nut's distance from that support, its `holding` the motor's (`Nema(..., holding=)`). A fixed support at
    each end is a spring at each, fixed–fixed over their distance, each its share (`springs.fixed_share`)."""
    from aicad.kernel.loads import units_of

    on = set(path)
    out = []
    for pair in pairs_under(node.part):
        nut_part, screw_part = pair._nut_part, pair._screw_part
        if nut_part is None or screw_part is None:
            continue
        fixed = [s for s in pair.supports if has(s, "screw-support") and s.spec.style == "fixed"]
        if not fixed:
            continue
        nut_units, screw_units = units_of(node, nut_part), units_of(node, screw_part)
        if len(nut_units) != 1 or len(screw_units) != 1:
            continue
        nut_u, screw_u = nut_units[0], screw_units[0]
        b_side = _holder(node, g, nut_u, on)
        held = [(s, u, _holder(node, g, u, on)) for s in fixed for u in units_of(node, s)]
        held = [(s, u, a_side) for s, u, a_side in held if a_side not in (None, b_side)]
        if b_side is None or not held:
            continue
        axis = _axes(node.children[screw_u])[2]
        origin = np.asarray(node.children[screw_u].to_world((0.0, 0.0, 0.0)), float)
        on_axis = lambda p: origin + axis * float((np.asarray(p, float) - origin) @ axis)  # noqa: E731
        ends = [on_axis(node.children[u].to_world((0.0, 0.0, 0.0))) for _, u, _ in held]
        nut_pt = on_axis(node.children[nut_u].to_world((0.0, 0.0, 0.0)))
        length = float(np.ptp([p @ axis for p in ends])) if len(ends) > 1 else None  # fixed–fixed: their distance
        coupler = pair.coupler.spec if pair.coupler is not None else None
        holding = None
        motor = _motor_on(node, g, pair)
        if motor is not None:
            holding = getattr(motor, "holding", None)
        side = np.cross(axis, (0.0, 0.0, 1.0) if abs(axis[2]) < 0.9 else (1.0, 0.0, 0.0))
        side /= np.linalg.norm(side)
        rows = (tuple(axis), tuple(side), tuple(np.cross(axis, side)))
        units = (nut_u, screw_u, *(u for _, u, _ in held))
        for (support, unit, a_side), bk in zip(held, ends):
            what = f"{screw_u}'s drive ({pair.screw.name}: {nut_u} to {unit})"
            out.append(PlacedSpring("drive", a_side, b_side, bk, rows, what, pair.screw, units,
                              fixed=support.spec, coupler=coupler, a_mm=abs(float((nut_pt - bk) @ axis)),
                              length=length, holding=holding.value * 1000 if holding is not None else None,
                              play=pair.screw.play.value))
    return out


def _motor_on(node, g, pair):
    """The motor whose shaft the pair's coupler joins (a `Nema`), or None."""
    from aicad.kernel.loads import units_of

    if pair.coupler is None:
        return None
    for u in units_of(node, pair.coupler):
        for nb in g.neighbours(u):
            if has(node.children[nb].part, "motor"):
                return node.children[nb].part
    return None


def guide_rating(placed: PlacedSpring, force) -> tuple[float, str]:
    """`(use, words)`: a block's equivalent static load (`EQUIVALENT`) from its spring's force and moment (in its rows:
    radial, lateral; roll about the rail, yaw about radial, pitch about lateral), times `GUIDE_SAFETY`, over its C0."""
    s = placed.spec
    f = np.abs(np.asarray(force, float))
    c0, mx, my, mz = s.c0.value, s.m0x.value * 1000, s.m0y.value * 1000, s.m0z.value * 1000
    p = f[1] + f[2] + c0 * (f[3] / mx + f[5] / my + f[4] / mz)
    use = p * GUIDE_SAFETY / c0
    words = (f"{placed.what} ({s.name}): radial {f[1]:.3g}N, lateral {f[2]:.3g}N, roll {f[3] / 1000:.3g}N·m, pitch "
             f"{f[5] / 1000:.3g}N·m, yaw {f[4] / 1000:.3g}N·m: P {p:.3g}N (the equivalent-load method, typical) at "
             f"f_s {GUIDE_SAFETY:g} (Hiwin) against C0 {c0:.4g}N")
    return use, words


def drive_rating(placed: PlacedSpring, force) -> tuple[float, str]:
    """`(use, words)`: a drive's axial force against its fixed support's permissible axial load (THK)."""
    axial = float(abs(np.asarray(force, float)[0]))
    allow = placed.fixed.axial.value if placed.fixed is not None and placed.fixed.axial is not None else math.inf
    return axial / allow, (f"{placed.what}: {axial:.3g}N along it into its {placed.fixed.name}, against its "
                           f"permissible axial load {allow:.4g}N (THK)")
