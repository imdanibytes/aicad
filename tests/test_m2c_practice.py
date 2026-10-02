"""The M2 practice re-run (M2c Task 7): twelve practice parts, modelled by
fresh agents from the public docs only, in `docs/superpowers/practice/m2/<slug>/`.
Each project builds with `aicad test --json` ok, with no `error` and no
`deprecated` row and at least one check, all passing; the assemblies have one
part per piece.

This module is written before the agents run, so it fails until they are done
(the projects do not exist yet). Each project is copied to a temporary
directory and built once per module, so no build cache lands in the repo."""
import contextlib
import io
import json
import shutil
from pathlib import Path

import pytest

from aicad import guides
from aicad.cli import main
from aicad.prompts import DESIGN_M2C, _process_line

REPO = Path(__file__).parent.parent
PRACTICE = REPO / "docs" / "superpowers" / "practice" / "m2"
SLUGS = ["wall_hook", "cable_clip", "hex_organizer", "gridfinity_bin", "knob",
         "shelf_bracket", "pipe_flange", "pillow_block", "picture_frame", "sliding_box",
         "bookshelf", "enclosure"]
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
OBJECT = "the object in your task"  # the object BRIEF.md quotes the design prompt for


def _cli(*argv) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([str(a) for a in argv])
    return code, out.getvalue()


@pytest.fixture(scope="module")
def replies(tmp_path_factory) -> dict:
    """Each existing project's `aicad test --json` reply, built once, with the
    package's own guides only; `None` for a project that does not exist."""
    tmp = tmp_path_factory.mktemp("m2_practice")
    out = {}
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv(guides.ENV, str(guides.PACKAGE_DIR))
        mp.setenv(guides.ENV_ONLY, "1")
        for slug in SLUGS:
            if not (PRACTICE / slug / "project.toml").is_file():
                out[slug] = None
                continue
            root = Path(shutil.copytree(PRACTICE / slug, tmp / slug, ignore=IGNORE))
            code, text = _cli("test", root, "--json")
            out[slug] = (code, json.loads(text))
    return out


def _reply(replies: dict, slug: str) -> dict:
    got = replies[slug]
    assert got is not None, f"{slug}: no project at {PRACTICE / slug}"
    return got[1]


def _main(replies: dict, slug: str) -> dict:
    """The main part's build result: `parts/<slug>.py`."""
    parts = {p["target"]: p for p in _reply(replies, slug)["parts"]}
    assert f"parts/{slug}.py" in parts, (slug, sorted(parts))
    return parts[f"parts/{slug}.py"]["result"]


# --- the briefs -----------------------------------------------------------------------------------


def test_the_brief_quotes_the_design_prompt_exactly():
    brief = (PRACTICE / "BRIEF.md").read_text(encoding="utf-8")
    m2c = DESIGN_M2C.format(object=OBJECT, process_line=_process_line(None, None))  # the frozen M2c prompt (M2d)
    quoted = "\n".join(("> " + line).rstrip() for line in m2c.splitlines())
    assert quoted in brief


def test_the_tasks_name_every_slug():
    tasks = (PRACTICE / "TASKS.md").read_text(encoding="utf-8")
    assert all(f"slug `{slug}`" in tasks for slug in SLUGS)
    assert "Tests:" not in tasks  # for scoring, not for the agent


# --- each project ---------------------------------------------------------------------------------


@pytest.mark.parametrize("slug", SLUGS)
def test_the_project_exists_with_a_part_file_and_ignores_its_renders(slug):
    root = PRACTICE / slug
    assert (root / "project.toml").is_file(), slug
    assert list((root / "parts").glob("*.py")), slug
    assert (root / "parts" / f"{slug}.py").is_file(), slug
    assert (root / ".gitignore").read_text() == "out/\n.aicad/\n", slug


@pytest.mark.parametrize("slug", SLUGS)
def test_the_project_passes_aicad_test(replies, slug):
    reply = _reply(replies, slug)
    assert replies[slug][0] == 0 and reply["ok"] is True, (slug, reply)
    for part in reply["parts"]:
        result = part["result"]
        where = (slug, part["target"])
        assert not [d for d in result["diagnostics"] if d["level"] == "error"], (where, result["diagnostics"])
        assert not [d for d in result["diagnostics"] if d["code"] == "deprecated"], (where, result["diagnostics"])


@pytest.mark.parametrize("slug", SLUGS)
def test_the_main_part_has_checks_and_all_pass(replies, slug):
    checks = _main(replies, slug)["checks"]
    assert checks, slug
    assert all(c["status"] == "pass" for c in checks), (slug, checks)


# --- the assemblies -------------------------------------------------------------------------------


def test_the_bookshelf_is_an_assembly_of_its_pieces_with_the_woodwork_guide(replies):
    """4 posts or 2 sides, 4 shelves and a back: at least 7 child parts."""
    result = _main(replies, "bookshelf")
    tree = result["tree"]
    assert tree["kind"] == "assembly", tree["kind"]
    parts = [c for c in tree["children"] if c["kind"] == "part"]
    assert len(parts) >= 7, [c["path"] for c in tree["children"]]
    assert "aicad://guides/woodwork-casework" in result["guides"], result["guides"]


def test_the_picture_frame_is_an_assembly_of_four_rails(replies):
    tree = _main(replies, "picture_frame")["tree"]
    assert tree["kind"] == "assembly", tree["kind"]
    assert len(tree["children"]) == 4, [c["path"] for c in tree["children"]]
    assert all(c["kind"] == "part" for c in tree["children"]), [c["path"] for c in tree["children"]]


def test_the_enclosure_is_an_assembly_matching_the_fdm_guide(replies):
    result = _main(replies, "enclosure")
    assert result["tree"]["kind"] == "assembly", result["tree"]["kind"]
    assert result["guides"] == ["aicad://guides/fdm-enclosures"], result["guides"]
