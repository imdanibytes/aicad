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
from aicad.kits.wiring import CLIPS, FERRULE_05, FERRULE_15, GX16, JST_VH, Cable, CableError, Clip, cables_ok
from aicad.kits.wiring import clip_rules as clr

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
    """W3 fix batch 7: this file's fixtures crimp each cable with a terminal that holds its core (cable-fit reads the
    fit with no current known): a GX16 plug and a 1.5mm² ferrule on a 1.5mm² core, a JST VH and a 0.5mm² ferrule on a
    0.5mm² one (a JST XH holds AWG 22 to 30 only)."""

    process = "cnc"
    material = "aluminium_6061"
    run: Length = 450 * mm

    def build(self):
        self.body = Box(900 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.j_frame = Datum.frame(at=(self.run - 150 * mm, 0 * mm, AXIS * mm), normal="-x")
        self.port("j", self.j_frame, hardware=GX16)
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
    # W2 fix E2: the line says the clip's body was checked against its neighbours too
    assert "along=\"x\", fix=\"screw\"), then self.sp_c1 in sp's via after self.base.j (checked: its mount, the spans " \
        "it makes, clear, its body clear of its neighbours)." in span.message, span.message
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


class Up(Run):
    """The run with `down="+x"`: the span from the junction to the terminal runs along x, so it is vertical."""

    def checks(self):
        yield from cables_ok(self, by=[], down="+x")


def test_a_vertical_still_span_fails_over_400mm():
    """W2 spec §13.1 (the final review's Minor 2): a vertical still span of 9mm cable passes at 380mm, within the
    IET's 400mm vertical, and fails at 420mm; the same 380mm read horizontal (the default down) fails over 250mm."""
    def span(cls, run):
        result = build(type("R", (cls,), {"run": run})())
        return {c.name: c for c in result.checks}["cables_ok(sp): span"]

    up = span(Up, 380.0)
    assert up.passed and "380mm of 400mm (IET, vertical" in up.message and "vertical 90deg" in up.message, up.message
    over = span(Up, 420.0)
    assert not over.passed and "is 420mm, over 400mm (IET, vertical" in over.message, over.message
    flat = span(Run, 380.0)
    assert not flat.passed and "is 380mm, over 250mm (IET, horizontal" in flat.message, flat.message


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
            self.port(f"j{k}", getattr(self, f"j{k}_f"), hardware=GX16)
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
        self.port("j", self.j_frame, hardware=GX16)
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
            self.port("J", self.J_frame, hardware=GX16)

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
            self.port(f"e{k}", getattr(self, f"e{k}_f"), hardware=FERRULE_15 if self.far else GX16)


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
        self.port("j", self.j_frame, hardware=GX16)


class High(Part):
    """A carriage whose terminal j and bare frame port p stand 30mm over its top, 80mm apart along x."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 10 * mm)
        self.j_frame = Datum.frame(at=(60 * mm, 0 * mm, 30 * mm), normal="-x")
        self.port("j", self.j_frame, hardware=GX16)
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
        self.port("j", self.j_frame, hardware=JST_VH)
        self.t_frame = Datum.frame(at=(-410 * mm, 0 * mm, ax * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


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


# --- offers against their neighbours (W2 fix E2, fix E's re-review Important 1) ---------------------------------------

class Side(Part):
    """A 12mm 6061 plate, two CF9_4X05 lying on it (axis 2.75mm) from a junction to a ferrule 400mm apart, p at y
    -gap/2 and q at +gap/2."""

    process = "cnc"
    material = "aluminium_6061"
    gap: Length = 12 * mm

    def build(self):
        self.body = Box(900 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        for name, y in (("p", -self.gap / 2), ("q", self.gap / 2)):
            setattr(self, f"{name}j_frame", Datum.frame(at=(200 * mm, y, 2.75 * mm), normal="-x"))
            self.port(f"{name}j", getattr(self, f"{name}j_frame"), hardware=JST_VH)
            setattr(self, f"{name}t_frame", Datum.frame(at=(-200 * mm, y, 2.75 * mm), normal="+x"))
            self.port(f"{name}t", getattr(self, f"{name}t_frame"), hardware=FERRULE_05)


class Wall(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(600 * mm, 6 * mm, 30 * mm)


class SideRun(Assembly):
    """p and q side by side (`two`: else p alone), `gap` mm apart; `wall`: a 6mm wall on the plate whose near face is
    10mm from p's axis, on the side away from q. `paste`: span failures' fixes pasted as printed."""

    gap = 12.0
    two = True
    wall = False
    paste = ""

    def build(self):
        self.base = Side(gap=self.gap * mm)
        if self.wall:
            self.wall_ = Wall().at(0 * mm, (-self.gap / 2 - 13) * mm, 0 * mm)
        vias = {"p": [], "q": []}
        paste_clips(self.paste, self)
        paste_vias(self.paste, self, vias)
        self.p = Cable("CF9_4X05", ends=(self.base.pj, self.base.pt), via=vias["p"])
        if self.two:
            self.q = Cable("CF9_4X05", ends=(self.base.qj, self.base.qt), via=vias["q"])

    def checks(self):
        yield from cables_ok(self, by=[])


def _fixes(rules: dict) -> list:
    """Each failing span's fix, once (a shared span's members print the same one)."""
    out = []
    for k, c in rules.items():
        if k.endswith(": span") and not c.passed and offered(c.message):
            fix = c.message.split(" Its span")[0]
            if fix not in out:
                out.append(fix)
    return out


FIX_WORDS = (": route ", ", or route ", ": declare ", ": share ", ": pick ", ": put a clip", ": bring ", ", or give span=")


def _names_a_fix(message: str) -> bool:
    """Whether a span line that offers no clip says what to do (W2 fix E3: every "No clip offered" names a fix): one of
    the fixes its reasons end with, before the span's own failure."""
    reason = message.split(" Its span")[0]
    return any(w in reason for w in FIX_WORDS)


def _pasted_any_subset_is_clean(cls, **attrs) -> list:
    """Every non-empty subset of the span failures' fixes pasted as printed: it builds, and nothing fails but the span
    of a cable whose fix was left out; a failing span that offers nothing says why. Returns the fixes."""
    import itertools

    rules = _all(build(type("Bench", (cls,), attrs)()))
    for k, c in rules.items():
        if k.endswith(": span") and not c.passed and not offered(c.message):
            assert c.message.startswith("No clip offered for its span") and " along it: " in c.message, c.message
            assert _names_a_fix(c.message), c.message  # W2 fix E3: and what to do about it
    fixes = _fixes(rules)
    for n in range(1, len(fixes) + 1):
        for subset in itertools.combinations(fixes, n):
            after = _all(build(type("Pasted", (cls,), {**attrs, "paste": " ".join(subset)})()))
            unfixed = {k for k, c in rules.items() if k.endswith(": span") and not c.passed and
                       not any(c.message.startswith(f) for f in subset)}
            # sheaths: an apart that failed before the paste is the rig's own (two cables drawn into each other where
            # they are placed), not the paste's: never worse for it
            before = {k for k, c in rules.items() if k.endswith(": apart") and not c.passed}
            worse = {k: c.message for k, c in after.items() if not c.passed and k not in unfixed and k not in before}
            assert not worse, (subset, worse)
    return fixes


def test_a_cables_offer_never_runs_into_the_cable_beside_it():
    """Fix E's re-review Important 1: p and q 8 and 12mm apart. Pasted alone, p's HT_MB4A made q's clear fail (550.9mm³
    into p_c1); pasted together the two offers overlapped (1053 to 2632mm³) and no cables_ok rule noticed. Now any
    subset of what is printed pastes clean, and a line that offers nothing names the cable in the way."""
    for gap in (8.0, 12.0):
        rules = _all(build(type("Bench", (SideRun,), {"gap": gap})()))
        for name in ("p", "q"):
            span = rules[f"cables_ok({name}): span"]
            assert not span.passed, span.message
            if not offered(span.message):
                other = "q" if name == "p" else "p"
                assert f"{other}'s span 0" in span.message and "share one clip for both by hand" in span.message, \
                    span.message
        _pasted_any_subset_is_clean(SideRun, gap=gap)


def test_two_offers_side_by_side_never_overlap_when_both_are_pasted():
    """20mm apart, each cable's offer clears the other cable, but a second clip at p's x would run into p's (an HT_MB4A,
    28mm wide): the second is shifted along its span (within a quarter of its spacing), so both paste together clean,
    their clear rules passing."""
    fixes = _pasted_any_subset_is_clean(SideRun, gap=20.0)
    assert len(fixes) == 2, fixes
    xs = [float(re.search(r"at=xyz\(x=([-\d.]+)\*mm", f)[1]) for f in fixes]
    assert xs[0] == 0 and 0 < abs(xs[1]) <= 400 / 2 / 4, fixes


def test_an_offer_never_runs_into_a_wall_beside_its_cable():
    """Fix E's re-review: a 6mm wall standing 10mm beside p, whose offered HT_MB4A (14mm half-width) ran 526mm³ into it
    while cables_ok passed. Now the offer clears it (a smaller row), or says the wall is in the way; pasted, it passes
    every rule, its clear included."""
    rules = _all(build(type("Bench", (SideRun,), {"two": False, "wall": True})()))
    span = rules["cables_ok(p): span"]
    assert not span.passed, span.message
    if offered(span.message):
        pasted = _all(build(type("Pasted", (SideRun,), {"two": False, "wall": True, "paste": span.message})()))
        assert "cables_ok(p_c1): clear" in pasted, sorted(pasted)
        assert not _failing(pasted), _failing(pasted)
    else:
        assert "wall_" in span.message, span.message


class Mixed(Part):
    """Fix E2's re-review Important 1 (probes/e2/dead_end.py): a 6mm 6061 plate; p a 7mm CF10_4X05C at z 8.2 and q a
    5.5mm CF9_4X05 at z 7.45, `gap` mm apart (12: y -6 and +6), from a junction to a ferrule 400mm apart (`zs`, `t`:
    other heights, another plate; `terms` the junction's and the ferrule's terminals, each holding the cores of the
    cables run on it: W3 fix batch 7, as `cable-fit` reads them with no current known)."""

    process = "cnc"
    material = "aluminium_6061"
    gap: Length = 12 * mm
    zs = (8.2, 7.45)
    t = 6.0
    terms = (JST_VH, FERRULE_05)  # 0.5mm² cores

    def build(self):
        self.body = Box(900 * mm, 200 * mm, self.t * mm).at(0 * mm, 0 * mm, -self.t * mm)
        for name, y, z in (("p", -self.gap / 2, self.zs[0]), ("q", self.gap / 2, self.zs[1])):
            setattr(self, f"{name}j_frame", Datum.frame(at=(200 * mm, y, z * mm), normal="-x"))
            self.port(f"{name}j", getattr(self, f"{name}j_frame"), hardware=self.terms[0])
            setattr(self, f"{name}t_frame", Datum.frame(at=(-200 * mm, y, z * mm), normal="+x"))
            self.port(f"{name}t", getattr(self, f"{name}t_frame"), hardware=self.terms[1])


class MixedRun(SideRun):
    """`SideRun` on `Mixed`: p the 7mm cable, q the 5.5mm one (`two`: else p alone; `wall` as `SideRun`'s; `plate` and
    `specs`: another plate, other cables)."""

    plate = Mixed
    specs = ("CF10_4X05C", "CF9_4X05")

    def build(self):
        self.base = self.plate(gap=self.gap * mm)
        if self.wall:
            self.wall_ = Wall().at(0 * mm, (-self.gap / 2 - 13) * mm, 0 * mm)
        vias = {"p": [], "q": []}
        paste_clips(self.paste, self)
        paste_vias(self.paste, self, vias)
        self.p = Cable(self.specs[0], ends=(self.base.pj, self.base.pt), via=vias["p"])
        if self.two:
            self.q = Cable(self.specs[1], ends=(self.base.qj, self.base.qt), via=vias["q"])


def test_a_proposal_whose_spans_meet_an_earlier_offer_moves_on_and_pastes_clean():
    """Fix E2's re-review Important 1: p is offered an HT_MB4A at x 0; q's HT_MB4A at x 25 overlapped it, so its HT_MB2
    was taken there, whose spans bend q into p's clip: q's line was withheld ("paste that line first, then build again:
    span offers round it") and, p's line pasted, said "its spans pass into p_c1" with no fix, though an HT_MB4A 30mm
    along passes every rule. Each place's spans are read before it is taken: q's offer moves on, both lines (and either
    alone) paste clean, and with p's pasted q's line still offers a clip that pastes clean."""
    fixes = _pasted_any_subset_is_clean(MixedRun)
    assert len(fixes) == 2, fixes
    rules = _all(build(type("Pasted", (MixedRun,), {"paste": fixes[0]})()))
    span = rules["cables_ok(q): span"]
    assert not span.passed and offered(span.message) == 1, span.message
    both = fixes[0] + " " + span.message.split(" Its span")[0]
    assert not _failing(_all(build(type("Pasted", (MixedRun,), {"paste": both})()))), both


# --- fix E's re-review minors (W2 fix E2)----------------------------------------------------------------------------

def test_a_shared_spans_fix_says_to_paste_it_once():
    """m2: each member's line prints the one clip; pasted from each, its Clip line was a build error ('a_b_c1' is
    already defined): the line says to paste it once."""
    rules = _all(build(SharedRun()))
    for name in ("c1", "c2"):
        message = rules[f"cables_ok({name}): span"].message
        assert "). Every member's span line prints this fix: paste it once. Its span 1" in message, message


class Twice(Assembly):
    """One Sub class placed twice; the cable runs over the first's base, so its clip goes in Sub's build()."""

    def build(self):
        self.sub = Sub()
        self.sub2 = Sub().at(0 * mm, 400 * mm, 0 * mm)
        self.sp = Cable("CF10_4G15C", ends=(self.sub.j, self.sub.t))

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_proposal_in_a_class_placed_twice_says_every_instance_gets_it():
    """m3: "in Sub's build(): self.sp_c1 = Clip(...)" adds the clip, and its mount, to every Sub: the line says so."""
    span = _all(build(Twice()))["cables_ok(sp): span"]
    assert span.message.startswith("fix: add a clip on sub.base's +z face, in Sub's build() (every Sub gets it: the "
                                   "class is placed 2 times): self.sp_c1 = Clip("), span.message


THREE_AXIS = 4.7 + clr.bundle_d([5.5] * 3) / 2  # three CF9_4X05 in an HT_MB4A


class ThreePosts(Part):
    """A 1000mm 6061 plate, posts at each end, three cables' terminals 6mm apart across, at three's bundle axis."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(1000 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.post_j = Box(10 * mm, 60 * mm, 40 * mm).at(405 * mm, 0 * mm, 0 * mm)
        self.post_t = Box(10 * mm, 60 * mm, 40 * mm).at(-405 * mm, 0 * mm, 0 * mm)
        for k, y in ((1, -6), (2, 0), (3, 6)):
            setattr(self, f"j{k}_f", Datum.frame(at=(400 * mm, y * mm, THREE_AXIS * mm), normal="-x"))
            self.port(f"j{k}", getattr(self, f"j{k}_f"), hardware=JST_VH)
            setattr(self, f"t{k}_f", Datum.frame(at=(-400 * mm, y * mm, THREE_AXIS * mm), normal="+x"))
            self.port(f"t{k}", getattr(self, f"t{k}_f"), hardware=FERRULE_05)


class Detour(Assembly):
    """c1 and c2 through a then b (400mm apart, their span over IET's 250mm); c3 through a, then m (50mm aside), then
    b: it passes both a and b but runs another way between them."""

    paste = ""

    def build(self):
        self.base = ThreePosts()
        self.a = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=200 * mm, y=0 * mm), along="x", fix="screw")
        self.b = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-200 * mm, y=0 * mm), along="x", fix="screw")
        self.m = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=60 * mm), along="x", fix="screw")
        vias = {"c1": [self.a, self.b], "c2": [self.a, self.b], "c3": [self.a, self.m, self.b]}
        paste_clips(self.paste, self)
        paste_vias(self.paste, self, vias)
        for k in (1, 2, 3):
            setattr(self, f"c{k}", Cable("CF9_4X05", ends=(getattr(self.base, f"j{k}"), getattr(self.base, f"t{k}")),
                                         via=vias[f"c{k}"]))

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_cable_through_both_clips_by_another_way_is_no_member_of_their_span():
    """m4: c3 passes a and b but not one after the other, so it runs no part of the span a to b: c1 and c2 get one
    clip for their bundle (it blocked the offer, "c3 passes both its clips but not one after the other"), pasted
    clean."""
    rules = _all(build(Detour()))
    for name in ("c1", "c2"):
        span = rules[f"cables_ok({name}): span"]
        assert not span.passed and offered(span.message) == 1, span.message
        assert span.message.startswith("fix: add one clip for the bundle c1 and c2 share"), span.message
        assert "c3" not in span.message.split(" Its span")[0], span.message
    pasted = _all(build(type("Pasted", (Detour,), {"paste": rules["cables_ok(c1): span"].message})()))
    assert not _failing(pasted), _failing(pasted)


def test_a_span_over_a_t_slot_says_its_nearest_is_an_edge():
    """m5: a cable on T-slot clips up an HFS5-2020's slot: under its middle the extrusion's nearest point is a slot
    lip, an edge; the line says so (it said "no face under it within its clip's axis height", though the cable is
    within reach) and names the fix."""
    from aicad.kits.cnc.frame import Extrusion

    class Blk(Part):
        process = "cnc"
        material = "aluminium_6061"
        top = False

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.p_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm if self.top else 10 * mm),
                                       normal="-z" if self.top else "+z")
            self.port("p", self.p_frame, hardware=JST_VH if self.top else FERRULE_05)

    class Upright(Assembly):
        def build(self):
            self.ext = Extrusion("HFS5-2020", length=1000 * mm)
            self.a = Clip("MISUMI_HFCN5", on=self.ext, face="+x", at=xyz(y=0 * mm, z=900 * mm), along="z")
            self.b = Clip("MISUMI_HFCN5", on=self.ext, face="+x", at=xyz(y=0 * mm, z=100 * mm), along="z")
            self.hi = type("Hi", (Blk,), {"top": True})().at(24 * mm, 0 * mm, 1010 * mm)
            self.lo = Blk().at(24 * mm, 0 * mm, -20 * mm)
            self.c = Cable("CF9_4X05", ends=(self.hi.p, self.lo.p), via=[self.a, self.b])

        def checks(self):
            yield from cables_ok(self, by=[])

    span = _all(build(Upright()))["cables_ok(c): span"]
    assert not span.passed and offered(span.message) == 0, span.message
    assert "the nearest of ext under it is an edge (a slot's lip, or a corner)" in span.message and \
        "put a clip on it by hand (a T-slot clip on its slot), or route it over a face" in span.message, span.message


def test_a_proposals_step_is_sourced():
    """m7: the 5mm a proposal's places are apart is a Factor on aicad's proposal source, not a bare number."""
    assert clr.STEP.value == 5.0 and clr.STEP.source is clr.AICAD_PROPOSAL
    assert "every 5mm" in clr.AICAD_PROPOSAL.title + " " + str(clr.AICAD_PROPOSAL)


class Thin(Part):
    """`Base` 4mm thick: an M3 tapped into it engages 4mm, over 1·d but under 2·d in aluminium (short-engagement)."""

    process = "cnc"
    material = "aluminium_6061"
    run: Length = 450 * mm

    def build(self):
        self.body = Box(900 * mm, 200 * mm, 4 * mm).at(0 * mm, 0 * mm, -4 * mm)
        self.j_frame = Datum.frame(at=(self.run - 150 * mm, 0 * mm, AXIS * mm), normal="-x")
        self.port("j", self.j_frame, hardware=GX16)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, AXIS * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_15)


def test_a_proposal_prefers_a_row_that_warns_nothing_and_names_what_a_row_warns():
    """m1: on 4mm 6061 the default HT_MB4A screwed would warn short-engagement once pasted (the line never said so): a
    row that warns nothing there is offered instead, and pasted no rule warns. And `warnings_of` reads what the rules
    warn: the HT_MB4A screwed into 4mm 6061 warns short-engagement."""
    span = _rules(base_class=Thin)["span"]
    assert not span.passed and offered(span.message) == 1, span.message
    assert "it will warn" not in span.message, span.message
    pasted = _all(build(type("Pasted", (Run,), {"base_class": Thin, "paste": span.message})()))
    assert not _failing(pasted), _failing(pasted)
    assert not {k: c.warns for k, c in pasted.items() if c.warns}, {k: c.message for k, c in pasted.items() if c.warns}
    case = clr.ClipCase("cnc", 4.0, bundle=9.0, material="aluminium_6061")
    assert clr.warnings_of(CLIPS["HT_MB4A"], "screw", case) == ("short-engagement",)
    assert clr.warnings_of(CLIPS["HT_MB4A"], "screw", clr.ClipCase("cnc", 12.0, bundle=9.0,
                                                               material="aluminium_6061")) == ()


# --- fix E2's re-review minors (W2 fix E3) ----------------------------------------------------------------------------

class Flat(Part):
    """A 12mm 6061 plate, a CF9_4X05's terminals 400mm apart lying on it (axis 2.75mm) at y 0."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(900 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.j_frame = Datum.frame(at=(200 * mm, 0 * mm, 2.75 * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_VH)
        self.t_frame = Datum.frame(at=(-200 * mm, 0 * mm, 2.75 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class FlatSub(Assembly):
    def build(self):
        self.base = Flat()
        self.port("j", self.base.j)
        self.port("t", self.base.t)


def test_a_withheld_line_names_the_face_under_the_cable_not_the_first_host_tried():
    """E2's re-review minor 4: the plate in a sub-assembly, the cable and a wall 6mm beside it at the root: the wall's
    side face (the cable's own assembly's) was tried first, and the line said "its HT_MB4A on wall_ would run into
    sub.base ...: route the cable further from sub.base", the plate under the cable. The reason given is the face under
    the cable's (looking up)."""

    class Bench(Assembly):
        def build(self):
            self.sub = FlatSub()
            self.wall_ = Wall().at(0 * mm, -9 * mm, 0 * mm)
            self.p = Cable("CF9_4X05", ends=(self.sub.j, self.sub.t))

        def checks(self):
            yield from cables_ok(self, by=[])

    span = _all(build(Bench()))["cables_ok(p): span"]
    assert not span.passed and offered(span.message) == 0, span.message
    assert "on sub.base would run into wall_" in span.message and "route the cable further from wall_" in \
        span.message, span.message
    assert "on wall_" not in span.message, span.message


def test_no_rows_axis_reaching_the_cable_names_a_fix():
    """E2's re-review minor 6 (E's m7): the cable passes a printed pad's HT_RB20 (its axis 15mm up), then runs 336mm on
    over a 6061 plate 15mm below it: the plate is within the nearest clip's reach, but no machined part's row reaches,
    and the line says so with the fix."""

    class Plate(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(350 * mm, 100 * mm, 6 * mm).at(-75 * mm, 0 * mm, -6 * mm)
            self.t_frame = Datum.frame(at=(-200 * mm, 0 * mm, 15 * mm), normal="+x")
            self.port("t", self.t_frame, hardware=FERRULE_05)

    class Pad(Part):
        process = "fdm"
        material = "petg"

        def build(self):
            self.body = Box(80 * mm, 40 * mm, 6 * mm).at(20 * mm, 0 * mm, -6 * mm)
            self.post = Box(10 * mm, 40 * mm, 30 * mm).at(55 * mm, 0 * mm, 0 * mm)
            self.j_frame = Datum.frame(at=(50 * mm, 0 * mm, 15 * mm), normal="-x")
            self.port("j", self.j_frame, hardware=JST_VH)

    class Bench(Assembly):
        def build(self):
            self.base = Plate()
            self.pad = Pad().at(150 * mm, 0 * mm, 0 * mm)
            self.a = Clip("HT_RB20", on=self.pad, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")
            self.p = Cable("CF9_4X05", ends=(self.pad.j, self.base.t), via=[self.a])

        def checks(self):
            yield from cables_ok(self, by=[])

    span = _all(build(Bench()))["cables_ok(p): span"]
    assert not span.passed and offered(span.message) == 0, span.message
    assert "no row's axis reaches the cable on base there within 2mm: bring the span within a clip's reach (route it " \
        "along a face, give it a stand-off, or move its ends down), or declare a clip on it yourself" in span.message, \
        span.message


def test_a_withheld_line_names_the_cable_beside_it_over_a_clip_at_its_nearest_place():
    """W2 fix E3 (found by the E2 re-review's side-by-side sweep, run again): two 9mm cables 6mm apart on 6061, p lying
    on the plate, q at an HT_MB4A's axis: p is offered a clip, q none ("share one clip for both by hand"). With p's
    pasted, q's line named p's clip, met at the nearest place ("declare a clip by hand where one clears it"), though p
    itself, along the run, blocks every place: the line names the cable beside it and the fix that works for that."""
    plate = type("Close", (Mixed,), {"zs": (4.5, 9.2), "terms": (GX16, FERRULE_15)})  # 1.5mm² cores
    attrs = {"plate": plate, "specs": ("CF10_4G15C", "CF10_4G15C"), "gap": 6.0}
    fixes = _pasted_any_subset_is_clean(MixedRun, **attrs)
    assert len(fixes) == 1 and "self.p_c1 = Clip(" in fixes[0], fixes
    span = _all(build(type("Pasted", (MixedRun,), {**attrs, "paste": fixes[0]})()))["cables_ok(q): span"]
    assert not span.passed and offered(span.message) == 0, span.message
    assert "would run into p's span 0" in span.message and "share one clip for both by hand" in span.message, \
        span.message
