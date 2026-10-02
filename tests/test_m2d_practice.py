"""The M2d proof loop (M2d Task 6): five parts, each modelled twice per round
by fresh agents from the public surface only (README, examples, CLI help,
`aicad skill`), in `docs/superpowers/practice/m2d/round-<r>/<slug>-<k>/`.

For the final round recorded in `REPORT.md` (its line `Final round: <r>`),
each of the ten projects builds with `aicad test --json` ok, with no `error`
and no `deprecated` row and at least one check, all passing; each build lists
the `designing-an-object` skill. The structural asserts encode only the
must-haves of `PARTS.md` that are measurable: the boxes use the wood kit with
no unexplained butt; the shelf bracket has a loaded port and no
`port-obstructed` or `load-on-brace`; the enclosure cuts its opening with a
tool and has no `opening-too-small`. The scorer's verdict, not this module,
is the criterion.

This module is written before round 1, so it fails until the final round's
directories exist. Each project is copied to a temporary directory and built
once per module, with the package's own skills only, so no build cache lands
in the repo."""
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
PRACTICE = REPO / "docs" / "superpowers" / "practice" / "m2d"
SLUGS = ["shelf_bracket", "sliding_box", "enclosure", "spice_rack", "storage_box"]
ATTEMPTS = [1, 2]
PROJECTS = [f"{slug}-{k}" for slug in SLUGS for k in ATTEMPTS]
FINAL = re.compile(r"^Final round: (\d+)\s*$", re.MULTILINE)
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


def _cli(*argv) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([str(a) for a in argv])
    return code, out.getvalue()


def _final_round() -> tuple[Path | None, str | None]:
    """The final round's directory, from `REPORT.md`'s line `Final round: <r>`,
    or the reason there is none (asserted in each test, so it fails there)."""
    report = PRACTICE / "REPORT.md"
    if not report.is_file():
        return None, f"no {report}: the controller records the final round there as 'Final round: <r>'"
    found = FINAL.findall(report.read_text(encoding="utf-8"))
    if len(found) != 1:
        return None, f"{report} must have exactly one line 'Final round: <r>', found {found}"
    path = PRACTICE / f"round-{found[0]}"
    if not path.is_dir():
        return None, f"REPORT.md names round {found[0]}, but {path} does not exist"
    return path, None


def _slug(project: str) -> str:
    return project.rsplit("-", 1)[0]


@pytest.fixture(scope="module")
def final() -> tuple[Path | None, str | None]:
    return _final_round()


def _round_dir(final) -> Path:
    path, problem = final
    assert path is not None, problem
    return path


@pytest.fixture(scope="module")
def replies(final, tmp_path_factory) -> dict:
    """Each existing project's `aicad test --json` reply, built once, with
    the package's own skills only; `None` for a project that does not exist;
    empty when there is no final round."""
    path, _ = final
    out = {}
    if path is None:
        return out
    tmp = tmp_path_factory.mktemp("m2d_practice")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv(skills.ENV, str(skills.PACKAGE_DIR))
        mp.setenv(skills.ENV_ONLY, "1")
        for project in PROJECTS:
            if not (path / project / "project.toml").is_file():
                out[project] = None
                continue
            root = Path(shutil.copytree(path / project, tmp / project, ignore=IGNORE))
            code, text = _cli("test", root, "--json")
            out[project] = (code, json.loads(text))
    return out


def _reply(replies: dict, project: str) -> dict:
    assert replies, _final_round()[1]
    got = replies[project]
    assert got is not None, f"{project}: no project in the final round"
    return got[1]


def _main(replies: dict, project: str) -> dict:
    """The main part's build result: `parts/<slug>.py`."""
    parts = {p["target"]: p for p in _reply(replies, project)["parts"]}
    target = f"parts/{_slug(project)}.py"
    assert target in parts, (project, sorted(parts))
    return parts[target]["result"]


def _nodes(node: dict):
    """The node and every node below it in a build's tree."""
    yield node
    for child in node.get("children", []):
        yield from _nodes(child)


def _diagnostics(replies: dict, project: str) -> list[dict]:
    """Every diagnostic of every build in the project, allowed ones too."""
    return [d for p in _reply(replies, project)["parts"] for d in p["result"]["diagnostics"]]


def _projects_of(slug: str) -> list[str]:
    return [p for p in PROJECTS if _slug(p) == slug]


# --- the briefs -----------------------------------------------------------------------------------


def test_the_tasks_name_every_slug_and_keep_the_designs_out():
    tasks = (PRACTICE / "TASKS.md").read_text(encoding="utf-8")
    assert all(f"slug `{slug}`" in tasks for slug in SLUGS)
    assert "PARTS.md" not in tasks and "Conventional design" not in tasks  # for scoring, not for the agent


def test_the_brief_names_the_workflow_skill_and_the_sources():
    brief = (PRACTICE / "BRIEF.md").read_text(encoding="utf-8")
    for source in ("uv run aicad skill designing-an-object", "uv run aicad help lints", "uv run aicad skill NAME"):
        assert source in brief, source
    assert "aicad guide" not in brief  # the guides are gone from the sources
    assert "Check item" in brief and "round-<r>/<slug>-<k>/" in brief


def test_the_parts_list_every_slug():
    parts = (PRACTICE / "PARTS.md").read_text(encoding="utf-8")
    assert all(f"`{slug}`" in parts for slug in SLUGS)


# --- each project of the final round ------------------------------------------------------------


@pytest.mark.parametrize("project", PROJECTS)
def test_the_project_exists_with_its_main_part_and_ignores_its_renders(final, project):
    round_dir = _round_dir(final)
    root = round_dir / project
    assert (root / "project.toml").is_file(), project
    assert (root / "parts" / f"{_slug(project)}.py").is_file(), project
    assert (root / ".gitignore").read_text() == "out/\n.aicad/\n", project
    assert (round_dir / f"REPORT-{project}.md").is_file(), project


@pytest.mark.parametrize("project", PROJECTS)
def test_the_project_passes_aicad_test(replies, project):
    reply = _reply(replies, project)
    assert replies[project][0] == 0 and reply["ok"] is True, (project, reply)
    for part in reply["parts"]:
        result = part["result"]
        where = (project, part["target"])
        assert not [d for d in result["diagnostics"] if d["level"] == "error"], (where, result["diagnostics"])
        assert not [d for d in result["diagnostics"] if d["code"] == "deprecated"], (where, result["diagnostics"])


@pytest.mark.parametrize("project", PROJECTS)
def test_the_main_part_has_checks_and_all_pass(replies, project):
    checks = _main(replies, project)["checks"]
    assert checks, project
    assert all(c["status"] == "pass" for c in checks), (project, checks)


@pytest.mark.parametrize("project", PROJECTS)
def test_every_build_lists_the_workflow_skill(replies, project):
    for part in _reply(replies, project)["parts"]:
        names = [s["name"] for s in part["result"]["skills"]]
        assert "designing-an-object" in names, (project, part["target"], names)


# --- the measurable must-haves ------------------------------------------------------------------


@pytest.mark.parametrize("project", _projects_of("sliding_box") + _projects_of("storage_box"))
def test_the_boxes_use_the_wood_kit_with_no_unexplained_butt(replies, project):
    tree = _main(replies, project)["tree"]
    calls = [c for node in _nodes(tree) for c in node.get("kit_calls", [])]
    assert calls, (project, "no wood-kit joint in the tree")
    bare = [c["name"] for c in calls if c["call"] == "wood.butt" and not c["reason"]]
    assert not bare, (project, "wood.butt without a reason", bare)


@pytest.mark.parametrize("project", _projects_of("shelf_bracket"))
def test_the_shelf_bracket_has_a_loaded_port_and_carries_it_square(replies, project):
    tree = _main(replies, project)["tree"]
    loaded = [p["path"] for node in _nodes(tree) for p in node.get("ports", []) if p.get("load") is not None]
    assert loaded, (project, "no port states load=")
    codes = {"port-obstructed", "load-on-brace"}
    hit = [(d["code"], d["path"]) for d in _diagnostics(replies, project) if d["code"] in codes]
    assert not hit, (project, hit)  # allowed or not: the arm's top must be clear and square to the load


@pytest.mark.parametrize("project", _projects_of("enclosure"))
def test_the_enclosure_cuts_its_opening_with_a_tool_that_reaches(replies, project):
    tree = _main(replies, project)["tree"]
    tools = [node["path"] for node in _nodes(tree) if node.get("kind") == "tool"]
    assert tools, (project, "no Tool (a Plug) in the tree")
    hit = [d["path"] for d in _diagnostics(replies, project) if d["code"] == "opening-too-small"]
    assert not hit, (project, hit)  # allowed or not: the plug must reach its seat
