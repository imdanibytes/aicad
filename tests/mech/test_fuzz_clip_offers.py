"""Fuzzing the rows W2's clip rules offer (W2 fix D; fix A's re-review Important and m4), read by the real rules.

A bench: a host of random process, material, thickness, width and temperature, a random catalogue clip on its top
face (fixed by a fixing it takes), one to three cables through it, their far ends level with it or well below it (a
span that hangs). Every fix a refusal, a failure or a warning names (a row, with the `fix=` printed beside it; the
row's own `fix=` or `tie=`) is built as printed in the same place, and the rule that named it passes there (without
the same warning, for a warning's fix), read by `cables_ok`'s own rules after a fresh build, never by the helper that
chose it (`clip_rules.passes`); another row passes every rule there, the row itself fixed or tied otherwise fails no
rule it passed (fix D's re-review m1: a fit's offer never fails its mount).

A span over its limit between two such clips (W2 fix E): its printed fix pasted as text, the spans and the offered
clips' rules all pass (their clear among them: W2 fix E2), nothing that passed fails, and the offered clips warn only
what their line says they will."""
import re

from hypothesis import event, example, given
from hypothesis import strategies as st

from aicad import Assembly, Box, Datum, Length, Part, build, mm, xyz
from aicad.kits.wiring import CLIPS, FERRULE_15, JST_XH, Cable, Clip, TieSpec, cables_ok
from aicad.kits.wiring.cable_checks import ClipRule
from aicad.kits.wiring.clip_rules import FIXED

from tests.mech.test_spans import _names_a_fix, offered, paste_clips, paste_vias

CABLES = {"9": "CF10_4G15C", "7": "CF10_4X05C", "5.5": "CF9_4X05"}
HOSTS = (("cnc", "aluminium_6061"), ("fdm", "petg"), ("fdm", "pla"))
ROW = r"[A-Z][A-Z0-9_]+"


def _fixes(spec) -> list:
    """The fixings a row takes at its `Clip` line (its family's default first)."""
    if spec.family not in FIXED:
        return [None]
    out = [None]
    if spec.adhesive is not None:
        out.append("adhesive")
    if spec.fixing is not None:
        out.append("screw")
    if spec.adhesive is not None and spec.fixing is not None:
        out.append("both")
    return out


def _host(process: str, material: str, t: float, w: float, temp: float | None, drop: float):
    attrs = {"process": process, "material": material, "t": t * mm, "__annotations__": {"t": Length}}
    if temp is not None:
        attrs["service_temp"] = temp

    def build_(self):
        self.body = Box(400 * mm, w * mm, self.t).at(0 * mm, 0 * mm, -self.t)
        for i, y in enumerate((-10, 0, 10)):
            setattr(self, f"t{i}_frame", Datum.frame(at=(-190 * mm, y * mm, 20 * mm), normal="+x"))
            self.port(f"t{i}", getattr(self, f"t{i}_frame"), hardware=FERRULE_15)
            setattr(self, f"j{i}_frame", Datum.frame(at=(190 * mm, y * mm, drop * mm), normal="-x"))
            self.port(f"j{i}", getattr(self, f"j{i}_frame"), hardware=JST_XH)

    attrs["build"] = build_
    return type("Host", (Part,), attrs)


def _bench(host, row: str, fix, tie, ods) -> dict:
    """The bench built fresh: `(errors, {rule: result})`."""
    def build_(self):
        self.base = host()
        self.c = Clip(row, on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix=fix, tie=tie)
        for i, od in enumerate(ods):
            setattr(self, f"cable{i}", Cable(CABLES[od], ends=(getattr(self.base, f"j{i}"),
                                                               getattr(self.base, f"t{i}")), via=[self.c]))

    def checks(self):
        yield from (d for d in cables_ok(self, by=[]) if isinstance(d, ClipRule))

    result = build(type("Bench", (Assembly,), {"build": build_, "checks": checks})())
    errors = [d.message for d in result.diagnostics if d.level == "error"]
    return errors, {c.name.removeprefix("cables_ok(c): "): c for c in result.checks}


def offers(message: str, row: str, fix, tie) -> list:
    """`(row, fix, tie)` for each fix a message names, as printed: "(ROW)", "(ROW, fix="screw")", "ROW (20mm)" or
    "ROW with TIE (50mm)" (the next row that fits), "(ROW: 0.5mm to 2.5mm)" (an edge clip), a bare `fix="..."` (this
    row so fixed) and `tie="..."` (this row with that tie). A row named takes its family's default fixing and tie."""
    found = []
    pattern = rf'\(({ROW})(?:, fix="(\w+)")?\)|(?<![\w"])({ROW})(?: with {ROW})? \(\d|\(({ROW}): [\d.]+mm to'
    for m in re.finditer(pattern, message):
        name = m[1] or m[3] or m[4]
        if name in CLIPS and name != row:
            found.append((name, m[2] if m[1] else None, None))
    found += [(row, f, tie) for f in re.findall(r'(?<!, )fix="(\w+)"', message)]
    found += [(row, fix, t) for t in re.findall(r'tie="(\w+)"', message)]
    return found


SMALL = TieSpec("SMALL_TIE", 2.4 * mm, 1.0 * mm, bundle=(1.0 * mm, 6.0 * mm), source="a fuzz tie")  # closes 1 to 6mm


def _takes_a_tie(spec) -> bool:
    return spec.seat == "rests" and not (spec.loop is not None and spec.bundle is not None)


@given(st.sampled_from(sorted(CLIPS)), st.integers(0, 3), st.booleans(), st.sampled_from(HOSTS),
       st.sampled_from([1.0, 2.0, 3.0, 3.5, 4.0, 6.0, 12.0, 25.0]), st.sampled_from([1.5, 2.0, 3.0, 20.0, 120.0]),
       st.sampled_from([None, 70.0]), st.sampled_from([20.0, -300.0]),
       st.lists(st.sampled_from(sorted(CABLES)), min_size=1, max_size=3))
@example("RICHCO_N4", 0, False, HOSTS[0], 3.5, 120.0, None, 20.0, ["9"])  # fits: not RICHCO_N6 (M4 in 3.5mm)
@example("TIE_SLOT", 0, False, HOSTS[0], 3.5, 120.0, None, 20.0, ["5.5"])  # refused: not HT_MB2, tapped 3.5mm
@example("HT_6D15", 0, False, HOSTS[1], 4.0, 120.0, None, 20.0, ["5.5"])  # refused on FDM: not RICHCO_N4's insert
@example("HT_MB3A", 1, False, HOSTS[0], 12.0, 120.0, None, 20.0, ["9", "9", "9"])  # load: a larger base, fix="both"
@example("HT_MB3A", 1, False, HOSTS[0], 12.0, 120.0, None, -300.0, ["5.5"])  # hang: fix="both", a screw base
@example("HT_MB5A", 0, False, HOSTS[0], 12.0, 120.0, 70.0, 20.0, ["5.5"])  # temperature: HT_MB3APT_A, a screw base
@example("HT_MB4A", 1, False, HOSTS[0], 12.0, 20.0, None, 20.0, ["5.5"])  # footprint off the face: a smaller base
@example("HT_EC1640", 0, False, HOSTS[0], 60.0, 1.0, None, 20.0, ["5.5"])  # edge outside: HT_156_01546
@example("HT_MB4A", 2, True, HOSTS[0], 12.0, 120.0, None, 20.0, ["9"])  # tie: tie="HT_T50R"
@example("MISUMI_HFCN5", 0, False, HOSTS[0], 12.0, 120.0, None, 20.0, ["5.5"])  # off an extrusion
@example("TIE_SLOT", 0, True, HOSTS[1], 6.0, 20.0, None, 20.0, ["5.5", "9"])  # W2 fix E2: not tie="HT_T50R", whose
# 5mm slots run off the 20mm face
def test_every_offered_fix_passes_the_rule_that_offered_it(row, fix_i, small, host, t, w, temp, drop, ods):
    fixes = _fixes(CLIPS[row])
    fix = fixes[fix_i % len(fixes)]
    tie = SMALL if small and _takes_a_tie(CLIPS[row]) else None
    Host = _host(*host, t, w, temp, drop)
    errors, rules = _bench(Host, row, fix, tie, ods)
    said = []  # (rule or None for a refusal, warning code or None, message)
    if errors:
        said += [(None, None, e) for e in errors if "no planar face" not in e]
    else:
        said += [(name, r.warns if r.passed else None, r.message) for name, r in rules.items()
                 if name != "hold" and (not r.passed or r.warns is not None)]
    failing = {name for name, r in rules.items() if not r.passed}
    for rule, code, message in said:
        found = offers(message, row, fix, tie)
        event(f"{rule or 'refused'}: {code or 'fails'}{'' if found else ', nothing to build'}")
        for other in found:
            got_errors, got = _bench(Host, *other, ods)
            assert not got_errors, (row, fix, rule, message, other, got_errors)
            result = got[rule or "mount"]
            assert result.passed, (row, fix, message, other, result.message)
            if code is not None:
                assert result.warns != code, (row, fix, message, other, result.message)
            # fix D's re-review m1: another row passes every rule there (an offer for its fit never fails its mount);
            # the row itself fixed or tied otherwise fails no rule it passed, and none at all where the bench was
            # refused (nothing passed: fix E's re-review m6, the refusal's same-row offer was exempt)
            worse = {name: r.message for name, r in got.items() if name != "hold" and not r.passed and (
                other[0] != row or errors or name not in failing)}
            assert not worse, (row, fix, rule, message, other, worse)


# --- span proposals (W2 fix E: T8 I1, I2, m2; fix D's re-review Important 1) -----------------------------------------

def _long_host(process: str, material: str, t: float, w: float, temp: float | None, axis: float):
    """A 900mm host `w` wide and `t` thick, its terminals 5mm either side of y 0 at each end, `axis` over its top."""
    attrs = {"process": process, "material": material}
    if temp is not None:
        attrs["service_temp"] = temp

    def build_(self):
        self.body = Box(900 * mm, w * mm, t * mm).at(0 * mm, 0 * mm, -t * mm)
        for i, y in enumerate((-5, 0, 5)):
            setattr(self, f"j{i}_frame", Datum.frame(at=(420 * mm, y * mm, axis * mm), normal="-x"))
            self.port(f"j{i}", getattr(self, f"j{i}_frame"), hardware=JST_XH)
            setattr(self, f"t{i}_frame", Datum.frame(at=(-420 * mm, y * mm, axis * mm), normal="+x"))
            self.port(f"t{i}", getattr(self, f"t{i}_frame"), hardware=FERRULE_15)

    attrs["build"] = build_
    return type("LongHost", (Part,), attrs)


def _span_bench(host, row: str, fix, ods, paste: str = ""):
    """Two clips of `row` 600mm apart on the host's top, each cable through both (alternate ones the other way); the
    span between them over IET's 250mm. `paste`: a span failure's fix pasted as printed. `(errors, {check: result})`."""
    def build_(self):
        self.base = host()
        self.a = Clip(row, on=self.base, face="+z", at=xyz(x=300 * mm, y=0 * mm), along="x", fix=fix)
        self.b = Clip(row, on=self.base, face="+z", at=xyz(x=-300 * mm, y=0 * mm), along="x", fix=fix)
        vias = {f"cable{i}": [self.a, self.b] if i % 2 == 0 else [self.b, self.a] for i in range(len(ods))}
        paste_clips(paste, self)
        paste_vias(paste, self, vias)
        for i, od in enumerate(ods):
            j, t = getattr(self.base, f"j{i}"), getattr(self.base, f"t{i}")
            setattr(self, f"cable{i}", Cable(CABLES[od], ends=(j, t) if i % 2 == 0 else (t, j),
                                             via=vias[f"cable{i}"]))

    def checks(self):
        yield from cables_ok(self, by=[])

    result = build(type("SpanBench", (Assembly,), {"build": build_, "checks": checks})())
    errors = [d.message for d in result.diagnostics if d.level == "error"]
    return errors, {c.name: c for c in result.checks}


@given(st.sampled_from(sorted(CLIPS)), st.integers(0, 3), st.sampled_from(HOSTS),
       st.sampled_from([2.0, 3.5, 4.0, 6.0, 12.0]), st.sampled_from([12.0, 15.0, 20.0, 120.0]),
       st.sampled_from([None, 70.0]), st.lists(st.sampled_from(sorted(CABLES)), min_size=1, max_size=3))
@example("RICHCO_N6", 0, HOSTS[0], 3.5, 120.0, None, ["7"])  # fix D's re-review: not RICHCO_N6's M4 in 3.5mm
@example("HT_MB3A", 0, HOSTS[0], 12.0, 15.0, None, ["9"])  # T8 I2: not an MB3A's 19mm footprint on a 15mm face
@example("HT_MB4A", 2, HOSTS[0], 12.0, 120.0, None, ["9", "9"])  # T8 I1: one clip for the bundle, in both vias
@example("TIE_SLOT", 0, HOSTS[1], 6.0, 120.0, None, ["5.5", "7", "9"])  # a printed host: a tie slot for three
def test_every_offered_span_clip_passes_every_rule_when_pasted(row, fix_i, host, t, w, temp, ods):
    """A span over its limit between two clips its cables pass: its printed fix pasted as text builds, every member's
    span passes, the offered clips' rules (fits, tie, mount, adhesive) all pass, and no rule that passed before fails;
    where nothing is offered, the line says why and names a fix (W2 fix E3), and a shared span is never offered one
    clip per member."""
    spec = CLIPS[row]
    fixes = _fixes(spec)
    fix = fixes[fix_i % len(fixes)]
    from aicad.kits.wiring import clip_rules as clr

    D = clr.bundle_d([float(od) for od in ods])
    Host = _long_host(*host, t, w, temp, clr.clip_axis(spec, D))
    errors, before = _span_bench(Host, row, fix, ods)
    if errors:
        event("the clips refused")
        return
    spans = {name: r for name, r in before.items() if name.endswith(": span")}
    message = spans["cables_ok(cable0): span"].message
    if spans["cables_ok(cable0): span"].passed:
        event("no span over its limit")
        return
    if not offered(message):
        event("no clip offered")
        assert message.startswith("No clip offered for its span") and ": " in message, message
        assert _names_a_fix(message), message  # W2 fix E3: every "No clip offered" names a fix
        if len(ods) > 1 and "share" in message.split(" Its span")[0]:
            assert "share a clip by hand" in message, message
        return
    event(f"offered {'for a bundle' if len(ods) > 1 else 'for one cable'}")
    if len(ods) > 1:  # one clip for the bundle: the same lines in every member's failure
        texts = {r.message.split(" (checked:")[0] for name, r in spans.items()}
        assert len(texts) == 1, texts
    got_errors, after = _span_bench(Host, row, fix, ods, message)
    assert not got_errors, (message, got_errors)
    new = {name.split("(")[1].split(")")[0] for name in after if name not in before}
    assert new, (message, sorted(after))
    worse = {name: r.message for name, r in after.items() if not r.passed and (
        name.endswith(": span") or any(f"cables_ok({n}): " in name for n in new) and not name.endswith(": hold")
        or (name in before and before[name].passed))}
    assert not worse, (message, worse)
    # W2 fix E2 (fix E's re-review m1): a pasted clip's rules warn only what its line said they will
    fix_text = message.split(" Its span")[0]
    unsaid = {name: r.warns for name, r in after.items() if r.warns and any(f"cables_ok({n}): " in name for n in new)
              and f"it will warn {r.warns} there" not in fix_text}
    assert not unsaid, (message, unsaid)
