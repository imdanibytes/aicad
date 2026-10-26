"""What the fab pack writes of a model's controller (controller settings spec §3), read from the checked build, never
typed in: each passing `controller_ok` record's inputs (the axes' steps/mm, rates, strokes, homing) and each homing
switch's `trips` record (where it trips past the travel's end, and its tolerance: the max travel), as
`fab.controller.Settings`; `controller_gaps` the lines no writer fills (the FluidNC pins, each driver's switch table,
the motor directions). A model with no `controller_ok` has no `controller/`. Kernel."""
from aicad.fab.controller import AxisSettings, Settings
from aicad.fab.gaps import Gap
from aicad.kernel.fab_electrics import _switch_trips
from aicad.parts import controller as ct


def _value(v):
    return getattr(v, "value", v)


def controller_records(result) -> list:
    """The passing `controller_ok` records, root-most first."""
    return sorted((c for c in result.checks if c.passed and any(i.name == ct.MARK for i in c.inputs)),
                  key=lambda c: c.path.count("."))


def settings_of(result) -> Settings | None:
    """The root-most passing `controller_ok`'s `Settings`, or None when the model declares none."""
    records = controller_records(result)
    if not records:
        return None
    rec = records[0]
    got = {i.name: i for i in rec.inputs}
    trips = {node.part.path: c for node, c in _switch_trips(result)}
    axes = []
    for name in got:
        if not name.endswith(" steps/mm"):
            continue
        L = name.split(" ")[0]

        def g(key, L=L):
            return _value(got[f"{L} {key}"].value)

        switch = g("switch")
        tr = {i.name: i for i in trips[switch].inputs} if switch in trips else {}
        # the earliest trip past the end, measured along the travel (a lever's t is in depression: a dog's ramp
        # turns it into more travel); none read: the stroke alone (the far limit short by the trip's offset)
        past = _value(tr["earliest past the end"].value) if "earliest past the end" in tr else 0.0
        t = 0.0
        axes.append(AxisSettings(
            letter=L.lower(), steps_mm=g("steps/mm"), rate=g("max rate") * 60, accel=g("accel"), stroke=g("stroke"),
            past=past, t=t, negative=g("homes") == "-", pull_off=g("pull-off"), motor=g("motor"), driver=g("driver"),
            microsteps=g("microsteps"), switch=switch,
            why={"steps/mm": got[f"{L} steps/mm"].source, "max rate": f"{got[f'{L} max rate'].source}, in mm/min",
                 "accel": got[f"{L} accel"].source, "seek": got[f"{L} seek"].source}))
    order = "xyzabc"
    axes.sort(key=lambda a: order.index(a.letter))
    cycles = tuple(tuple(k.lower() for k in group.split(" ")) for group in _value(got["homing cycle"].value)
                   .split(", then "))
    return Settings(rec.path, _value(got[ct.MARK].value), tuple(axes), int(_value(got["limit invert"].value)),
                    _value(got["homing seek"].value) * 60, _value(got["pull-off"].value), cycles)


def controller_gaps(settings: Settings | None) -> list:
    """The `GAPS.md` lines for the controller settings: what the pack's files leave to the builder."""
    if settings is None:
        return []
    root = settings.root
    gaps = [Gap(a.driver, f"not read: {a.driver.rsplit('.', 1)[-1]}'s microstep switch table (controller/ sets "
                          f"{a.microsteps} microsteps)",
                "set its switches to that many microsteps from its maker's table, and check the table offers it")
            for a in settings.axes]
    gaps += [Gap(root, "not modelled: the motors' directions (grbl's $3; a coil pair's order is not in the model)",
                 "jog each axis +1mm and set $3 where it moves the wrong way (controller/README.md, step 4)"),
             Gap(root, "not modelled: the board's pins in controller/fluidnc-axes.yaml (NO_PIN)",
                 "take the step, direction and limit pins from your board's FluidNC config, or use "
                 "controller/grbl-settings.txt on its stock firmware")]
    return gaps
