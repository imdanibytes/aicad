"""The `Grow` feature (grown bodies spec §5, plan T3) and its `grown_ok` (§6, T5): the main bearing cap's brief grown
into a cast body, its roles, what composes after it, and the frame read back from the drawn region."""
import dataclasses
import math

import pytest

from aicad import Datum, Extrude, Fillet, Holes, Length, Part, Sketch, deg, kN, mm, xyz
from aicad.kits.grown import Grow
from aicad.errors import AicadError
from aicad.kits.grown.kernel import form
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume
from aicad.kernel.feature_apply import local_frame
from aicad.kits.grown.kernel.apply import grown
from aicad.kits.grown.kernel.check import read
from aicad.kernel.measure import run_checks
from aicad.profile import Profile


class Cap(Part):
    """The main bearing cap's brief: two bolt bosses, a half ring round the journal, the bearing load down. Flat in
    section (a casting's default is flanged, grown bodies spec §5d: `tests/grow/test_flange.py` grows it so): these
    tests read the flat body's members, faces and volume."""

    process = "cast"
    material = "grey_iron"
    pull_direction = (1, 0, 0)
    width: Length = 20 * mm
    form = "soft"
    margin = 3
    section = "flat"

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.g = Grow(
            self.plane, thickness=self.width,
            space=Sketch.rect(96 * mm, 40 * mm).at(0 * mm, -20 * mm),
            keep=[Grow.boss((40 * mm, -20 * mm), Sketch.rect(14 * mm, 40 * mm)),
                  Grow.boss((-40 * mm, -20 * mm), Sketch.rect(14 * mm, 40 * mm)),
                  Grow.ring((0 * mm, 0 * mm), inner=27 * mm, wall=5 * mm, span=(210 * deg, 330 * deg))],
            avoid=[Sketch.circle(27 * mm)],
            loads=[Grow.bearing((0 * mm, 0 * mm), 27 * mm, 20.3 * kN, toward=(0, -1))],
            supports=[Grow.fixed((40 * mm, -2 * mm)), Grow.fixed((-40 * mm, -2 * mm)),
                      Grow.guided((47 * mm, -20 * mm), "v"), Grow.guided((-47 * mm, -20 * mm), "v")],
            form=self.form, margin=self.margin, section=self.section)


class Bolted(Cap):
    """The cap with its two bolt holes through the bosses and a 3mm relief cut in its far face after."""

    def build(self):
        super().build()
        self.bolts = Holes(10 * mm, depth=self.width, at=[(40 * mm, -20 * mm), (-40 * mm, -20 * mm)]).through(
            self.g.start)
        self.relief = Extrude(Sketch.rect(6 * mm, 10 * mm).on(self.g.end, offset=xyz(y=40 * mm, z=-30 * mm)), 3 * mm, cut=True)


class Finished(Cap):
    """The cap's far edges on its first boss rounded, and that boss's faces machined."""

    def build(self):
        super().build()
        self.round = Fillet(1 * mm, edges_between=(self.g.end, self.g.keep[0]))
        self.machined(self.g.keep[0])


class Demanding(Cap):
    # 40 before the plane-stress read, a frame reading only: the section cannot bend at 40 in its space. From about
    # 3.85 the evened fit is refused and soft's own drawing stands, with a Kt of 1.48 where the columns meet the arch
    # (a carry-over), so 3.6 here.
    margin = 3.6


class Extreme(Cap):
    margin = 10


def _grown(built):
    f = built.part.g
    return grown(f, lambda ref: local_frame(built.local_body, built.datums, ref, f, built.roles), Profile())


@pytest.fixture(scope="module")
def cap():
    return evaluate(Cap())


def test_the_cap_grows_into_one_solid_inside_its_space(cap):
    v = volume(cap.local_body.shape)
    envelope = 96 * 40 * 20
    assert 0.3 * envelope < v < envelope
    assert evaluate(Cap()).local_body is not None
    assert math.isclose(volume(evaluate(Cap()).local_body.shape), v, rel_tol=1e-9)


@pytest.mark.parametrize("form", ["boxy", "smooth"])
def test_every_form_builds_one_valid_solid(form, cap):
    """The boxy and smooth caps each have a short flat the 1deg draft closes before the far face (a triangle side)."""
    from aicad.kernel.faces import is_valid

    built = evaluate(type(f"Cap_{form}", (Cap,), {"form": form})())
    assert is_valid(built.local_body.shape)
    assert 0.5 < volume(built.local_body.shape) / volume(cap.local_body.shape) < 1.5


def test_the_roles_resolve(cap):
    names = cap.part.g.role_names()
    assert {"start", "end", "side", "keep[0]", "keep[1]", "keep[2]"} <= set(names)
    for role in (cap.part.g.start, cap.part.g.end, cap.part.g.side, cap.part.g.keep[0], cap.part.g.keep[2]):
        assert cap.faces(role), role


def test_holes_through_start_and_a_cut_after_it_compose(cap):
    bolted = evaluate(Bolted())
    removed = volume(cap.local_body.shape) - volume(bolted.local_body.shape)
    holes = 2 * math.pi * 5 ** 2 * 20
    assert holes < removed < holes + 10 * 6 * 3 + 1


class Machined(Cap):
    """The cap with its first boss's faces machined (square: no draft), nothing rounded."""

    def build(self):
        super().build()
        self.machined(self.g.keep[0])


def test_a_fillet_and_machining_on_a_keep_compose(cap):
    """The machined boss is drawn square (a little more than the drafted cap's); the fillet then takes off its edge."""
    finished, machined = evaluate(Finished()), evaluate(Machined())
    assert volume(cap.local_body.shape) < volume(machined.local_body.shape)
    assert volume(finished.local_body.shape) < volume(machined.local_body.shape)
    assert finished.faces(finished.part.g.keep[0])


def test_inspect_how_shows_the_members(cap):
    from aicad.kits.grown.kernel.apply import grown_how

    how = grown_how(_grown(cap), 7.2)
    assert how["form"] == "soft" and how["members"]
    assert how["volume"] < how["envelope_volume"]


def test_grown_ok_is_added_and_passes(cap):
    results = [r for r in run_checks(cap, Profile()) if r.name.startswith("grown_ok")]
    assert len(results) == 1
    r = results[0]
    assert r.status == "pass", r.message
    assert "least margin" in r.message and "against the envelope's" in r.message


def test_grown_ok_fails_naming_the_member_when_the_body_reads_thinner(cap, monkeypatch):
    """Every member read at a tenth of its drawn width: the check fails, naming the member and the width it needs."""
    from aicad.kits.grown.kernel import check

    whole = check.width_of
    monkeypatch.setattr(check, "width_of", lambda *args: whole(*args) / 10)
    r = next(r for r in run_checks(cap, Profile()) if r.name.startswith("grown_ok"))
    assert r.status == "fail"
    assert "member " in r.message and "under 3" in r.message and "it needs" in r.message


def test_a_higher_margin_grows_a_heavier_body(cap):
    """The layout sizes the members to the brief's margin, so asking more of it grows more: the members at
    3.6 against 3, and the whole body at 10 (at 3.6 the outline's own evening moves its volume by more than they do)."""
    def members(built):
        return sum(m.width * math.dist(m.a, m.b) for m in _grown(built).layout.members)

    demanding, extreme = evaluate(Demanding()), evaluate(Extreme())
    assert members(cap) < members(demanding) < members(extreme)
    assert volume(cap.local_body.shape) < volume(extreme.local_body.shape)
    r = next(r for r in run_checks(demanding, Profile()) if r.name.startswith("grown_ok"))
    assert r.status == "pass", r.message


@pytest.mark.parametrize("thinned", [-1, 1])
def test_the_first_of_two_mirrored_members_is_named_whichever_reads_thinner(cap, thinned):
    """The cap's sides mirror each other, but its outline is drawn to `FIT`: which side comes out thinner within it is
    chance, and the member named must not be."""
    from shapely import box, unary_union

    g = _grown(cap)
    drawn = form.region_polygon(g.region, 0.05)
    side = box(*((-1e3, -1e3, 0, 1e3) if thinned < 0 else (0, -1e3, 1e3, 1e3)))
    section = unary_union([drawn.difference(side), drawn.buffer(-form.FIT / 2).intersection(side)])
    reading = read(g.layout, g.region, g.brief, g.rules, sections=[section])
    least = min(reading.members, key=lambda m: m.margins[0])
    assert (least.a[0] + least.b[0]) * thinned > 0   # the thinned side does read the least
    twins = [m.index for m in reading.members if m.margins[0] == pytest.approx(reading.least[0], rel=1e-3)]
    assert len(twins) > 1 and reading.worst[0] == min(twins)


def test_a_section_reads_the_same_however_its_curves_are_knotted():
    """OCCT cuts the same curve (a pocket's drafted side) into more or fewer knots on another machine: the widths read
    off a section must not move with them."""
    import numpy as np
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
    from OCP.collections import Array1_gp_Pnt
    from OCP.GeomAPI import GeomAPI_PointsToBSpline
    from OCP.gp import gp_Pnt

    from aicad.kernel.frames import Frame
    from aicad.kits.grown.kernel.check import _face_polygon, chord

    def widths(knots):
        wavy = Array1_gp_Pnt(1, 41)
        for k in range(41):
            wavy.SetValue(k + 1, gp_Pnt(1.25 * k, 7 + 1.5 * math.sin(k / 4), 0))
        curve = GeomAPI_PointsToBSpline(wavy).Curve()
        for u in np.linspace(curve.FirstParameter(), curve.LastParameter(), knots + 2)[1:-1]:
            curve.InsertKnot(float(u), curve.Degree(), 1e-9, False)   # the same curve in more pieces
        a, b = curve.StartPoint(), curve.EndPoint()
        c, d = gp_Pnt(b.X(), 0, 0), gp_Pnt(a.X(), 0, 0)
        wire = BRepBuilderAPI_MakeWire()
        for edge in (BRepBuilderAPI_MakeEdge(curve), BRepBuilderAPI_MakeEdge(b, c), BRepBuilderAPI_MakeEdge(c, d),
                     BRepBuilderAPI_MakeEdge(d, a)):
            wire.Add(edge.Edge())
        plane = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
        section = _face_polygon(BRepBuilderAPI_MakeFace(wire.Wire()).Face(), plane)
        return [chord(section, (0.0, 1.0), (50.0, 1.0), s, 20.0) for s in np.linspace(0.1, 0.9, 33)]

    plain = widths(0)
    assert min(plain) > 5
    for knots in (19, 60):
        assert widths(knots) == pytest.approx(plain, abs=2e-4)


def test_a_thinned_copy_fails_its_margin(cap):
    """Every member drawn at a quarter of its width (the form's sizes with it): the frame read back from the thinner
    region carries the same forces on less section, under the brief's margin."""
    g = _grown(cap)
    whole = read(g.layout, g.region, g.brief, g.rules)
    assert min(whole.least) >= g.brief.margin
    k = 0.25
    rules = dataclasses.replace(g.rules, min_member=g.rules.min_member * k, min_gap=g.rules.min_gap * k,
                                inside_r=g.rules.inside_r * k, outside_r=g.rules.outside_r * k)
    thin = dataclasses.replace(g.layout, members=tuple(dataclasses.replace(m, width=m.width * k)
                                                       for m in g.layout.members))
    # drawn as the thinned layout says, not evened (evening would grow it back toward the brief's margin)
    reading = read(thin, form.draw(thin, g.brief, rules, "soft", even=False), g.brief, rules)
    assert min(reading.least) < g.brief.margin
    worst = reading.worst[0]
    assert reading.members[worst].width < whole.members[worst].width


@pytest.mark.parametrize("kwargs, code", [
    (dict(thickness=-1 * mm), "bad-feature-args"),
    (dict(margin=0.5), "bad-feature-args"),
    (dict(objective="speed"), "bad-feature-args"),
    (dict(supports=[]), "bad-feature-args"),
])
def test_bad_arguments_are_refused(kwargs, code):
    base = dict(thickness=10 * mm, space=Sketch.rect(40 * mm, 20 * mm), loads=[Grow.force((0 * mm, 0 * mm),
                (0 * kN, -1 * kN))], supports=[Grow.fixed((-15 * mm, 0 * mm)), Grow.fixed((15 * mm, 0 * mm))])
    base.update(kwargs)

    class Bad(Part):
        process = "cast"
        material = "grey_iron"

        def build(self):
            self.g = Grow(Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z"), **base)

    with pytest.raises(AicadError) as err:
        evaluate(Bad())
    assert err.value.code == code


def test_a_process_with_no_rules_for_a_grown_body_is_refused():
    class Turned(Cap):
        process = "turn"
        material = "steel"

    with pytest.raises(AicadError) as err:
        evaluate(Turned())
    assert err.value.code == "grow-process"


class Clamped(Cap):
    """The cap held by one-sided contacts: each bolt head pushing up, each register side pushing in, the joint face
    pushing down at each boss's edges (`Grow.contact`)."""

    def build(self):
        super().build()
        self.g.supports = (*(Grow.contact((s * 40 * mm, -40 * mm), "+v") for s in (1, -1)),
                           *(Grow.contact((s * 47 * mm, -20 * mm), "-u" if s > 0 else "+u") for s in (1, -1)),
                           *(Grow.contact((s * x * mm, 0 * mm), "-v") for s in (1, -1) for x in (33, 47)))


def test_contacts_become_signed_reactions_the_layout_uses_one_way():
    """A contact is the layout's signed support ("v+", "u-" ...): every reaction pushes the way its contact names."""
    from aicad.kits.grown.kernel.apply import brief_of

    built = evaluate(Clamped())
    f = built.part.g
    brief, _ = brief_of(f, lambda ref: local_frame(built.local_body, built.datums, ref, f, built.roles))
    assert [fx for _, fx in brief.supports] == ["v+", "v+", "u-", "u+", "v-", "v-", "v-", "v-"]
    g = _grown(built)
    for (_, fixes), per_case in zip(brief.supports, g.layout.reactions, strict=True):
        r = per_case[0]
        axis = 0 if fixes[0] == "u" else 1
        assert r[axis] * (1 if fixes[1] == "+" else -1) >= -1e-6 * 20.3e3, (fixes, r)
    result = next(r for r in run_checks(built, Profile()) if r.name.startswith("grown_ok"))
    assert result.status == "pass", result.message


def test_a_contact_pushes_along_u_or_v():
    with pytest.raises(AicadError) as err:
        class Skew(Cap):
            def build(self):
                super().build()
                self.g.supports = (Grow.contact((40 * mm, -40 * mm), (1, 1)),
                                   Grow.contact((-40 * mm, -40 * mm), "+v"))

        evaluate(Skew())
    assert err.value.code == "bad-feature-args" and "Grow.contact push" in str(err.value)


def test_a_machined_keep_is_drawn_square_and_the_rest_drafted(cap):
    """A keep the part machines (`Finished`: `machined(self.g.keep[0])`) is cut square after casting: its flat faces
    stand along the pull, while an unmachined keep's lean the [cast] draft in."""
    from OCP.BRepTools import BRepTools

    from aicad.kernel.surfaces import normal

    def leans(built, role):
        """How far each of the role's faces leans off the pull (x), read at its middle: a straight side's face is
        ruled (BRepFill), not a plane, so read its normal."""
        out = []
        for f in built.faces(role):
            u0, u1, v0, v1 = BRepTools.UVBounds_s(f.face)
            out.append(abs(normal(f.face, (u0 + u1) / 2, (v0 + v1) / 2)[1][0]))
        return out

    finished = evaluate(Finished())
    square = leans(finished, finished.part.g.keep[0])
    assert square and max(square) < 1e-9
    drafted = leans(cap, cap.part.g.keep[0])
    assert drafted and min(drafted) == pytest.approx(math.sin(math.radians(1.0)), rel=1e-6)
    assert min(leans(finished, finished.part.g.keep[1])) == pytest.approx(math.sin(math.radians(1.0)), rel=1e-6)


class Columns(Part):
    """The engine's main cap's brief: two bolt columns kept, the bore avoided, held by contacts; the columns machined.
    The body's underside runs on along the space's edge past each column's seat."""

    process = "cast"
    material = "grey_iron"
    pull_direction = (1, 0, 0)
    section = None   # the process's: flanged (grown bodies spec §5d)

    def build(self):
        self.plane = Datum.frame(at=(-10 * mm, 0 * mm, 0 * mm), normal="+x")
        self.g = Grow(
            # 50 deep as the engine's cap (at 40 deep and 20 thick the section bends to a solved margin of 2.1, and
            # at 40 deep its evened underside still reads an edge Kt of 1.33)
            self.plane, thickness=20 * mm, space=Sketch.rect(96 * mm, 50 * mm).at(0 * mm, -25 * mm),
            keep=[Grow.boss((s * 38.25 * mm, -25 * mm), Sketch.rect(19.5 * mm, 50 * mm)) for s in (1, -1)],
            avoid=[Sketch.circle(26 * mm)],
            loads=[Grow.bearing((0 * mm, 0 * mm), 27 * mm, 33.9 * kN, toward="-v")],
            supports=[*(Grow.contact((s * 38 * mm, -50 * mm), "+v") for s in (1, -1)),
                      *(Grow.contact((s * 48 * mm, -25 * mm), "-u" if s > 0 else "+u") for s in (1, -1)),
                      *(Grow.contact((s * x * mm, 0 * mm), "-v") for s in (1, -1) for x in (28.5, 48))],
            form="soft", margin=3, section=self.section)
        self.machined(self.g.keep[0], self.g.keep[1])


def test_a_side_running_on_past_a_machined_keep_is_split_and_stepped():
    """Each column's seat (z -50) is one line with the underside running on inward: split at the column's corner
    (`split_at_keeps`), the seat drawn square (with the underside running on in line with it, `_run_on`) and the rest
    drafted."""
    from OCP.BRepTools import BRepTools

    from aicad.kits.grown.kernel.draft_outline import split_at_keeps
    from aicad.kernel.faces import is_valid
    from aicad.kernel.surfaces import normal

    built = evaluate(Columns())
    assert is_valid(built.local_body.shape)
    g = _grown(built)
    split = split_at_keeps(g.region, g.brief)
    assert len(split.outer[0].segments) > len(g.region.outer[0].segments)
    for i in (0, 1):
        faces = built.faces(built.part.g.keep[i])
        seats = []
        for f in faces:
            u0, u1, v0, v1 = BRepTools.UVBounds_s(f.face)
            p, n = normal(f.face, (u0 + u1) / 2, (v0 + v1) / 2)
            assert abs(n[0]) < 1e-9, (p, n)
            seats += [p] if n[2] < -0.999 else []
        assert seats and all(abs(p[2] + 50) < 1e-6 for p in seats)
    result = next(r for r in run_checks(built, Profile()) if r.name.startswith("grown_ok"))
    assert result.status == "pass", result.message


def test_the_store_keeps_the_whole_layout_and_its_key_covers_the_plain_types(cap):
    """What the solve store gives back is what a fresh solve gives (the reactions too), and `VERSION` reads the plain
    types' source, so a change to them is a new key."""
    from pathlib import Path

    from aicad.core import grow_types
    from aicad.kits.grown import grown_types
    from aicad.kits.grown.kernel import apply

    g = _grown(cap)
    lay, region, flanged, why = apply._loaded(apply._dumped(g.layout, g.region))
    assert g.layout.reactions and lay == g.layout and region == g.region and flanged is None and why is None
    assert {Path(grow_types.__file__), Path(grown_types.__file__)} <= set(apply._SOURCES)
    # and the drawn solid's key reads every kernel module it is made by, not `ops` alone (#170)
    assert {"ops.py", "op_guards.py", "nondestructive.py", "faces.py", "sketch.py"} <= {
        p.name for p in apply._SOLID_SOURCES}


class Stood(Part):
    """Grown on a plate's top face, then the plate cut away: the face the Grow's plane named is gone."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.base = Extrude(Sketch.rect(120 * mm, 60 * mm), 5 * mm)
        self.g = Grow(self.base.end, thickness=8 * mm, space=Sketch.rect(80 * mm, 30 * mm),
                      loads=[Grow.force((0 * mm, 10 * mm), (0 * kN, -1 * kN))],
                      supports=[Grow.fixed((-35 * mm, -10 * mm)), Grow.fixed((35 * mm, -10 * mm))])
        self.away = Extrude(Sketch.rect(130 * mm, 70 * mm).on(self.base.start), 5 * mm, cut=True)


def test_grown_ok_reads_the_plane_the_build_read():
    """The check reads the plane's frame (and its ports') as the build recorded them, not off the finished body,
    where a later cut has taken the plane's face away."""
    built = evaluate(Stood())
    assert built.drilled[(built.part.g, None)].origin == pytest.approx((0.0, 0.0, 5.0))
    r = next(r for r in run_checks(built, Profile()) if r.name.startswith("grown_ok"))
    assert r.status == "pass", r.message


class Drilled(Cap):
    """The cap with a 10mm hole drilled through the middle of its most loaded member on the +u side (the strut from
    the ring to the first boss, (27.71, -16) to (33, -20), 16.6kN in compression; its mirror image on the -u side
    carries the same), after the Grow."""

    def build(self):
        super().build()
        self.hole = Holes(10 * mm, depth=self.width, at=[(30.356 * mm, -18.0 * mm)]).through(self.g.end)


def test_grown_ok_reads_the_built_body_so_a_hole_after_the_grow_fails_it(cap):
    """The check sections the body as built, every feature after the Grow included: a hole through the most loaded
    member's middle fails it, naming that member."""
    from aicad.kits.grown.kernel.check import body_sections

    built = evaluate(Drilled())
    g = _grown(built)
    whole = read(g.layout, g.region, g.brief, g.rules, sections=body_sections(cap.local_body.shape, g.plane, 20.0))
    worst = max((k for k, m in enumerate(g.layout.members) if m.a[0] > 0), key=lambda k: abs(g.layout.members[k].force))
    m = g.layout.members[worst]
    assert m.a == pytest.approx((27.71, -16.0), abs=0.01) and m.b == pytest.approx((33.0, -20.0), abs=0.01)
    assert min(whole.least) >= 3
    r = next(r for r in run_checks(built, Profile()) if r.name.startswith("grown_ok"))
    assert r.status == "fail", r.message
    assert f"member {worst} " in r.message and "(27.7, -16.0) to (33.0, -20.0)" in r.message


def test_a_members_section_is_its_own_not_its_neighbours(cap):
    """Each chord is clipped to the piece of the drawn region holding the member's line: the cap's members read their
    own drawn strip (no more than it, and no less than it narrowed by the draft's taper), not the keeps and the
    members beside them."""
    from aicad.kits.grown.kernel.form import region_polygon, taper_allowance
    from aicad.kits.grown.kernel.check import BAND, body_sections, width_of

    g = _grown(cap)
    extra = taper_allowance(g.brief, g.rules)
    drawn = region_polygon(g.region, 0.05)
    reading = read(g.layout, g.region, g.brief, g.rules, sections=body_sections(cap.local_body.shape, g.plane, 20.0))
    for m, r in zip(g.layout.members, reading.members):
        own = width_of([drawn], m.a, m.b, BAND * m.width + extra / 2, drawn)
        assert own - extra - 0.05 <= r.width <= own + 1e-6, (m, r, own)


def _two_struts(gap):
    """Two parallel 10mm members 100mm long, `gap` apart, each pulled at the margin 3 (a 10 x 10 section at 250MPa)."""
    from aicad.core.grow_types import GrowRules
    from aicad.kits.grown.grown_types import Brief2D, GrownMember, Layout

    f = 10 * 10 * 250 / 3
    y = 10 + gap
    lay = Layout(tuple(GrownMember(a=(0.0, v), b=(100.0, v), force=f, forces=(f,), width=10.0) for v in (0.0, y)),
                 0.0, 0.0, 0.0)
    brief = Brief2D(space=(((-5.0, -30.0), (105.0, -30.0), (105.0, y + 30), (-5.0, y + 30)),), keep=(), avoid=(),
                    cases=((((100.0, 0.0), (f, 0.0)), ((100.0, y), (f, 0.0))),),
                    supports=(((0.0, 0.0), "uv"), ((0.0, y), "uv")), thickness=10.0)
    rules = GrowRules(min_member=4.0, min_gap=4.0, inside_r=0.0, outside_r=0.0, tension=250.0, compression=250.0,
                      modulus=200_000.0)
    return lay, brief, rules, y


def test_a_thinned_member_beside_a_neighbour_fails_naming_it():
    """Two parallel members 5mm apart, the first cut to half its width after the Grow: it reads 5mm wide (its
    neighbour across the gap is not its section, though it lies within 1.5x its width) and fails at a margin of 1.5,
    named; its neighbour reads its own 10mm at 3."""
    from shapely.geometry import box

    lay, brief, rules, y = _two_struts(5.0)
    drawn = box(0, -5, 100, 5).union(box(0, y - 5, 100, y + 5))
    thinned = box(0, -5, 100, 0).union(box(0, y - 5, 100, y + 5))
    whole = read(lay, None, brief, rules, sections=[drawn])
    assert [r.width for r in whole.members] == pytest.approx([10.0, 10.0])
    assert whole.least[0] == pytest.approx(3.0)
    reading = read(lay, None, brief, rules, sections=[thinned])
    assert [r.width for r in reading.members] == pytest.approx([5.0, 10.0])
    assert reading.worst[0] == 0 and reading.least[0] == pytest.approx(1.5)
    assert reading.least[0] < brief.margin


class Notched(Cap):
    """The cap with a 4mm square notch cut through it after the Grow where the most loaded strut on the +u side meets
    the ring ((29, -16) to (33, -12)): outside the strut's middle, which the frame reads."""

    def build(self):
        super().build()
        self.notch_at = Datum.frame(at=(20 * mm, 31 * mm, -14 * mm), normal="+x")
        self.notch = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.notch_at), self.width, cut=True)


def test_a_cut_after_the_grow_fails_the_plane_read():
    """The plane-stress read sections the body as built: the notch at the strut's joint, which the frame's members'
    middles pass by, fails its solved stress."""
    built = evaluate(Notched())
    r = next(r for r in run_checks(built, Profile()) if r.name.startswith("grown_ok"))
    assert r.status == "fail", r.message
    assert "the solved stress is at a margin of" in r.message and "member " not in r.message


def test_a_flanged_struts_buckling_is_euler_on_its_true_section():
    """A slender strut 600mm long, 20 wide and 20 thick, flanged (two 4mm rims at the full thickness, a 4mm web
    between them): its margin in compression is Euler's on the true section's least second moment (the I on its side,
    out of the plane: 2 b t^3 / 12 + (w - 2b) t_w^3 / 12), not a solid strip's of the mean width."""
    from shapely.geometry import box

    from aicad.core.grow_types import GrowRules
    from aicad.kits.grown.grown_types import Brief2D, Flanged, GrownMember, Layout
    from aicad.kits.grown.kernel.check import section_depths

    L, W, T, b, tw, f = 600.0, 20.0, 20.0, 4.0, 4.0, -1000.0
    lay = Layout((GrownMember(a=(0.0, 0.0), b=(L, 0.0), force=f, forces=(f,), width=W),), 0.0, 0.0, 0.0)
    brief = Brief2D(space=(((-5.0, -30.0), (L + 5, -30.0), (L + 5, 30.0), (-5.0, 30.0)),), keep=(), avoid=(),
                    cases=((((L, 0.0), (f, 0.0)),),), supports=(((0.0, 0.0), "uv"), ((L, 0.0), "v")), thickness=T)
    rules = GrowRules(min_member=4.0, min_gap=4.0, inside_r=0.0, outside_r=0.0, tension=250.0, compression=250.0,
                      modulus=200_000.0)
    depths, weights = section_depths(brief, Flanged(web=tw, rim=b))
    rims, web = box(0, -W / 2, L, -W / 2 + b).union(box(0, W / 2 - b, L, W / 2)), box(0, -W / 2, L, W / 2)
    sections = [web if d == 0.5 else rims for d in depths]
    reading = read(lay, None, brief, rules, sections=sections, weights=weights, depths=depths)
    area = 2 * b * T + (W - 2 * b) * tw
    inertia = 2 * b * T ** 3 / 12 + (W - 2 * b) * tw ** 3 / 12
    r = reading.members[0]
    assert r.width * T == pytest.approx(area)
    assert r.buckles == (True,)
    assert r.margins[0] == pytest.approx(math.pi ** 2 * 200_000 * inertia / L ** 2 / abs(f), rel=1e-6)
    solid = min(T * r.width ** 3, r.width * T ** 3) / 12
    assert solid < 0.4 * inertia  # a strip of the mean width (10.4 x 20) would buckle it in the plane, far too soon


def test_a_member_whose_middle_lies_in_a_keep_is_a_tie_not_judged():
    """A bar through a kept block: its middle member lies in the keep (a rigid body), so it is not judged however its
    strip reads; the members outside it are."""
    from shapely.geometry import box

    from aicad.core.grow_types import GrowRules
    from aicad.kits.grown.grown_types import Brief2D, GrownMember, Layout

    members = tuple(GrownMember(a=a, b=b, force=1000.0, forces=(1000.0,), width=4.0)
                    for a, b in (((0.0, 0.0), (40.0, 0.0)), ((40.0, 0.0), (60.0, 0.0)), ((60.0, 0.0), (100.0, 0.0))))
    keep = ((35.0, -10.0), (65.0, -10.0), (65.0, 10.0), (35.0, 10.0))
    brief = Brief2D(space=(((-5.0, -20.0), (105.0, -20.0), (105.0, 20.0), (-5.0, 20.0)),), keep=(keep,), avoid=(),
                    cases=((((100.0, 0.0), (1000.0, 0.0)),),), supports=(((0.0, 0.0), "uv"),), thickness=10.0)
    rules = GrowRules(min_member=4.0, min_gap=4.0, inside_r=0.0, outside_r=0.0)
    section = box(0, -2, 100, 2).union(box(35, -10, 65, 10))
    reading = read(Layout(members, 0.0, 0.0, 0.0), None, brief, rules, sections=[section])
    assert [r.kept for r in reading.members] == [False, True, False]
    assert reading.members[1].margins == (math.inf,)
    assert reading.members[0].margins[0] == pytest.approx(100 * 4 * 10 / 1000, rel=1e-3)


def test_the_far_face_holds_the_sized_widths_under_the_taper(cap):
    """The cast cap's 1deg draft narrows each member by 2 t tan(1deg) by its far face: the form draws them that much
    wider, so at the far face every member (but a tie inside a keep) still has its sized width and the process's least
    member."""
    from aicad.kits.grown.kernel.form import taper_allowance
    from aicad.kits.grown.kernel.check import BAND, body_sections, width_of

    g = _grown(cap)
    assert g.rules.taper_deg == 1.0
    extra = taper_allowance(g.brief, g.rules)
    assert extra == pytest.approx(2 * 20 * math.tan(math.radians(1)))
    far = body_sections(cap.local_body.shape, g.plane.moved_along(19.95), 1e-4, levels=1)
    reading = read(g.layout, g.region, g.brief, g.rules, sections=far)
    for m, r in zip(g.layout.members, reading.members):
        if r.kept:
            continue
        w = width_of(far, m.a, m.b, BAND * m.width + extra / 2)
        assert w >= max(m.width, g.rules.min_member) - 0.02, (m, w)


def test_the_volume_counts_the_taper(cap):
    """`volumes` counts the draft (Simpson's rule over the near, middle and far sections): within 0.2% of the
    solid's."""
    from aicad.kits.grown.kernel.apply import volumes

    body, envelope = volumes(_grown(cap))
    assert body == pytest.approx(volume(cap.local_body.shape), rel=2e-3)
    assert envelope == pytest.approx(96 * 40 * 20 - math.pi * 27 ** 2 / 2 * 20, rel=1e-3)


def test_an_unread_case_after_a_read_one_keeps_each_under_its_own_index():
    """A strut on a one-way contact: case 1 pushes it onto the contact (read), case 2 pulls it off (unread). Each
    case's least margin and worst member stay under its own index, so the check reports each as its own."""
    from shapely.geometry import LineString

    from aicad.core.grow_types import GrowRules
    from aicad.kits.grown.grown_types import Brief2D, GrownMember, Layout

    rules = GrowRules(min_member=1.0, min_gap=1.0, inside_r=0.0, outside_r=0.0, tension=250.0, compression=250.0,
                      modulus=200_000.0)
    m = GrownMember(a=(0.0, 0.0), b=(100.0, 0.0), force=-1000.0, forces=(-1000.0, 1000.0), width=10.0)
    brief = Brief2D(space=(((-200.0, -200.0), (200.0, -200.0), (200.0, 200.0), (-200.0, 200.0)),), keep=(), avoid=(),
                    cases=((((100.0, 0.0), (-1000.0, 0.0)),), (((100.0, 0.0), (1000.0, 0.0)),)),
                    supports=(((0.0, 0.0), "u+v"),), thickness=20.0)
    section = LineString([(0, 0), (100, 0)]).buffer(1.0, cap_style="flat")
    r = read(Layout((m,), 0.0, 0.0, 0.0), None, brief, rules, sections=[section])
    assert r.unread[0] is None and r.unread[1] is not None and "contact" in r.unread[1]
    assert r.worst == (0, None)
    assert r.least[0] > 0 and r.least[1] == 0.0
