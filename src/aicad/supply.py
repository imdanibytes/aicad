"""Design chains: what a
machine can make, what a design's parts need made, and whether a set of designs closes on itself.

- A `Capability` is a machine design's offer: the process it runs, the largest blank it takes (`envelope`, mm, long
  side x short side x thickness), the materials it cuts (each "ok", or "marginal" with why), the least inside-corner
  radius its cutter leaves, and the checks of the machine's own build the offer rests on (`evidence`). The machine's
  design computes it from its own model (the router's `lib/capability.py` reads its strokes and its cutter), so an
  edit to the machine moves the offer.
- A `Need` is one made part of a design: its process, material and blank in its shop frame (read from a build by
  `aicad.kernel.supply_needs`, as the fab pack's BOM reads them).
- `can_make(capability, need)` grades one pair; `match(needs, capabilities)` the best maker of each need, with every
  machine's reason for refusing; `chain(designs, start)` walks from one design through the machines that make its
  parts to the parts of those machines, and lists what nothing in the set makes.
- `lock(capabilities)` and `diff(old, new)`: a consumer's committed snapshot of the offers it was checked against,
  and what changed since: the cascade made visible (a machine edit that shrinks its envelope is a diff in every
  consumer's lock, and a `match` that no longer passes).

Pure Python: never imports OCP or `aicad.kernel`."""
import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


OK, MARGINAL, NONE = "ok", "marginal", "none"
PLASTICS = ("pla", "petg", "abs", "asa", "pa", "nylon", "pom", "acetal", "hdpe", "uhmw", "pc", "acrylic", "pmma")
TOL = 1e-6  # mm


def family_of(material: str) -> str:
    """A material's family, which a capability may list instead of every grade: a process's own families
    (`Process.families`: the machining kit's "aluminium" for any 6061, 5083..., "steel", "stainless", "brass" by
    prefix, "wood" for its woods, hardwood, softwood), else "plastic" (`PLASTICS`, by prefix), else the material
    itself."""
    from aicad.kit import function
    from aicad.process import in_house_process, processes

    in_house_process()  # the shop's own metals and woods are its families
    name = (material or "").lower()
    for made in processes().values():
        family = function(made.families)(name) if made.families is not None else None
        if family is not None:
            return family
    if name.split("_")[0] in PLASTICS:
        return "plastic"
    return name


@dataclass(frozen=True)
class Capability:
    """What one machine design makes: `machine` (its design's name), `version` (a digest of its sources, `digest`, or
    its package's version), `process` (a kind of `aicad.process.processes()`), `envelope` (mm: the longest and shortest
    side and the thickness of the largest blank it takes, in the blank's shop frame), `materials` (a material or
    `family_of` name -> "ok" or "marginal: <why>"), `inside_radius` (mm: the least inside-corner radius its cutter
    leaves, None: not read), `thick_marginal` (mm: a blank up to this thick is marginal, past `envelope`'s thickness:
    cut from both faces), `evidence` (the labels of the machine's own checks the offer rests on), `notes`."""

    machine: str
    version: str
    process: str
    envelope: tuple[float, float, float]
    materials: dict[str, str]
    inside_radius: float | None = None
    thick_marginal: float | None = None
    evidence: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        d = asdict(self)
        d["envelope"], d["evidence"], d["notes"] = list(self.envelope), list(self.evidence), list(self.notes)
        d["materials"] = dict(sorted(self.materials.items()))
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Capability":
        return cls(d["machine"], d["version"], d["process"], tuple(float(v) for v in d["envelope"]),
                   dict(d["materials"]), d.get("inside_radius"), d.get("thick_marginal"),
                   tuple(d.get("evidence", ())), tuple(d.get("notes", ())))

    def grade_material(self, material: str) -> str:
        """The material's grade here: its own entry, else its family's, else "none"."""
        for key in (material, family_of(material)):
            if key in self.materials:
                return self.materials[key]
        return NONE


@dataclass(frozen=True)
class Need:
    """One made part (or a group of like parts, `count`) of design `design`: `part` its path, `process` and `material`
    its effective ones, `size` its blank (mm) in its shop frame (x the long side, z the thickness, as
    `aicad.kernel.shop_frame` lays it)."""

    design: str
    part: str
    process: str
    material: str
    size: tuple[float, float, float]
    count: int = 1


@dataclass(frozen=True)
class MakerMatch:
    """A need and its best maker (`machine`, None: no machine in the set), its `grade` ("ok", "marginal", "none")
    and `reasons`: the maker's caveats, or every machine's refusal when none makes it."""

    need: Need
    machine: str | None
    grade: str
    reasons: tuple[str, ...] = ()


def _fmt(v: float) -> str:
    return f"{round(v, 1) + 0.0:g}"


def can_make(cap: Capability, need: Need) -> tuple[str, list[str]]:
    """`(grade, reasons)`: "ok" with no reasons; "marginal" with each caveat; "none" with each refusal. The blank
    fits when its two plan sides fit the envelope's either way round and its thickness is within it; up to
    `thick_marginal` it is marginal (cut from both faces)."""
    if need.process != cap.process:
        return NONE, [f"{cap.machine} runs {cap.process}, the part is {need.process}"]
    refusals, caveats = [], []
    grade = cap.grade_material(need.material)
    if grade == NONE:
        refusals.append(f"{cap.machine} does not cut {need.material} (it cuts {', '.join(sorted(cap.materials))})")
    elif grade != OK:
        caveats.append(f"{need.material}: {grade}")
    long_, short_ = sorted(need.size[:2], reverse=True)
    elong, eshort = sorted(cap.envelope[:2], reverse=True)
    if long_ > elong + TOL or short_ > eshort + TOL:
        refusals.append(f"its blank's {_fmt(long_)} x {_fmt(short_)}mm is over {cap.machine}'s "
                        f"{_fmt(elong)} x {_fmt(eshort)}mm")
    thick = need.size[2]
    if thick > cap.envelope[2] + TOL:
        if cap.thick_marginal is not None and thick <= cap.thick_marginal + TOL:
            caveats.append(f"{_fmt(thick)}mm thick is over {_fmt(cap.envelope[2])}mm from one face: cut from both")
        else:
            refusals.append(f"{_fmt(thick)}mm thick is over {cap.machine}'s "
                            f"{_fmt(cap.thick_marginal or cap.envelope[2])}mm")
    if refusals:
        return NONE, refusals
    return (MARGINAL, caveats) if caveats else (OK, [])


_RANK = {OK: 0, MARGINAL: 1, NONE: 2}


def match(needs, caps) -> list[MakerMatch]:
    """Each need's best maker among `caps` (ok before marginal; ties by machine name), or none with every machine's
    refusal (a need whose process no machine runs says so once)."""
    out = []
    for need in needs:
        graded = sorted(((can_make(c, need), c.machine) for c in caps), key=lambda g: (_RANK[g[0][0]], g[1]))
        if graded and graded[0][0][0] != NONE:
            (grade, reasons), machine = graded[0]
            out.append(MakerMatch(need, machine, grade, tuple(reasons)))
            continue
        runs = [(g, m) for g, m in graded if not g[1][0].startswith(f"{m} runs ")]
        reasons = tuple(f"{m}: {'; '.join(r)}" for (_, r), m in runs) or \
            (f"no machine in the set runs {need.process}",)
        out.append(MakerMatch(need, None, NONE, reasons))
    return out


@dataclass
class Design:
    """One design in a chain: its `name`, its made parts' `needs` and what it `offers` (a machine's capabilities;
    none for a product)."""

    name: str
    needs: list[Need] = field(default_factory=list)
    offers: list[Capability] = field(default_factory=list)


def chain(designs, start: str) -> dict[str, list[MakerMatch]]:
    """Each design reached from `start` -> its needs' matches: `start`'s parts, then the parts of every machine that
    makes one of them, and so on (a machine that makes its own parts closes on itself: it is walked once)."""
    by_name = {d.name: d for d in designs}
    caps = [c for d in designs for c in d.offers]
    maker_of = {c.machine: d.name for d in designs for c in d.offers}
    out, todo = {}, [start]
    while todo:
        name = todo.pop(0)
        if name in out:
            continue
        out[name] = match(by_name[name].needs, caps)
        todo += [maker_of[m.machine] for m in out[name] if m.machine is not None and maker_of[m.machine] not in out]
    return out


def report(walk: dict[str, list[MakerMatch]]) -> str:
    """The chain as text: per design, its needs grouped by maker and grade, then what nothing makes."""
    lines = []
    for design, matches in walk.items():
        lines.append(f"{design}: {len(matches)} made part kinds")
        for m in matches:
            n = m.need
            size = " x ".join(_fmt(v) for v in n.size)
            who = m.machine or "nothing in the set"
            lines.append(f"  {m.grade:8} {n.part} x{n.count} ({n.process}, {n.material}, {size}mm) <- {who}")
            for r in m.reasons:
                lines.append(f"           {r}")
    return "\n".join(lines)


def digest(root, overrides: dict[str, str] | None = None, patterns=("**/*.py", "project.toml")) -> str:
    """A design's version when it is not a package: the sha256 (first 12) over its sources' paths and bytes, and the
    `overrides` it is read with (none: the design as written)."""
    root = Path(root)
    h = hashlib.sha256(json.dumps(sorted((overrides or {}).items())).encode() if overrides else b"")
    for path in sorted({p for pat in patterns for p in root.glob(pat) if "__pycache__" not in p.parts}):
        h.update(path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    return h.hexdigest()[:12]


def lock(caps) -> str:
    """The lock text a consumer commits: its machines' offers, sorted, as JSON."""
    return json.dumps({"capabilities": [c.to_dict() for c in sorted(caps, key=lambda c: (c.machine, c.process))]},
                      indent=2, sort_keys=True) + "\n"


def read_lock(text: str) -> list[Capability]:
    return [Capability.from_dict(d) for d in json.loads(text)["capabilities"]]


def diff(old, new) -> list[str]:
    """What changed between two sets of offers, one line a field: a machine gone or new, and each changed field of
    one present in both (its version included)."""
    a, b = ({(c.machine, c.process): c.to_dict() for c in caps} for caps in (old, new))
    out = []
    for key in sorted(a.keys() | b.keys()):
        name = f"{key[0]} ({key[1]})"
        if key not in b:
            out.append(f"{name}: gone")
        elif key not in a:
            out.append(f"{name}: new")
        else:
            out += [f"{name}: {f} {a[key][f]!r} -> {b[key][f]!r}" for f in a[key] if a[key][f] != b[key][f]]
    return out
