"""The growth kit's plugin, `growth.free` (analysis layer spec §4 row P5, §2.8): free thermal expansion of one
assembly's parts, from an anchor along the connection graph. Pure: it reads `temperature` and the backbone's growth
tree, port points and expansions for its scope, and writes `strain[part]` and `shift[port]`, each with a band.

- **Strain.** ε = α·(T − T_ref): α the part's material's (the part class's `expansion`, else the project's
  `[materials.<name>] expansion`, else the kit's table, `growth_data`), T its `temperature` (the network's, else its
  declared `service_temp`), T_ref the assembly temperature the model is drawn at (20°C unless said). A wood's strain
  is across its grain (the larger); along it the shift uses its along-grain α.
- **Shift.** The tree (`GrowthPart`): from the anchor, each part reached by the fewest joints (ties by name), each
  entered at the point its joint to the part before it sits (its screws' middle, a joint's anchor, a press fit's or
  slide's point, else its contacts' middle by area). A part grows about its entry point: a point x of it moves by
  u(entry) + ε·(x − entry), its entry moving as the part before it moves there. So a port's shift is
  Σ ε_i·lever_i over the parts on its path, `lever_i` from where the path enters part i to where it leaves it (to the
  port, on the last): linear in every ΔT, 0 at the anchor's point and at ΔT = 0. A wood part splits each lever along
  and across its grain, each with its own α.
- **Free expansion only** (spec §5 item 5): no thermal stress, no bowing; where two paths meet (a loop in the graph)
  their free growths disagree, which is constrained mismatch: not modelled (the reply says so).
- **The band.** Each value is linear in each part's ΔT and bilinear in it and its material's α: Σ_m α_m·S_m, S_m the
  sum over the terms of material m of w·(T − T_ref). Each part's T is taken anywhere in its band, independently (the
  network's corners move them together, so this is wider than theirs: conservative), and each material's α anywhere
  in its band, one α per material (two aluminium parts expand alike): S_m's range is the sum of its terms' ends, and
  α_m·S_m's the least and most of its four corners. Conservative, so it holds every interior draw (fuzzed); exact for
  parts of one way, wider for a wood part (its T in its along and across groups taken apart) and wherever two parts
  of one material in fact differ in α (one α per material narrows a gap between them).

Lengths in mm, temperatures in °C, α in 1/K.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.facets import AnalysisError
from aicad.analysis.plugin import FacetValue
from aicad.checks import Input
from aicad.core.iso286 import T_REF  # the assembly temperature a model is drawn at, unless growth.free(t_ref=) says
from aicad.core.vec import dot as _dot, sub as _sub

FREE = ("free expansion only: each part grows about the point its path from the anchor enters it; no thermal stress, "
        "no bowing, and where two paths meet (a frame of mixed metals bolted all round) the mismatch is not modelled")
BAND = ("each part's temperature anywhere in its band, independently, and each material's α anywhere in its band (one "
        "α per material)")


@dataclass(frozen=True)
class GrowthPart:
    """One part on the growth tree: `parent` (the part its path comes from; None for the anchor), `entry` (mm, the
    model's axes: where the path enters it; the anchor's point for the anchor), `grain` (a wood's grain direction, a
    unit vec3, else None), `via` (how it is joined to its parent, in words)."""

    parent: object
    entry: tuple
    grain: tuple | None = None
    via: str = ""


@dataclass(frozen=True)
class GrowthPort:
    """A port's `part` (its unit's key on the tree) and its `point` (mm, the model's axes: its frame's origin)."""

    part: object
    point: tuple


@dataclass(frozen=True)
class Expansion:
    """A part's material `name` and its α, 1/K, `(nominal, low, high)`: `across` (every way, or a wood's across its
    grain) and `along` (a wood's along its grain, else None), with `said` (where it came from)."""

    name: str
    across: tuple
    along: tuple | None = None
    said: str = ""


def chain(tree: dict, part) -> list:
    """The parts from the anchor to `part`, anchor first."""
    out, seen = [], set()
    k = part
    while k is not None:
        if k in seen:
            raise AnalysisError(f"the growth tree loops at {k}", code="bad-analysis")
        seen.add(k)
        out.append(k)
        k = tree[k].parent
    return out[::-1]


def levers(tree: dict, part, point) -> list:
    """`[(part, lever)]`: each part on `part`'s path with the vector (mm) from where the path enters it to where it
    leaves it (`point`, on `part` itself)."""
    path = chain(tree, part)
    out = []
    for i, k in enumerate(path):
        end = tree[path[i + 1]].entry if i + 1 < len(path) else point
        out.append((k, _sub(end, tree[k].entry)))
    return out


def terms(tree: dict, part, point) -> list:
    """`[(part, way, vector)]`: `levers` with a wood's split along (`"along"`) and across (`"across"`) its grain;
    every other part's whole (`"across"`: its one α). The shift is Σ α(part, way)·(T(part) − T_ref)·vector."""
    out = []
    for k, v in levers(tree, part, point):
        g = tree[k].grain
        if g is None:
            out.append((k, "across", v))
            continue
        s = _dot(v, g)
        along = tuple(s * x for x in g)
        out += [(k, "along", along), (k, "across", _sub(v, along))]
    return out


def alpha(exp: Expansion, way: str) -> tuple:
    """`exp`'s α `(nominal, low, high)` for `way`: a wood's along its grain, else its one."""
    return exp.along if way == "along" and exp.along is not None else exp.across


def linear(weights: dict, temps: dict, bands: dict, exps: dict, t_ref: float) -> tuple:
    """`(nominal, low, high)` of Σ α(part, way)·(T(part) − T_ref)·w over `weights` ((part, way) -> w): each part's T
    in `bands` (part -> (low, high)) independently, each material's α in its band, one per material (and way)."""
    nominal = 0.0
    groups: dict = {}  # (material, way) -> [α, S_lo, S_hi]
    for (k, way), w in sorted(weights.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if w == 0.0:
            continue
        a = alpha(exps[k], way)
        t = temps[k]
        lo, hi = bands.get(k, (t, t))
        nominal += a[0] * (t - t_ref) * w
        ends = sorted((w * (lo - t_ref), w * (hi - t_ref)))
        g = groups.setdefault((exps[k].name, way, a), [0.0, 0.0])
        g[0] += ends[0]
        g[1] += ends[1]
    low = high = 0.0
    for (_, _, a), (s_lo, s_hi) in groups.items():
        corners = [x * s for x in (a[1], a[2]) for s in (s_lo, s_hi)]
        low += min(corners)
        high += max(corners)
    # the nominal lies in the band (each α and S in its own): rounding alone could put it a hair outside
    return nominal, min(low, nominal), max(high, nominal)


def weights_along(term_list, direction, sign: float = 1.0, into: dict | None = None) -> dict:
    """`(part, way) -> w`: each term's vector along `direction` (times `sign`), summed per part and way."""
    out = {} if into is None else into
    for k, way, v in term_list:
        out[(k, way)] = out.get((k, way), 0.0) + sign * _dot(v, direction)
    return out


AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def strain_band(exp: Expansion, t: float, band: tuple, t_ref: float) -> tuple:
    """`(nominal, low, high)` of α·(T − T_ref): `exp`'s across (or only) α, T in `band`."""
    a = exp.across
    corners = [x * (y - t_ref) for x in (a[1], a[2]) for y in band]
    nominal = a[0] * (t - t_ref)
    return nominal, min(min(corners), nominal), max(max(corners), nominal)


def hot_gap(tree: dict, exps: dict, temps: dict, bands: dict, t_ref: float, a, p, b, q, cold: float) -> tuple:
    """`(nominal, low, high)` of the gap between point `p` on part `a` and `q` on part `b` (mm), `cold` apart along
    n = (q − p)/|q − p|, once each part has grown freely: cold + (u_b(q) − u_a(p))·n, its band as `linear`'s with the
    parts both paths share counted once (their growth moves both ends alike)."""
    d = _sub(q, p)
    norm = math.sqrt(_dot(d, d))
    if norm <= 0:
        raise AnalysisError("a gap of 0 has no normal", code="not-measurable")
    n = tuple(x / norm for x in d)
    w = weights_along(terms(tree, b, q), n)
    weights_along(terms(tree, a, p), n, -1.0, w)
    nominal, low, high = linear(w, temps, bands, exps, t_ref)
    return cold + nominal, cold + low, cold + high


@dataclass(frozen=True)
class FreeGrowth:
    """The plugin `growth.free` for one scope (`scope`, the checking assembly's path) from `anchor` (a part's or a
    port's path, `anchor_point` its point, mm), at `t_ref` °C. It reads `mean_temperature` and the backbone's
    `growth_tree:<scope>@<anchor>`, `growth_ports:<scope>` and `growth_alpha:<scope>`; writes `strain` for each part on
    the tree and `shift` for each port of one, with their bands."""

    scope: str
    anchor: str
    t_ref: float = T_REF
    source: str | None = None
    name: ClassVar[str] = "growth.free"
    version: ClassVar[int] = 2
    carries_bands: ClassVar[bool] = True
    reads: ClassVar[tuple] = ("mean_temperature",)
    writes: ClassVar[tuple] = ("strain", "shift")

    @property
    def views(self) -> tuple:
        return (f"growth_tree:{self.scope}@{self.anchor}", f"growth_ports:{self.scope}", f"growth_alpha:{self.scope}")

    def solve(self, view) -> dict:
        tree_view, ports_view, exp_view = self.views
        # each view: key -> (value, origin), a value None where it has none, its origin then why
        tree = {k: v for k, (v, _) in view.attribute(tree_view).items()}
        ports = {k: v for k, (v, _) in view.attribute(ports_view).items() if v is not None}
        port_why = {k: why for k, (v, why) in view.attribute(ports_view).items() if v is None}
        exps = {k: v for k, (v, _) in view.attribute(exp_view).items() if v is not None}
        exp_why = {k: why for k, (v, why) in view.attribute(exp_view).items() if v is None}
        temps = view.read("mean_temperature")
        t, tb, missing_part = {}, {}, {}
        for k in sorted(tree):
            if k not in temps.values:
                missing_part[k] = temps.missing.get(k) or f"{k}: no temperature for it ({temps.writer})"
                continue
            t[k] = float(temps.values[k])
            lo, hi = temps.bands.get(k, (t[k], t[k]))
            tb[k] = (float(lo), float(hi))
            if k not in exps:
                missing_part[k] = exp_why.get(k) or f"{k}: its material has no expansion in aicad"
        strain, strain_bands, strain_origin = {}, {}, {}
        for k in sorted(tree):
            if k in missing_part:
                continue
            nominal, lo, hi = strain_band(exps[k], t[k], tb[k], self.t_ref)
            strain[k], strain_bands[k], strain_origin[k] = nominal, (lo, hi), f"{exps[k].name}: {exps[k].said}"
        shift, shift_bands, shift_origin, shift_missing = {}, {}, {}, {}
        for p in sorted(set(ports) | set(port_why)):
            if p not in ports:
                shift_missing[p] = port_why[p]
                continue
            gp = ports[p]
            if gp.part not in tree:
                shift_missing[p] = (f"{p}: its part {gp.part} is not joined to the anchor {self.anchor} through "
                                    f"screws, contacts or joints in {self.scope}: no path to grow along")
                continue
            ts = terms(tree, gp.part, gp.point)
            gone = sorted({k for k, _, _ in ts} & set(missing_part))
            if gone:
                shift_missing[p] = f"{p}: its path crosses " + "; ".join(missing_part[k] for k in gone)
                continue
            lo3, hi3, val = [], [], []
            for axis in AXES:
                nominal, lo, hi = linear(weights_along(ts, axis), t, tb, exps, self.t_ref)
                val.append(nominal)
                lo3.append(lo)
                hi3.append(hi)
            shift[p], shift_bands[p] = tuple(val), (tuple(lo3), tuple(hi3))
            shift_origin[p] = " -> ".join(k.path for k in chain(tree, gp.part))
        assumed = (Input("assembly temperature", f"{self.t_ref:g}°C", "declared" if self.t_ref != T_REF else "typical",
                         "growth.free(t_ref=): the temperature the model is drawn at"),
                   Input("anchor", self.anchor, "declared", "growth.free(anchor=)"),
                   Input("expansion", "by material: " + ", ".join(sorted({
                       f"{e.name} {e.across[0] * 1e6:.3g}e-6/K" for k, e in exps.items() if k in strain})) or "none",
                         "typical", "aicad.kits.growth.growth_data (aicad help growth)"),
                   Input("growth", FREE, "derived", "growth.free (spec §5 item 5)"),
                   Input("band", BAND, "derived", "growth.free's band"))
        return {"strain": FacetValue(strain, self.name, strain_origin, assumed, "", missing_part, strain_bands),
                "shift": FacetValue(shift, self.name, shift_origin, assumed, "", shift_missing, shift_bands)}


__all__ = ["AXES", "BAND", "Expansion", "FREE", "FreeGrowth", "GrowthPart", "GrowthPort", "T_REF", "alpha", "chain",
           "hot_gap", "levers", "linear", "strain_band", "terms", "weights_along"]
