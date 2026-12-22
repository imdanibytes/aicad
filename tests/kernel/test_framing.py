"""The framing kit (`aicad.kits.framing`) and its checks (`aicad.kits.framing.kernel.framing_measured`), the timber lints and the cut list:
`framing.member`'s refusals; a nail joint's facts (the members touch, its penetration, the nails fit the contact or
the member's faces when skewed, a nail run out of the far side, a member too thin to nail unbored, end grain); a
notch over a third of the depth warns; a trim cuts a member's end flush to another; a span's sag and bending; the
`timber-stock` and `timber-length` lints; `framing_rules.lay_out` and the patch geometry (`hull`, `inset`, `fits`)."""
import pytest

from aicad import Assembly, build, kPa, mm
from aicad.kits.framing import framing_rules as rules
from aicad.cards import timber
from aicad.kits.framing.kernel.framing_measured import area, hull, inset
from aicad.kits.framing.framing_rules import fits
from aicad.kits import framing

S = timber.metric(47, 100)
THIN = timber.metric(38, 89)


def at(*c):
    return tuple(v * mm for v in c)


def framing_checks(result):
    return [c for c in result.checks if c.name.startswith("framing")]


def one(result):
    (c,) = [c for c in framing_checks(result) if not c.name.startswith("framing span")] or [None]
    return c


class Pair(Assembly):
    """A joist on edge across a bearer on edge, skew-nailed."""
    size, skew, nails, gap = "3.75x90", True, 2, 0.0

    def build(self):
        self.bearer = framing.member(at(0, 0, 50), at(1200, 0, 50), spec=S, up=(0, 0, 1))
        self.joist = framing.member(at(600, -600, 150 + self.gap), at(600, 600, 150 + self.gap), spec=S,
                                    up=(0, 0, 1))
        self.j = framing.nail(self.joist, self.bearer, nails=self.nails, size=self.size, skew=self.skew)

    def checks(self):
        yield from framing.checks(self)


def pair(**kw):
    return build(type("P", (Pair,), kw)())


def test_a_skew_nailed_joist_on_its_bearer_passes():
    c = one(pair())
    assert c.passed and c.warns is None, c.message
    # each a line: started 30mm up a side face at 30deg, 35mm of it in the joist and 55mm in the bearer
    assert "35mm in joist, 55mm in bearer (8d 30.0mm)" in c.message, c.message


def test_members_apart_are_not_nailed():
    c = one(pair(gap=5.0))
    assert not c.passed and "5mm from bearer" in c.message


def test_too_many_skew_nails_fail():
    c = one(pair(nails=40))
    assert not c.passed and "two faces hold 2 over the 47mm joint" in c.message, c.message


def test_a_face_nail_short_of_8d_fails():
    c = one(pair(size="2.65x50", skew=False))
    assert not c.passed and "under 8d (21.2mm" in c.message, c.message


def test_big_nails_that_dont_fit_the_contact_fail():
    c = one(pair(size="6x150", skew=False))
    assert not c.passed and "holds 0 at Eurocode 5's spacings" in c.message and "predrill=True" in c.message


class Flat(Assembly):
    """A 38 x 89 board laid flat across a 47 x 100 on its side, face-nailed through the board."""
    size, nails, predrill = "6x150", 1, False

    def build(self):
        self.lower = framing.member(at(0, -300, 50), at(0, 300, 50), spec=S, up=(1, 0, 0))
        self.upper = framing.member(at(-300, 0, 92.5), at(300, 0, 92.5), spec=THIN, up=(0, 1, 0))
        self.n = framing.nail(self.upper, self.lower, nails=self.nails, size=self.size, predrill=self.predrill)

    def checks(self):
        yield from framing.checks(self)


def test_a_long_nail_through_a_thin_board_warns_through_and_split():
    r = build(Flat())
    c = one(r)
    assert c.passed and c.warns == "framing-nail-through", c.message
    assert "65mm out of lower's far side" in c.message and "under 42.0mm for a 6mm nail" in c.message
    assert [d.code for d in r.diagnostics if d.level == "warning"] == ["framing-nail-through"]


def test_pre_drilling_drops_the_split_warning_and_fits_more_nails():
    plain = one(build(type("F", (Flat,), {"size": "3.35x75", "nails": 10})()))
    assert not plain.passed and "don't fit" in plain.message, plain.message
    drilled = one(build(type("F", (Flat,), {"size": "3.35x75", "nails": 10, "predrill": True})()))
    assert drilled.passed and "(pre-drilled)" in drilled.message, drilled.message


class Notched(Assembly):
    """A rafter on edge notched over a plate on edge: `z` is the rafter's underside, the plate's top at 100."""
    z = 60.0

    def build(self):
        self.plate = framing.member(at(-300, 0, 50), at(300, 0, 50), spec=S, up=(0, 0, 1))
        self.raf = framing.member(at(0, -400, self.z + 50), at(0, 400, self.z + 50), spec=S, up=(0, 0, 1))
        self.bm = framing.notch(self.raf, onto=self.plate)

    def checks(self):
        yield from framing.checks(self)


@pytest.mark.parametrize("z, warns", [(60.0, True), (80.0, False)])
def test_a_notch_over_a_third_of_the_depth_warns(z, warns):
    r = build(type("N", (Notched,), {"z": z})())
    c = one(r)
    assert c.passed and (c.warns == "framing-notch") == warns, c.message
    assert f"notched {100 - z:.1f}mm into its 100mm depth" in c.message
    stock = next(d for d in r.diagnostics if d.code == "timber-stock" and d.path.endswith(".raf"))
    assert "notched" in stock.message and "cut 800mm" in stock.message


class Trimmed(Assembly):
    """A joist run into a bearer's middle, trimmed flush to its face and nailed through the bearer."""

    def build(self):
        self.bearer = framing.member(at(-300, 0, 50), at(300, 0, 50), spec=S, up=(0, 0, 1))
        self.joist = framing.member(at(0, -300, 50), at(0, 0, 50), spec=S, up=(0, 0, 1))
        self.t = framing.trim(self.joist, to=self.bearer)
        self.n = framing.nail(self.bearer, self.joist, size="3.75x90")

    def checks(self):
        yield from framing.checks(self)


def test_a_trim_cuts_the_end_flush_and_the_nail_reads_end_grain():
    r = build(Trimmed())
    checks = {c.name.split(":")[0]: c for c in framing_checks(r)}
    assert all(c.passed for c in checks.values()), [c.message for c in checks.values()]
    assert "end cut flush to bearer" in checks["framing t"].message
    assert "(end grain)" in checks["framing n"].message
    stock = next(d for d in r.diagnostics if d.code == "timber-stock" and d.path.endswith(".joist"))
    assert "cut 277mm" in stock.message and "its end square" in stock.message  # 300 - 23.5, rounded up


class Beam(Assembly):
    imposed = 1.5
    span_mm = 2000.0

    def build(self):
        L = self.span_mm
        self.b0 = framing.member(at(23.5, -300, 50), at(23.5, 300, 50), spec=S, up=(0, 0, 1))
        self.b1 = framing.member(at(L - 23.5, -300, 50), at(L - 23.5, 300, 50), spec=S, up=(0, 0, 1))
        self.beam = framing.member(at(0, 0, 150), at(L, 0, 150), spec=S, up=(0, 0, 1))
        self.n0 = framing.nail(self.beam, self.b0, skew=True, size="3.75x90")

    def checks(self):
        yield from framing.checks(self)
        yield framing.span_ok(self.beam, supports=[self.b0, self.b1], dead=0.3 * kPa, imposed=self.imposed * kPa,
                           spacing=600 * mm, on_plan=False)


def _span(**kw):
    r = build(type("B", (Beam,), kw)())
    return next(c for c in r.checks if c.name.startswith("framing span"))


def test_a_span_reads_its_bay_and_checks_bending_and_sag():
    c = _span(span_mm=1500.0)
    assert c.passed, c.message
    assert "span 1453mm" in c.message
    # by hand: (0.3 + 1.5) kPa x 600mm plus 47 x 100 x 370kg/m3 x g, 1.35G + 1.5Q; M = wL^2/8 over b h^2 / 6
    g = (0.3e-3 * 600 + 47 * 100 * 370e-9 * 9.81)
    w = 1.35 * g + 1.5 * 1.5e-3 * 600
    sigma = w * 1453 ** 2 / 8 / (47 * 100 ** 2 / 6)
    assert f"bending {sigma:.2f}MPa" in c.message, (sigma, c.message)
    loud = _span(imposed=40.0)
    assert not loud.passed and "is over 10.68MPa" in loud.message and "sags" in loud.message


def test_the_sag_limit_fails_on_its_own():
    c = _span()
    assert not c.passed and "over span/300" in c.message and "92%" in c.message, c.message


def test_timber_length_warns_past_the_longest_stock():
    class Long(Assembly):
        def build(self):
            self.a = framing.member(at(0, 0, 50), at(7500, 0, 50), spec=S, up=(0, 0, 1))
            self.b = framing.member(at(0, 0, 150), at(7190, 0, 150), spec=S, up=(0, 0, 1))

    r = build(Long())
    long = [d for d in r.diagnostics if d.code == "timber-length"]
    assert [d.path.rsplit(".", 1)[1] for d in long] == ["a"], [d.message for d in long]
    assert "7190mm once its ends are trimmed" in long[0].message


# --- the kit's refusals -------------------------------------------------------------------------------------------

def _refused(build_body, words):
    class Bad(Assembly):
        def build(self):
            build_body(self)

    errors = [d.message for d in build(Bad()).diagnostics if d.level == "error"]
    assert any(words in e for e in errors), errors


def _member(self, a=(0, 0, 0), b=(1000, 0, 0), up=(0, 0, 1)):
    return framing.member(at(*a), at(*b), spec=S, up=up)


def test_up_along_the_member_is_refused():
    _refused(lambda s: setattr(s, "a", _member(s, up=(1, 0, 0))), "runs along the member")


def test_a_member_of_no_length_is_refused():
    _refused(lambda s: setattr(s, "a", _member(s, b=(0, 0, 0))), "the same point")


def test_nail_refusals():
    def to_itself(s):
        s.a = _member(s)
        s.n = framing.nail(s.a, s.a)

    def unknown_size(s):
        s.a, s.b = _member(s), _member(s, (0, 0, 100), (1000, 0, 100))
        s.n = framing.nail(s.a, s.b, size="3x80")

    def no_nails(s):
        s.a, s.b = _member(s), _member(s, (0, 0, 100), (1000, 0, 100))
        s.n = framing.nail(s.a, s.b, nails=0)

    _refused(to_itself, "nailed to itself")
    _refused(unknown_size, "one of '2.65x50'")
    _refused(no_nails, "at least 1")


# --- the rules and the geometry -------------------------------------------------------------------------------------

def test_nail_names_and_mass():
    assert rules.nail("3.35 x 75mm") == (3.35, 75) and rules.nail("3x80") is None
    assert rules.nail_mass(3.75, 90) == pytest.approx(7.80, abs=0.01)
    assert rules.min_through(3.75, 310) == pytest.approx(26.25)  # 7d over (13d - 30) rho / 400
    assert rules.min_through(6.0, 350) == pytest.approx(42.0)


def test_lay_out_buys_the_shortest_length_that_holds_each_board():
    stock = [1800.0, 2400.0, 3000.0, 4800.0]
    laid = rules.lay_out([2000, 2000, 900, 700, 5000], stock)
    assert (None, [5000]) in laid
    boards = [b for b in laid if b[0] is not None]
    assert boards == [(4800.0, [2000, 2000, 700]), (1800.0, [900])]


def test_lay_out_caps_the_lengths_bought_at_longest():
    """`[timber] longest` (shed finding 4): no length over it is bought where the pieces allow; a piece no capped
    length holds is laid out on the lengths sold over it, and `over_longest` names those."""
    stock = [1800.0, 2400.0, 3000.0, 4800.0, 7200.0]
    pieces = [3000, 2900, 1200, 1100, 5000]
    assert max(b[0] for b in rules.lay_out(pieces, stock)) == 7200.0
    laid = rules.lay_out(pieces, stock, longest=4800.0)
    assert sorted(p for _, ps in laid for p in ps) == sorted(pieces)
    assert rules.over_longest(laid, 4800.0) == [(7200.0, [5000])]
    assert all(b[0] <= 4800.0 for b in laid if b[1] != [5000])
    assert rules.lay_out([500], stock, longest=1000.0) == [(1800.0, [500])]  # under the shortest sold: that one


def test_timber_longest_reads_from_the_profile(tmp_path):
    from aicad.errors import AicadError
    from aicad.profile import Profile, load_profile

    (tmp_path / "aicad.toml").write_text('[timber]\nlongest = "4.8m"\n')
    assert load_profile(tmp_path / "aicad.toml").settings("timber").longest == 4800 * mm
    assert Profile().settings("timber").longest is None
    for bad in ('longest = "0m"', 'longest = "4.8deg"', 'shortest = "1m"'):
        (tmp_path / "aicad.toml").write_text(f"[timber]\n{bad}\n")
        with pytest.raises(AicadError) as exc:
            load_profile(tmp_path / "aicad.toml")
        assert "timber." in str(exc.value.path), bad


def test_hull_inset_and_fits():
    square = hull([(0, 0), (100, 0), (100, 100), (0, 100), (50, 50), (20, 80)])
    assert len(square) == 4 and area(square) == pytest.approx(10000)
    inner = inset(square, lambda p, q: 10.0)
    assert area(inner) == pytest.approx(80 * 80)
    assert fits(inner, 20, 40) == 5 * 3  # x 10..90 every 20, y 10..90 every 40
    assert inset(square, lambda p, q: 60.0) == [] and fits([], 1, 1) == 0


# --- framing anchors and uplift -------------------------------------------------------------------------------------

class Tied(Assembly):
    """A joist on edge across two plates on edge (at y = -500 and 500), tied down with hurricane ties."""
    wind, both, anchor, route = 1.0, False, "H2.5A", False

    def build(self):
        self.p0 = framing.member(at(0, -500, 50), at(1200, -500, 50), spec=S, up=(0, 0, 1))
        self.p1 = framing.member(at(0, 500, 50), at(1200, 500, 50), spec=S, up=(0, 0, 1))
        self.raf = framing.member(at(600, -600, 150), at(600, 600, 150), spec=S, up=(0, 0, 1))
        self.t0 = framing.tie(self.raf, self.p0, anchor=self.anchor, face=(0, 1, 0), a_face=(1, 0, 0))
        if self.both:
            self.t1 = framing.tie(self.raf, self.p1, anchor=self.anchor, face=(0, -1, 0), a_face=(1, 0, 0))
        if self.route:
            self.post = framing.member(at(600, -500, 0), at(600, -500, -1000), spec=S, up=(1, 0, 0))
            self.pp = framing.tie(self.post, self.p0, anchor="SSP", face=(0, 1, 0))

    def checks(self):
        yield from framing.checks(self)
        yield framing.uplift_ok(self.raf, supports=[self.p0, self.p1], wind=self.wind * kPa, dead=0.3 * kPa,
                             spacing=600 * mm, path=[(self.p0, self.post)] if self.route else [])


def _lift(**kw):
    r = build(type("T", (Tied,), kw)())
    return r, next(c for c in r.checks if c.name.startswith("framing uplift"))


def test_a_tie_lies_flush_and_clear_and_is_a_bought_part():
    r, _ = _lift()
    c = next(c for c in r.checks if " tied to " in c.name)
    assert c.passed and "5 x N3.75x30 square twist nails into raf" in c.message, c.message
    assert not [d for d in r.diagnostics if d.level == "warning"], [d.message for d in r.diagnostics]
    anchor = r.built.children["t0_anchor"].part
    assert anchor.designation == "Simpson Strong-Tie H2.5A hurricane tie" and anchor.bought
    assert not r.built.children["t0_leg"].part.bought


def test_one_tie_carries_the_whole_members_lift():
    _, c = _lift()
    own = 47 * 100 * 0.37e-3 * 9.81e-3  # N/mm: C16 at 370kg/m3
    load = 1e-3 * 600 * 1200 - 0.6 * (0.3e-3 * 600 + own) * 1200
    assert c.passed and f"resist 2.30kN of {load / 1000:.2f}kN" in c.message, (load, c.message)


def test_two_ties_share_it_by_tributary_length():
    _, c = _lift(both=True)
    assert c.passed and c.message.count("1 x H2.5A resist 2.30kN of 0.29kN") == 2, c.message


def test_too_much_wind_fails():
    _, c = _lift(wind=5.0)
    assert not c.passed and "more or stronger anchors" in c.message


def test_the_lift_is_carried_down_its_path_and_a_missing_link_fails():
    _, c = _lift(route=True)
    assert c.passed and "p0 to post: 1 x SSP resist 1.78kN" in c.message, c.message

    class NoLink(Tied):
        route = True

        def checks(self):
            yield framing.uplift_ok(self.raf, supports=[self.p0, self.p1], wind=1.0 * kPa, dead=0.3 * kPa,
                                 spacing=600 * mm, path=[(self.p0, self.post), (self.post, self.p1)])

    c = next(c for c in build(NoLink()).checks if c.name.startswith("framing uplift"))
    assert not c.passed and "nothing ties post down to p1" in c.message, c.message


def test_a_member_with_no_tie_is_not_held_down():
    class Loose(Assembly):
        def build(self):
            self.p0 = framing.member(at(0, -500, 50), at(1200, -500, 50), spec=S, up=(0, 0, 1))
            self.raf = framing.member(at(600, -600, 150), at(600, 600, 150), spec=S, up=(0, 0, 1))
            self.n = framing.nail(self.raf, self.p0, skew=True, size="3.75x90")

        def checks(self):
            yield from framing.checks(self)
            yield framing.uplift_ok(self.raf, supports=[self.p0], wind=1 * kPa, dead=0.3 * kPa, spacing=600 * mm)

    c = next(c for c in build(Loose()).checks if c.name.startswith("framing uplift"))
    assert not c.passed and "nothing ties raf down to p0" in c.message


def test_tie_refusals():
    def wide_leg(s):  # the SP1's 89mm legs on a 47mm face
        s.a, s.b = _member(s, (0, 0, 0), (0, 0, 1000), up=(1, 0, 0)), _member(s, (-500, 0, 1023.5), (500, 0, 1023.5))
        s.t = framing.tie(s.a, s.b, anchor="SP1", face=(0, 1, 0), a_face=(1, 0, 0))

    def unknown(s):
        s.a, s.b = _member(s), _member(s, (500, -500, 100), (500, 500, 100))
        s.t = framing.tie(s.a, s.b, anchor="H10", face=(0, 1, 0))

    def along(s):
        s.a, s.b = _member(s), _member(s, (500, -500, 100), (500, 500, 100))
        s.t = framing.tie(s.a, s.b, face=(1, 0, 0))

    def parallel(s):
        s.a, s.b = _member(s), _member(s, (0, 0, 100), (1000, 0, 100))
        s.t = framing.tie(s.a, s.b, face=(0, 1, 0))

    _refused(wide_leg, "doesn't fit")
    _refused(unknown, "one of 'H2.5A'")
    _refused(along, "runs along a")
    _refused(parallel, "run side by side")


def test_anchor_rules():
    assert rules.tributary([100, 1300], 1500) == [700, 800]
    assert rules.tributary([500], 1200) == [1200]
    assert rules.uplift_load(1000, 500, "allowable") == pytest.approx(700)
    assert rules.uplift_load(1000, 500, "characteristic") == pytest.approx(1050)
    h = rules.ANCHORS["H2.5A"]
    assert rules.anchor_resists(h, "instantaneous", 2) == 2300
    eta = rules.AnchorSpec("X", "x", ((50, 30), (50, 30)), 1.0, ("", ""), 1300.0, "characteristic", h.source, 1.0)
    assert rules.anchor_resists(eta, "instantaneous", 2) == pytest.approx(1100)  # k_mod 1.1 / gamma_M 1.3
    assert rules.ANCHORS["SSP"].uplift == pytest.approx(400 * 4.448222, abs=1)
