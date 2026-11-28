"""The `Grow` feature (grown bodies spec §5, plan T3) and its `grown_ok` (§6, T5): the main bearing cap's brief grown
into a cast body, its roles, what composes after it, and the frame read back from the drawn region."""
import dataclasses
import math

import pytest

from aicad import Datum, Extrude, Fillet, Grow, Holes, Length, Part, Sketch, deg, kN, mm, xyz
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume
from aicad.kernel.feature_apply import local_frame
from aicad.kernel.grow import form
from aicad.kernel.grow.apply import grown
from aicad.kernel.grow.check import read
from aicad.kernel.measure import run_checks
from aicad.profile import Profile


class Cap(Part):
    """The main bearing cap's brief: two bolt bosses, a half ring round the journal, the bearing load down."""

    process = "cast"
    material = "grey_iron"
    pull_direction = (1, 0, 0)
    width: Length = 20 * mm
    form = "soft"
    margin = 3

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
            form=self.form, margin=self.margin)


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
    margin = 40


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
    from aicad.kernel.grow.apply import grown_how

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
    from aicad.kernel.grow import check

    whole = check.width_of
    monkeypatch.setattr(check, "width_of", lambda poly, a, b: whole(poly, a, b) / 10)
    r = next(r for r in run_checks(cap, Profile()) if r.name.startswith("grown_ok"))
    assert r.status == "fail"
    assert "member " in r.message and "under 3" in r.message and "it needs" in r.message


def test_a_higher_margin_grows_a_heavier_body(cap):
    """The layout sizes the members to the brief's margin, so asking more of it grows more."""
    demanding = evaluate(Demanding())
    assert volume(demanding.local_body.shape) > volume(cap.local_body.shape)
    r = next(r for r in run_checks(demanding, Profile()) if r.name.startswith("grown_ok"))
    assert r.status == "pass", r.message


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
    reading = read(thin, form.draw(thin, g.brief, rules, "soft"), g.brief, rules)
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
    from aicad.kernel.grow.apply import brief_of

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
    assert max(leans(finished, finished.part.g.keep[1])) == pytest.approx(math.sin(math.radians(1.0)), rel=1e-6)


class Columns(Part):
    """The engine's main cap's brief: two bolt columns kept, the bore avoided, held by contacts; the columns machined.
    The body's underside runs on along the space's edge past each column's seat."""

    process = "cast"
    material = "grey_iron"
    pull_direction = (1, 0, 0)

    def build(self):
        self.plane = Datum.frame(at=(-10 * mm, 0 * mm, 0 * mm), normal="+x")
        self.g = Grow(
            self.plane, thickness=20 * mm, space=Sketch.rect(96 * mm, 40 * mm).at(0 * mm, -20 * mm),
            keep=[Grow.boss((s * 38.25 * mm, -20 * mm), Sketch.rect(19.5 * mm, 40 * mm)) for s in (1, -1)],
            avoid=[Sketch.circle(26 * mm)],
            loads=[Grow.bearing((0 * mm, 0 * mm), 27 * mm, 33.9 * kN, toward="-v")],
            supports=[*(Grow.contact((s * 38 * mm, -40 * mm), "+v") for s in (1, -1)),
                      *(Grow.contact((s * 48 * mm, -20 * mm), "-u" if s > 0 else "+u") for s in (1, -1)),
                      *(Grow.contact((s * x * mm, 0 * mm), "-v") for s in (1, -1) for x in (28.5, 48))],
            form="soft", margin=3)
        self.machined(self.g.keep[0], self.g.keep[1])


def test_a_side_running_on_past_a_machined_keep_is_split_and_stepped():
    """Each column's seat (z -40) is one line with the underside running on inward: split at the column's corner
    (`split_at_keeps`), the seat drawn square and the rest drafted, a machined step between them at the far face."""
    from OCP.BRepTools import BRepTools

    from aicad.kernel.faces import is_valid
    from aicad.kernel.grow.apply import split_at_keeps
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
        assert seats and all(abs(p[2] + 40) < 1e-6 for p in seats)
    result = next(r for r in run_checks(built, Profile()) if r.name.startswith("grown_ok"))
    assert result.status == "pass", result.message
