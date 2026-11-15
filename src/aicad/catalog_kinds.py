"""The catalogue's kinds, and where a miss leads (probe FINDINGS quick fix 8): 31 lookups missed across nine probe
runs, and each miss printed the template for a bolt of your own, whatever was asked.

`kinds()` is `aicad catalog` alone: each kind with its count, a query to try (`KIND_QUERIES`) and its first names.
`nearest(query)` is a miss's way on: the item names close to the query (difflib), and the kinds close to it or
holding those names (a kind's name, spaced or as printed, or one of its aliases); a metric size (`M7`) is near the
bolts. `not_yet(query)` names a common ask aicad has no part for yet (`NOT_YET`: a KW12 microswitch, a hot end, a
washer, a tube, a D rod), with how to model one as your own. Pure Python."""
import difflib
import re

# A query that finds each kind (tests/test_catalog_discovery.py holds every kind to one)
KIND_QUERIES = {
    "bolt": "M3", "insert": "M3 heatset", "bearing": "608", "connector": "usb-c", "contact": "aa spring",
    "wood_screw": "#8 wood screw", "shaft": "d shaft", "panel_part": "panel", "motor": "nema17",
    "coupler": "5x8", "lead_screw": "tr8x2", "flange_nut": "t8", "rod": "rod8", "linear_bearing": "lm8uu",
    "shaft_support": "sk8", "bearing_block": "sc8uu", "rail": "mgn12", "carriage": "mgn12h",
    "pillow_block": "kfl08", "hex_key": "hex key 2.5", "screwdriver": "ph2", "pulley": "gt2 pulley",
    "idler": "idler", "belt": "gt2 belt", "servo": "sg90", "horn": "servo horn", "foot": "bumpon",
    "board": "board", "ball_screw": "sfu1204", "ball_nut": "ball nut", "end_support": "bk12",
    "extrusion": "2020", "t-nut": "t-nut", "bracket": "corner bracket", "drag_chain": "drag chain",
    "spindle": "spindle", "collet": "er11", "end_mill": "end mill", "cable": "chainflex", "terminal": "jst xh",
    "clip": "tie mount", "tie": "cable tie",  # W2
    "socket": "terminal block", "limit_switch": "limit switch", "power_supply": "psu",
    "stepper_driver": "stepper driver", "speed_controller": "speed controller",  # W3
    "inlet": "iec inlet", "fuse": "fuse", "pushbutton": "e-stop", "contactor": "contactor",  # W4
    "hex_bolt": "m8 hex bolt", "hex_nut": "m8 nyloc", "washer": "m8 washer", "shoulder_bolt": "shoulder bolt",
    "chicago_screw": "chicago screw", "rivet": "rivet", "blind_rivet": "blind rivet",
    "spacer_sleeve": "spacer sleeve",  # hardware spec §2
    "dowel_pin": "dowel pin",  # hardware spec §3
    "clinch_nut": "clinch nut", "standoff": "m3 standoff",  # hardware spec §5
    "circlip": "circlip 25", "lip_seal": "lip seal 25x40", "shim": "shim 42x52", "screw_plug": "drain plug m16",
    "sealing_ring": "sealing ring 16", "breather": "breather",  # hardware spec §5
    "dc_motor": "bldc",  # E5
}

_OWN = ('your own: class {cls}(Part), process = "none": its body from the maker\'s drawing ({body}), Holes for its '
        'screws and a port where it fixes on (examples/enclosure/parts/pcb.py models a bought-in board so)')
# (the words that ask for it, each whole; what aicad lacks; its own-part line)
NOT_YET = (
    (("kw12", "kw11", "kw12-3", "kw11-3z", "kw12 3"), "hobby microswitches (KW11, KW12): no maker datasheet gives their "
     "trip window",
     'your own: SwitchSpec(name="MY_SWITCH", family="lever", op=..., op_tol=..., ot=..., md=..., fp=..., source="its '
     'datasheet") from your measurements (a KW12 is 20 x 10 x 6mm, 5A; no trip window is published)'),
    (("hot end", "hotend", "hot ends", "hotends", "extruder", "heated bed", "heatbed", "heat bed", "thermistor",
      "fan", "fans", "heater"), "printer parts: hot ends, extruders, fans, heated beds and thermistors",
     _OWN.format(cls="HotEnd", body="its envelope: a Cylinder or an Extrude, with a port at the nozzle's tip")),
    (("e-clip", "eclip", "collar", "shaft collar"),
     "e-clips and shaft collars (DIN 471/472 circlips are aicad.parts': Circlip)",
     _OWN.format(cls="Collar", body="Extrude(Sketch.circle(od / 2), width), its bore Holes(d, ...) (washers, "
                                    "sleeves, nylocs, shoulder bolts and PEM standoffs are aicad.parts': Washer, "
                                    "Sleeve, HexNut, ShoulderBolt, Standoff)")),
    (("tube", "tubes", "tubing", "pipe", "hollow rod", "hollow shaft"), "tubes",
     _OWN.format(cls="Tube", body="Extrude(Sketch.circle(od / 2), length) with its bore Extrude(Sketch.circle(id / 2)"
                                  ".on(...), cut=True)")),
    (("d rod", "d-rod", "d cut", "d-cut", "dcut", "d shaft rod", "flatted rod"), "D-cut rods",
     _OWN.format(cls="DRod", body="Extrude(Sketch.d_shape(d, across_flat), length), as docs/guide/gears.md models a "
                                  "5mm D-shaft; its bore: hole.bore(Shaft(name=..., d=..., flat=..., source=...))")),
)


def _items():
    from aicad.catalog_search import all_items

    return all_items()


def kinds() -> list[dict]:
    """Each kind in the catalogue's order: `{"kind", "count", "try", "names"}`, `names` its first four items'."""
    out: dict[str, dict] = {}
    for item in _items():
        entry = out.setdefault(item.kind, {"kind": item.kind, "count": 0, "try": KIND_QUERIES.get(item.kind,
                                                                                                    item.kind),
                                           "names": []})
        entry["count"] += 1
        if len(entry["names"]) < 4:
            entry["names"].append(item.name)
    return list(out.values())


def _phrases(item) -> list[str]:
    """The words a kind is asked for by: its name as printed and spaced, and its aliases."""
    return [item.kind, item.kind.replace("_", " "), *(a.lower() for a in getattr(item, "aliases", ()))]


_BOLT_SIZE = re.compile(r"^m\d+(\.\d+)?(x\d+(\.\d+)?)?$")


def nearest(query: str) -> dict:
    """`{"kinds": [kind entries as kinds() gives them], "names": [...]}`: the item names close to `query`, then the
    kinds close to it or holding those names, each at most five."""
    q = " ".join(query.strip().lower().replace("_", " ").split())
    items = _items()
    by_name: dict[str, list] = {}
    for item in items:
        for name in {item.name.lower(), str(getattr(item, "import_name", "") or "").lower()} - {""}:
            by_name.setdefault(name, []).append(item)
    close_names = difflib.get_close_matches(q.replace(" ", "_"), list(by_name), n=5, cutoff=0.75)
    names = list(dict.fromkeys(i.name for n in close_names for i in by_name[n]))[:5]
    wanted: list[str] = [i.kind for n in close_names for i in by_name[n]]
    by_phrase: dict[str, str] = {}
    for item in items:
        for phrase in _phrases(item):
            by_phrase.setdefault(phrase, item.kind)
    words = [w for w in re.split(r"[^a-z0-9.\-]+", q) if len(w) >= 3]
    for w in [q, *words]:
        wanted += [by_phrase[p] for p in difflib.get_close_matches(w, list(by_phrase), n=3, cutoff=0.8)]
    if _BOLT_SIZE.match(q.replace(" ", "")):  # a metric size the catalogue lacks: the bolts it has
        wanted.insert(0, "bolt")
        size = float(re.match(r"m(\d+(?:\.\d+)?)", q.replace(" ", "")).group(1))
        metric = [i for i in items if i.kind == "bolt" and getattr(i, "head", "") == "socket" and i.name[0] == "M"]
        names = [i.name for i in sorted(metric, key=lambda i: abs(i.d.value - size))][:6]
    entries = {k["kind"]: k for k in kinds()}
    return {"kinds": [entries[k] for k in dict.fromkeys(wanted)][:5], "names": names}


def not_yet(query: str) -> dict | None:
    """`{"what", "own"}` when `query` asks for a part aicad has none of yet (`NOT_YET`), else None."""
    q = " ".join(query.strip().lower().replace("_", " ").split())
    for words, what, own in NOT_YET:
        if any(re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", q) for w in words):
            return {"what": what, "own": own}
    return None
