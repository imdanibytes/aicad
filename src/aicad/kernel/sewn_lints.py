"""The sewn lints, on each `sewn` part: a fabric panel made by `aicad.kits.sewn.panel`, read off its cut pattern
(`aicad.kits.sewn.pattern`, pure: the panel's params and sleeves, not its body) against the roll it is cut from
(`[sewn] roll_width`).

- `sewn-stock` (info): the fabric (material, thickness, weight per area), the roll, the finished and cut sizes, the
  cut area, each end's hem or sleeve and the cut piece's mass; a sewn part that is not a `sewn.Panel` says it has no
  pattern to read.
- `sewn-width` (warning): the cut piece's narrower side wider than the roll: it can't be cut in one piece."""
from aicad.diagnostics import INFO, WARNING, Diagnostic

CODES = ("sewn-stock", "sewn-width")


def findings(node, profile) -> list[Diagnostic]:
    """Every sewn finding on `node`'s part, made once per node and profile."""
    memo = node.__dict__.get("_sewn_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_sewn_findings"] = (profile, found)
    return found


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the part's findings of that code (`findings`, made once per node)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        if node is None:
            return []
        return [d for d in findings(node, profile) if d.code == code]

    return run


def _mm(x: float) -> str:
    return f"{x:.3g}mm" if x < 100 else f"{x:.0f}mm"


def describe(part, profile) -> dict | None:
    """What a sewn panel is cut from and to: `material`, `t` (mm), `weight` (g/m², None with no density), `roll`
    (mm), the pattern's (`aicad.kits.sewn.pattern`) `finished`, `cut`, `area` (mm²) and `ends`, `roll_length` (mm of
    roll the piece takes, None when it does not fit across) and `mass` (g, the cut piece's; None with no density);
    None for a part that is not a `sewn.Panel`."""
    from aicad.kits.sewn import Panel, pattern, roll_length
    from aicad.process import material_of

    if not isinstance(part, Panel):
        return None
    p = pattern(part)
    resolved = material_of(part, profile)
    density = None if resolved.density is None else float(resolved.density.value)
    t = part.thickness.value
    weight = density * t * 1000 if density is not None else None  # g/cm³ x mm = kg/m², x 1000 g/m²
    roll = float(profile.sewn_roll.value)
    return {"material": resolved.value, "t": t, "weight": weight, "roll": roll, "finished": p["finished"],
            "cut": p["cut"], "area": p["area"], "ends": p["ends"], "hem": p["hem"],
            "roll_length": roll_length(p["cut"], roll),
            "mass": weight * p["area"] / 1e6 if weight is not None else None}


def fabric_text(d: dict) -> str:
    """`polyester_canvas 1mm (400g/m²) from a 1524mm roll`."""
    weight = f" ({d['weight']:.0f}g/m²)" if d["weight"] is not None else ""
    return f"{d['material']} {d['t']:g}mm{weight} from a {d['roll']:.0f}mm roll"


def ends_text(d: dict) -> str:
    """`sleeves round back and front; sides hemmed 12mm`."""
    sleeves = [name for kind, _, name, _ in d["ends"] if kind == "sleeve"]
    hems = sum(1 for kind, _, _, _ in d["ends"] if kind == "hem")
    out = []
    if sleeves:
        out.append(f"sleeve{'s' if len(sleeves) > 1 else ''} round {' and '.join(sleeves)}")
    if hems:
        out.append(f"{'both ends' if hems == 2 else 'one end'} hemmed {d['hem']:g}mm")
    out.append(f"sides hemmed {d['hem']:g}mm" if d["hem"] > 0 else "sides unhemmed")
    return "; ".join(out)


def _made(node, profile) -> list[Diagnostic]:
    part = node.part
    d = describe(part, profile)
    if d is None:
        return [Diagnostic(INFO, "sewn-stock", part.path,
                           f"{part.path} is process \"sewn\" but not a sewn.panel, so aicad reads no cut pattern for "
                           f"it (sewn.md leaves it out): make it with sewn.panel(...) and sewn.sleeve(...)",
                           source=part._source, measured="no pattern", expected="a sewn.panel")]
    out = []
    lo = min(d["cut"])
    if d["roll_length"] is None:
        out.append(Diagnostic(WARNING, "sewn-width", part.path,
                              f"{part.path}: its cut piece is {_mm(d['cut'][0])} x {_mm(d['cut'][1])}, {_mm(lo)} "
                              f"across at its narrowest, wider than the {d['roll']:.0f}mm roll ([sewn] roll_width): "
                              f"it can't be cut in one piece; narrow it, buy a wider roll, or seam two panels",
                              source=part._source, measured=f"{lo:.0f}mm", expected=f"<= {d['roll']:.0f}mm"))
    (fl, fw), (cl, cw) = d["finished"], d["cut"]
    weight = f"; {d['mass']:.0f}g" if d["mass"] is not None else ""
    out.append(Diagnostic(INFO, "sewn-stock", part.path,
                          f"{part.path}: {fabric_text(d)}; finished {_mm(fl)} x {_mm(fw)}, cut {_mm(cl)} x "
                          f"{_mm(cw)} ({d['area'] / 1e6:.3g}m²); {ends_text(d)}{weight} (sewn.md)",
                          source=part._source, measured=f"{cl:.0f} x {cw:.0f}mm", expected=f"{fl:.0f} x {fw:.0f}mm"))
    return out


def blank(node, frame, text: str, material: str, profile) -> str:
    """A sewn panel's BOM blank (`aicad.process.Process.blank`): `489 x 448 mm cut from a 1524mm roll (sewn.md)`,
    else `text` (a sewn part that is not a panel)."""
    if profile is None:
        return text
    d = describe(node.part, profile)
    if d is None:
        return text
    cl, cw = (round(v, 1) + 0.0 for v in d["cut"])
    return f"{cl:g} x {cw:g} mm cut from a {d['roll']:.0f}mm roll (sewn.md)"
