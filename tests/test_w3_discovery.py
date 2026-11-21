"""W3's discovery (spec §10.5, plan Task 10): `aicad help electrics` and its MCP resource, `--find` leading to it, the
catalogue finding each new kind first, `docs/guide/electrics.md` with every example built (and each rule failing on
its change), the skills' lines, every W3 code present and described in the main spec §4.2, and every refusal W3 added
naming its fix. The page's numbers are read from the code that applies them; the quotes below are about substance
(rule names, codes, the sources), never the exact prose of a message another batch may reword."""
import contextlib
import io
import re
from pathlib import Path

import pytest

from aicad import A, Assembly, Box, Datum, Part, Power, V, W, build, mm, s
from aicad.cli import main
from aicad.errors import AicadError
from aicad.guides import code_blocks
from aicad.help_find import find
from aicad.help_pages import TOPICS, help_index_text, topic_text
from aicad.kits import mech
from aicad.kits.cnc import GRBL
from aicad.parts import Cable, electrics_ok
from aicad.electrics import elec_help as eh
from aicad.electrics.circuits import circuits
from aicad.kits.devices.device_catalogue import SWITCHES
from aicad.parts.help import cables_text
from tests.w3_fixtures import FIXTURE, Junction, Load, Src
from tests.w3_trips_bed import bed

REPO = Path(__file__).parent.parent
GUIDE = REPO / "docs" / "guide" / "electrics.md"
SPEC = REPO / "docs" / "superpowers" / "specs" / "2026-09-26-aicad-design.md"
SKILLS = REPO / "src" / "aicad" / "skills"
HEADINGS = eh.HEADINGS
W3_CODES = ("bad-power", "cable-fit", "cable-current", "limit-no", "driver-current")


def _cli(*argv) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        assert main(list(argv)) == 0
    return out.getvalue()


def _flat(text: str) -> str:
    return " ".join(text.split())


# --- the catalogue ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("query, kind, rows", [
    ("limit switch", "limit_switch", ("SS-5GL", "D2HW_ROLLER", "LJ12A3-4-Z/BX")),
    ("endstop", "limit_switch", ("D2F-L",)),
    ("psu", "power_supply", ("LRS-350-48", "RSP-500-48")),
    ("driver", "stepper_driver", ("DM556", "DM556T")),
    ("speed controller", "speed_controller", ("KIT_GOVERNOR_500W",)),
    ("terminal block", "socket", ("PT_25", "KF301_508")),
])
def test_the_catalogue_lists_each_kind_first(query, kind, rows):
    lines = [line for line in _cli("catalog", query).splitlines() if not line.startswith("warning:")]
    assert lines[0].startswith(f"{kind} "), lines[0][:80]
    text = "\n".join(lines)
    for row in rows:
        assert row in text, (query, row)
    first = [line.split()[0] for line in lines if re.match(r"[a-z_]+ \S", line)]
    assert first[0] == kind and first.index(kind) == 0
    # the kind's rows are one block at the top, before any other kind's
    block = [k for k in first if k == kind]
    assert first[:len(block)] == block


# --- the page --------------------------------------------------------------------------------------------------------


def test_help_electrics_is_a_topic_and_prints_each_section():
    names = [name for name, _, _ in TOPICS]
    assert names.index("electrics") == names.index("clips") + 1
    text = _cli("help", "electrics").rstrip("\n")
    assert text == eh.electrics_text() == topic_text("electrics")
    lines = text.splitlines()
    for heading in HEADINGS:
        assert heading in lines, heading  # a heading is a line of its own, not indented (--find ranks it)
    assert [lines.index(h) for h in HEADINGS] == sorted(lines.index(h) for h in HEADINGS)
    assert all(len(line) <= 120 for line in lines), [line for line in lines if len(line) > 120]
    assert "electrics" in help_index_text() and "docs/guide/electrics.md" in text


@pytest.mark.parametrize("words", [["homing"], ["power budget"], ["endstop"], ["limit switch"], ["psu"], ["supply"],
                                   ["driver"], ["ampacity"], ["terminal block"], ["volt drop"]])
def test_find_leads_to_the_page(words):
    hits = find(words, limit=None)["hits"]
    assert "help electrics" in [h["source"] for h in hits], words


@pytest.mark.parametrize("words, first", [(["homing"], "help cnc.Homing"), (["power", "budget"], "help electrics"),
                                          (["power budget"], "help electrics")])
def test_find_names_the_page_first(words, first, capsys):
    """"homing" names the CNC kit's `cnc.Homing` first since every kit's names are searched (kit help, 2026-11-17),
    with the electrics page among the next."""
    assert main(["help", "--find", *words]) == 0
    hits = [m for m in (re.match(r"^(.+?):(\d+)  ", line) for line in capsys.readouterr().out.splitlines()[2:]) if m]
    assert hits and hits[0].group(1) == first, [h.group(1) for h in hits[:4]]
    assert "help electrics" in [h.group(1) for h in hits[:4]]


def test_the_mcp_serves_the_page():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import ELECTRICS_URI, INSTRUCTIONS, create_server

    assert ELECTRICS_URI == "aicad://reference/electrics"
    [served] = list(anyio.run(create_server().read_resource, ELECTRICS_URI))
    assert served.content == eh.electrics_text() and ELECTRICS_URI in INSTRUCTIONS
    guide = (REPO / "docs" / "guide" / "claude-code.md").read_text(encoding="utf-8")
    assert ELECTRICS_URI in guide


def test_the_pages_numbers_are_the_codes():
    """Every figure the page prints is read from the code or the rows that apply it."""
    from aicad.kits.mech.kernel import trips_measured as kt
    from aicad.electrics import ampacity as amp
    from aicad.electrics.electrics_ok import MARGIN
    from aicad.kits.devices.device_catalogue import DRIVERS

    text = _flat(eh.electrics_text())
    assert eh.HARD_STOP_ROOM == kt.ROOM and f"plus {kt.ROOM:g}mm" in text
    assert eh.SPREAD == pytest.approx(1.1 * 1.1) and f"{eh.SPREAD:g} x sn x k" in text
    assert eh.PRINTED == 0.4 and "0.4" in eh.tr.OMRON_GENERAL.where
    assert MARGIN == 0.2 and "20% by default" in text
    assert DRIVERS["DM556"].share == 0.67 and "share=0.67" in text
    assert f"{eh.hm.SEEK_SPEED * 60:g}mm/min" in text and eh.hm.SEEK_SPEED * 60 == pytest.approx(500)
    assert eh.rapid_d() == pytest.approx(5.0) and eh.seek_d() == pytest.approx((500 / 60) ** 2 / 2000)
    for t, f in amp.AMBIENT_FACTORS.items():
        assert f"{t}°C {f:g}" in text
    for sec, a in amp.VDE_GROUP2.items():
        assert f"{sec:g}mm² {a:g}A" in text
    assert f"{amp.GROUPED_TWO:g} where another cable" in text
    for name in eh.TABLE_ROWS:
        row = SWITCHES[name]
        assert eh.head_on_room(name) == pytest.approx(0.9 * row.ot - 2 * row.op_tol)
        assert eh.head_on_room(name, 0.4) == pytest.approx(0.9 * row.ot - 2 * (row.op_tol + 0.4))
        assert eh.dog_flat(name, eh.rapid_d()) == pytest.approx(row.op_tol + 5.0)
        assert re.search(rf"{re.escape(name)} +{row.ot:g} +{row.md:g} +{eh.head_on_room(name):.2f}mm", text), name
    # "every head-on lever fails at rapid": every lever and plunger row of the catalogue, slotted or printed
    levers = [n for n, r in SWITCHES.items() if r.family in ("lever", "plunger")]
    assert levers and all(eh.head_on_room(n) < eh.rapid_d() for n in levers)
    assert eh.seek_verdict("D2HW_LONG_HINGE") == "slotted only" and eh.seek_verdict("SS-5GL") == "fails"


def test_the_pages_trips_table_is_what_trips_decides():
    """The table's verdicts, built: a head-on D2HW (slotted) fails at rapid (not crushed) and passes at the seek; a dog
    with a flat of t + d passes at rapid and one shorter releases; the printed mount (+/-0.4) takes the head-on lever
    out even at the seek."""
    rapid = dict(speed=100 * mm / s, accel=1000 * mm / s**2)
    seek = dict(seek_only=True, accel=1000 * mm / s**2)

    def verdict(**kw):
        result = build(bed(**kw))
        [check] = [c for c in result.checks if c.name.startswith("trips(")]
        return check

    head_rapid = verdict(stop=-20 * mm, **rapid)  # the switch's own case the hard stop, as head-on it always is
    assert head_rapid.status == "fail" and "not crushed" in head_rapid.message
    assert verdict(**seek).status == "pass"
    printed = verdict(adjusted=False, host="fdm", **seek)
    assert printed.status == "fail" and "not crushed" in printed.message, printed.message
    dog = verdict(layout="dog", switch_name="D2HW_ROLLER", **rapid)
    assert dog.status == "pass", dog.message
    assert eh.dog_flat("D2HW_ROLLER", eh.rapid_d()) < 8  # the Bed's 8mm flat clears the t + d of 5.5mm
    short = verdict(layout="dog", switch_name="D2HW_ROLLER", flat=4 * mm, **rapid)
    assert short.status == "fail" and "not crushed" in short.message and "flat" in short.message


def test_the_page_and_the_guide_say_each_rule_by_its_name():
    text = _flat(eh.electrics_text())
    guide = _flat(GUIDE.read_text(encoding="utf-8"))
    for words in ("supply", "volts", "fed", "wired", "rated", "rated=\"all\"", "margin=0.3", "Jameco", "Mean Well",
                  "No false trip inside the travel", "Trips in time", "Not crushed", "pull_off > md", "$27",
                  "struck off its line", "not struck", "seek_only", "adjusted=True", "Wire NC", "Littelfuse", "75%",
                  "5V header", "Mains wiring", "not checked: mains", "cannot be allowed"):
        assert words.lower() in (text + " " + guide).lower(), words
    for words in ("d = v²/2a", "Gecko", "0.67", "VDE 0298-4", "Kollmorgen", "Table 26",
                  "volt drop", "ambient"):
        assert words.lower() in text.lower(), words
    for rule in ("supply", "volts", "fed", "wired", "rated"):
        assert f"**`{rule}`**" in GUIDE.read_text(encoding="utf-8"), rule
    for heading in ("## 1. A port's `power=`", "## 2. Circuits", "## 3. `cables_ok`'s current", "## 4. `electrics_ok`",
                    "## 5. `mech.trips_ok`", "## 6. Advice, not checks"):
        assert heading in GUIDE.read_text(encoding="utf-8"), heading


# --- the guide's examples ----------------------------------------------------------------------------------------------


def _blocks() -> list:
    """W3's three examples: sections 1 to 5's blocks (W5's section 7 has its own, tests/test_w5_discovery.py)."""
    text = GUIDE.read_text(encoding="utf-8").split("\n## 7. Wiring to the pin")[0]
    return [b for b in code_blocks(text, path=GUIDE) if b.lang == "python"]


def _machine(source: str):
    """The last Assembly class a guide block defines, run (its module's own scope)."""
    scope: dict = {}
    exec(compile(source, "<electrics guide>", "exec"), scope)
    classes = [v for v in scope.values() if isinstance(v, type) and issubclass(v, Assembly) and v is not Assembly
               and v.__module__ == scope.get("__name__", v.__module__)]
    return classes[-1]()


def _checks(result) -> dict:
    return {c.name: c for c in result.checks}


def test_the_guide_has_its_three_examples():
    blocks = _blocks()
    assert len(blocks) == 3 and all("from aicad" in b.code for b in blocks)
    assert [b.info for b in blocks] == ["", "", ""]  # built whole (tests/test_m2c_examples.py builds them too)


@pytest.fixture(scope="module")
def sources() -> dict:
    a, b, c = (blk.code for blk in _blocks())
    return {"cooling": a, "bay": b, "axis": c}


def _built(source: str):
    result = build(_machine(source))
    assert result.ok, [(c.name, c.message) for c in result.checks if not c.passed]
    return result


def test_every_example_builds_with_every_check_passing(sources):
    for name, source in sources.items():
        result = _built(source)
        assert all(c.passed for c in result.checks), (name, [(c.name, c.message) for c in result.checks if not c.passed])
        assert not [d for d in result.diagnostics if d.level == "error"], name


def test_the_power_example_checks_its_circuit(sources):
    checks = _checks(_built(sources["cooling"]))
    assert checks["electrics_ok(supply, supply.dc_out)"].message.startswith("supply.dc_out gives 0.4A of its 2A")
    assert "24V" in checks["electrics_ok(volts, fan.dc_in)"].message
    assert "fed from supply.dc_out" in checks["electrics_ok(fed, fan.dc_in)"].message
    assert "KF301_508" in checks["cables_ok(feed): current"].message
    # the guide's `supply` and `rated` text, pinned on its own example (fix batch 12, the Task 10 review's Important 1):
    # a supply of your own has no supply row, so `rated` lists it; the KF301's rating is a distributor's, not KEFA's
    rated = checks["electrics_ok(rated, cooling)"]
    assert rated.passed and "1 source's derating not read" in rated.message, rated.message
    assert "supply.dc_out: its derating is not read (no supply row)" in rated.message, rated.message
    assert "socket KF301_508 at supply.dc_out: rated 16A, not by its maker" in rated.message, rated.message


def test_the_bay_example_reads_the_drivers_share_and_lists_what_it_could_not_rate(sources):
    checks = _checks(_built(sources["bay"]))
    assert "0.67 x driver.motor 2.8A = 1.876A" in checks["electrics_ok(supply, psu.dc_out)"].message
    assert "drop 0.034V at 1.876A" in checks["cables_ok(feed): resistance"].message
    assert "wired to board.x_limit" in checks["electrics_ok(wired, switch.contacts)"].message
    rated = checks["electrics_ok(rated, bay)"]
    assert rated.passed and "not rated" in rated.message and "DG381A_35" in rated.message  # a fix named
    # what the guide says `rated` counts, each pinned so the page cannot drift from it again (fix batch 12, I1): the
    # load with no published draw, and the driver's dc_in block (a Power.into port: neither the block nor the port rated)
    assert "1 load's draw not published" in rated.message, rated.message
    assert "board.dc_in: its draw is not published" in rated.message, rated.message
    assert "socket BLOCK_508_DEVICE at driver.dc_in: not rated" in rated.message, rated.message
    assert "board.dc_in's draw is not found" in checks["electrics_ok(fed, board.dc_in)"].message


def test_the_trips_example_passes_at_rapid(sources):
    [check] = [c for c in _built(sources["axis"]).checks if c.name.startswith("trips(")]
    assert check.message.startswith("trips(switch): trips at 103.25mm") and "stops within d 5mm" in check.message
    flat = _checks(build(_machine(sources["axis"].replace("flat = 8 ", "flat = 4 ")))), None
    [short] = [c for c in flat[0].values() if c.name.startswith("trips(")]
    assert not short.passed and "not crushed" in short.message


def _variant(source: str, old: str, new: str):
    assert source.count(old) == 1, old
    return build(_machine(source.replace(old, new)))


def test_each_rule_fails_on_its_change_and_names_the_rule(sources):
    cooling, bay = sources["cooling"], sources["bay"]
    over = _checks(_variant(cooling, "amps=0.4 * A", "amps=1.9 * A"))
    supply = over["electrics_ok(supply, supply.dc_out)"]
    assert not supply.passed and ("second supply" in supply.message or "catalogue" in supply.message)
    off = _checks(_variant(cooling, "(12 * V, 28 * V)", "(5 * V, 12 * V)"))
    assert not off["electrics_ok(volts, fan.dc_in)"].passed
    unfed = _checks(_variant(cooling, "        self.feed = Cable(\"CF9_4X05\", ends=(self.supply.dc_out, self.fan.dc_in))\n", ""))
    assert not unfed["electrics_ok(fed, fan.dc_in)"].passed
    held = _checks(_variant(bay, "yield from electrics_ok(self, ambient=self.ambient)",
                            "yield from electrics_ok(self, ambient=self.ambient, rated=\"all\")"))
    assert not held["electrics_ok(rated, bay)"].passed and "rated=\"all\"" in held["electrics_ok(rated, bay)"].message
    no = _checks(_variant(bay, 'LimitSwitch("D2HW_ROLLER")', 'LimitSwitch("D2HW_ROLLER", wiring="no")'))
    wired = no["electrics_ok(wired, switch.contacts)"]
    assert wired.passed and wired.warns == "limit-no", (wired.status, wired.warns)
    hot = _checks(_variant(bay, "ambient = 40", "ambient = 70"))  # past Kollmorgen's table: the conductors not rated
    assert "not rated: past Kollmorgen's table" in hot["cables_ok(feed): current"].message


def test_cable_fit_and_cable_current_are_the_two_codes_a_link_raises(sources):
    bay = sources["bay"]
    loud = _checks(_variant(bay.replace("from aicad import Assembly,", "from aicad import A, Assembly,"),
                            'self.feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.driver.dc_in))',
                            'self.feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.driver.dc_in), current=12 * A)'))
    over = loud["cables_ok(feed): current"]
    assert over.passed and over.warns == "cable-current" and "CF9" in over.message, (over.status, over.warns)
    fit = _checks(_variant(bay, 'self.feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.driver.dc_in))',
                           'self.feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.driver.dc_in), '
                           'terminals=("FERRULE_15", None))'))
    bad = fit["cables_ok(feed): current"]
    assert not bad.passed and bad.code == "cable-fit" and "FERRULE_05" in bad.message, (bad.status, bad.code)


def test_a_motor_over_its_drivers_range_warns_driver_current(sources):
    """The fifth code, on the bay: the same motor (2.8A) on a driver of its own whose range tops out at 2A."""
    variant = sources["bay"].replace('StepperDriver("DM556T")', 'StepperDriver(spec=replace(driver("DM556T"), '
                                     'name="DM_2A", amps=(1.0, 2.0)))').replace(
        "from aicad.parts.drive_data import MKS_DLC32", "from dataclasses import replace\n\nfrom aicad.parts.drive_data import "
        "MKS_DLC32\nfrom aicad.kits.devices.device_catalogue import driver")
    wired = _checks(build(_machine(variant)))["electrics_ok(wired, driver.motor)"]
    assert wired.passed and wired.warns == "driver-current", (wired.status, wired.warns, wired.message)
    assert "2.8A" in wired.message and "2A" in wired.message and "allow('driver-current'" in wired.message


# --- every W3 code, present and described ---------------------------------------------------------------------------


def test_every_w3_code_is_in_the_diagnostics_the_spec_the_page_and_the_guide():
    spec = SPEC.read_text(encoding="utf-8")
    page, guide = eh.electrics_text(), GUIDE.read_text(encoding="utf-8")
    source = (REPO / "src" / "aicad" / "diagnostics.py").read_text(encoding="utf-8")
    for code in W3_CODES:
        assert f'"{code}"' in source, code
        assert re.search(rf"^- `{code}` \((error|warning)", spec, re.M), code
        assert code in page and code in guide, code
    line = {c: next(x for x in spec.splitlines() if x.startswith(f"- `{c}`")) for c in W3_CODES}
    for code in W3_CODES:
        assert "W3" in line[code], code
    assert "allowable" in line["cable-current"] and "Not allowable" in line["cable-fit"]
    assert "allowable" in line["limit-no"] and "allowable" in line["driver-current"]
    # the codes the refusals raise are described too: a W3 case in each of these lines
    for code in ("bad-cable", "bad-check-args", "bad-part", "bad-port"):
        assert "W3" in next(x for x in spec.splitlines() if x.startswith(f"- `{code}`")), code


def test_the_codes_the_checks_return_are_the_specs(sources):
    from aicad.diagnostics import allowable, STOPPING

    assert {"limit-no", "driver-current", "cable-current"} <= set(allowable())
    assert "cable-fit" in STOPPING and "bad-power" in STOPPING


# --- the refusals, each naming its fix ---------------------------------------------------------------------------------


def _record(build_fn):
    def make():
        return type("Subject", (Assembly,), {"build": build_fn})().record()
    return make


def _power_port(value):
    def build_it(self):
        self.body = Box(10 * mm, 10 * mm, 5 * mm)
        self.port("dc_out", self.body.top, power=value)
    return type("Brick", (Part,), {"build": build_it})().record


def _cable(ends=None, **kw):
    """A 24V source and a one-amp load, and a CF9_4X05 between `ends` (names of the model's ports as `("src",
    "dc_out")` pairs; default source to load) with `kw`: recorded, so a refusal in `Cable(...)` is raised."""
    def build_it(self):
        self.src, self.load = Src(), Load(amps=1 * A).at(200 * mm, 0 * mm, 0 * mm)
        self.jn = Junction().at(100 * mm, 100 * mm, 0 * mm)
        pair = (("src", "dc_out"), ("load", "dc_in")) if ends is None else ends
        self.feed = Cable("CF9_4X05", ends=tuple(getattr(getattr(self, a), b) for a, b in pair), **kw)
    return _record(build_it)


def _no_power():
    from tests.w3_fixtures import Tray

    def call():
        class Plain(Assembly):
            def build(self):
                self.tray = Tray()

        a = Plain()
        a.record()
        return electrics_ok(a)
    return call


def _machine_with_power():
    class Machine(Assembly):
        def build(self):
            self.src = Src()
            self.load = Load(amps=1 * A).at(200 * mm, 0 * mm, 0 * mm)

    a = Machine()
    a.record()
    return a


def _trips_args(*args, **kw):
    kw.setdefault("homing", GRBL)

    def make():
        b = bed()
        b.record()
        return mech.trips_ok(*(getattr(b, a) if isinstance(a, str) and hasattr(b, a) else a for a in args), **kw)
    return make


def _led_wiring():
    from aicad.kits.devices import LimitSwitch
    return lambda: LimitSwitch("D2HW_ROLLER", wiring="sideways")


REFUSALS = [
    # bad-power (nine)
    (lambda: Power.out(48, 7.3 * A), "bad-power", ("Power.out(48*V, 7.3*A)",)),
    (lambda: Power.out(48 * V, -1 * A), "bad-power", ("amps", "7.3*A")),
    (lambda: Power.into((45 * V, 20 * V)), "bad-power", ("(20*V, 45*V)",)),
    (lambda: Power.into(24 * V, amps=1 * A, watts=24 * W), "bad-power", ("amps= or watts=",)),
    (lambda: Power.into(24 * V, share=1.5), "bad-power", ("share=0.67",)),
    (lambda: Power.signal("sideways"), "bad-power", ('"in" or "out"',)),
    (lambda: Power.signal("out", form="relay"), "bad-power", ('form="contact"',)),
    (lambda: Power.signal("out", rating=5 * A), "bad-power", ("rating=(5*A, 30*V)",)),
    (_power_port(48), "bad-power", ("Power.out(48*V, 7.3*A)",)),
    # terminals=
    (_cable(terminals=("NOPE", None)), "bad-cable", ("aicad catalog terminal",)),
    (_cable(terminals=("FERRULE_15",)), "bad-cable", ('terminals=("FERRULE_15", None)',)),
    (_cable(ends=(("src", "dc_out"), ("jn", "j")), terminals=(None, "FERRULE_15")), "bad-cable", ("give None there",)),
    # mech.trips_ok
    (_trips_args("base", "slide", "high"), "bad-check-args", ("LimitSwitch child", "LimitSwitch(")),
    (_trips_args("sw", "slide", "top"), "bad-check-args", ('"low" or "high"',)),
    (_trips_args("sw", "base", "high"), "bad-check-args", ("mech.Slide",)),
    (_trips_args("sw", "slide", "high", pull_off=0 * mm), "bad-check-args", ("pull_off=1*mm",)),
    (_trips_args("sw", "slide", "high", seek_only="yes"), "bad-check-args", ("seek_only", "True")),
    # electrics_ok
    (lambda: electrics_ok(_machine_with_power(), margin=1.5), "bad-check-args", ("margin=0.3",)),
    (lambda: electrics_ok(_machine_with_power(), rated="most"), "bad-check-args", ('"list"', '"all"')),
    (lambda: electrics_ok(_machine_with_power(), ambient="hot"), "bad-check-args", ("ambient=40",)),
    (_no_power(), "bad-check-args", ("PowerSupply", "LimitSwitch", "power=Power.into")),
    # the parts
    (_led_wiring(), "bad-part", ('"nc"',)),
]


@pytest.mark.parametrize("call, code, words", REFUSALS, ids=[f"{i}-{c}" for i, (_, c, _) in enumerate(REFUSALS)])
def test_every_refusal_names_its_fix(call, code, words):
    with pytest.raises(AicadError) as err:
        call()
    assert err.value.code == code, (err.value.code, err.value.message)
    for word in words:
        assert word in err.value.message, (word, err.value.message)


def test_a_missing_speed_is_refused_naming_where_it_comes_from():
    from aicad.kits.mech.kernel.trips_measured import speeds

    b = bed()
    b.record()
    with pytest.raises(AicadError) as err:
        speeds(mech.trips_ok(b.sw, b.slide, "high", homing=GRBL), [])
    assert err.value.code == "bad-check-args"
    assert "speed=self.x.speed, accel=self.x.accel" in err.value.message and "seek_only=True" in err.value.message


def test_a_circuit_with_two_sources_is_refused_naming_its_cables():
    class TwoSources(Assembly):
        def build(self):
            self.a = Src()
            self.b = Src().at(0 * mm, 100 * mm, 0 * mm)
            self.load = Load(amps=1 * A, through=True).at(200 * mm, 0 * mm, 0 * mm)
            self.feed_a = Cable("CF9_4X05", ends=(self.a.dc_out, self.load.dc_in))
            self.feed_b = Cable("CF9_4X05", ends=(self.b.dc_out, self.load.dc_in))

    machine = TwoSources()
    machine.record()
    [text] = circuits(machine).refusals
    assert "a circuit has one source" in text and "feed_a" in text and "feed_b" in text
    assert "take the cable off one of them" in text


# --- the skills, the guides and the spec point to it -----------------------------------------------------------------------


def test_the_skills_say_where_a_switch_and_the_power_parts_go():
    mechanisms = (SKILLS / "building-mechanisms" / "SKILL.md").read_text(encoding="utf-8").splitlines()
    assert len(mechanisms) <= 130  # E7: rewritten for mechanisms in general (W3: 130, a decide-first row, a sounds-like row)
    text = _flat("\n".join(mechanisms))
    assert "mech.trips_ok(switch, slide, \"high\", speed=, accel=, homing=cnc.GRBL)" in text
    assert "`turns` leaves its actuator to it" in text and "aicad help electrics" in text
    housing = (SKILLS / "housing-electronics" / "SKILL.md").read_text(encoding="utf-8").splitlines()
    assert len(housing) == 130  # a line in, a line out
    assert "electrics_ok(self)" in _flat("\n".join(housing)) and "power=" in "\n".join(housing)


def test_the_cables_guide_the_readme_and_the_help_point_to_it():
    cables = _flat((REPO / "docs" / "guide" / "cables.md").read_text(encoding="utf-8"))
    for words in ("terminals=", "ambient=40", "(electrics.md)", "aicad help electrics", "cable-current", "cable-fit"):
        assert words in cables, words
    assert "[Electrics](docs/guide/electrics.md)" in (REPO / "README.md").read_text(encoding="utf-8")
    assert "aicad help electrics" in _flat(cables_text())
    assert (GUIDE.parent / "cables.md").is_file() and "](cables.md)" in GUIDE.read_text(encoding="utf-8")
