"""cables_ok's span rules (W2 spec §7, §8): each still span against the IET table for its smallest member and its
orientation, capped at FAA's 610mm; a span too long proposes clips, each checked, as lines to paste; a cable's first
clip at least NASA's 25mm from its terminal.

The rig: the spindle's 9mm CF10_4G15C along a 12mm 6061 base from a junction to a ferrule's terminal, `run`mm apart,
nothing between them, each at an HT_MB4A's axis height over the base (so a clip there keeps it straight); optionally a
clip `clip_at` mm from the terminal."""
import re

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm, xyz
from aicad.core.part import export_target
from aicad.kits import mech
from aicad.parts import CLIPS, FERRULE_15, JST_XH, Cable, CableError, Clip, cables_ok, clip_rules as clr

AXIS = 4.7 + 4.5  # the CF10_4G15C's axis on an HT_MB4A over the base: H + d/2
CLIP_LINE = re.compile(r'(self\.\w+ = Clip\(.*?\))(?: and (self\.port\("\w+", self\.\w+\)))?(?:, then|; then)')
VIA_LINE = re.compile(r"(self\.[\w.]+) in (\w+)'s via after (self\.[\w.]+)")


def offered(message: str) -> int:
    """How many clips a span's failure offers: each `self.<name> = Clip(...)` it prints."""
    return len(CLIP_LINE.findall(message))


def paste_clips(message: str, holder) -> None:
    """Each clip `message` offers, run as printed in `holder`'s build (`self` is `holder`): its `Clip(...)` line and,
    where printed, the line that exports it (T8 m2: the printed text itself, never numbers parsed out of it)."""
    scope = {"self": holder, "Clip": Clip, "xyz": xyz, "mm": mm}
    for line, export in CLIP_LINE.findall(message):
        exec(line, scope)  # noqa: S102 (a test pasting the printed fix)
        if export:
            exec(export, scope)  # noqa: S102


def paste_vias(message: str, owner, vias: dict) -> None:
    """Each `<ref> in <cable>'s via after <stop>` `message` prints, run in `owner`'s build: `<ref>` put in
    `vias[<cable>]` after `<stop>` (at its start when `<stop>` is the cable's first end, which is no via item)."""
    scope = {"self": owner}
    for ref, cable, stop in VIA_LINE.findall(message):
        if cable not in vias:
            continue
        via, item, after = vias[cable], eval(ref, scope), export_target(eval(stop, scope))  # noqa: S307
        at = next((i + 1 for i, v in enumerate(via) if export_target(v) is after), 0)
        via.insert(at, item)


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"
    run: Length = 450 * mm

    def build(self):
        self.body = Box(900 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.j_frame = Datum.frame(at=(self.run - 150 * mm, 0 * mm, AXIS * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_XH)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, AXIS * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)


class Run(Assembly):
    run = 450.0  # mm
    span = None
    clip_at = None  # mm from the terminal to the clip's near edge
    paste = ""  # a span's failure, its fix pasted as printed
    base_class = Base

    def build(self):
        self.base = self.base_class(run=self.run * mm)
        via = []
        if self.clip_at is not None:
            self.c = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=(-150 + self.clip_at + 14) * mm, y=0 * mm),
                          along="x", fix="screw")
            via = [self.c]
        vias = {"sp": via}
        paste_clips(self.paste, self)
        paste_vias(self.paste, self, vias)
        self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=vias["sp"],
                        span=None if self.span is None else self.span * mm)

    def checks(self):
        yield from cables_ok(self, by=[])


def _rules(**attrs) -> dict:
    result = build(type("Run", (Run,), attrs)())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(sp): "): c for c in result.checks if c.name.startswith("cables_ok(sp)")}


def test_a_long_still_span_fails_at_the_iet_row_with_a_checked_proposal():
    """W2 spec §13: a 450mm horizontal still span of 9mm cable fails at 250mm (1.8 times), its fix first: one clip near
    its middle on the base's top (no clip of its own: aluminium's default, an HT_MB4A screwed into M3), checked."""
    span = _rules()["span"]
    assert not span.passed, span.message
    assert span.message.startswith("fix: add a clip on base's +z face: self.sp_c1 = Clip(\"HT_MB4A\", on=self.base, "
                                   "face=\"+z\", at=xyz(x="), span.message
    assert "along=\"x\", fix=\"screw\"), then self.sp_c1 in sp's via after self.base.j (checked: its mount, the spans " \
        "it makes, clear)." in span.message, span.message
    assert span.message.endswith("Its span 0 (base.j to base.t) is 450mm, over 250mm (IET, horizontal, d ≤ 9mm: "
                                 "typical, extrapolated from flat cable).")
    x = float(re.search(r"at=xyz\(x=([-\d.]+)\*mm", span.message)[1])
    assert x == pytest.approx(75, abs=2)  # near its middle


def test_the_proposal_passes_when_pasted():
    """T8 m2: the printed lines themselves pasted (its Clip line run as text, its name put in the via it names), so a
    wrong row, face, point or fix in the text fails here."""
    span = _rules()["span"]
    assert offered(span.message) == 1, span.message
    rules = {c.name: c for c in build(type("Pasted", (Run,), {"paste": span.message})()).checks}
    assert "cables_ok(sp_c1): mount" in rules, sorted(rules)
    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items() if not c.passed}
    assert "every still span within its spacing" in rules["cables_ok(sp): span"].message


def test_a_stated_span_is_never_past_faas_610mm():
    """W2 spec §13: span=450*mm passes; a 611mm span fails whatever is stated: span= past 610mm is refused."""
    assert _rules(span=450.0)["span"].passed
    assert "of 450mm (span= 450mm (stated; never past 610mm" in _rules(span=450.0)["span"].message
    over = _rules(run=611.0, span=610.0)["span"]
    assert not over.passed and "is 611mm, over 610mm (span= 610mm" in over.message, over.message
    with pytest.raises(CableError, match=r"span is the most a still span may run between its supports, over 0mm and "
                                         r"never past 610mm \(FAA AC 43.13-1B, 11-146\), got 611mm"):
        Cable("CF10_4G15C", ends=(Base().j, Base().t), span=611 * mm)


def test_a_first_clip_too_near_its_terminal_warns():
    """W2 spec §13: a clip 24mm from a terminal on a 9mm cable warns (NASA's 25mm); at 25mm it passes."""
    near = _rules(run=300.0, clip_at=24.0)["lead_in"]
    assert near.passed and near.warns == "cable-lead-in" and "its first clip c is 24mm from t, under 25mm for a " \
        "9mm bundle" in near.message, near.message
    far = _rules(run=300.0, clip_at=25.0)["lead_in"]
    assert far.passed and far.warns is None and "c 25mm from t (at least 25mm)" in far.message, far.message


def _all(result) -> dict:
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name: c for c in result.checks}


def _failing(rules: dict) -> dict:
    return {k: c.message for k, c in rules.items() if not c.passed}


# --- a span two cables share (T8 I1: one proposal, sized for the bundle, in every member's via) ----------------------

BUNDLE = clr.bundle_d([9.0, 9.0])  # 18mm: two CF10_4G15C
BUNDLE_AXIS = 4.7 + BUNDLE / 2  # on an HT_MB4A


class Long(Part):
    """A 1000mm 6061 plate with a post at each end; each cable's terminals on a post's inner face, at the bundle's
    axis on an HT_MB4A, 5mm either side of the run."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(1000 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.post_j = Box(10 * mm, 60 * mm, 40 * mm).at(405 * mm, 0 * mm, 0 * mm)
        self.post_t = Box(10 * mm, 60 * mm, 40 * mm).at(-405 * mm, 0 * mm, 0 * mm)
        for k, y in ((1, -5), (2, 5)):
            setattr(self, f"j{k}_f", Datum.frame(at=(400 * mm, y * mm, BUNDLE_AXIS * mm), normal="-x"))
            self.port(f"j{k}", getattr(self, f"j{k}_f"), hardware=JST_XH)
            setattr(self, f"t{k}_f", Datum.frame(at=(-400 * mm, y * mm, BUNDLE_AXIS * mm), normal="+x"))
            self.port(f"t{k}", getattr(self, f"t{k}_f"), hardware=FERRULE_15)


class SharedRun(Assembly):
    """c1 from j1 to t1 through a then b, c2 the other way (t2 to j2 through b then a): their span between a and b,
    472mm, is a bundle's (Decision 18), over IET's 250mm for a 9mm cable."""

    paste = ""

    def build(self):
        self.base = Long()
        self.a = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=250 * mm, y=0 * mm), along="x", fix="screw")
        self.b = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-250 * mm, y=0 * mm), along="x", fix="screw")
        vias = {"c1": [self.a, self.b], "c2": [self.b, self.a]}
        paste_clips(self.paste, self)
        paste_vias(self.paste, self, vias)
        self.c1 = Cable("CF10_4G15C", ends=(self.base.j1, self.base.t1), via=vias["c1"])
        self.c2 = Cable("CF10_4G15C", ends=(self.base.t2, self.base.j2), via=vias["c2"])

    def checks(self):
        yield from cables_ok(self, by=[])


def _fix(message: str) -> str:
    return message[:message.index(" (checked:")]


def test_a_shared_span_gets_one_clip_for_its_bundle_named_in_each_members_via():
    """T8 I1: both members fail span with the same one clip, at the bundle's height (a face under it within the
    HT_MB4A's 4.7 + 18/2 + 2mm), listed in each member's via after the clip it leaves (c2 runs the other way)."""
    rules = _all(build(SharedRun()))
    c1, c2 = rules["cables_ok(c1): span"], rules["cables_ok(c2): span"]
    assert not c1.passed and not c2.passed
    assert offered(c1.message) == offered(c2.message) == 1, (c1.message, c2.message)
    assert _fix(c1.message) == _fix(c2.message), (c1.message, c2.message)
    assert c1.message.startswith("fix: add one clip for the bundle c1 and c2 share, on base's +z face: self.a_b_c1 = "
                                 "Clip(\"HT_MB4A\", on=self.base, face=\"+z\", at=xyz(x=0*mm, y=0*mm), along=\"x\", "
                                 "fix=\"screw\"), then self.a_b_c1 in c1's via after self.a and self.a_b_c1 in c2's "
                                 "via after self.b (checked:"), c1.message
    assert "Its span 1 (a.cable to b.cable) is 472mm, over 250mm" in c1.message, c1.message
    assert "Its span 1 (b.cable to a.cable) is 472mm, over 250mm" in c2.message, c2.message


def test_a_shared_spans_one_clip_passes_when_pasted():
    """T8 I1: the printed text pasted (the Clip line once, its name in both vias): every rule passes, the clip's own
    rules read the bundle through it, and each member's spans either side are within IET's 250mm."""
    message = _all(build(SharedRun()))["cables_ok(c1): span"].message
    rules = _all(build(type("Pasted", (SharedRun,), {"paste": message})()))
    assert "cables_ok(a_b_c1): fits" in rules, sorted(rules)
    assert not _failing(rules), _failing(rules)
    assert "18mm" in rules["cables_ok(a_b_c1): fits"].message, rules["cables_ok(a_b_c1): fits"].message
    for name in ("c1", "c2"):
        assert "every still span within its spacing" in rules[f"cables_ok({name}): span"].message


# --- the row a proposal offers: checked by the mount rule's own verdict (T8 I2) --------------------------------------

class Strip(Part):
    """A 15mm-wide 6061 bar (narrower than an HT_MB3A's 19mm footprint) with a 60mm pad at its t end, where the cable's
    own HT_MB3A sits stuck on."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(900 * mm, 15 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.pad = Box(60 * mm, 60 * mm, 12 * mm).at(-120 * mm, 0 * mm, -12 * mm)
        self.j_frame = Datum.frame(at=(300 * mm, 0 * mm, (3.8 + 4.5) * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_XH)
        self.t_frame = Datum.frame(at=(-200 * mm, 0 * mm, (3.8 + 4.5) * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)


class StripRun(Assembly):
    paste = ""

    def build(self):
        self.base = Strip()
        self.y = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=-120 * mm, y=0 * mm), along="x")
        vias = {"sp": [self.y]}
        paste_clips(self.paste, self)
        paste_vias(self.paste, self, vias)
        self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=vias["sp"])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_an_adhesive_row_whose_footprint_runs_off_the_face_is_never_offered():
    """T8 I2: the cable's nearest clip is an adhesive HT_MB3A, whose 19mm footprint runs off the 15mm bar under the
    span's middle: the mount rule would fail it, so the proposal offers a row whose mount passes there, and pasted it
    passes."""
    rules = _all(build(StripRun()))
    span = rules["cables_ok(sp): span"]
    assert not span.passed and offered(span.message) == 1, span.message
    assert 'Clip("HT_MB3A"' not in span.message, span.message
    pasted = _all(build(type("Pasted", (StripRun,), {"paste": span.message})()))
    assert "cables_ok(sp_c1): mount" in pasted, sorted(pasted)
    assert not _failing(pasted), _failing(pasted)


# --- the spans a proposal makes read as clear reads them (T8 m4) ----------------------------------------------------

class Posts(Base):
    """`Base` with its terminals on posts' faces (the cable leaves each touching its post: clear reads it less d/2
    there)."""

    def build(self):
        super().build()
        self.post_j = Box(10 * mm, 40 * mm, 30 * mm).at(self.run - 145 * mm, 0 * mm, 0 * mm)
        self.post_t = Box(10 * mm, 40 * mm, 30 * mm).at(-155 * mm, 0 * mm, 0 * mm)


def test_a_proposal_from_a_terminal_on_its_post_is_read_as_clear_reads_it():
    """T8 m4: the span from j starts on its post's face; clear trims a stop's d/2 on the part it sits on, so the spans
    the proposal makes must be read the same way: the offer is made, and passes when pasted."""
    span = _rules(base_class=Posts)["span"]
    assert not span.passed and offered(span.message) == 1, span.message
    rules = _all(build(type("Pasted", (Run,), {"base_class": Posts, "paste": span.message})()))
    assert not _failing(rules), _failing(rules)


def test_two_long_spans_of_one_cable_offer_clips_of_two_names():
    """One cable with two spans over its limit offers two clips, never two of one name: sp_c1 and sp_c2, each pasted
    after its own span's first stop."""
    class Wide(Base):
        def build(self):
            super().build()
            self.more = Box(600 * mm, 200 * mm, 12 * mm).at(600 * mm, 0 * mm, -12 * mm)

    class TwoSpans(Run):
        run = 800.0

        def build(self):
            self.base = Wide(run=self.run * mm)
            self.c = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=250 * mm, y=0 * mm), along="x", fix="screw")
            vias = {"sp": [self.c]}
            paste_clips(self.paste, self)
            paste_vias(self.paste, self, vias)
            self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=vias["sp"])

    span = _all(build(TwoSpans()))["cables_ok(sp): span"]
    assert offered(span.message) == 2 and "self.sp_c1 = " in span.message and "self.sp_c2 = " in span.message, \
        span.message
    rules = _all(build(type("Pasted", (TwoSpans,), {"paste": span.message})()))
    assert not _failing(rules), _failing(rules)


def test_a_span_of_a_capitalised_part_keeps_its_name():
    """T8 m5: the failure's span label keeps a name's capitals (str.capitalize lowered them)."""
    class Capital(Base):
        def build(self):
            super().build()
            self.J_frame = Datum.frame(at=(self.run - 150 * mm, 0 * mm, AXIS * mm), normal="-x")
            self.port("J", self.J_frame, hardware=JST_XH)

    class CapitalRun(Run):
        def build(self):
            self.base = Capital(run=self.run * mm)
            self.sp = Cable("CF10_4G15C", ends=(self.base.J, self.base.t))

    span = _all(build(CapitalRun()))["cables_ok(sp): span"]
    assert "Its span 0 (base.J to base.t) is 450mm" in span.message, span.message


# --- a host in a sub-assembly (T8 m6): declared there, exported, named through it ------------------------------------

class Sub(Assembly):
    paste = ""

    def build(self):
        self.base = Base()
        paste_clips(self.paste, self)
        self.port("j", self.base.j)
        self.port("t", self.base.t)


class Outer(Assembly):
    paste = ""

    def build(self):
        self.sub = type("Sub", (Sub,), {"paste": self.paste})()
        vias = {"sp": []}
        paste_vias(self.paste, self, vias)
        self.sp = Cable("CF10_4G15C", ends=(self.sub.j, self.sub.t), via=vias["sp"])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_proposal_on_a_sub_assemblys_part_is_declared_there_and_exported():
    """T8 m6: the clip goes in the host's assembly's build (on=self.base there), exported, and the cable's via names
    it through the sub-assembly (self.sub.sp_c1), after its end as the cable names it (self.sub.j); pasted, it
    passes."""
    span = _all(build(Outer()))["cables_ok(sp): span"]
    assert span.message.startswith("fix: add a clip on sub.base's +z face, in Sub's build(): self.sp_c1 = Clip("
                                   "\"HT_MB4A\", on=self.base, face=\"+z\", at=xyz(x="), span.message
    assert "and self.port(\"sp_c1\", self.sp_c1); then self.sub.sp_c1 in sp's via after self.sub.j (checked:" in \
        span.message, span.message
    rules = _all(build(type("Pasted", (Outer,), {"paste": span.message})()))
    assert "cables_ok(sub.sp_c1): mount" in rules or "cables_ok(sp_c1): mount" in rules, sorted(rules)
    assert not _failing(rules), _failing(rules)


# --- Decision 26's fallback: a shared span no one clip can be pasted for --------------------------------------------

class Post(Part):
    """A post with two terminals on its inner face (+x, or -x for the far one) at the bundle's axis, 5mm either side
    of y 0."""

    process = "cnc"
    material = "aluminium_6061"
    far = False

    def build(self):
        sense = -1 if self.far else 1
        self.body = Box(10 * mm, 60 * mm, 40 * mm).at(sense * 5 * mm, 0 * mm, 0 * mm)
        for k, y in ((1, -5), (2, 5)):
            setattr(self, f"e{k}_f", Datum.frame(at=(0 * mm, y * mm, BUNDLE_AXIS * mm), normal="+x" if self.far else
                                                 "-x"))
            self.port(f"e{k}", getattr(self, f"e{k}_f"), hardware=FERRULE_15 if self.far else JST_XH)


class Blk(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Pair(Assembly):
    """Two posts, two blocks 500mm apart each with a clip on top, and sp through both clips; the clips and the second
    terminals exported."""

    def build(self):
        self.pj = Post().at(400 * mm, 0 * mm, 0 * mm)
        self.pt = type("Far", (Post,), {"far": True})().at(-400 * mm, 0 * mm, 0 * mm)
        self.ba = Blk().at(250 * mm, 0 * mm, 0 * mm)
        self.bb = Blk().at(-250 * mm, 0 * mm, 0 * mm)
        self.a = Clip("HT_MB4A", on=self.ba, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
        self.b = Clip("HT_MB4A", on=self.bb, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
        self.port("a", self.a)
        self.port("b", self.b)
        self.port("j2", self.pj.e2)
        self.port("t2", self.pt.e2)
        self.sp = Cable("CF10_4G15C", ends=(self.pj.e1, self.pt.e1), via=[self.a, self.b])


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(700 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)


class OuterPair(Assembly):
    """The pair over the root's plate (its top level with the blocks'), and the root's z through the pair's clips: their
    span's middle lies over the root's plate only, which the pair's own cable sp can't name."""

    def build(self):
        self.plate = Plate()
        self.pair = Pair()
        self.z = Cable("CF10_4G15C", ends=(self.pair.j2, self.pair.t2), via=[self.pair.a, self.pair.b])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_shared_span_no_one_clip_can_be_pasted_for_says_to_share_one_by_hand():
    """Decision 26, kept where T8 I1's one clip can't be pasted: the only face under the span is the root's plate,
    which the pair's cable sp (declared in the pair) can't name in its via. No clip is offered to either member, never
    one each; the line says to share one by hand, and how."""
    rules = _all(build(OuterPair()))
    spans = {k: c for k, c in rules.items() if k.endswith(": span")}
    assert any(k.endswith("z): span") for k in spans), sorted(spans)
    for span in spans.values():
        assert not span.passed and offered(span.message) == 0, span.message
        assert "share a clip by hand" in span.message, span.message
        assert re.search(r"which (sp and z|z and sp) share", span.message), span.message


# --- the moving span's warnings and the lead-in at its nearest (T8 m7, m8) -------------------------------------------

class Carriage(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 10 * mm)
        self.j_frame = Datum.frame(at=(-20 * mm, 0 * mm, AXIS * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_XH)


class High(Part):
    """A carriage whose terminal j and bare frame port p stand 30mm over its top, 80mm apart along x."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 10 * mm)
        self.j_frame = Datum.frame(at=(60 * mm, 0 * mm, 30 * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_XH)
        self.p_frame = Datum.frame(at=(-20 * mm, 0 * mm, 30 * mm), normal="-x")
        self.port("p", self.p_frame)


class Sliding(Assembly):
    """A carriage on the base sliding 40mm either way along x; its terminal j 60mm from the base's clip c at the
    built pose (20mm at the slide's -40)."""

    def build(self):
        self.base = Base()
        self.carriage = Carriage().at(100 * mm, 0 * mm, 0 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-40 * mm, 40 * mm), at=0 * mm)
        self.c = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=(80 - 60 - 14) * mm, y=0 * mm), along="x",
                      fix="screw")
        self.sp = Cable("CF10_4G15C", ends=(self.carriage.j, self.base.t), via=[self.c])

    def checks(self):
        yield from cables_ok(self, by=[self.slide])


def test_a_first_clip_a_moving_terminal_comes_near_warns_at_its_nearest():
    """T8 m7: 60mm from its terminal as built, 20mm at the slide's -40: under NASA's 25mm there, so it warns."""
    lead = _all(build(Sliding()))["cables_ok(sp): lead_in"]
    assert lead.warns == "cable-lead-in" and "is 20mm from j at its nearest" in lead.message, lead.message


class Unfixed(Assembly):
    """The carriage high over the base: from its bare port p the cable falls to the base's terminal, over 300mm at
    its longest, its moving end a port that declares no fixing."""

    def build(self):
        self.base = Base()
        self.carriage = High().at(150 * mm, 0 * mm, 200 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-40 * mm, 40 * mm), at=0 * mm)
        self.sp = Cable("CF10_4G15C", ends=(self.carriage.j, self.base.t), via=[self.carriage.p])

    def checks(self):
        yield from cables_ok(self, by=[self.slide])


def test_a_moving_span_with_two_warnings_says_one_allow_covers_both():
    """T8 m8: a moving span over 300mm ending at a bare port warns cable-moving-span; its cable-unfixed line says the
    one allow() covers it with this check, as the clip rules' second cause does."""
    span = _all(build(Unfixed()))["cables_ok(sp): span"]
    assert span.passed and span.warns == "cable-moving-span", span.message
    assert "(also cable-unfixed: allow('cable-moving-span', ...) covers it with this check)" in span.message, \
        span.message


class ThinPlate(Part):
    """A 3.5mm 6061 plate (fix D's re-review repro): an M4 tapped into it engages 3.5mm, under 1·d."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(900 * mm, 200 * mm, 3.5 * mm).at(0 * mm, 0 * mm, -3.5 * mm)
        ax = clr.clip_axis(CLIPS["RICHCO_N6"], 7.0)
        self.j_frame = Datum.frame(at=(300 * mm, 0 * mm, ax * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_XH)
        self.t_frame = Datum.frame(at=(-410 * mm, 0 * mm, ax * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)


class ThinRun(Assembly):
    """The cable's nearest clip a RICHCO_N6 screwed (M4) to a 12mm block on the plate; its span from j, 650mm, runs
    over the 3.5mm plate."""

    paste = ""

    def build(self):
        self.base = ThinPlate()
        self.blk = Block().at(-375 * mm, 0 * mm, 0 * mm)
        self.c = Clip("RICHCO_N6", on=self.blk, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")
        vias = {"sp": [self.c]}
        paste_clips(self.paste, self)
        paste_vias(self.paste, self, vias)
        self.sp = Cable("CF10_4X05C", ends=(self.base.j, self.base.t), via=vias["sp"])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_nearest_row_whose_screw_cant_engage_the_plate_is_never_offered():
    """Fix D's re-review Important 1 (probes/d/span_probe.py): the nearest clip's RICHCO_N6 takes an M4, which a 3.5mm
    plate engages under 1·d, so the mount rule would fail it there; the proposal offers rows the rule passes, and
    pasted as printed no rule fails."""
    span = _all(build(ThinRun()))["cables_ok(sp): span"]
    assert not span.passed and offered(span.message) == 2, span.message
    assert "RICHCO_N6" not in span.message.split(" Its span")[0], span.message
    rules = _all(build(type("Pasted", (ThinRun,), {"paste": span.message})()))
    assert "cables_ok(sp_c2): mount" in rules, sorted(rules)
    assert not _failing(rules), _failing(rules)
