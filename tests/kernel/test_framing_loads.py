"""The framing kit's loads read from the model (plan rev 2 item 6, C), each against a hand calculation: a nail's
lateral capacity by Johansen's equations and its withdrawal (EN 1995-1-1 8.2, 8.3), k_ef and n_ef, k_v at a notch
(6.5.2); a beam's reactions, moments, shear, sag and a rafter's thrust by superposition; `framing.span(point=)`,
`framing.reaction` and the notch shear at a support; `framing.nails_hold` on a face-nailed joint, into end grain and
under a thrust; `framing.sheet` and `framing.racking` (9.2.4.2 method A) on a sheathed and a bare wall; uplift's path
counting a nailed link's withdrawal; and the refusals."""
import math

import pytest

from aicad import Assembly, build, kN, kPa, mm
from aicad import framing_rules as rules
from aicad.cards import timber
from aicad.kernel import framing as kf
from aicad.kits import framing

S = timber.metric(47, 100)
THIN = timber.metric(38, 89)


def at(*c):
    return tuple(v * mm for v in c)


def named(result, start):
    return [c for c in result.checks if c.name.startswith(start)]


# --- the rules, by hand ----------------------------------------------------------------------------------------------

def test_johansen_a_face_nail_through_a_47mm_member():
    # 3.35 x 75 through 47mm C16 (rho_k 310) into 28mm of another: f_h = 0.082 x 310 x 3.35^-0.3 = 17.687MPa,
    # M_y = 0.3 x 600 x 3.35^2.6 = 4172.4Nmm; beta = 1, t2/t1 = 0.596. Mode (e): 1.05 f_h t2 d / 3 x
    # (sqrt(4 + 12 M_y / (f_h d t2^2)) - 1) = 1.05 x 17.687 x 28 x 3.35 / 3 x (sqrt(4 + 1.0767) - 1) = 727.8N,
    # the least; the rope effect F_ax/4 = 16.1/4 = 4.0N (under 15% of it): 731.9N
    fh, my = rules.embedment(3.35, 310), rules.yield_moment(3.35)
    assert fh == pytest.approx(17.687, abs=1e-3) and my == pytest.approx(4172.4, abs=0.1)
    e = 1.05 * fh * 28 * 3.35 / 3 * (math.sqrt(4 + 12 * my / (fh * 3.35 * 28 ** 2)) - 1)
    fax = rules.withdrawal(3.35, 28, 47, 310)
    got, mode = rules.johansen(fh, fh, 47, 28, 3.35, my, fax)
    assert mode == "e" and got == pytest.approx(e + fax / 4) and got == pytest.approx(731.9, abs=0.1)


def test_johansen_the_rope_effect_is_capped_at_15_percent():
    fh, my = rules.embedment(3.0, 350), rules.yield_moment(3.0)
    bare, mode = rules.johansen(fh, fh, 30, 40, 3.0, my, 0.0)
    roped, _ = rules.johansen(fh, fh, 30, 40, 3.0, my, 1e6)
    assert roped == pytest.approx(min(bare * 1.15, rules.johansen(fh, fh, 30, 40, 3.0, my, 1e6)[0]))
    assert roped <= 1.15 * bare + 1e-9 and roped > bare


def test_withdrawal_by_hand():
    # f_ax,k = 20e-6 x 310^2 = 1.922MPa; at 28mm (8.36d) times 28/(4 x 3.35) - 2 = 0.0896: 1.922 x 0.0896 x 3.35 x 28
    assert rules.withdrawal(3.35, 28, 47, 310) == pytest.approx(1.922 * (28 / 13.4 - 2) * 3.35 * 28, rel=1e-3)
    # 12d in: the pointside 1.922 x 3.75 x 60 = 432.4N; the head 1.922 x 3.75 x 30 + 70e-6 x 310^2 x 7.5^2 = 594.8N
    assert rules.withdrawal(3.75, 60, 30, 310) == pytest.approx(20e-6 * 310 ** 2 * 3.75 * 60)
    assert rules.withdrawal(3.75, 20, 30, 310) == 0.0  # under 8d
    assert rules.withdrawal(3.75, 60, 30, 310, end_grain=True) == 0.0


def test_k_ef_and_n_ef():
    assert rules.k_ef(10, False) == pytest.approx(0.85) and rules.k_ef(14, False) == 1.0
    assert rules.k_ef(12, False) == pytest.approx(0.925)  # halfway from 10d to 14d
    assert rules.k_ef(5, True) == pytest.approx(0.5 + 0.2 / 3)
    assert rules.n_ef([3], 0.85) == pytest.approx(3 ** 0.85) and rules.n_ef([1, 1, 1], 0.85) == 3


def test_k_v_by_hand():
    # h 100, h_ef 68.3, x 41: 5 / (10 x (sqrt(0.683 x 0.317) + 0.8 x 0.41 x sqrt(1/0.683 - 0.683^2))) = 0.6306
    assert rules.k_v(100, 68.3, 41) == pytest.approx(0.6306, abs=1e-4)
    assert rules.k_v(100, 100, 41) == 1.0 and rules.k_v(100, 99, 0) == 1.0  # capped at 1


def test_k_mod_and_the_racking_panel():
    assert rules.k_mod("medium") == 0.8 and rules.k_mod("instantaneous", 3) == 0.9
    assert rules.k_mod("short", 2, "osb") == 0.7 and rules.k_mod("short", 3, "osb") is None
    # a panel 600 wide, 1900 high: b0 950, c = 600/950; 500N nails at 150mm: 500 x 600 x 0.6316 / 150
    assert rules.racking_panel(500, 600, 1900, 150) == pytest.approx(500 * 600 * (600 / 950) / 150)
    assert rules.racking_panel(500, 1200, 1900, 150) == pytest.approx(4000)


# --- a beam by superposition ----------------------------------------------------------------------------------------

def test_a_beam_with_a_point_load_by_hand():
    bs, w, p, ei = [0.0, 1000.0], 1.0, [(1000.0, 500.0)], 1e10
    r = kf.reactions(bs, 1000.0, w, p)
    assert r[0.0] == pytest.approx(1000) and r[1000.0] == pytest.approx(1000)
    m, where = kf.bending(bs, 1000.0, w, p)
    assert m == pytest.approx(1000 ** 2 / 8 + 1000 * 1000 / 4) and where == 1000
    assert kf.shear(bs, 1000.0, w, p) == pytest.approx(1000)
    (sag, span), = kf.sags(bs, w, p, ei)
    assert sag == pytest.approx(5 * 1000 ** 4 / (384 * ei) + 1000 * 1000 ** 3 / (48 * ei)) and span == 1000


def test_an_overhang_by_hand():
    # bearings at 200 and 1000 of a 1000 member, 1 N/mm: the right reaction (800^2 - 200^2)/2/800 = 375, the left 625
    r = kf.reactions([200.0, 1000.0], 1000.0, 1.0, [])
    assert r[200.0] == pytest.approx(625) and r[1000.0] == pytest.approx(375)
    assert kf.bending([200.0, 1000.0], 1000.0, 1.0, []) == (pytest.approx(80000), 800)  # the bay's, over 200^2/2
    assert kf.bending([200.0, 1000.0], 1000.0, 0.0, [(100.0, 0.0)]) == (pytest.approx(20000), "overhang")
    assert kf.shear([200.0, 1000.0], 1000.0, 1.0, []) == pytest.approx(425)  # just right of 200: 625 - 200


def test_a_rafter_pairs_thrust_by_hand():
    # a 1000mm rafter at 30deg on bearings at its ends, 1 N/mm vertical: H = (1 x cos30 x 1000^2 / 2) / (1000 sin30)
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    assert kf.thrust(0.0, 1000.0, 1000.0, 1.0, [], c, s) == pytest.approx(500 * c / s)
    assert kf.thrust(0.0, 1000.0, 1000.0, 0.0, [(100.0, 500.0)], c, s) == pytest.approx(100 * 500 * c / (1000 * s))


# --- framing.span(point=), framing.reaction and the notch at a support ---------------------------------------------

class Header(Assembly):
    """A 47 x 100 beam on edge over two plates 900 apart, a post standing on its middle."""
    point = "post"

    def build(self):
        self.b0 = framing.member(at(23.5, -300, 50), at(23.5, 300, 50), spec=S, up=(0, 0, 1))
        self.b1 = framing.member(at(923.5, -300, 50), at(923.5, 300, 50), spec=S, up=(0, 0, 1))
        self.beam = framing.member(at(0, 0, 150), at(947, 0, 150), spec=S, up=(0, 0, 1))
        self.post = framing.member(at(473.5, 0, 200), at(473.5, 0, 700), spec=S, up=(1, 0, 0))
        self.n0 = framing.nail(self.beam, self.b0, skew=True, size="3.75x90")

    def checks(self):
        yield from framing.checks(self)
        at_ = self.post if self.point == "post" else 473.5 * mm
        yield framing.span(self.beam, supports=[self.b0, self.b1], dead=0 * kPa, imposed=0 * kPa, spacing=47 * mm,
                           point=[(0.2 * kN, 1.0 * kN, at_)])


def test_a_point_load_on_a_span_by_hand():
    for point in ("post", "length"):
        c = named(build(type("H", (Header,), {"point": point})()), "framing span")[0]
        assert c.passed, c.message
        # span 900 (the plates' middles); P_d = 1.35 x 0.2 + 1.5 x 1.0 = 1.77kN at 473.5 along the beam from its
        # start (the post's middle), 450 into the bay from the left plate's middle at 23.5; its own weight 47 x 100 x 370e-9 x 9.81 = 0.01706 N/mm, 1.35 on it
        own = 47 * 100 * 370e-9 * 9.81
        m = 1.35 * own * 900 ** 2 / 8 + 1770 * 900 / 4
        assert "1.77kN at 474mm" in c.message and f"bending {m / (47 * 100 ** 2 / 6):.2f}MPa" in c.message, c.message
        v = 1.35 * own * 450 + 885
        assert f"shear {1.5 * v / (0.67 * 47 * 100):.2f}MPa" in c.message, c.message
        ei = 8000 * 47 * 100 ** 3 / 12
        sag = 5 * own * 900 ** 4 / (384 * ei) + 1200 * 900 ** 3 / (48 * ei)
        assert f"sag {sag:.1f}mm" in c.message


class Chain(Header):
    """The header's post carries a second beam's reaction: a beam from the post's top to a stand."""

    def build(self):
        super().build()
        self.stand = framing.member(at(1473.5, -300, 650), at(1473.5, 300, 650), spec=S, up=(0, 0, 1))
        self.upper = framing.member(at(450, 0, 750), at(1500, 0, 750), spec=S, up=(0, 0, 1))

    def checks(self):
        upper = framing.span(self.upper, supports=[self.post, self.stand], dead=0 * kPa, imposed=0.6 * kPa,
                             spacing=1000 * mm)
        yield upper
        yield framing.span(self.beam, supports=[self.b0, self.b1], dead=0 * kPa, imposed=0 * kPa, spacing=47 * mm,
                           point=[(framing.reaction(upper, at=self.post), self.post)])


def test_a_reaction_is_a_point_load_read_from_another_span():
    r = build(Chain())
    upper, lower = named(r, "framing span")
    assert upper.passed and lower.passed, (upper.message, lower.message)
    # the upper beam: 1050 long from 450. The post (100 deep along x, 423.5 to 523.5) bears on it from 450 to 523.5:
    # its bearing the middle of that, 36.75 along; the stand's at 1473.5 - 450 = 1023.5. Q 0.6kPa x 1000mm = 0.6 N/mm,
    # G its own weight. The post's reaction: the 986.75 bay's share plus the 36.75 overhang, by statics:
    # R = w (1023.5 - 525) ... = w x (1050 x (1023.5 - 525)) / 986.75
    own = 47 * 100 * 370e-9 * 9.81
    share = 1050 * (1023.5 - 525) / 986.75
    assert kf.reactions([36.75, 1023.5], 1050.0, 1.0, [])[36.75] == pytest.approx(share)
    assert f"{(1.35 * own + 1.5 * 0.6) * share / 1000:.2f}kN at 474mm" in lower.message, lower.message


def test_point_load_refusals():
    class Bad(Header):
        def checks(self):
            yield framing.span(self.beam, supports=[self.b0, self.b1], dead=0 * kPa, imposed=0 * kPa,
                               spacing=47 * mm, point=[(1 * kN,)])

    class Wrong(Header):
        def checks(self):
            e = framing.span(self.beam, supports=[self.b0, self.b1], dead=0 * kPa, imposed=0 * kPa, spacing=47 * mm)
            yield e
            framing.reaction(e, at=self.post)

    for cls, words in ((Bad, "point= entries are (load, at)"), (Wrong, "one of beam's supports")):
        refused = [c.message for c in build(cls()).checks if not c.passed]
        assert any(words in m for m in refused), (cls.__name__, refused)


def test_a_continuous_beam_by_hand():
    # two equal 1000mm bays, 1 N/mm: the middle bearing's moment -wL^2/8, the reactions 3/8, 10/8 and 3/8 of wL
    two = kf.continuous([0.0, 1000.0, 2000.0], 2000.0, [(1.0, 0.0, 2000.0)], [])
    assert two["M"][1] == pytest.approx(-125000)
    assert kf.reactions([0.0, 1000.0, 2000.0], 2000.0, 1.0, []) == pytest.approx({0.0: 375, 1000.0: 1250, 2000.0: 375})
    # three equal bays: 0.4, 1.1, 1.1, 0.4 wL
    assert list(kf.reactions([0.0, 1e3, 2e3, 3e3], 3e3, 1.0, []).values()) == pytest.approx([400, 1100, 1100, 400])
    # P at the middle of the first of two bays: M_1 = -3PL/32, so R = 13/32, 22/32, -3/32 of P
    r = kf.reactions([0.0, 1000.0, 2000.0], 2000.0, 0.0, [(1000.0, 500.0)])
    assert list(r.values()) == pytest.approx([406.25, 687.5, -93.75])
    # the imposed load patterned: an end bearing's most with its own bay loaded alone, 7/16 wL
    assert kf.pattern_reactions([0.0, 1000.0, 2000.0], 2000.0, 1.0, [])[0.0] == pytest.approx(437.5)
    # bending: the hogging over the middle bearing wL^2/8 equals each bay's own sagging; shear 5/8 wL beside it
    assert kf.bending([0.0, 1000.0, 2000.0], 2000.0, 1.0, [])[0] == pytest.approx(125000)
    assert kf.shear([0.0, 1000.0, 2000.0], 2000.0, 1.0, []) == pytest.approx(625)


def test_an_overhangs_tip_by_hand():
    # bearings at 200 and 1000, 1 N/mm, EI 1e10: the 200mm overhang's own w a^4 / 8EI, plus its bearing's turn as
    # the 800mm bay bends under its moment w a^2 / 2 alone (M L / 3EI) times a; its limit 2 x 200 / 300
    (tip, twice), = kf.tips([200.0, 1000.0], 1000.0, 1.0, [], 1e10)
    assert tip == pytest.approx((200 ** 4 / 8 + 20000 * 800 / 3 * 200) / 1e10) and twice == 400


def test_packed_nail_rows():
    # five nails in rows of room 3, 2 and 4: the roomiest filled first, the least favourable for n_ef
    assert kf.packed(5, [3, 2, 4]) == [4, 1] and kf.packed(2, [1, 1, 1]) == [1, 1] and kf.packed(9, [2, 2]) == [2, 2]


class NotchedBeam(Assembly):
    """A beam on edge along y over two plates on edge, notched 20mm over each."""

    def build(self):
        self.p0 = framing.member(at(-300, -350, 50), at(300, -350, 50), spec=S, up=(0, 0, 1))
        self.p1 = framing.member(at(-300, 350, 50), at(300, 350, 50), spec=S, up=(0, 0, 1))
        self.beam = framing.member(at(0, -400, 130), at(0, 400, 130), spec=S, up=(0, 0, 1))
        self.n0 = framing.notch(self.beam, onto=self.p0)
        self.n1 = framing.notch(self.beam, onto=self.p1)

    def checks(self):
        yield from framing.checks(self)
        yield framing.span(self.beam, supports=[self.p0, self.p1], dead=0.3 * kPa, imposed=1.5 * kPa,
                           spacing=600 * mm, on_plan=False)


class Cleated(NotchedBeam):
    """The beam also notched 30mm over a cleat against the first plate's outer face."""

    def build(self):
        super().build()
        self.cleat = framing.member(at(-300, -397, 60), at(300, -397, 60), spec=S, up=(0, 0, 1))
        self.nc = framing.notch(self.beam, onto=self.cleat)


def test_the_deepest_notch_at_a_support_governs():
    c = named(build(Cleated()), "framing span")[0]
    # the cleat's notch (110 - 80 = 30mm) reaches the plate's stretch along the beam: h_ef 70; the corner the plate
    # notch's, toward the bay, 23.5mm from the bearing
    assert "notched 30.0mm over p0 and cleat (h_ef 70.0 of 100mm, its corner 24mm from the reaction)" in c.message, \
        c.message
    assert f"k_v {rules.k_v(100, 70, 23.5):.2f}" in c.message
    assert "notched 20.0mm over p1 (h_ef 80.0" in c.message  # the other end, the plate's alone


def test_the_notch_at_each_support_by_hand():
    c = named(build(NotchedBeam()), "framing span")[0]
    assert c.passed, c.message
    # h_ef 80 of 100; the notch's corner at the plate's inner face, 23.5mm from its middle: k_v = 5 / (10 x
    # (sqrt(0.8 x 0.2) + 0.8 x 0.235 x sqrt(1.25 - 0.64))) = 0.914
    kv = rules.k_v(100, 80, 23.5)
    assert kv == pytest.approx(0.914, abs=1e-3)
    assert c.message.count(f"(h_ef 80.0 of 100mm, its corner 24mm from the reaction)") == 2, c.message
    # the reaction: (1.35 (0.3e-3 x 600 + own) + 1.5 x 1.5e-3 x 600) x 800 / 2 (its ends overhang the plates by 50)
    own = 47 * 100 * 370e-9 * 9.81
    v = (1.35 * (0.3e-3 * 600 + own) + 1.5 * 1.5e-3 * 600) * 800 / 2
    tau = 1.5 * v / (0.67 * 47 * 80)
    assert f"{v / 1000:.2f}kN shear {tau:.2f}MPa of k_v {kv:.2f}" in c.message, c.message


# --- framing.nails_hold --------------------------------------------------------------------------------------------

class Flat(Assembly):
    """A 38 x 89 board laid flat across a 47 x 100 on its side, face-nailed through the board."""
    shear, withdrawal, nails, size = 1.0, None, 2, "3.35x75"

    def build(self):
        self.lower = framing.member(at(0, -300, 50), at(0, 300, 50), spec=S, up=(1, 0, 0))
        self.upper = framing.member(at(-300, 0, 92.5), at(300, 0, 92.5), spec=THIN, up=(0, 1, 0))
        self.n = framing.nail(self.upper, self.lower, nails=self.nails, size=self.size)

    def checks(self):
        yield from framing.checks(self)
        yield framing.nails_hold(self.n, shear=None if self.shear is None else self.shear * kN,
                                 withdrawal=None if self.withdrawal is None else self.withdrawal * kN,
                                 duration="short")


def _hold(**kw):
    return named(build(type("F", (Flat,), kw)()), "framing nails_hold")[0]


def test_a_face_nailed_joints_shear_by_hand():
    c = _hold()
    # 3.35 x 75 through the 38mm board into 37mm of the 47 x 100 on its side; both C16 (rho_k 310)
    fh, my = rules.embedment(3.35, 310), rules.yield_moment(3.35)
    fax = rules.withdrawal(3.35, 37, 38, 310)
    fv, mode = rules.johansen(fh, fh, 38, 37, 3.35, my, fax)
    assert f"each nail F_v,Rk {fv:.0f}N (Johansen mode {mode}" in c.message, c.message
    # two nails, short-term k_mod 0.9, gamma_M 1.3; laid the least favourable way, both in one row along the
    # board's grain at 10d (k_ef 0.85): n_ef 2^0.85 = 1.80
    assert "n_ef 1.80 of 2 (rows of 2 along upper's grain, k_ef 0.85; each row filled before the next" in c.message
    rd = 0.9 * 2 ** 0.85 * fv / 1.3
    assert f"shear 1.00kN of {rd / 1000:.2f}kN ({1000 / rd:.0%})" in c.message and c.passed, c.message
    loud = _hold(shear=2.0)
    assert not loud.passed and "the nails are short of the load" in loud.message


def test_shear_and_withdrawal_combine_linearly():
    c = _hold(shear=0.5, withdrawal=0.05)
    fh, my = rules.embedment(3.35, 310), rules.yield_moment(3.35)
    fax = rules.withdrawal(3.35, 37, 38, 310)
    fv, _ = rules.johansen(fh, fh, 38, 37, 3.35, my, fax)
    use = 500 / (0.9 * 2 ** 0.85 * fv / 1.3) + 50 / (0.9 * 2 * fax / 1.3)  # n_ef for shear, every nail pulls
    assert c.measured == f"{use:.0%}", c.message


def test_a_permanent_pull_on_a_smooth_nail_fails():
    class Hung(Flat):
        def checks(self):
            yield framing.nails_hold(self.n, withdrawal=0.01 * kN, duration="permanent")

    c = named(build(Hung()), "framing nails_hold")[0]
    assert not c.passed and "withdrawal 0.01kN of 0.00kN" in c.message, c.message


class EndGrain(Assembly):
    """A joist trimmed to a bearer and nailed through the bearer into its end grain."""
    secondary = False

    def build(self):
        self.bearer = framing.member(at(-300, 0, 50), at(300, 0, 50), spec=S, up=(0, 0, 1))
        self.joist = framing.member(at(0, -300, 50), at(0, 0, 50), spec=S, up=(0, 0, 1))
        self.t = framing.trim(self.joist, to=self.bearer)
        self.n = framing.nail(self.bearer, self.joist, nails=3, size="3.75x90")

    def checks(self):
        yield framing.nails_hold(self.n, shear=0.1 * kN, secondary=self.secondary)


def test_a_smooth_nail_in_end_grain_carries_no_shear():
    c = named(build(EndGrain()), "framing nails_hold")[0]
    assert not c.passed and "no lateral load" in c.message and "a nail into side grain" in c.message, c.message
    # 3 nails, 90 - 47 = 43mm in (11.5d): a secondary structure's third
    third = named(build(type("E", (EndGrain,), {"secondary": True})()), "framing nails_hold")[0]
    assert third.passed and "a third of it, a secondary structure" in third.message, third.message


class Rafter(Assembly):
    """A rafter at 30deg from a plate up onto a ridge, skew-nailed to the plate: the nails carry its thrust."""

    def build(self):
        c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
        self.plate = framing.member(at(-300, 0, 50), at(300, 0, 50), spec=S, up=(0, 0, 1))
        self.ridge = framing.member(at(-300, 1000, 50 + 1000 * s / c), at(300, 1000, 50 + 1000 * s / c), spec=S,
                                    up=(0, 0, 1))
        self.raf = framing.member(at(0, -100, 150 - 100 * s / c), at(0, 1000, 150 + 1000 * s / c), spec=S,
                                  up=(0, 0, 1))
        self.bm = framing.notch(self.raf, onto=self.plate)
        self.rp = framing.nail(self.raf, self.plate, size="3.75x90", skew=True)

    def checks(self):
        e = framing.span(self.raf, supports=[self.plate, self.ridge], dead=0.3 * kPa, imposed=0.6 * kPa,
                         spacing=600 * mm)
        yield e
        yield framing.nails_hold(self.rp, shear=framing.thrust(e))


class RafterOnPlate(Rafter):
    """The rafter's plate is a beam on two blocks, carrying the rafter's reaction; `top_kind` its span's ridge=."""
    top_kind, at_top = "board", False

    def build(self):
        super().build()
        self.b0 = framing.member(at(-250, -300, -50), at(-250, 300, -50), spec=S, up=(0, 0, 1))
        self.b1 = framing.member(at(250, -300, -50), at(250, 300, -50), spec=S, up=(0, 0, 1))

    def checks(self):
        e = framing.span(self.raf, supports=[self.plate, self.ridge], dead=0.3 * kPa, imposed=0.6 * kPa,
                         spacing=600 * mm, ridge=self.top_kind)
        yield e
        on = self.ridge if self.at_top else self.plate
        yield framing.span(self.plate, supports=[self.b0, self.b1], dead=0 * kPa, imposed=0 * kPa, spacing=47 * mm,
                           point=[(framing.reaction(e, at=on), self.raf)])
        yield framing.nails_hold(self.rp, shear=framing.thrust(e))


def test_a_leaning_rafters_reaction_agrees_with_its_thrust():
    r = build(RafterOnPlate())
    plate = named(r, "framing span")[1]
    # a rafter pair leaning on each other at a ridge board: the plate takes the rafter's whole vertical load, the
    # ridge none (the thrust's moment equation about the plate assumes it). Its length 1100 / cos 30; G its dead load
    # 0.3kPa x 600 along the slope and its own weight, Q 0.6kPa x 600 on plan (x cos 30 along it)
    c = math.cos(math.radians(30))
    length = 1100 / c
    own = 47 * 100 * 370e-9 * 9.81
    g, q = (0.3e-3 * 600 + own) * length, 0.6e-3 * 600 * c * length
    assert f"{(1.35 * g + 1.5 * q) / 1000:.2f}kN at 300mm" in plate.message, plate.message
    top = named(build(type("R", (RafterOnPlate,), {"at_top": True})()), "framing span")[1]
    assert not top.passed and 'takes only its thrust, no vertical load; give its span ridge="beam"' in top.message


def test_a_rafter_on_a_ridge_beam_has_no_thrust():
    r = build(type("R", (RafterOnPlate,), {"top_kind": "beam"})())
    plate, hold = named(r, "framing span")[1], named(r, "framing nails_hold")[0]
    assert plate.passed, plate.message  # a beam's share now, less than the whole
    assert not hold.passed and 'ridge="beam": its top is carried as a beam\'s, so it has no thrust' in hold.message
    with_top = named(build(type("R", (RafterOnPlate,), {"top_kind": "beam", "at_top": True})()), "framing span")[1]
    assert with_top.passed, with_top.message


def test_a_rafters_thrust_on_its_skew_nails():
    r = build(Rafter())
    span, hold = named(r, "framing span")[0], named(r, "framing nails_hold")[0]
    assert span.passed, span.message
    assert hold.passed and "1.35G (permanent, k_mod 0.6)" in hold.message, hold.message
    assert "1.35G + 1.5Q (medium, k_mod 0.8)" in hold.message and "2 skew nails, each counted" in hold.message


def test_nails_hold_refusals():
    class NoLoad(Flat):
        def checks(self):
            yield framing.nails_hold(self.n)

    class NotANail(Flat):
        def checks(self):
            yield framing.nails_hold(self.lower, shear=1 * kN)

    class BadDuration(Flat):
        def checks(self):
            yield framing.nails_hold(self.n, shear=1 * kN, duration="forever")

    for cls, words in ((NoLoad, "shear=, withdrawal= or both"), (NotANail, "reads a framing.nail joint"),
                       (BadDuration, "duration= is how long the load lasts")):
        c = [c for c in build(cls()).checks if not c.passed]
        assert c and words in c[0].message, (cls.__name__, [x.message for x in c])


# --- sheathing and racking ------------------------------------------------------------------------------------------

class Wall(Assembly):
    """A wall panel 1200 long, 1900 high, of 47 x 75 studs at 600 between a sole and a top plate, sheathed on its -y
    face with one 9mm OSB sheet (or none)."""
    sheathed, spacing, wide, tied = True, 150.0, 1200.0, True

    def build(self):
        stud = timber.metric(47, 75)
        L, H = self.wide, 1900.0
        self.sole = framing.member(at(0, 0, 23.5), at(L, 0, 23.5), spec=stud, up=(0, 1, 0))
        self.top = framing.member(at(0, 0, H - 23.5), at(L, 0, H - 23.5), spec=stud, up=(0, 1, 0))
        for j, x in enumerate((23.5, L / 2, L - 23.5)):
            s = framing.member(at(x, 0, 47), at(x, 0, H - 47), spec=stud, up=(0, 1, 0))
            setattr(self, f"stud_{j}", s)
            setattr(self, f"ss_{j}", framing.nail(self.sole, s, size="3.75x90", predrill=True))
            setattr(self, f"ts_{j}", framing.nail(self.top, s, size="3.75x90", predrill=True))
            if self.tied and j != 1:  # the end studs held down to the sole, on the unsheathed face
                setattr(self, f"hd_{j}", framing.tie(s, self.sole, anchor="SSP", face=(0, 1, 0)))
        if self.sheathed:
            self.sheet = framing.sheet(at(0, -37.5, 0), at(L, -37.5, H), out=(0, -1, 0), spacing=self.spacing * mm)

    def checks(self):
        yield from framing.checks(self)


class Box(Assembly):
    """The wall and a board square to it the wind blows on, 1000 wide from the wall's half height up 950."""
    sheathed, spacing, wide, tied = True, 150.0, 1200.0, True

    def build(self):
        self.wall = type("W", (Wall,), {"sheathed": self.sheathed, "spacing": self.spacing, "wide": self.wide,
                                        "tied": self.tied})()
        self.face = framing.member(at(-500, -2000, 950), at(-500, -1000, 950), spec=timber.metric(47, 100),
                                   up=(1, 0, 0))
        self.board = framing.member(at(-500, -2000, 1900), at(-500, -1000, 1900), spec=timber.metric(47, 100),
                                    up=(1, 0, 0))

    def checks(self):
        yield framing.racking(self.wall, wind=1.0 * kPa, face=[self.face, self.board], shared=1)


def _rack(**kw):
    return named(build(type("B", (Box,), kw)()), "framing racking")[0]


def test_a_sheet_lies_on_the_framing_and_its_nails_land():
    r = build(Wall())
    c = named(r, "framing sheet")[0]
    # 1200 x 1900 at 150mm, 8mm (3d) in: along the top and bottom 1184 / 150 -> 8 gaps, 9 nails each; up each side
    # 1884 / 150 -> 13 gaps, 14 nails less the 2 corners already counted: 9 + 9 + 12 + 12 = 42
    assert c.passed and "42 x 2.65x50 perimeter nails at 150mm, 8mm from its edges" in c.message, c.message
    assert "42 into the framing, 41mm in" in c.message
    sheet = r.built.children["sheet"].part
    assert sheet.bought and sheet.designation == "OSB/3 9mm sheathing, cut 1200 x 1900mm from a 1220 x 2440mm sheet"


def test_a_sheet_off_the_studs_fails():
    class Off(Wall):
        def build(self):
            super().build()
            self.extra = framing.sheet(at(0, -37.5, 100), at(500, -37.5, 600), out=(0, -1, 0))

    c = next(c for c in named(build(Off()), "framing sheet") if "extra" in c.name)
    assert not c.passed and "miss the framing" in c.message, c.message


def test_racking_method_a_by_hand():
    c = _rack()
    assert c.passed, c.message
    # the face: 1000 wide, the boards 47 thick along z (up x): from z 950 - 23.5 to 1900 + 23.5, above the wall's
    # half height 950: 1000 x 973.5 = 0.97m2 at 1kPa: 0.97kN, 1.46kN design. The wall: one sheet 1200 wide >= h/2 (c 1);
    # each 2.65x50 nail: OSB f_h 65 x 2.65^-0.7 x 9^0.1, timber 0.082 x 310 x 2.65^-0.3, t 9 and 41
    d, t, pen = 2.65, 9.0, 41.0
    fv, mode = rules.johansen(rules.embedment_panel(d, "osb", t), rules.embedment(d, 310), t, pen, d,
                              rules.yield_moment(d), rules.withdrawal(d, pen, t, 310, rules.RHO_K_OSB))
    rd = 1.2 * math.sqrt(1.1 * 0.9) * fv / 1.3
    r = rd * 1200 / 150
    assert "0.97m2 of face" in c.message and "0.97kN, 1.46kN design" in c.message, c.message
    assert f"racking resistance {r / 1000:.2f}kN" in c.message
    # the hold-downs: the sheet's ends lift F h / b = 973.5 x 1900 / 1200 = 1541N, characteristic (the SSP's rating is
    # a safe working load, against W - 0.6G, G not counted), on one SSP at each end (1779N): 87%, which governs
    ssp = rules.anchor_resists(rules.anchor("SSP"))
    t_k = 973.5 * 1900 / 1200
    assert f"stud_0 to sole: 1 x SSP resist {ssp / 1000:.2f}kN of {t_k / 1000:.2f}kN" in c.message, c.message
    assert c.measured == f"{max(1460.25 / r, t_k / ssp):.0%}", c.message
    # a narrow wall, 600 wide: c = 600 / 950; its ends lift 973.5 x 1900 / 600 = 3083N, over one SSP
    narrow = _rack(wide=600.0)
    r2 = rd * 600 * (600 / 950) / 150
    assert f"racking resistance {r2 / 1000:.2f}kN" in narrow.message and "(c 0.63)" in narrow.message
    assert not narrow.passed and "the hold-down at the sheathed run's end at 0mm (stud_0): 1 x SSP resist" in \
        narrow.message


def test_a_run_with_nothing_holding_its_end_down_fails():
    c = _rack(tied=False)  # the studs end-nailed through the sole: a smooth nail in end grain withdraws nothing
    assert not c.passed and "nothing holds the sheathed run's end at 0mm (stud_0) down to sole" in c.message, \
        c.message
    assert "a framing.tie from the end stud to the sole" in c.message


def test_a_bare_wall_has_no_racking_resistance():
    c = _rack(sheathed=False)
    assert not c.passed and "no full-height sheathing" in c.message and c.measured == "no resistance", c.message


def test_too_sparse_nailing_fails():
    c = _rack(spacing=1000.0, wide=600.0)
    assert not c.passed and "nail it closer" in c.message, c.message


def test_sheet_refusals():
    for kw, words in (({"spec": "OSB/2 7"}, "one of"), ({"out": (0, -1, 1)}, "an axis direction"),
                      ({"b": at(2400, -37.5, 1000)}, None), ({"b": at(1200, -30, 1900)}, "lie in one plane"),
                      ({"b": at(1300, -37.5, 2500)}, "larger than the")):
        class Bad(Assembly):
            def build(self):
                args = {"a": at(0, -37.5, 0), "b": at(1200, -37.5, 1900), "out": (0, -1, 0), **kw}
                self.s = framing.sheet(args.pop("a"), args.pop("b"), **args)

        errors = [d.message for d in build(Bad()).diagnostics if d.level == "error"]
        if words is None:
            assert not errors, errors  # a 2400 x 1000 sheet: cut from a 1220 x 2440 one turned, it fits
            continue
        assert any(words in e for e in errors), (kw, errors)


# --- uplift down a nailed link --------------------------------------------------------------------------------------

class TiedThenNailed(Assembly):
    """A joist tied to a plate on edge, the plate nailed down into a post's side (no anchor)."""

    def build(self):
        self.p0 = framing.member(at(0, -500, 50), at(1200, -500, 50), spec=S, up=(0, 0, 1))
        self.p1 = framing.member(at(0, 500, 50), at(1200, 500, 50), spec=S, up=(0, 0, 1))
        self.raf = framing.member(at(600, -600, 150), at(600, 600, 150), spec=S, up=(0, 0, 1))
        self.t0 = framing.tie(self.raf, self.p0, anchor="H2.5A", face=(0, 1, 0), a_face=(1, 0, 0))
        self.post = framing.member(at(300, -500 - 23.5 - 50, -500), at(300, -500 - 23.5 - 50, 100), spec=S,
                                   up=(0, 1, 0))
        self.pn = framing.nail(self.p0, self.post, nails=2, size="3.75x90")

    def checks(self):
        yield framing.uplift(self.raf, supports=[self.p0, self.p1], wind=1.0 * kPa, dead=0.3 * kPa,
                             spacing=600 * mm, path=[(self.p0, self.post)])


def test_a_nailed_link_counts_its_nails_withdrawal():
    r = build(TiedThenNailed())
    c = named(r, "framing uplift")[0]
    assert "p0 to post: 2 x 3.75x90 nails' withdrawal" in c.message, c.message
    # through the 47mm plate into the post's side: 43mm in (11.5d), f_ax 1.922 x (43/15 - 2) x 3.75 x 43 each,
    # under the wind (k_mod 1.1, gamma_M 1.3), against 1.5W - 0.9G
    each = rules.withdrawal(3.75, 43, 47, 310)
    assert f"resist {2 * each * 1.1 / 1.3 / 1000:.2f}kN" in c.message, c.message
