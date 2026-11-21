"""The drag chain (R1 spec §2, W1, W2; the cnc kit's since O5): `DragChain`, whole: its runs and its bend,
re-solved by `turns` as its slide moves (its re-solver `kits.cnc.kernel.chain_body.ChainBody`, `aicad.flexible`), its
closed envelope `ChainEnvelope` it is measured as, and `SlotPort`, where a cable leaves it. Its catalogue is
`kits.cnc.chain_data`. Pure Python."""
import math

from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes, Revolve
from aicad.core.part import Part, PartPattern
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, deg, mm, require, value_text
from aicad.errors import caller_source
from aicad.flexible import Flexible
from aicad.materials import density
from aicad.parts.data import PartError, _plain, check_size
from aicad.kits.cnc.chain_data import IGUS_08_CHAINS, ChainSpec, drag_chain


END_GAP = 0.01 * mm  # a chain's ends stop this short of its ports: a bracket there does not touch it
MIN_PITCH = 1 * mm  # (fuzz B17): aicad's bound on a generic chain's link, not a maker's number


def _clamps(name: str, clamps, source) -> tuple:
    """`DragChain(clamps=(fixed, moving))` (W1): each "bracket", None or a frame port, else `bad-part`."""
    from aicad.core.part import Port
    from aicad.cables.cable import FRAME_KINDS

    ok = isinstance(clamps, (tuple, list)) and len(clamps) == 2 and all(
        (isinstance(c, str) and c == "bracket") or c is None or (isinstance(c, Port) and c.kind in FRAME_KINDS)
        for c in clamps)
    if not ok:
        raise PartError(f"DragChain(\"{name}\") clamps is (fixed, moving), each end's strain relief: \"bracket\" (the "
                        f"bracket's own clamp, the default), None (none) or a frame port of an external clamp, got "
                        f"{value_text(clamps)}", source=source)
    return tuple(clamps)


def _section_fits(spec: ChainSpec, source) -> None:
    """Refuse a chain spec whose inside is not inside its outside: the open channel's side plates are
    (outer − inner width)/2 thick and its web (outer − inner height)/2, and they drive its body and its density; and a
    separator under 0. `bad-part` at the DragChain's line, naming the field and a catalogue chain that builds, by name
    and its sizes (its sizes alone)."""
    good = IGUS_08_CHAINS["IGUS_08_20_R38"]
    igus = (f"a catalogue chain that builds: {good.name}, inner {good.inner_h.value:g} x {good.inner_w.value:g}mm, "
            f"outer {good.outer_h.value:g} x {good.outer_w.value:g}mm")
    for inner, outer, what, wall in (("inner_h", "outer_h", "height", "web"), ("inner_w", "outer_w", "width",
                                                                              "side plates")):
        i, o = getattr(spec, inner), getattr(spec, outer)
        ok = all(isinstance(q, Quantity) and q.dim == "length" and math.isfinite(q.value) for q in (i, o))
        if not (ok and 0 < i.value < o.value):
            raise PartError(f"DragChain(\"{spec.name}\"): its ChainSpec {spec.name}'s {inner} {value_text(i)} is its "
                            f"inside {what}, over 0 and under {outer} {value_text(o)} (its {wall} (outer − inner)/2 "
                            f"thick; {igus})", source=source)
    t = spec.separator
    if t is not None and not (isinstance(t, Quantity) and t.dim == "length" and math.isfinite(t.value)
                              and t.value >= 0):
        raise PartError(f"DragChain(\"{spec.name}\"): its ChainSpec {spec.name}'s separator is a separator's "
                        f"thickness, 0mm or more (None: unpublished; separator=1.5*mm), got {value_text(t)}",
                        source=source)


PA_DENSITY = density("pa")  # g/cm³: igus' PA, R1's envelope


class DragChain(Part):
    """A cable drag chain, whole (`DragChain("IGUS_08_20_R38", stroke=300*mm, position=0*mm, tray=self.beam)`, R1
    its lower run from its fixed end along +x, resting on z = 0 (its tray), its bend, a half ring of its
    outer section round its radius `r` (to its pitch line) bulging +x, and its upper run back along -x to its moving
    end, `outer_w` wide across y, `2·r + outer_h` tall. Its `length` (igus: L = S/2 + K for a fixed end at mid-stroke,
    whole links) and `links` for the `stroke`; `pitch` for a generic chain (unpublished). `position` is where its
    moving end is as built, from mid-stroke (its fixed end's x): the bend sits at `bend(position)` from the fixed end
    and the runs are `runs(position)` long. `reverse=True` is a chain laid end for end
    on its slide, placed turned (`.at(..., turn=180*deg)`: its runs along the slide's -x): its `position` (and
    `bend`'s and `runs`') is read along its own -x, so the slide's position goes in as is (`position=self.pos,
    reverse=True`, where a plain chain turned so needs `position=-self.pos`); `place` is the moving end along its own
    runs either way. A flag rather than the place read from the slide: the chain is drawn and its ports placed when
    it is built, before any Slide names it, and a Slide's positions are on a scale you choose (its `at=`), not
    offsets from the chain's fixed end, so only you know which way it lies. A sweep that finds the moving end past
    the stroke where the other sign fits names reverse=True. On a slide (`mech.Slide(..., chains=[self.chain])`, its
    runs along the slide) the moving end goes with the carriage, the bend at half its speed, the runs changing
    length: `turns` re-solves the whole chain at every step and probe (one slide, several, a Train), as a belt's band
    is. `tray` (a child part: the beam or the trough under it) is what the lower run rests on: their contact is not a
    collision (swept with the chain lifted 0.01mm off it); every other contact is. Its ends stop 0.01mm short of its
    ports, so a bracket on a port does not touch it. W1: drawn as an open channel, its side plates and its web on the bend's
    inside, open along its outside (its lower run's underside on its tray, the ring's outside, its upper run's top),
    so the cables in it show; it weighs what R1's solid envelope did, about 0.61kg/m on an 08.20 (near igus' 0.21 to
    0.37kg/m plus its 0.3kg/m cable fill). It is measured and swept as that envelope, closed (`ChainEnvelope`: a
    real chain's crossbars close its open side, and its cables fill it). Ports `fixed` (the fixed end, at its
    section's middle, n -x) and `moving` (the moving end's, as built, n -x): a riser or a bracket joints to them
    (`joint(self.chain.moving, self.riser.seat)`, the riser carried with the carriage): the chain's mount (W1 Task
    9b, `mounts`; or a part touching the bracket's end as built that moves with it, within 1mm of
    the chain's section at the port), standing beyond the port, which `turns` proves clear of the chain's whole
    sweep once and leaves out of the steps, as it does the tray (a mount that reaches under or over the chain, or
    that the bracket does not carry, is swept as any part; a cable or belt is never a mount, though
    it touch a bracket: it bends, re-solved at every step, so it is always swept); and
    a `Cable` rides the chain from one to the other by `via=[chain]` (W1: a bracket's port is no cable's end or clip;
    it rolls with the chain). `separator=` a separator's thickness (0: its spec's, None for series 08),
    `clamps=(fixed, moving)` each end's strain relief (W1: "bracket" by default, None, or an external clamp's frame
    port). A `ChainSpec` of your own is inside its outside: 0 < inner_h < outer_h and 0 < inner_w < outer_w (its
    walls (outer − inner)/2). Its material is its own (`chain_<name>`, `own_density`): no structure data, so `holds`
    and `belt_ok`'s frame read no stiffness through it (a chain is no member)."""

    traits = frozenset({"cable-carrier"})
    flexible = Flexible("aicad.kits.cnc.kernel.chain_body:ChainBody", rolled=True)  # re-solved where its slide rolls it

    process = "none"
    spec: ChainSpec = IGUS_08_CHAINS["IGUS_08_20_R38"]
    stroke: Length = 300 * mm
    pitch: Length = 0 * mm  # 0: the spec's
    position: Length = 0 * mm  # the moving end as built, from mid-stroke (the fixed end's x)
    separator: Length = 0 * mm  # W1: a separator's thickness; 0: the spec's (series 08's is unpublished)
    reverse = False  # laid end for end: `position` read along its own -x (`DragChain(..., reverse=True)`)

    def __init__(self, name=None, *, tray=None, clamps=("bracket", "bracket"), reverse=None, **params):
        source = caller_source()
        if name is not None:
            params["spec"] = drag_chain(name)
        super().__init__(**params)
        if reverse is not None:  # external state, so the build cache keys on it and a fresh copy keeps it
            self.reverse = reverse
        if not isinstance(self.reverse, bool):
            raise PartError(f"DragChain(\"{self.spec.name}\") reverse is True (a chain laid end for end, its runs "
                            f"along its slide's -x: position= is the slide's position as is) or False, got "
                            f"{value_text(self.reverse)}", source=source)
        if tray is not None and not isinstance(tray, (Part, PartPattern)):
            raise PartError(f"DragChain(\"{self.spec.name}\") tray is the part its lower run rests on, a child part "
                            f"like tray=self.beam, got {value_text(tray)}", source=source)
        object.__setattr__(self, "_tray", tray)
        object.__setattr__(self, "_clamps", _clamps(self.spec.name, clamps, source))
        for what in ("stroke", "pitch", "position", "separator"):  # (fuzz B17, B18, B21): a sane size
            check_size(getattr(self, what), f"DragChain(\"{self.spec.name}\") {what}", source)
        if self.separator.value < 0:  # a negative one read as unpublished
            raise PartError(f"DragChain(\"{self.spec.name}\") separator is a separator's thickness, 0mm or more (0: "
                            f"its spec's; separator=1.5*mm), got {self.separator}", source=source)
        _section_fits(self.spec, source)
        if not self.stroke.value > 0:  # (m10)
            raise PartError(f"DragChain(\"{self.spec.name}\") stroke is its moving end's travel, a length over 0: "
                            f"stroke=300*mm, got {self.stroke}", source=source)
        pitch = self.pitch.value
        if pitch < 0 or 0 < pitch < MIN_PITCH.value:  # (fuzz B17): 1e-308mm overflowed its link count
            raise PartError(f"DragChain(\"{self.spec.name}\") pitch is a link's length, {MIN_PITCH} or more (0: the "
                            f"spec's; igus' are 10 to 80mm), got {self.pitch}", source=source)
        self._within(self.position.value, "position", source)
        self._runs_fit(source)

    def _runs_fit(self, source) -> None:
        """Refuse a length that leaves a run `END_GAP` or under at a stroke's end, its shortest (review of: a
        ChainSpec k= under π·R; at either end both runs are (L - π·R - stroke/2)/2). A pitch unpublished is refused
        where its length is first asked for."""
        if self.pitch.value < 0 or (self.pitch.value == 0 and self.spec.pitch is None):
            return
        s, half = self.spec, self.stroke.value / 2
        run = (self.length.value - math.pi * s.r.value - half) / 2
        if run > END_GAP.value:
            return
        pr = math.pi * s.r.value
        k = "the default" if s.k is None else f"k={s.k}"
        raise PartError(f"DragChain(\"{s.name}\"): a run would be {Quantity(run, 'length')} long at the stroke's end "
                        f"(position ±{Quantity(half, 'length')}): its length {self.length} is short of π·R + stroke/2 "
                        f"(its ChainSpec {k} too small): a larger ChainSpec(..., k=), over π·R + 2·0.01mm "
                        f"({Quantity(pr + 2 * END_GAP.value, 'length')}), or k=None for the default π·R + 2·pitch "
                        f"({Quantity(pr + 2 * self._pitch.value, 'length')})", source=source)

    def _walls(self) -> tuple:
        """`(side, web, inner)`: a side plate's thickness ((outer − inner width)/2), the web's on the bend's inside
        ((outer − inner height)/2), the inner width."""
        s = self.spec
        side = (_plain(s.outer_w) - _plain(s.inner_w)) / 2
        web = (_plain(s.outer_h) - _plain(s.inner_h)) / 2
        return side, web, _plain(s.inner_w)

    @property
    def material(self) -> str:
        return f"chain_{self.spec.name.lower()}"

    def own_density(self, name: str):
        """R1's mass in W1's open channel (W1 spec §5): PA's density times the solid envelope's volume over the
        channel's, so the chain weighs what R1's envelope did (about 0.61kg/m on an 08.20: the chain and a typical
        fill, `cable_rules.FILL_TYPICAL`)."""
        if name != self.material:
            return None
        s = self.spec
        r, h, w = s.r.value, s.outer_h.value, s.outer_w.value
        side, web, inner = (v.value for v in self._walls())
        runs = self.length.value - math.pi * r - 2 * END_GAP.value
        envelope = runs * w * h + math.pi * r * h * w
        channel = (runs * (2 * side * h + inner * web) + 2 * side * math.pi * r * h
                   + inner * math.pi * ((r - h / 2 + web) ** 2 - (r - h / 2) ** 2) / 2)
        return Quantity(PA_DENSITY * envelope / channel, "density")

    @property
    def tray(self):
        """The part its lower run rests on (`tray=`), or None."""
        return self._tray

    @property
    def mounts(self) -> tuple:
        """`(end, part)` for each part jointed to one of its bracket ports, `end` "fixed" or "moving" (W1 Task 9b: a
        riser under its moving bracket, a block under its fixed one), read from the joint graph of every assembly
        above it, either side of the joint, a forwarded port followed to its own. `turns` proves a mount clear of
        the chain's whole sweep once, from its bracket, and leaves it out of the steps, as it does its tray."""
        from aicad.core.part import Port, port_origin

        out = []
        owner = self.owner
        while owner is not None:
            for j in owner.joints:
                for mine, other in ((j.anchor, j.moving), (j.moving, j.anchor)):
                    if not (isinstance(mine, Port) and isinstance(other, Port)):
                        continue
                    end = port_origin(mine)
                    part = port_origin(other).owner
                    if end.owner is self and end.name in ("fixed", "moving") and part.kind != "assembly" and \
                            not any(e == end.name and p is part for e, p in out):
                        out.append((end.name, part))
            owner = owner.owner
        return tuple(out)

    @property
    def clamps(self) -> tuple:
        """`(fixed, moving)` (W1): each end's strain relief, "bracket" (the bracket's integrated clamp: igus' chainflex
        practice, the default), None (removed) or a frame port (an external clamp the cables pass just outside the
        bracket)."""
        return self._clamps

    def slot(self, cable, end: str = "fixed") -> "SlotPort":
        """W2 spec §6: where `cable` (a `Cable` riding this chain, or its name in the assembly that declares it, since
        a clip in its `via` is declared before it) leaves this chain at its `end` bracket ("fixed" or "moving"), on
        its slot (offset across the width by the chain's layout), n out of the chain along the run: for reading and for
        placing a clip in line with it (`Clip(..., at=self.x.chain.slot("z_cable"))`), never a waypoint (the chain
        section already ends there). Resolved once the model's cables are known, as the layout is."""
        source = caller_source()
        from aicad.cables.cable import Cable

        if not (isinstance(cable, Cable) or (isinstance(cable, str) and cable.strip())):
            raise PartError(f"DragChain.slot takes a Cable riding the chain, or its name (slot(\"z_cable\")), got "
                            f"{value_text(cable)}", source=source)
        if end not in ("fixed", "moving"):
            raise PartError(f"DragChain.slot end is \"fixed\" or \"moving\" (the bracket), got {value_text(end)}",
                            source=source)
        return SlotPort(self, cable, end, source)

    def separator_t(self) -> Quantity | None:
        """A separator's thickness (W1): `separator=`, else its spec's, else None (unpublished)."""
        if self.separator.value > 0:
            return self.separator
        return self.spec.separator

    def _within(self, p: float, what: str, source) -> None:
        """Refuse a moving end's place outside ±stroke/2 from mid-stroke: igus' length covers that."""
        half = self.stroke.value / 2
        if not abs(p) <= half + 1e-9:  # (fuzz B18): a NaN place is outside too
            raise PartError(f"DragChain(\"{self.spec.name}\") {what} is its moving end's place from mid-stroke (its "
                            f"fixed end), within ±{Quantity(half, 'length')} for its stroke {self.stroke}, got "
                            f"{Quantity(p, 'length')}: a longer stroke=, or a place within it", source=source)

    @property
    def _pitch(self):
        if self.pitch.value < 0:
            raise PartError(f"DragChain(\"{self.spec.name}\") pitch is a link's length over 0 (0: the spec's), got "
                            f"{self.pitch}", source=caller_source())
        return self.pitch if self.pitch.value > 0 else self.spec.pitch

    @property
    def length(self):
        if self._pitch is None:
            raise PartError(f"DragChain(\"{self.spec.name}\"): its pitch is unpublished: give it, pitch=15*mm",
                            source=caller_source())
        return self.spec.length(self.stroke, self._pitch)

    @property
    def links(self) -> int:
        return round(self.length.value / self._pitch.value)

    @property
    def _sense(self) -> float:
        """+1, or -1 for a chain laid end for end (`reverse`): `position`'s sense along its own runs."""
        return -1.0 if self.reverse else 1.0

    @property
    def place(self) -> Quantity:
        """Its moving end's place as built along its own runs (its +x, toward its bend) from mid-stroke: `position`,
        or -`position` for a chain laid end for end (`reverse=True`). The kernel reads this one."""
        return Quantity(self._sense * self.position.value + 0.0, "length")

    def _bend_at(self, q: float) -> float:
        """The bend's distance from the fixed end along the runs (mm), the moving end `q` mm along its own runs from
        mid-stroke (`place`'s scale, `reverse` already read): (L - π·R + q)/2."""
        return (self.length.value - math.pi * self.spec.r.value + q) / 2

    def bend(self, position) -> Quantity:
        """How far the bend sits from the fixed end along the runs when the moving end is `position` from
        mid-stroke (within ±stroke/2; along its own -x when `reverse`, as `position=` is): (L - π·R + position)/2,
        or (L - π·R - position)/2 reversed."""
        source = caller_source()
        p = require(position, "length", "DragChain.bend position", source).value
        self._within(p, "bend position", source)
        return Quantity(self._bend_at(self._sense * p), "length")

    def runs(self, position) -> tuple[Quantity, Quantity]:
        """`(lower, upper)`: each run's length, from the fixed end to the bend and from the bend back to the moving
        end, with the moving end `position` from mid-stroke (as `bend` reads it): (L - π·R ± position)/2."""
        b = self.bend(position)
        p = require(position, "length", "DragChain.runs position", caller_source()).value
        return b, Quantity(b.value - self._sense * p, "length")

    def build(self):
        self._chain_body(closed=False)

    def _chain_body(self, closed: bool) -> None:
        """Its features: the open channel it is drawn as, or (`closed`, `ChainEnvelope`) R1's solid envelope it is
        measured and swept as; its ports either way."""
        s = self.spec
        r, h, w = _plain(s.r), _plain(s.outer_h), _plain(s.outer_w)
        q, gap = self.place, END_GAP
        # each run over END_GAP long: `_runs_fit`, at its stroke's ends, where they are shortest
        b = Quantity(self._bend_at(q.value), "length")
        mid = h / 2 + r  # the bend's centre over the tray
        if closed:  # R1: its runs outer_w x outer_h boxes, its bend a half ring of that section, whole
            self.ring = Cylinder(r + h / 2, w).at(b, -w / 2, mid, axis="+y")
            self.ring_frame = Datum.frame(at=(b, w / 2, mid), normal="+y")
            self.inner = Holes(2 * r - h).through(self.ring_frame)
            self.half_frame = Datum.frame(at=(b - (r + h), 0 * mm, 2 * r + 3 * h / 2), normal="+z")
            self.half = Extrude(Sketch.rect(2 * (r + h), 2 * w).on(self.half_frame), 2 * r + 2 * h, cut=True)
            self.lower = Box(b - gap, w, h).at((b + gap) / 2, 0 * mm, 0 * mm)
            self.upper = Box(b - q - gap, w, h).at((b + q + gap) / 2, 0 * mm, 2 * r)
            self._bracket_ports(r, h, q)
            return
        side, web, inner = self._walls()
        # W1: an open channel, its two side plates and its web on the bend's inside; open along its outside (the lower
        # run's underside on its tray, the ring's outside, the upper run's top), so the cables in it show. Three
        # features (a sweep rebuilds it at every step): the lower run's U section extruded, turned half round the
        # bend's axis, the upper run's extruded back to the moving end
        def section(z0, web_top: bool):
            """The channel's U across the width (u along y, v up), its base at z0, its web on top or at the bottom."""
            if web_top:  # the lower run's: open below, on its tray
                return Sketch.polygon(points=[(-w / 2, z0), (-w / 2 + side, z0), (-w / 2 + side, z0 + h - web),
                                              (w / 2 - side, z0 + h - web), (w / 2 - side, z0), (w / 2, z0),
                                              (w / 2, z0 + h), (-w / 2, z0 + h)])
            return Sketch.polygon(points=[(-w / 2, z0), (w / 2, z0), (w / 2, z0 + h), (w / 2 - side, z0 + h),
                                          (w / 2 - side, z0 + web), (-w / 2 + side, z0 + web), (-w / 2 + side, z0 + h),
                                          (-w / 2, z0 + h)])

        self.lower_frame = Datum.frame(at=(gap, 0 * mm, 0 * mm), normal="+x")
        self.lower = Extrude(section(0 * mm, True).on(self.lower_frame), b - gap)
        self.ring_frame = Datum.frame(at=(b, 0 * mm, 0 * mm), normal="-x")  # u along -y: a turn about it goes over +x
        self.ring = Revolve(section(0 * mm, True).on(self.ring_frame), 180 * deg, axis="u", offset=mid)
        self.upper_frame = Datum.frame(at=(q + gap, 0 * mm, 0 * mm), normal="+x")
        self.upper = Extrude(section(2 * r, False).on(self.upper_frame), b - q - gap)
        self._bracket_ports(r, h, q)

    def _bracket_ports(self, r: float, h: float, q) -> None:
        self.fixed_frame = Datum.frame(at=(0 * mm, 0 * mm, h / 2), normal="-x")
        self.moving_frame = Datum.frame(at=(q, 0 * mm, 2 * r + h / 2), normal="-x")
        self.port("fixed", self.fixed_frame, hardware=self.spec)
        self.port("moving", self.moving_frame)


class ChainEnvelope(DragChain):
    """A drag chain's closed envelope (soundness 3), R1's solid: its runs `outer_w` x `outer_h` boxes,
    its bend a half ring of that section. aicad measures and sweeps a `DragChain` as this against every other part
    (`kits.cnc.kernel.chain_body.chain_at`, `envelope_of`): a series-08 chain's crossbars close the side its open channel leaves
    open, and its cables fill it. The chain is drawn, and weighs, as its open channel. Never a model's part."""

    def build(self):
        self._chain_body(closed=True)


class SlotPort:
    """`DragChain.slot(cable, end)` (W2 spec §6): where a cable leaves a chain's bracket on its slot, a place for
    reading and for placing a clip (`Clip(at=)`); no waypoint. `cable` a `Cable` or its name; the kernel reads it in a
    node's frame (`aicad.cables.kernel.clip_bodies.slot_way`)."""

    _aicad_slot_port = True

    def __init__(self, chain, cable, end: str, source=None):
        self.chain, self.cable, self.end, self.source = chain, cable, end, source

    def resolved(self):
        """The `Cable` it names: itself, or the cable of that name riding the chain (`bad-part` when none does)."""
        from aicad.cables.ok import chain_cables

        riding = chain_cables(self.chain)
        if not isinstance(self.cable, str):
            if not any(c is self.cable for c in riding):
                raise PartError(f"{self.cable.path} does not ride {self.chain.path}: a chain's slot is a cable's that "
                                f"rides it (via=[..., chain, ...])", source=self.source)
            return self.cable
        found = [c for c in riding if c.name == self.cable.strip()]
        if not found:
            names = ", ".join(c.name for c in riding) or "none yet"
            raise PartError(f"no cable named {self.cable} rides {self.chain.path} (its cables: {names})",
                            source=self.source)
        if len(found) > 1:
            raise PartError(f"{len(found)} cables named {self.cable.strip()} ride {self.chain.path} "
                            f"({', '.join(c.path for c in found)}): give the one you mean a name of its own, or pass the "
                            f"Cable itself (slot(cable, end) takes either) where it is declared before the clip",
                            source=self.source)
        return found[0]

    def __str__(self) -> str:
        name = self.cable if isinstance(self.cable, str) else self.cable.name
        return f"{self.chain.path}.slot({name}, {self.end})"
