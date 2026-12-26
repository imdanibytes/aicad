"""The examples' golden: the identity oracle first recorded for open core O1 (moving modules and the kit registry),
now every example's end-to-end record. Each example's own test file in `tests/examples/` binds its targets' test
(`test_unchanged = golden_test(...)`), so a change to one example rebuilds only that example's golden, and the CI
shards spread the examples over their runners; `tests/test_example_goldens.py` holds every target (every example's
`parts/*.py`, as `aicad test` finds them, a helper file's golden its `no-part` diagnostic; every loose `examples/*.py`;
and the variants E7's golden lists, `VARIANTS`) to exactly one test, and every golden to a target, so a new example
fails until its golden is recorded. For each target, built in a copy of its project with every check (and its
`OVERRIDES`):

- the reply's `checks` and `diagnostics` (as E7), sources relative to the project;
- per part of the tree (tool parts too): class, process and material as the reply's tree states them, its own body's
  mass (g, its own material) and world bounding box (mm), and the colour its STEP product gets (`aicad.kernel.xcaf`'s
  lookup: the part's own `colour`, or its process's);
- for the examples whose tests export a fab pack (`FAB`): built at heavy as the pack is, the pack's text files by
  relative path (tmp paths, dates and aicad's version normalised), and the names of its binary files.

Numbers are rounded (`_num`) so a last-bit difference of the kernel is not a change, and compared within float noise
(`tests.golden_compare`: another machine's BLAS and OCCT move a solve's late digits and a printed figure's last one);
bounding boxes are OCCT's optimal box (no triangulation), so a mesh made earlier by a check never moves them.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest -n auto tests/examples -k test_unchanged
"""
import gzip
import json
import math
import os
import re
import shutil
from pathlib import Path

import pytest
from threadpoolctl import threadpool_limits

from tests.golden_compare import as_recorded, assert_entries, mismatch, same, unlevelled

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "examples"
GOLDEN = Path(__file__).resolve().parents[1] / "fixtures" / "golden" / "open_core"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")

VARIANTS = ["router/variants/weak_router.py"]  # E7's golden's variant
# the examples whose tests export a fab pack (`aicad export --format fab`): their main part's pack is recorded
FAB = {"router/parts/router.py", "plotter/parts/plotter.py", "junction_box/parts/junction_box.py",
       "table/parts/table.py", "pc_case/parts/pc_case.py"}
# a target's overrides: the tire at its own test's coarse pitch (13 pitches in place of 64; at 64 it builds for over
# 20 minutes on a 4-CPU box)
OVERRIDES = {"tire/parts/tire.py": {"tire.casing.pitch": "150mm"}}
# a target's level: the rod's stress solve takes 44 minutes on 4 CPUs and the drone's arm's over ten, the snap clip's 25, so they stay
# under heavy; the whole drone is built at heavy with its build order, which a target that is not here leaves out
LEVELS = {"engine/parts/rod_strength.py": "medium", "drone/parts/arm.py": "medium", "snap_clip/parts/clip.py": "medium",
          "snap_box/parts/snap_box.py": "medium",  # build_order can't put a snap-on lid on (#425)
          "key_rack/parts/key_rack.py": "medium",  # above it, only the slicer's checks and the build order
          "drone/parts/drone.py": "heavy",
          "change_gear/parts/change_gear.py": "medium"}  # its G-code needs FreeCAD, which this may run without
BINARY = {".step", ".stp", ".stl", ".3mf", ".png", ".pdf", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm", ".glb",
          ".zip", ".npz"}


def targets() -> list[str]:
    """Each target as `<example>/<path in it>`, or a loose `<file>.py`, in name order."""
    found = [f"{p.parent.parent.name}/parts/{p.name}" for p in EXAMPLES.glob("*/parts/*.py") if p.name != "__init__.py"]
    found += [p.name for p in EXAMPLES.glob("*.py")]
    return sorted(found + VARIANTS)


def golden_path(target: str) -> Path:
    return GOLDEN / (target.removesuffix(".py").replace("/", "__") + ".json.gz")


def _read(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def _write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(path, "wb", mtime=0) as raw:  # mtime 0: the same golden is the same bytes
        raw.write(json.dumps(value, sort_keys=True, indent=0).encode("utf-8"))


def _num(x: float) -> float:
    """`x` to 7 significant digits (and -0 as 0)."""
    if not x or not math.isfinite(x):
        return 0.0 if x == 0 else x
    return float(f"{x:.7g}") + 0.0


def _rel(obj, root: Path):
    if isinstance(obj, str):  # the build_file call's own line is this file's, or `as_recorded`'s (which makes the
        # call), not the model's
        text = obj.replace(str(root) + os.sep, "").replace(str(root), "<root>").replace(str(REPO) + os.sep, "")
        return re.sub(r"tests/(?:examples/golden|golden_compare)\.py:\d+", "<the build_file call>", text)
    if isinstance(obj, (list, tuple)):
        return [_rel(x, root) for x in obj]
    if isinstance(obj, dict):
        if obj.get("name") == "program" and "provenance" in obj:  # which program answered, not the version this
            return {"name": "program", "value": obj["value"].split()[0]}  # machine has: its numbers are compared
        return {k: _rel(v, root) for k, v in obj.items()}
    if isinstance(obj, float):
        return _num(obj)
    return obj


def _project(target: str, tmp_path: Path) -> tuple[Path, str]:
    """`(root, file)`: a copy of `target`'s project and the target's path in it."""
    if "/" not in target:  # a loose example file: alone in its own root
        root = tmp_path / "loose"
        root.mkdir()
        shutil.copy(EXAMPLES / target, root / target)
        return root, target
    name, _, file = target.partition("/")
    return Path(shutil.copytree(EXAMPLES / name, tmp_path / name, ignore=IGNORE)), file


def _tree_rows(tree: dict) -> dict:
    """The reply's tree, by path: each part's class, process and material (value and where from)."""
    rows = {}

    def walk(node):
        rows[node["path"]] = {"class": node.get("class"), "process": node.get("process"),
                              "material": node.get("material")}
        for child in node.get("children") or []:
            walk(child)

    walk(tree)
    return rows


def _parts(result) -> dict:
    """By part path: its own body's mass and world box, and its STEP colour (`kernel.xcaf.build_doc`'s lookup)."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    from aicad.colour import colour_of
    from aicad.colour import parse as parse_colour
    from aicad.kernel.faces import volume_props
    from aicad.kernel.mass import nodes
    from aicad.kernel.xcaf import _process, process_colours
    from aicad.process import material_of

    profile = result.profile
    out, hues = {}, process_colours()
    for n in nodes(result.built):
        row = {}
        if n.body is not None:
            box = Bnd_Box()
            BRepBndLib.AddOptimal_s(n.body.shape, box, False, False)
            lo, hi = box.CornerMin(), box.CornerMax()
            row["bbox"] = None if box.IsVoid() else [_num(v) for v in (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())]
            if n.part.kind != "tool":
                grams = volume_props(n.body.shape).Mass() / 1000 * material_of(n.part, profile).density.value
                row["mass_g"] = _num(grams)
                painted = colour_of(n.part)
                row["colour"] = (parse_colour(painted)[1] if painted is not None
                                 else hues.get(_process(n.part, profile), hues["none"]))
        out[n.part.path] = row
    return out


DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?\b")


def _pack(out: Path, root: Path) -> dict:
    """The fab pack under `out`: text files' contents by relative path (normalised), binary files' names."""
    from importlib.metadata import version

    v = re.escape(version("aicad"))
    texts, binaries = {}, []
    for p in sorted(out.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(out).as_posix()
        if p.suffix.lower() in BINARY:
            binaries.append(rel)
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            binaries.append(rel)
            continue
        text = text.replace(str(out), "<out>").replace(str(root), "<root>").replace(str(REPO), "<repo>")
        text = re.sub(rf'(aicad |"version": "){v}\b', r"\1<version>", text)
        texts[rel] = DATE.sub("<date>", text)
    return {"texts": texts, "binaries": binaries}


def build(target: str, tmp_path: Path):
    """`target` built as its golden builds it, in a copy of its project under `tmp_path`: the `BuildResult`, for an
    example's own tests to read too (`golden_test(..., built=)`), so the example builds once."""
    from aicad import build_file

    root, file = _project(target, tmp_path)
    # one BLAS thread, as under -n (the plugin's OMP_NUM_THREADS=1): a solve's last bits, and the order of the
    # contributions at noise level that the stiffness lines list, would otherwise depend on how the run was started
    with threadpool_limits(1):
        # check levels: at heavy, the level the golden was recorded at; its build_order left out as it was then, but
        # where the example's tests export a fab pack, which runs it
        if target in FAB or target in LEVELS:
            return build_file(file, root=root, level=LEVELS.get(target, "heavy"), overrides=OVERRIDES.get(target))
        return as_recorded(build_file)(file, root=root, overrides=OVERRIDES.get(target))


def _record(target: str, result, tmp_path: Path) -> dict:
    from aicad.kernel.export import export

    root = Path(result.root)
    reply = result.to_dict()
    got = {"ok": reply["ok"], "checks": _rel(unlevelled(reply["checks"]), root),
           "diagnostics": _rel(reply["diagnostics"], root)}
    if result.built is not None:
        got["tree"] = _rel(_tree_rows(reply["tree"]), root)
        got["parts"] = _parts(result)
    if target in FAB:
        out = tmp_path / "out"
        written = export(result, "fab", out_dir=out)
        assert "error" not in written, written
        got["fab"] = _pack(out / "fab", root)
    return got


def _compare(target: str, got: dict, want: dict) -> None:
    for part in ("checks", "diagnostics"):  # float noise apart (`tests.golden_compare`)
        assert_entries(target, part, got[part], want[part])
    for part in ("tree", "parts"):
        a, b = got.get(part, {}), want.get(part, {})
        assert a.keys() == b.keys(), f"{target} {part}: paths differ: new {sorted(a.keys() - b.keys())[:20]}, " \
                                     f"gone {sorted(b.keys() - a.keys())[:20]}"
        for path in a:
            found = mismatch(a[path], b[path])
            assert found is None, f"{target} {part}[{path}] differs ({found}):\n got  {a[path]}\n want {b[path]}"
    a, b = got.get("fab"), want.get("fab")
    assert (a is None) == (b is None), f"{target}: fab pack recorded {b is not None}, made {a is not None}"
    if a is not None:
        assert a["binaries"] == b["binaries"], f"{target}: the pack's binary files differ"
        assert a["texts"].keys() == b["texts"].keys(), f"{target}: the pack's text files differ: " \
            f"new {sorted(a['texts'].keys() - b['texts'].keys())}, gone {sorted(b['texts'].keys() - a['texts'].keys())}"
        for rel, text in a["texts"].items():
            if same(text, b["texts"][rel]):
                continue
            mine, theirs = text.splitlines(), b["texts"][rel].splitlines()
            at = next((i for i, (x, y) in enumerate(zip(mine, theirs)) if not same(x, y)), None)
            where = (f"line {at + 1}:\n got  {mine[at]}\n want {theirs[at]}" if at is not None
                     else f"its end: {len(mine)} lines, golden {len(theirs)}")
            pytest.fail(f"{target}: fab/{rel} differs at {where}")
    assert got["ok"] == want["ok"], f"{target}: ok {got['ok']}, golden {want['ok']}"


def golden_test(*names: str, built: str | None = None):
    """The golden test of `names`' targets (each `<example>/<path in it>` or a loose `<file>.py`), for an example's
    own test file in `tests/examples/` to bind as `test_unchanged`; `tests/test_example_goldens.py` holds every target
    to exactly one such call. `built`: the name of the file's fixture holding the one target's `build()`, which the
    file's other tests read, so the example builds once for both."""
    assert built is None or len(names) == 1, "built= is one target's build"

    @pytest.mark.parametrize("target", names)
    def test_unchanged(target, tmp_path, request):
        path = golden_path(target)
        if not RECORD and not path.exists():
            pytest.fail(f"no golden for {target} ({path.relative_to(REPO)}): record it on purpose with "
                        f"AICAD_RECORD_GOLDEN=1 uv run pytest tests/examples -k 'test_unchanged and {target}'")
        result = request.getfixturevalue(built) if built else build(target, tmp_path)
        got = _record(target, result, tmp_path)
        if RECORD:
            _write(path, got)
            return
        _compare(target, got, _read(path))

    return test_unchanged
