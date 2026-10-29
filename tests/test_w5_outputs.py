"""W5 Tasks 5 and 7 (spec §5; criteria 3 and 4): `wiring.md` and the WireViz harness agree core for core (each core's
pin at each end, its bridges as loops, spares undrawn, every terminal-table line with its cable-table line), on the
bed's small machines (`tests/parts/w5_bed.py`) and on the router; FluidNC's pins from the landed wiring (a real pin
for every landed controller pin, the I2SO names, the limit modifiers by NC or NO), and the controller README's
commissioning list against the nets. The router's part builds it once for the module (a cold build: minutes)."""
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from aicad.core.units import Quantity
from aicad.fab import controller as fc
from aicad.fab.wiring import Index, harness_wires, parse_tables, wiring_md
from aicad.kernel.cable_export import harness
from aicad.parts.nets import nets, node_label
from tests.parts import w5_bed as bed

ROUTER = Path(__file__).parent.parent / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


# ---- reading the two against each other -------------------------------------------------------------------------

def _cell_pins(cell: str):
    """`(port, [pins])` of a cable table's end cell (`drv_x.control PUL-, DIR- (bridged)`), None for `-`."""
    if cell == "-":
        return None
    cell = cell.removesuffix(" (bridged)")
    port, _, pins = cell.partition(" ")
    return port, pins.split(", ")


def _wires(h: dict) -> dict:
    """`{(cable path, wire): [(connector, pin label) or None at end a, at end b]}` from a harness's connections."""
    out = {}
    for conn in h["connections"]:
        [i] = [n for n, side in enumerate(conn) if next(iter(side)) in h["cables"]]
        path, wires = next(iter(conn[i].items()))
        for j, w in enumerate(wires):
            got = out.setdefault((path, w), [None, None])
            for side, end in ((conn[i - 1] if i > 0 else None, 0), (conn[i + 1] if i + 1 < len(conn) else None, 1)):
                if side is None:
                    continue
                name, pins = next(iter(side.items()))
                labels = h["connectors"][name].get("pinlabels")
                got[end] = (name, labels[pins[j] - 1] if labels else str(pins[j]))
    return out


def agree(text: str, h: dict, root: str) -> int:
    """Assert `wiring.md` (`text`) and the harness `h` say the same of every core; the cores checked."""
    tables = parse_tables(text)
    wires = _wires(h)
    checked = 0
    for name, rows in tables["cables"].items():
        path = f"{root}.{name}"
        for row in rows:
            core = int(row["core"])
            if row["how"] == "spare":
                assert (path, core) not in wires, (path, core)
                continue
            got = wires.get((path, core), [None, None])
            for end, cell in ((0, row["from"]), (1, row["to"])):
                said = _cell_pins(cell)
                if said is None:
                    assert got[end] is None or not h["connectors"][got[end][0]].get("pinlabels"), (path, core, end)
                    continue
                port, pins = said
                assert got[end] == (f"{root}.{port}", pins[0]), (path, core, end, got[end], cell)
                conn = h["connectors"][got[end][0]]
                labels = conn["pinlabels"]
                for other in pins[1:]:  # a bridge: a loop from the core's pin to each other
                    assert [labels.index(pins[0]) + 1, labels.index(other) + 1] in conn.get("loops", []) or \
                        any(loop == [labels.index(a) + 1, labels.index(b) + 1] for a, b in zip(pins, pins[1:])
                            for loop in conn.get("loops", [])), (path, core, other, conn.get("loops"))
            checked += 1
    said = {(f"{root}.{n}", int(r["core"])) for n, rows in tables["cables"].items() for r in rows}
    assert set(wires) <= said, set(wires) - said  # every harness wire is a wiring.md core
    # every terminal-table line has its cable-table line (W5 criterion 5's)
    cells = {(n, int(r["core"])): (r["from"], r["to"]) for n, rows in tables["cables"].items() for r in rows}
    for part, rows in tables["terminals"].items():
        for r in rows:
            if r["lands"] == "-":
                continue
            cable, _, rest = r["lands"].partition(" core ")
            ends = cells[(cable, int(rest.split()[0]))]
            here = [_cell_pins(c) for c in ends]
            assert any(e is not None and e[0] == f"{part}.{r['port']}" and r["pin"] in e[1] for e in here), (part, r)
    return checked


def _records(landings) -> dict:
    """The `cables_ok` record fields `harness` reads, for a bed machine's cables (no geometry: lengths 100mm)."""
    def item(v):
        return SimpleNamespace(value=v, provenance="declared")

    out = {}
    for ld in landings:
        c = ld.cable
        spec = c.spec
        out[c.path] = {k: item(v) for k, v in {
            "cores": spec.cores, "pins": " ".join(spec.pins), "port a": f"{c.ends[0].owner.path}.{c.ends[0].name}",
            "port b": f"{c.ends[1].owner.path}.{c.ends[1].name}", "terminal a": "FERRULE_014", "terminal b": "",
            "given": "", "cut": Quantity(100.0, "length"), "spec": spec.name, "shielded": False, "mm2": "",
            "colors": " ".join(spec.colors)}.items()}
    return out


@pytest.mark.parametrize("machine", ["step", "limit", "mains", "drive", "analog", "two_outputs"])
def test_wiring_md_and_the_harness_agree_on_a_bed_machine(machine):
    asm = getattr(bed, machine)()
    found = nets(asm)
    index = Index(found)
    landed = {ld.cable.path: w for ld in found.landings if (w := harness_wires(ld, index)) is not None}
    records = _records(found.landings)
    text = wiring_md(asm.path, found, {p: ("FERRULE_014 (ferrule)", "") for p in records})
    h = harness(asm.path, records, None, landed)
    assert agree(text, h, asm.path) >= 1


def test_the_step_cable_lands_its_bridge_and_leaves_ena_open():
    """Spec §7 on the bed: S on PUL+, D on DIR+, G on PUL- bridged to DIR- (a WireViz loop), ENA open by its sheet."""
    asm = bed.step()
    found = nets(asm)
    text = wiring_md(asm.path, found)
    assert "| 3 | - | board.x_step G | drv.control PUL-, DIR- (bridged) |" in text
    assert "- Bridged: PUL- and DIR- bridged at drv.control (x_step core 3 on PUL-): a link wire from PUL- to DIR-" \
        in text
    assert "- Open: ENA+/ENA- at drv.control: the part works with it unconnected (its sheet: 'By default it is left " \
           "UNCONNECTED (ENABLED)')." in text
    assert "- Open: E at board.x_step: its pair, drv.control ENA+, may stay unconnected, so it is not wired." in text
    assert "| control | PUL+ | in+ step | x_step core 1 | board.x_step S | board.x_step.S |" in text
    assert "| x_step | E | out enable | - | - | - | open, optional on x_step: its pair, drv.control ENA+, may stay " \
           "unconnected |" in text
    w = harness_wires(found.landings.of(asm.x_step), Index(found))
    b, d = "bed.board.x_step", "bed.drv.control"
    assert w["wires"] == [(1, (b, 2), (d, 1)), (2, (b, 3), (d, 3)), (3, (b, 4), (d, 2))]
    assert w["loops"] == {d: [[2, 4]]}


def test_a_spare_and_the_cords_neutral_are_said():
    asm = bed.limit()
    text = wiring_md(asm.path, nets(asm))
    assert "- Spare: core 3: cut back and insulate at both ends." in text
    assert "| contacts | NO | no | - | - | - | not used: the switch is wired NC |" in text
    text = wiring_md(bed.mains().path, nets(bed.mains()))
    assert "W4's single-line mains" in text


# ---- FluidNC's modifiers -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("contact, common, pulled, mods", [
    ("nc", "-", True, ""),        # NC to GND on the board's pull-up: low until it trips, then high: active high
    ("no", "-", True, ":low"),    # NO to GND: high until it trips, then low: active low
    ("nc", "-", False, ":pu"),    # no pull-up on the board: the ESP32's own
    ("no", "-", False, ":low:pu"),
    ("nc", "+", False, ":low:pd"),  # to the rail: the other way, pulled down
    ("no", "+", False, ":pd"),
])
def test_limit_modifiers_by_nc_or_no(contact, common, pulled, mods):
    got, why = fc.limit_modifiers(contact, common, pulled)
    assert got == mods, why
    assert ("active low" in why) == (":low" in mods)


def _settings():
    axis = fc.AxisSettings("x", 400.0, 6000.0, 1000.0, 300.0, 1.0, 0.0, True, 1.0, motor="m.mot", driver="m.drv",
                           microsteps=8, switch="m.sw")
    return fc.Settings("m", "grbl_esp32", (axis,), 1, 500.0, 1.0, (("x",),))


def test_fluidnc_text_writes_the_landed_pins():
    pins = fc.FluidPins({"x": fc.AxisPins("x", "I2SO.1", "I2SO.2", None, "gpio.36",
                                          {"step": "board.x_step.S to drv.control.PUL+"})},
                        None, "NO_PIN: nothing lands on the drivers' ENA", (("bck_pin", "gpio.16"),
                                                                             ("data_pin", "gpio.21"),
                                                                             ("ws_pin", "gpio.17")), "the bus",
                        "gpio.22:low", "the probe", "gpio.32", "the spindle")
    y = fc.fluidnc_text(_settings(), pins)
    assert "step_pin: I2SO.1" in y and "direction_pin: I2SO.2" in y and "limit_neg_pin: gpio.36" in y
    assert "i2so:\n  bck_pin: gpio.16\n  data_pin: gpio.21\n  ws_pin: gpio.17" in y
    assert "shared_stepper_disable_pin: NO_PIN" in y and "# NO_PIN: nothing lands on the drivers' ENA" in y
    assert "probe:\n  pin: gpio.22:low" in y and "PWM:\n  pwm_hz: 5000\n  output_pin: gpio.32" in y
    no_pin = [line.strip() for line in y.splitlines() if line.strip().endswith("NO_PIN") and line[0] != "#"]
    assert no_pin == ["shared_stepper_disable_pin: NO_PIN", "enable_pin: NO_PIN", "direction_pin: NO_PIN"]
    readme = fc.readme_text(_settings(), "FluidNC", pins, fc.Commissioning(
        (("n.S", "b.x.S", "d.c.PUL+"),), (("psu.dc_out", "48V", (("psu.dc_out.+V", "drv.dc_in.+V", "feed"),)),),
        (("drv", "DM556T", 8, 1600, "2.8A"),), (("x", "mot", "drv", "x_cable"),)))
    assert "- [ ] `b.x.S` to `d.c.PUL+`" in readme and "`psu.dc_out.+V` to `drv.dc_in.+V` (feed)" in readme
    assert "microsteps 8 (1600 pulses a turn)" in readme and "`x_cable` off `drv`" in readme
    assert readme.index("## Commissioning") < readme.index("## Settings and homing")


# ---- the router ---------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def router(tmp_path_factory):
    from aicad.kernel.export import export
    from aicad.project import build_file

    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    result = build_file("parts/router.py", root=root)
    out = export(result, "cables", out_dir=root / "out")
    assert "error" not in out, out
    return result, root / "out" / "cables"


def test_the_routers_wiring_md_and_harness_agree_core_for_core(router):
    result, folder = router
    text = (folder / "router.wiring.md").read_text()
    h = json.loads((folder / "router.harness.yml").read_text())
    assert agree(text, h, "router") >= 60
    assert "| 3 | - | board.x_step G | drv_x.control PUL-, DIR- (bridged) |" in text
    assert "drv_x.control: the DM556T" not in text  # (a sentence, not a port: guards the parse)
    assert h["connectors"]["router.drv_x.control"]["loops"] == [[2, 4]]  # PUL- to DIR-
    assert "which share a pole is yours" not in json.dumps(h)


def test_the_routers_fluidnc_pins_name_every_landed_pin(router):
    """Criterion 4: no NO_PIN on a wired pin; X steps on I2SO.1, dirs on I2SO.2; the limits on the board's IO36,
    IO35, IO34, NC to GND on its own pull-up: no :low, no :pu; the drivers' ENA open, so the shared disable NO_PIN,
    said why; the i2so bus, and the spindle's PWM on gpio.32."""
    from aicad.kernel import fab_controller as fk
    from aicad.kernel.measure import nets_for

    result, _ = router
    settings = fk.settings_of(result)
    pins = fk.fluidnc_pins(result, settings)
    want = {"x": ("I2SO.1", "I2SO.2", "gpio.36"), "y": ("I2SO.5", "I2SO.6", "gpio.35"),
            "z": ("I2SO.3", "I2SO.4", "gpio.34")}
    for L, (step, direction, limit) in want.items():
        a = pins.axes[L]
        assert (a.step, a.direction, a.limit) == (step, direction, limit), a
    y = fc.fluidnc_text(settings, pins)
    assert "i2so:\n  bck_pin: gpio.16\n  data_pin: gpio.21\n  ws_pin: gpio.17" in y
    assert "shared_stepper_disable_pin: NO_PIN" in y and "UNCONNECTED" in pins.disable_why
    assert "output_pin: gpio.32" in y
    # every controller pin a core lands on is named in the file, and NO_PIN only on what nothing lands on
    found = nets_for(result.built.part)
    written = {v.split(":")[0] for _, v in pins.landed()}
    from aicad.parts.boards import Board
    landed = {t.pin.firmware for ld in found.landings for c in ld.cores for s in (0, 1) for t in c.at(s)
              if isinstance(t.port.owner, Board) and t.pin.firmware and t.pin.role in ("out", "in")}
    assert landed <= written, landed - written
    no_pin = [line for line in y.splitlines() if line.strip().endswith("NO_PIN") and not line.strip().startswith("#")]
    assert no_pin == ["  shared_stepper_disable_pin: NO_PIN", "  enable_pin: NO_PIN", "  direction_pin: NO_PIN"], no_pin
    assert not [g for g in fk.controller_gaps(settings, pins) if "NO_PIN" in g.what]


def test_the_routers_commissioning_list_matches_the_nets(router):
    from aicad.kernel import fab_controller as fk
    from aicad.kernel.measure import nets_for

    result, _ = router
    settings = fk.settings_of(result)
    c = fk.commissioning(result, settings)
    found = nets_for(result.built.part)
    lands = found.landings
    got = {(n, a, b) for n, a, b in c.continuity}
    assert ("board.x_step.S", "board.x_step.S", "drv_x.control.PUL+") in got
    for net in found:  # every node a core lands on is checked from its net's source
        cored = {node_label(k) for k in net.real if lands.at(k)}
        if len(cored) < 2:
            continue
        ours = {x for n, a, b in got if n == net.name for x in (a, b)}
        assert ours == cored, (net.name, cored ^ ours)
    supplies = {p for p, _, _ in c.polarity}
    assert {"psu.dc_out", "psu24.dc_out"} <= supplies
    rows = dict((p, r) for p, _, r in c.polarity)["psu.dc_out"]
    assert {(load, cable) for _, load, cable in rows} >= {("drv_x.dc_in.+V", "x_feed"), ("drv_x.dc_in.GND", "x_feed")}
    assert [(d, m) for d, _, m, _, _ in c.drivers] == [(a.driver.split(".", 1)[1], a.microsteps)
                                                       for a in settings.axes]
    assert all("rated current" in cur for *_, cur in c.drivers)
    readme = fc.readme_text(settings, "x", fk.fluidnc_pins(result, settings), c)
    for n, a, b in c.continuity:
        assert f"- [ ] `{a}` to `{b}`" in readme
