"""R2 (spec §1, §5): where the catalogue's springs sit in a load path's frame. A carriage on its rail is a guide: a
spring at the block (the centre of its contact with the rail's top), between the carriage and the rail, in place of
their one-way contacts. A ball-screw drive is an axial spring along the screw at its fixed support, between the part
the nut is screwed to and the part the support is (the nut, the screw and the support are the spring: the frame
carries no members for them). `frame_model.build_model` places them for `holds`; the tip check places them per pose.

Each spring (`GuideSpring`, `DriveSpring`) carries its band (`aicad.structure.springs`) and its rating: a block's equivalent static load
against its C0 (Hiwin's static safety), a drive's axial force against its fixed support's permissible axial load
(THK). Working units N, mm, N·mm."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.cards._core import Source
from aicad.core.part_fields import optional
from aicad.structure import springs as sp
from aicad.structure.frame_springs import DriveTrain, FrameSpring, FrameSprings, Rated
from aicad.traits import capable, has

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


@dataclass(eq=False, kw_only=True)
class GuideSpring(FrameSpring):
    """A carriage `b` on its rail `a`, `rows` along the rail, radial, lateral: its `spec` (a `CarriageSpec`) and
    `preload`."""

    kind = "guide"
    replaces = True
    slides_on = "rails"

    spec: object
    preload: str = "Z0"

    def band(self, force: float = 1.0) -> sp.Band:
        return sp.guide(self.spec, self.preload)

    def rated(self, force, case: str) -> Rated:
        """Its block's equivalent static load (`EQUIVALENT`) from its force and moment (in its rows: radial, lateral;
        roll about the rail, yaw about radial, pitch about lateral), times `GUIDE_SAFETY`, over its C0; it warns
        `preload-exceeded` past THK's 2.8·P0 where a preload is stated."""
        s = self.spec
        f = np.abs(np.asarray(force, float))
        c0, mx, my, mz = s.c0.value, s.m0x.value * 1000, s.m0y.value * 1000, s.m0z.value * 1000
        p = f[1] + f[2] + c0 * (f[3] / mx + f[5] / my + f[4] / mz)
        across = float(f[1] + f[2])
        warns = ()
        if sp.preload_exceeded(s, self.preload, across):
            warns = (("preload-exceeded", f"{self.what}: {across:.3g}N across its rail ({case}), "
                                          f"{sp.preload_words(s, self.preload)}"),)
        return Rated(p * GUIDE_SAFETY / c0,
                     f"{self.what} ({s.name}): radial {f[1]:.3g}N, lateral {f[2]:.3g}N, roll {f[3] / 1000:.3g}N·m, "
                     f"pitch {f[5] / 1000:.3g}N·m, yaw {f[4] / 1000:.3g}N·m: P {p:.3g}N (the equivalent-load method, "
                     f"typical) at f_s {GUIDE_SAFETY:g} (Hiwin) against C0 {c0:.4g}N",
                     "a larger block or a second one, or the load nearer its rails", warns)


@dataclass(eq=False, kw_only=True)
class DriveSpring(FrameSpring):
    """A ball-screw drive, from its fixed support's part `a` to its nut's `b`, along its screw: its `train`, the fixed
    `support` it is read from, the nut's distance `a_mm` from that, `length` (fixed–fixed, else None) and its motor's
    `holding` torque (N·mm)."""

    kind = "drive"

    train: "ScrewTrain"
    support: str
    a_mm: float = 0.0
    length: float | None = None
    holding: float | None = None

    def band(self, force: float = 1.0) -> sp.Band:
        """Its nut read at the axial force `force`."""
        whole = self.train.band(self.support, self.a_mm, force, holding=self.holding, length=self.length)
        return whole.times(sp.fixed_share(self.a_mm, self.length))

    def rated(self, force, case: str) -> Rated:
        """Its axial force against its fixed support's permissible axial load (THK)."""
        axial = float(abs(np.asarray(force, float)[0]))
        fixed = self.train.fixed_specs[self.support]
        allow = fixed.axial.value if fixed.axial is not None else math.inf
        return Rated(axial / allow, f"{self.what}: {axial:.3g}N along it into its {fixed.name}, against its "
                                    f"permissible axial load {allow:.4g}N (THK)",
                     f"a larger support than its {fixed.name}, or a lighter load along the screw")


def _axes(b) -> list:
    from aicad.kernel.members import own_axes

    return own_axes(b)


def guide_of(node, g, a: str, b: str) -> GuideSpring | None:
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
    preload = getattr(parts[car], "preload", "Z0")
    return GuideSpring(a=rail, b=car, point=point, rows=rows, what=f"{car} on {rail}", spec=parts[car].spec,
                       preload=preload)


@dataclass(eq=False, kw_only=True)
class ScrewTrain(DriveTrain):
    """A `BallScrewPair`'s drive train: its `pair`, and each fixed support's spec by its unit (`fixed_specs`)."""

    pair: object
    fixed_specs: dict

    @property
    def coupler(self):
        """Its coupler's spec, or None."""
        return self.pair.coupler.spec if self.pair.coupler is not None else None

    def band(self, support: str, a_mm: float, force: float, *, holding: float | None = None,
             length: float | None = None) -> sp.Band:
        return sp.drive(self.pair.screw, self.fixed_specs[support], self.coupler, a_mm, force, holding=holding,
                        length=length)


def screw_trains(node) -> list[ScrewTrain]:
    """The ball-screw pairs the assemblies at and below `node` declare (`self.pair = mech.BallScrewPair(...)`) whose nut
    and screw each stand as one child of it, with a fixed support."""
    from aicad.kernel.loads import units_of
    from aicad.kits.mech.slide import BallScrewPair

    out, todo = [], [node.part]
    while todo:
        p = todo.pop()
        todo += list(getattr(p, "_children", {}).values())
        for pair in vars(p).values():
            if not isinstance(pair, BallScrewPair) or pair._nut_part is None or pair._screw_part is None:
                continue
            nut, screw = units_of(node, pair._nut_part), units_of(node, pair._screw_part)
            supports = [(u, s) for s in pair.supports for u in units_of(node, s)]
            fixed = {u: s.spec for u, s in supports if capable(s, "thrust-support") and s.spec.style == "fixed"}
            if len(nut) != 1 or len(screw) != 1 or not fixed:
                continue
            out.append(ScrewTrain(
                nut=nut[0], screw=screw[0], fixed=tuple(fixed), supports=tuple(u for u, _ in supports),
                couplers=tuple(units_of(node, pair.coupler)) if pair.coupler is not None else (),
                name=pair.screw.name, makers="THK, Hiwin", lead=pair.screw.lead.value, play=pair.screw.play,
                pair=pair, fixed_specs=fixed))
    return out


def _holder(node, g, unit: str, on: set) -> str | None:
    """`unit` itself when on the path, else the path part it is joined to (a nut's plate, a support's bed)."""
    if unit in on:
        return unit
    near = [nb for nb in g.neighbours(unit) if nb in on]
    return near[0] if len(near) == 1 else None


def drives_on(node, g, path: list) -> list[DriveSpring]:
    """The drives whose nut and fixed support stand on the path (each itself a path part, or joined to exactly one):
    an axial spring at the fixed support's centre on the screw's axis, from the support's part to the nut's. Its
    `a_mm` the nut's distance from that support, its `holding` the motor's (`Nema(..., holding=)`). A fixed support at
    each end is a spring at each, fixed–fixed over their distance, each its share (`springs.fixed_share`)."""
    on = set(path)
    out = []
    for t in screw_trains(node):
        b_side = _holder(node, g, t.nut, on)
        held = [(u, _holder(node, g, u, on)) for u in t.fixed]
        held = [(u, a_side) for u, a_side in held if a_side not in (None, b_side)]
        if b_side is None or not held:
            continue
        axis = _axes(node.children[t.screw])[2]
        origin = np.asarray(node.children[t.screw].to_world((0.0, 0.0, 0.0)), float)
        on_axis = lambda p: origin + axis * float((np.asarray(p, float) - origin) @ axis)  # noqa: E731
        ends = [on_axis(node.children[u].to_world((0.0, 0.0, 0.0))) for u, _ in held]
        nut_pt = on_axis(node.children[t.nut].to_world((0.0, 0.0, 0.0)))
        length = float(np.ptp([p @ axis for p in ends])) if len(ends) > 1 else None  # fixed–fixed: their distance
        motor = _motor_on(node, g, t)
        holding = optional(motor, "holding") if motor is not None else None
        side = np.cross(axis, (0.0, 0.0, 1.0) if abs(axis[2]) < 0.9 else (1.0, 0.0, 0.0))
        side /= np.linalg.norm(side)
        rows = (tuple(axis), tuple(side), tuple(np.cross(axis, side)))
        for (unit, a_side), bk in zip(held, ends):
            what = f"{t.screw}'s drive ({t.name}: {t.nut} to {unit})"
            out.append(DriveSpring(a=a_side, b=b_side, point=bk, rows=rows, what=what, train=t, support=unit,
                                   a_mm=abs(float((nut_pt - bk) @ axis)), length=length,
                                   holding=holding.value * 1000 if holding is not None else None))
    return out


def _motor_on(node, g, train):
    """The motor whose shaft the train's coupler joins (a `Nema`), or None."""
    for u in train.couplers:
        for nb in g.neighbours(u):
            if has(node.children[nb].part, "motor"):
                return node.children[nb].part
    return None


def drives_beside(node, g, path: list) -> str:
    """"; <the drive> beside the path has parts off it: add <them> to the path" for each ball-screw pair whose nut or
    fixed support stands on the path or is joined to a part of it, naming its nut, screw and fixed support not on the
    path; "" for none (the after-probe's stuck point #8: its Y path, plate, carriages, rails, bed and base,
    was `ill-conditioned`, its softest motions bending the rails and the base, though the drive's spring stood
    between the bed and the plate; with the nut, the screw and the BK10 on the path it held, and the agent found them
    by trial)."""
    on = set(path)
    out = []
    for t in screw_trains(node):
        if not any(u in on or any(nb in on for nb in g.neighbours(u)) for u in (t.nut, *t.fixed)):
            continue  # a drive elsewhere in the model
        missing = [u for u in dict.fromkeys((t.nut, t.screw, *t.fixed)) if u not in on]
        if not missing:
            continue
        listed = missing[0] if len(missing) == 1 else f"{', '.join(missing[:-1])} and {missing[-1]}"
        out.append(f"{t.screw}'s drive beside the path ({t.name}: {t.nut} to {t.fixed[0]}) has parts off it: "
                   f"add {listed} to the path (holds_ok(..., {', '.join(missing)})), so the drive is read through them")
    return "".join(f"; {o}" for o in out)


class Springs(FrameSprings):
    """The mechanisms kit's springs (`Kit(frame_springs=)`): guides in place of a carriage's contacts with its rail, and
    ball-screw drives."""

    def on(self, node, graph, path: list, links: dict) -> list:
        guides = [guide_of(node, graph, a, b) for a, b in links]
        return [*(g for g in guides if g is not None), *drives_on(node, graph, path)]

    def beside(self, node, graph, path: list) -> str:
        return drives_beside(node, graph, path)

    def trains(self, node) -> list:
        return screw_trains(node)
