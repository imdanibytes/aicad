"""`mech.fits_ok`'s measurer (hardware-fits spec §1): the checking assembly's round faces paired by coaxial touch
(the build-order graph's children, `kernel.connections`: one axis within `TOUCH`, radii within `TOUCH`, overlapping
along it by more than `TOUCH`), one convex (a shaft's) in one concave (a bore's), each side's class read:

- a declared fit (`Part.fit`) on the feature the face belongs to, a lower-case class on a shaft's face and an
  upper-case one on a bore's;
- a bore of a machined `hole.bore` (its ISO 286 class, H7; a printed part's has none);
- a bought ball bearing's inner ring (its bore) or outer ring (its outside): ISO 492's normal class;
- a bought lip seal's outside (ISO 6194-1's press-fit allowance: an interference in its bore, H8 asked) and its lip,
  whose journal must be declared and within the class the seal asks (DIN 3760: h11).

The pairs are those of two children, then of two children of each sub-assembly below that yields no `fits_ok` of
its own (one that does reads its own). A pair is read where the shaft has a class and the bore has one, or a bearing
is in it: a classed shaft in an unclassed bore is a finding, as is a bearing's ring on a diameter with no declared
fit (an outer ring in a machined bore with no class among them; a printed part's bore, which takes no class, is not).
A catalogue part's implicit class counts as declared: a dowel pin's m6 or h8 (`DowelPinSpec.fit`). Pure reading: the model's
nominal sizes are not used, only the classes at the shared nominal diameter.

A pair is read as made, at 20°C, and in use (#288): where its parts have a temperature (solved in this run, else a
declared `service_temp`), the bore's growth past the shaft (`_growth`) moves its limits, and it passes only where it is
the kind its pair asks for at both (`_judged`). A seal's journal is held to its class alone.

Relations (W1, relations spec §5.3, #40): a pair of rounds a relation of the two parts covers (one of its shared
rounds, `kernel.related`) is read by that relation's `fit`: `fit="bearing"` (the mech kit's finder: a journal in a
`BearingShell`'s bore) leaves it to the bearing (`mech.PlainBearing` judges its clearance); an ISO 286 class pair
(`relate(pin, bore, "press", fit="H7/p6")`) judges it in place of the parts' `Part.fit` marks, against the kind its
relation asks (`RELATION_ASKS`: a press a transition or interference fit, a turn or a slide a clearance one), and
where a mark disagrees with it the finding names both. Any other fit (a length) leaves the marks to judge."""
import itertools
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.gp import gp_Pnt, gp_Vec

from aicad.analysis.entity_keys import PartKey
from aicad.analysis.kernel.backbone_reader import facet, solved_reading
from aicad.analysis.kits import part_expansion
from aicad.checks import FAIL, PASS
from aicad.core.iso286 import T_REF, ToleranceError, grade_limits, limits, num, signed
from aicad.kernel.connections import PARALLEL, TOUCH, _leaves, graph
from aicad.kits.mech import fits as F
from aicad.kernel.related import ROUND_KINDS, ROUND_TOL, relations
from aicad.kits.mech.plain_bearing import BearingShell
from aicad.kernel.common import xyz_array as _vec
from aicad.core.part_fields import optional


RELATION_ASKS = {"press": ("transition", "interference"), "turns": ("clearance",), "slides": ("clearance",)}


@dataclass
class _Round:
    """One cylindrical face of a child (`kid`), world: a point `o` on its axis, unit `axis`, radius `r`, its span
    `lo`..`hi` along the axis from `o`, `convex` (a shaft's) or not (a bore's); `what` names it, `cls` its class
    (None: none), `needs` a declared fit's own kinds, `ring` "inner"/"outer" for a bearing's, `spec` that bearing's,
    `leaf` the Built it is of and `target` the fit's or the feature's identity (a pair's key), `declared` whether its
    class was declared (or is a catalogue part's own), `machined` whether its part is cut on a machine."""

    kid: str
    leaf: object
    o: np.ndarray
    axis: np.ndarray
    r: float
    lo: float
    hi: float
    convex: bool
    what: str
    cls: str | None
    needs: tuple | None
    ring: str | None
    spec: object
    target: object
    declared: bool = False
    machined: bool = False  # its part is cut on a machine (`process.machined`): a bore there takes a class
    grades: int | None = None  # a graded fit's grades (`Part.fit(grades=)`): made by selection


def _bearing_spec(part):
    from aicad.kits.mech.catalogue.data import BallBearingSpec

    spec = optional(part, "spec")
    return spec if isinstance(spec, BallBearingSpec) else None


def _pin_spec(part):
    """A catalogue part's own class on its round (a dowel pin's m6 or h8: `DowelPinSpec.fit`), None for none."""
    from aicad.parts.pin_data import DowelPinSpec

    spec = optional(part, "spec")
    return spec if isinstance(spec, DowelPinSpec) else None


def _seal_spec(part):
    """A lip seal's spec (`aicad.parts.LipSeal`, hardware spec §5), else None."""
    from aicad.parts.gearbox_data import LipSealSpec

    spec = optional(part, "spec")
    return spec if isinstance(spec, LipSealSpec) else None


def _key(target) -> object:
    """A round's target as a pair's key: a bearing ring's name, else the feature's identity."""
    return target if isinstance(target, str) else id(target)


def _bore_class(leaf, f, profile) -> str | None:
    """A machined `hole.bore`'s class (H7) when feature `f` is one, else None (a printed part's, one whose process adds a hole allowance, has none)."""
    from aicad.core.features import Holes
    from aicad.hole.spec import MACHINED_FITS
    from aicad.process import process_of, processes

    if not (isinstance(f, Holes) and f.spec is not None and getattr(f.spec, "purpose", None) == "bore"):
        return None
    made = processes().get(process_of(leaf.part, profile, strict=False).value)
    if made is not None and made.holes.allowance:  # a printed bore, sized by its allowance (`HoleSpec.resolve`)
        return None
    cls = MACHINED_FITS.get(f.spec.fit)
    return cls if cls is not None and ":" not in cls else None


def _machined(part, profile) -> bool:
    from aicad.process import machined

    try:
        return machined(part, profile)
    except Exception:  # noqa: BLE001 - a part whose process cannot be read is not known to be machined
        return False


def _is_shell(part) -> bool:
    return isinstance(part, BearingShell)


def _rounds(kid: str, leaf, profile) -> list[_Round]:
    """Every cylindrical face of `leaf` (world), classified; a `BearingShell`'s bore and back as `ring="shell"`
    (its pairs are `mech.PlainBearing`'s, #40)."""
    from aicad.core.part_joints import allow_covers
    from aicad.kernel.faces import FaceKey

    body = leaf.body
    if body is None:
        return []
    fits = leaf.part.declared_fits
    shell = _is_shell(leaf.part)
    spec = _bearing_spec(leaf.part)
    pin = _pin_spec(leaf.part)
    seal = _seal_spec(leaf.part) if spec is None else None
    owner = kid if leaf.part.__dict__.get("_owner") is None or kid.endswith(leaf.part.name or "") else \
        f"{kid}.{leaf.part.name}"
    out = []
    cut = _machined(leaf.part, profile)
    for key, tags in body.table.faces.items():
        face = key.face if isinstance(key, FaceKey) else key
        s = BRepAdaptor_Surface(face)
        if s.GetType() != GeomAbs_Cylinder:
            continue
        g = s.Cylinder()
        r = g.Radius()
        ax = g.Axis()
        o, d = _vec(ax.Location()), _vec(ax.Direction())
        u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
        p, n = gp_Pnt(), gp_Vec()
        BRepGProp_Face(face).Normal((u0 + u1) / 2, (v0 + v1) / 2, p, n)
        pt = _vec(p)
        radial = (pt - o) - ((pt - o) @ d) * d
        convex = float(radial @ _vec(n)) > 0
        lo, hi = sorted((v0, v1))
        ring = None
        if shell:  # a plain bearing's shell: its bore on the journal, its back in the housing
            out.append(_Round(kid, leaf, o, d, r, lo, hi, convex, f"{kid}'s {leaf.part.spec.name}", None, None,
                              "shell", leaf.part.spec, "shell"))
            continue
        if spec is not None:  # a bearing's ring: the whole face
            for name, size in (("inner", spec.bore.value), ("outer", spec.od.value)):
                if abs(2 * r - size) <= 2 * TOUCH and convex == (name == "outer"):
                    ring = name
        if pin is not None and convex and abs(2 * r - pin.d.value) <= 2 * TOUCH:  # its class is its spec's
            out.append(_Round(kid, leaf, o, d, r, lo, hi, convex, f"{kid}'s {pin.name} pin", pin.fit, F.PINNED, None,
                              pin, "pin", True, False))
            continue
        if seal is not None:  # a lip seal's outside (pressed in) and its lip (on its journal): the whole face
            for name, size, outside in (("seal_outer", seal.D.value, True), ("seal_lip", seal.d1.value, False)):
                if abs(2 * r - size) <= 2 * TOUCH and convex == outside:
                    ring = name
        if ring is not None:
            if seal is not None:
                what = f"{kid}'s {seal.name} {'outside' if ring == 'seal_outer' else 'lip'}"
            else:
                what = f"{kid}'s {spec.name} {'bore' if ring == 'inner' else 'outer ring'}"
            out.append(_Round(kid, leaf, o, d, r, lo, hi, convex, what, None, None, ring, spec or seal, ring))
            continue
        # a face two features share (a turned step k6 beside a run g6 of one diameter, fused): each feature's own
        # part of it, by the span of the tools it was made with
        by_feature: dict = {}
        for t in sorted(tags, key=lambda t: (str(getattr(t.feature, "path", "")), str(t.role))):
            by_feature.setdefault(id(t.feature), (t.feature, []))[1].append(t)
        for feature, ftags in by_feature.values():
            span = _tool_span(leaf, feature, o, d)
            flo, fhi = (lo, hi) if span is None else (max(lo, span[0]), min(hi, span[1]))
            if fhi - flo <= TOUCH:
                continue
            # the fit of this face's case: a tube's outside takes its shaft class, its inside its hole's
            got = next((f for f in fits if f.shaft == convex and any(allow_covers(f.target, t) for t in ftags)),
                       None)
            if got is not None:
                out.append(_Round(kid, leaf, o, d, r, flo, fhi, convex, f"{owner}.{_short(got.target)}", got.cls,
                                  got.needs, None, None, got.target, True, cut, got.grades))
                continue
            cls = _bore_class(leaf, feature, profile) if not convex else None
            out.append(_Round(kid, leaf, o, d, r, flo, fhi, convex, f"{owner}.{_short(feature)}", cls, None, None,
                              None, feature, False, cut))
    return out


def _tool_span(leaf, feature, o, d) -> tuple[float, float] | None:
    """The span along `d` from `o` (world) of the tools `feature` was made with (`Built.tools`), None when unknown."""
    boxes = [b for (f, _), bs in (leaf.tools or {}).items() if f is feature for b in bs]
    if not boxes:
        return None
    along = [float((np.array(leaf.to_world((x, y, z))) - o) @ d) for b in boxes
             for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]
    return min(along), max(along)


def _short(feature) -> str:
    name = getattr(feature, "_name", None) or getattr(feature, "name", None)
    if name:
        return str(name)
    path = getattr(feature, "path", None) or str(feature)
    return str(path).rsplit(".", 1)[-1]


def _overlap(a: _Round, b: _Round) -> tuple[float, float] | None:
    """`a`'s and `b`'s overlap along `a`'s axis from `a.o` (`(lo, hi)`), or None when they are not one round."""
    cos = float(a.axis @ b.axis)
    if abs(cos) < PARALLEL or abs(a.r - b.r) > TOUCH:
        return None
    v = b.o - a.o
    if np.linalg.norm(v - (v @ a.axis) * a.axis) > TOUCH:
        return None
    t = float(v @ a.axis)
    c0, c1 = sorted((t + b.lo * cos, t + b.hi * cos))
    lo, hi = max(a.lo, c0), min(a.hi, c1)
    return (lo, hi) if hi - lo > TOUCH else None


@dataclass
class _Read:
    """One pair's verdict: `ok`, its `text`, the world `point` it is about; `left` a pair this check leaves to
    another (a shell's, to its `mech.PlainBearing`)."""

    ok: bool
    text: str
    point: tuple
    kind: str | None = None
    left: bool = False


def _keyed(shaft: _Round, point) -> bool:
    """Whether `point` (world) on `shaft`'s axis lies along a keyseat of its part (`mech.keyseat`, along its z)."""
    seats = F.keyseats_of(shaft.leaf.part)
    if not seats:
        return False
    z = shaft.leaf.to_local(point)[2]
    return any(s.z0 - TOUCH <= z <= s.z1 + TOUCH for s in seats)


def _read(shaft: _Round, bore: _Round, point, profile) -> _Read | None:
    """The verdict of `shaft` in `bore`, None when there is nothing to read (neither side classed nor a bearing)."""
    d = round(2 * (shaft.r + bore.r) / 2, 3)
    if "shell" in (shaft.ring, bore.ring):  # a journal in its shells, a shell's back in its housing (#40)
        return _Read(True, f"{shaft.what} in {bore.what}", point, left=True)
    if bore.ring == "seal_lip":
        return _journal(shaft, bore, d, point)
    if shaft.ring == "seal_outer":  # a lip seal pressed into its bore (hardware spec §5)
        if bore.cls is None:
            return _Read(False, f"{shaft.what} (⌀{num(d, 3)}) is pressed into {bore.what}, which has no class: "
                                f"declare it, self.fit(self.<bore>, \"{shaft.spec.HOUSING}\") (DIN 3760)", point)
        upper, lower = shaft.spec.od_limits()
        shaft_dev = (upper, lower)
        shaft_text = f"{shaft.what} ⌀{num(d, 3)} (ISO 6194-1, {signed(upper)}/{signed(lower)})"
        wanted = ("interference",)
        why = f"a lip seal's outside is pressed into its bore (DIN 3760 asks {shaft.spec.HOUSING})"
    elif shaft.ring == "outer":  # a bearing's outer ring in its housing
        if bore.cls is None:  # a machined housing's bore takes a class; a printed or bought one's is its own
            if not bore.machined:
                return None
            return _Read(False, f"{shaft.what} (⌀{num(d, 3)}) sits in {bore.what}, with no fit declared on the bore: "
                                f"declare it, self.fit(self.<bore>, \"H7\") (a stationary outer ring, JTEKT's H7), "
                                f"or bore it with hole.bore", point)
        shaft_dev, shaft_text = F.bearing_od(d), f"{shaft.what} (ISO 492 normal, 0/{signed(F.bearing_od(d)[1])})"
        wanted, why = F.STATIONARY_OUTER, "a stationary outer ring asks a clearance or transition fit (JTEKT: H7)"
    elif shaft.cls is None:
        if bore.ring == "inner":
            return _Read(False, f"{bore.what} sits on {shaft.what} (⌀{num(d, 3)}) with no fit declared: declare its "
                                f"class in that part's build(), self.fit(self.<feature>, \"k6\") (the makers' "
                                f"{F.seat_class(d) or 'k6'} for normal loads)", point)
        if bore.declared:
            return _Read(False, f"{bore.what} ⌀{num(d, 3)} {bore.cls} sits on {shaft.what} with no fit declared: "
                                f"declare the shaft's class, self.fit(self.<feature>, \"k6\")", point)
        return None
    else:
        shaft_dev, shaft_text = limits(shaft.cls, d), f"{shaft.what} ⌀{num(d, 3)} {F.limits_text(shaft.cls, d)}"
        if bore.ring == "inner":
            wanted = shaft.needs or F.ROTATING_INNER
            best = F.seat_class(d)
            why = (f"a rotating inner ring asks {F.needs_text(wanted)}" +
                   (f" (JTEKT gives {best} at ⌀{num(d, 3)} for normal loads)" if best else ""))
        elif isinstance(shaft.target, str) and shaft.target == "pin":
            wanted, why = shaft.needs, f"a dowel pin locates: it asks {F.needs_text(shaft.needs)}"
        elif shaft.needs:
            wanted, why = shaft.needs, f"its fit() asks {F.needs_text(shaft.needs)}"
        elif _keyed(shaft, point):
            wanted, why = F.KEYED, "a hub on a keyed seat asks a transition fit"
        else:
            wanted, why = F.DEFAULT, "a part that slides on asks a clearance fit"
    if bore.ring == "inner":
        hole_dev = F.bearing_bore(d)
        hole_text = f"{bore.what} (ISO 492 normal, 0/{signed(hole_dev[1])})"
    elif bore.cls is None:
        return _Read(False, f"{shaft_text} sits in {bore.what}, which has no class: declare it, self.fit(self.<bore>, "
                            f"\"H7\"), or bore it with hole.bore", point)
    else:
        hole_dev = limits(bore.cls, d)
        hole_text = f"{bore.what} {F.limits_text(bore.cls, d)}"
    got, graded = _graded(shaft, bore, d, hole_dev, shaft_dev)
    ok, judged = _judged(shaft, bore, d, got, wanted, profile)
    return _Read(ok, f"{shaft_text} in {hole_text}{graded}: {judged}; {why}", point, got.kind)


def _judged(shaft: _Round, bore: _Round, d: float, got, wanted: tuple, profile) -> tuple:
    """`(ok, words)`: the pair's limits `got` held to the kinds `wanted` as made (at `T_REF`) and in use, where its
    parts have a temperature (`_growth`): a fit is the kind its pair asks for at both, and at both ends of the band
    in use."""
    def said(pair) -> str:
        return pair.text() + ("" if pair.kind in wanted else f", not {F.needs_text(wanted)}")

    grown, unread = _growth(shaft, bore, d, profile)
    if unread is not None:
        return got.kind in wanted, f"{said(got)}; read at {T_REF:g}°C only: {unread}"
    ends = [(g, got.grown(g.bore)) for g in grown]
    off = [(g, pair) for g, pair in ends if pair.kind not in wanted]
    words = said(got)
    if ends:  # the end that is not the kind asked, else the one that moves the most
        g, pair = max(off or ends, key=lambda e: abs(e[0].bore))
        words += f"; {g.at}, the bore {signed(g.bore)}mm on the shaft: {said(pair)}"
    return got.kind in wanted and not off, words


@dataclass(frozen=True)
class _Growth:
    """How far a pair's bore grows past its shaft in use, `bore` mm on the diameter (negative: the shaft grows past
    it), and `at`, the temperatures in words."""

    bore: float
    at: str


def _growth(shaft: _Round, bore: _Round, d: float, profile) -> tuple:
    """`(ends, None)`: the least and the most the bore of nominal `d` grows past its shaft (`_Growth`s, none where the
    pair stays as made), or `(), why` where a part's material has no expansion. Each side grows by d·α·(T − T_ref),
    free (its material's α, `part_expansion`), T its `mean_temperature`: solved in this run, else its declared
    `service_temp`; a pair of two parts nobody gave one stays as made. The two are at the low ends of their bands
    together, or at the high ends (they touch); each material's α is anywhere in its band, one α where both read the
    same figure. To the micrometre, as ISO 286's own limits."""
    temps, stated = [], False
    for part in (shaft.leaf.part, bore.leaf.part):
        value, origin = facet(part, "mean_temperature", None, profile)
        solved = solved_reading(PartKey(part.path), "mean_temperature")
        lo, hi = (value, value) if solved is None else solved.band
        temps.append((value, lo, hi))
        stated = stated or origin != "project"
    if not stated:
        return (), None
    read = [part_expansion(x.leaf.part, profile) for x in (shaft, bore)]
    if any(figure is None for _, figure, _, _ in read):
        return (), "; ".join(dict.fromkeys(why for _, figure, why, _ in read if figure is None))
    on, around = (figure for _, figure, _, _ in read)
    pairs = list(zip(on, on)) if on == around else list(itertools.product(on, around))
    ends = {}
    for t_shaft, t_bore in zip(*temps):
        for a_shaft, a_bore in pairs:
            grows = round(d * (a_bore * (t_bore - T_REF) - a_shaft * (t_shaft - T_REF)), 3)
            at = f"at {num(t_bore, 1)}°C" if num(t_bore, 1) == num(t_shaft, 1) else \
                f"with the bore at {num(t_bore, 1)}°C and the shaft at {num(t_shaft, 1)}°C"
            ends.setdefault(grows, _Growth(grows, at))
    return tuple(ends[g] for g in sorted({min(ends), max(ends)}) if g != 0), None


def _graded(shaft: _Round, bore: _Round, d: float, hole_dev, shaft_dev):
    """The pair's limits (`fits.pair`), and its text's graded clause: a shaft and a bore graded the same number of
    ways pair grade for grade (the worst pair's clearance and interference); otherwise each side's whole band (a
    graded side against an ungraded one, or graded differently)."""
    n = shaft.grades
    if n is None or bore.grades != n or bore.ring is not None:
        clause = ""
        if shaft.grades or bore.grades:
            clause = (f", graded {shaft.grades or 'not'} and {bore.grades or 'not'} ways: each side's whole band "
                      f"(grade for grade needs both graded alike)")
        return F.pair(hole_dev, shaft_dev), clause
    holes = grade_limits(bore.cls, d, n)
    shafts = grade_limits(shaft.cls, d, n)
    pairs = [F.pair(h, s) for h, s in zip(holes, shafts)]
    got = F.Pair(max(p.max_clearance for p in pairs), max(p.max_interference for p in pairs))
    return got, f", {n} grades paired grade for grade"


def _own_fits_ok(kid) -> bool:
    """Whether sub-assembly `kid`'s own checks() yield a `mech.fits_ok` (read again, not run), which then reads the
    pairs among its children itself."""
    from aicad.checks import _CHECKING, Declaration
    from aicad.kits.mech.fits import FitsOk

    token = _CHECKING.set(kid.part)
    try:
        made = kid.part.checks()
        return any(isinstance(d, FitsOk) for d in
                   (() if made is None else [made] if isinstance(made, Declaration) else made))
    except (Exception, SystemExit):  # noqa: BLE001 - the build reports a failing checks() at its own part
        return False
    finally:
        _CHECKING.reset(token)


def _journal(shaft: _Round, bore: _Round, d: float, point) -> _Read:
    """A shaft's journal under a lip seal (hardware spec §5): declared, and within the class the seal asks (h11)."""
    asked = bore.spec.JOURNAL
    if shaft.cls is None:
        return _Read(False, f"{bore.what} runs on {shaft.what} (⌀{num(d, 3)}) with no fit declared: declare the "
                            f"journal's class, self.fit(self.<feature>, \"{asked}\") (DIN 3760)", point)
    upper, lower = limits(shaft.cls, d)
    hi, lo = limits(asked, d)
    ok = upper <= hi + 1e-9 and lower >= lo - 1e-9
    verdict = f"within {asked}" if ok else f"not within {asked} ({signed(hi)}/{signed(lo)}), which DIN 3760 asks"
    return _Read(ok, f"{shaft.what} ⌀{num(d, 3)} {F.limits_text(shaft.cls, d)} under {bore.what}: {verdict}; its "
                     f"finish (Ra 0.2-0.8µm) and hardness (45-60 HRC) are the drawing's, not checked", point)


def _fitted(node) -> dict:
    """The relations of `node`'s tree with a `fit` between rounds (`ROUND_KINDS`), by their two parts' ids."""
    out: dict = {}
    for r in relations(node):
        if r.kind in ROUND_KINDS and r.relation.fit is not None:
            out.setdefault(frozenset((id(r.a), id(r.b))), []).append(r)
    return out


def _covering(fitted: dict, shaft: _Round, bore: _Round):
    """The relation of `fitted` between the shaft's and the bore's parts that covers their round (one of its shared
    rounds on their axis, of their radius), else None."""
    for r in fitted.get(frozenset((id(shaft.leaf.part), id(bore.leaf.part))), ()):
        if not r.rounds:
            return r
        for c in r.rounds:
            axis, o = np.asarray(c.axis), np.asarray(c.point)
            v = shaft.o - o
            on_axis = np.linalg.norm(v - (v @ axis) * axis) <= ROUND_TOL
            if abs(float(axis @ shaft.axis)) >= PARALLEL and on_axis and \
                    min(abs(c.ra - shaft.r), abs(c.rb - shaft.r)) <= ROUND_TOL:
                return r
    return None


def _stated(rel, shaft: _Round, bore: _Round, point, profile) -> _Read | None:
    """`shaft` in `bore` judged by `rel`'s stated class pair (`"H7/p6"`) against the kind its relation asks; a
    `Part.fit` mark on either that is not the relation's class fails, naming both. None for a fit that is no class
    pair (a length), or a bearing's ring or a seal on either side: the marks judge it."""
    fit = rel.relation.fit
    if not (isinstance(fit, str) and fit.count("/") == 1) or shaft.ring or bore.ring:
        return None
    hole_cls, shaft_cls = (c.strip() for c in fit.split("/"))
    d = round(2 * (shaft.r + bore.r) / 2, 3)
    said = f"the {rel.kind} relation's fit {fit}"
    clashes = [f"{x.what} is marked {x.cls}" for x, cls in ((shaft, shaft_cls), (bore, hole_cls))
               if x.declared and x.cls is not None and x.cls != cls]
    if clashes:
        return _Read(False, f"{shaft.what} in {bore.what}: {said} disagrees with its part's mark: "
                            f"{' and '.join(clashes)}; state the fit once: drop the mark (self.fit) or the relation's "
                            f"fit=, or make them one class", point)
    got = F.pair(limits(hole_cls, d), limits(shaft_cls, d))
    ok, judged = _judged(shaft, bore, d, got, RELATION_ASKS.get(rel.kind, F.KINDS), profile)
    return _Read(ok, f"{shaft.what} ⌀{num(d, 3)} {F.limits_text(shaft_cls, d)} in {bore.what} "
                     f"{F.limits_text(hole_cls, d)}: {judged}; {said}", point, got.kind)


def _pairs(node, profile, seen=None, cache=None, prefix="", own=None, fitted=None, left=None) -> list[_Read]:
    """Each pair of rounds of two of `node`'s children (their descendants' rounds among them), then, the same way,
    of the children of each sub-assembly below it that yields no `fits_ok` of its own (one that does reads them, and
    its path goes in `own`). A pair a relation with a fit covers is read by it (`_covering`, `_stated`): a bearing's
    is left to it, named in `left`."""
    seen = {} if seen is None else seen
    cache = {} if cache is None else cache
    fitted = _fitted(node) if fitted is None else fitted
    g = graph(node)

    def rounds_of(name, kid):
        if (id(kid), name) not in cache:
            cache[(id(kid), name)] = [r for leaf in _leaves(kid) for r in _rounds(name, leaf, profile)]
        return cache[(id(kid), name)]

    rounds = {name: rounds_of(prefix + name, kid) for name, kid in g.kids.items()}
    names = sorted(n for n in rounds if rounds[n])
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if g.boxes[a].IsOut(g.boxes[b]):
                continue
            for x in rounds[a]:
                for y in rounds[b]:
                    if x.convex == y.convex:
                        continue
                    span = _overlap(x, y)
                    if span is None:
                        continue
                    shaft, bore = (x, y) if x.convex else (y, x)
                    point = tuple(float(c) for c in x.o + (span[0] + span[1]) / 2 * x.axis)
                    key = (id(shaft.leaf), _key(shaft.target), id(bore.leaf), _key(bore.target))
                    if key in seen:
                        continue
                    rel = _covering(fitted, shaft, bore)
                    if rel is not None and rel.relation.fit == "bearing":  # the bearing's to judge (#40)
                        seen[key] = None
                        if left is not None:
                            left.append(f"{shaft.what} in {bore.what}")
                        continue
                    try:
                        got = _stated(rel, shaft, bore, point, profile) if rel is not None else None
                        got = got if got is not None else _read(shaft, bore, point, profile)
                    except ToleranceError as err:
                        got = _Read(False, f"{shaft.what} in {bore.what}: {err.message}", point)
                    seen[key] = got
    for name, kid in g.kids.items():
        if len([c for c in kid.children.values() if c.part.kind != "tool"]) > 1:
            if _own_fits_ok(kid):
                if own is not None:
                    own.append(prefix + name)
            else:
                _pairs(kid, profile, seen, cache, f"{prefix}{name}.", own, fitted, left)
    return [r for r in seen.values() if r is not None]


def run_fits_ok(node, decl, call):
    """`mech.fits_ok`'s measurer (`aicad.checks.Measured`)."""
    from aicad.kernel.measure import _result

    own: list = []
    found: list = []  # the pairs a bearing relation covers (the mech kit's finder, #40)
    reads = _pairs(node, call.profile, own=own, left=found)
    left = found + [r.text for r in reads if r.left]  # and a shell's own rounds, read as its (#40)
    reads = [r for r in reads if not r.left]
    aside = (f"; {len(left)} pair{'s' if len(left) != 1 else ''} in plain bearing shells left to mech.PlainBearing "
             f"(its oil clearance and crush): {', '.join(left)}" if left else "")
    if not reads and (own or left):
        owns = (f"; {', '.join(own)} read{'s' if len(own) == 1 else ''} its own (fits_ok)") if own else ""
        return _result(node, decl, PASS, f"{decl.label}: no fit pairs two of its children{owns}{aside}",
                       "0 of 0 fits as asked", "0 of 0")
    if not reads:
        return _result(node, decl, FAIL, f"{decl.label}: no declared fit and no bearing's ring touches a round of "
                                         f"another child: declare the fits, self.fit(self.<feature>, \"k6\")")
    bad = [r for r in reads if not r.ok]
    kinds = {}
    for r in reads:
        if r.kind is not None:
            kinds[r.kind] = kinds.get(r.kind, 0) + 1
    tally = ", ".join(f"{n} {k}" for k, n in sorted(kinds.items()))
    measured = f"{len(reads) - len(bad)} of {len(reads)} fits as asked"
    if bad:
        return _result(node, decl, FAIL, f"{decl.label}: {len(bad)} of {len(reads)} fits are not the kind their "
                                         f"pair asks for: " + "; ".join(r.text for r in bad) + aside,
                       measured, f"{len(reads)} of {len(reads)}", location=bad[0].point)
    return _result(node, decl, PASS, f"{decl.label}: {len(reads)} fits read ({tally}), each the kind its pair asks "
                                     f"for: " + "; ".join(r.text for r in reads) + aside, measured,
                   f"{len(reads)} of {len(reads)}")
