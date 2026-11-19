"""The M2d re-run (M2d Task 9): the twelve parts of the M2 practice re-run,
modelled again after M2d by fresh agents from the public surface only, in
`docs/superpowers/practice/m2d/rerun/<slug>/`, with three task statements
fixed first (the bookshelf's wording, and sizes for the knob and the
enclosure that no example or skill example has).

Each project builds with `aicad test --json` ok, with no `error` and no
`deprecated` row, and the main part has at least one check, all passing;
every build lists the `designing-an-object` skill; the bookshelf and the
picture frame are assemblies of one part per piece (as
`tests/test_m2c_practice.py` asserts). The scorer's verdict, not this
module, is criterion 5.

This module is written before the agents run, so it fails until they are
done (the projects do not exist yet). Each project is copied to a temporary
directory and built once per module, with the package's own skills only,
so no build cache lands in the repo."""
import contextlib
import io
import json
import re
import shutil
from pathlib import Path

import pytest

from aicad import skills
from aicad.cli import main

REPO = Path(__file__).parent.parent
RERUN = REPO / "docs" / "superpowers" / "practice" / "m2d" / "rerun"
SLUGS = ["wall_hook", "cable_clip", "hex_organizer", "gridfinity_bin", "knob",
         "shelf_bracket", "pipe_flange", "pillow_block", "picture_frame", "sliding_box",
         "bookshelf", "enclosure"]
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
LENGTH = re.compile(r"Length = ([0-9.]+) \* mm")


def _cli(*argv) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([str(a) for a in argv])
    return code, out.getvalue()


@pytest.fixture(scope="module")
def replies(tmp_path_factory) -> dict:
    """Each existing project's `aicad test --json` reply, built once, with the
    package's own skills only; `None` for a project that does not exist."""
    tmp = tmp_path_factory.mktemp("m2d_rerun")
    out = {}
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv(skills.ENV, str(skills.PACKAGE_DIR))
        mp.setenv(skills.ENV_ONLY, "1")
        for slug in SLUGS:
            if not (RERUN / slug / "project.toml").is_file():
                out[slug] = None
                continue
            root = Path(shutil.copytree(RERUN / slug, tmp / slug, ignore=IGNORE))
            code, text = _cli("test", root, "--json")
            out[slug] = (code, json.loads(text))
    return out


def _reply(replies: dict, slug: str) -> dict:
    got = replies[slug]
    assert got is not None, f"{slug}: no project at {RERUN / slug}"
    return got[1]


def _main(replies: dict, slug: str) -> dict:
    """The main part's build result: `parts/<slug>.py`."""
    parts = {p["target"]: p for p in _reply(replies, slug)["parts"]}
    assert f"parts/{slug}.py" in parts, (slug, sorted(parts))
    return parts[f"parts/{slug}.py"]["result"]


# --- the tasks ------------------------------------------------------------------------------------


def _tasks() -> str:
    return (RERUN / "TASKS.md").read_text(encoding="utf-8")


def test_the_tasks_name_every_slug():
    tasks = _tasks()
    assert all(f"slug `{slug}`" in tasks for slug in SLUGS)
    assert "Tests:" not in tasks  # for scoring, not for the agent


def test_the_bookshelf_task_says_what_counts_and_where_the_hole_is():
    tasks = _tasks()
    assert "four shelves above the base, plus a top" in tasks
    assert "the cord hole's centre 30mm from the back panel's front face" in tasks


def _lengths(*paths: Path) -> set[float]:
    """Every `Length = N * mm` param value in the Python files under `paths`."""
    found = set()
    for path in paths:
        for file in ([path] if path.is_file() else path.rglob("*.py")):
            found |= {float(v) for v in LENGTH.findall(file.read_text(encoding="utf-8"))}
    return found


def test_the_knobs_sizes_are_in_no_knob_example():
    tasks = _tasks()
    given = {40.0, 22.0, 6.35, 5.8, 14.0}
    assert "40mm across and 22mm tall, for a 6.35mm (1/4 in) D-shaft measuring 5.8mm across its flat" in tasks
    assert "goes 14mm into the knob" in tasks
    assert not given & _lengths(REPO / "examples" / "knob"), given & _lengths(REPO / "examples" / "knob")


def test_the_enclosures_board_is_in_no_enclosure_example():
    tasks = _tasks()
    assert "84 × 45 × 1.6mm board with four M3 mounting holes on a 76 × 37mm rectangle and 14mm" in tasks
    examples = _lengths(REPO / "examples" / "enclosure", skills.PACKAGE_DIR / "housing-electronics" / "example")
    guide = (REPO / "src" / "aicad" / "guides" / "fdm-enclosures.md").read_text(encoding="utf-8")
    examples |= {float(v) for v in LENGTH.findall(guide)}
    given = {84.0, 45.0, 76.0, 37.0, 14.0}
    assert not given & examples, given & examples


# --- each project ---------------------------------------------------------------------------------


@pytest.mark.parametrize("slug", SLUGS)
def test_the_project_exists_with_a_part_file_and_ignores_its_renders(slug):
    root = RERUN / slug
    assert (root / "project.toml").is_file(), slug
    assert (root / "parts" / f"{slug}.py").is_file(), slug
    assert (root / ".gitignore").read_text() == "out/\n.aicad/\n", slug


@pytest.mark.parametrize("slug", SLUGS)
def test_the_project_passes_aicad_test(replies, slug):
    reply = _reply(replies, slug)
    assert replies[slug][0] == 0 and reply["ok"] is True, (slug, reply)
    for part in reply["parts"]:
        result = part["result"]
        where = (slug, part["target"])
        # R2: a CNC lint's error can be allowed (`diagnostics.allowable_errors()`, the build stays ok): only an
        # unallowed one fails
        assert not [d for d in result["diagnostics"] if d["level"] == "error" and not d.get("suppressed_reason")], \
            (where, result["diagnostics"])
        assert not [d for d in result["diagnostics"] if d["code"] == "deprecated"], (where, result["diagnostics"])


@pytest.mark.parametrize("slug", SLUGS)
def test_the_main_part_has_checks_and_all_pass(replies, slug):
    checks = _main(replies, slug)["checks"]
    assert checks, slug
    assert all(c["status"] == "pass" for c in checks), (slug, checks)


@pytest.mark.parametrize("slug", SLUGS)
def test_every_build_lists_the_workflow_skill(replies, slug):
    for part in _reply(replies, slug)["parts"]:
        names = [s["name"] for s in part["result"]["skills"]]
        assert "designing-an-object" in names, (slug, part["target"], names)


# --- the assemblies -------------------------------------------------------------------------------


def test_the_bookshelf_is_an_assembly_of_one_part_per_piece(replies):
    """2 sides, a base, 4 shelves, a top and a back: at least 7 child parts, as M2c asserted."""
    tree = _main(replies, "bookshelf")["tree"]
    assert tree["kind"] == "assembly", tree["kind"]
    parts = [c for c in tree["children"] if c["kind"] == "part"]
    assert len(parts) >= 7, [c["path"] for c in tree["children"]]


def test_the_picture_frame_is_an_assembly_of_four_rails(replies):
    """One part per piece: four rails, each mitred to two others by the wood
    kit; any other piece (glass, backing, splines) is a part of its own, and a
    cutter is a tool."""
    tree = _main(replies, "picture_frame")["tree"]
    assert tree["kind"] == "assembly", tree["kind"]
    kinds = {c["path"].rsplit(".", 1)[-1]: c["kind"] for c in tree["children"]}
    assert set(kinds.values()) <= {"part", "tool"}, kinds
    mitres = [k for k in tree["kit_calls"] if k["call"] == "wood.mitre"]
    assert len(mitres) == 4, [k["call"] for k in tree["kit_calls"]]
    rails = {r for k in mitres for r in (k["args"]["a"], k["args"]["b"])}
    assert len(rails) == 4 and all(kinds.get(r) == "part" for r in rails), (rails, kinds)
