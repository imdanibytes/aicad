"""The MCP resources `aicad://skills`, `aicad://skills/{name}`,
`aicad://skills/{name}/resources/{file}` and `aicad://skills/{name}/example`,
the server's `INSTRUCTIONS` and the `design` and `review-structure` prompts
(M2d Task 4). The server runs in-process, as in `tests/test_mcp_guides.py`."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")

import anyio  # noqa: E402
from mcp.server.mcpserver.exceptions import ResourceError  # noqa: E402

from aicad import skills  # noqa: E402
from aicad.cli import main  # noqa: E402
from aicad.mcp_server import (INSTRUCTIONS, SKILL_EXAMPLE_TEMPLATE, SKILL_RESOURCE_TEMPLATE,  # noqa: E402
                              SKILL_TEMPLATE, SKILLS_URI, create_server)
from aicad.prompts import DESIGN_M2C, design_prompt, review_structure_prompt  # noqa: E402

FIXTURE = (Path(__file__).parent / "fixtures" / "skills").resolve()


@pytest.fixture(autouse=True)
def fixture_skills(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [FIXTURE])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv("AICAD_SKILL_DIRS", str(FIXTURE))
    monkeypatch.setenv("AICAD_SKILL_DIRS_ONLY", "1")


@pytest.fixture(scope="module")
def server():
    return create_server()


def run(fn, *args):
    return anyio.run(fn, *args)


def read(server, uri: str):
    [content] = list(run(server.read_resource, uri))
    return content


def cli(capsys, *argv) -> tuple[int, str, str]:
    code = main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# --- resources --------------------------------------------------------------------------------------


def test_the_uris():
    assert (SKILLS_URI, SKILL_TEMPLATE, SKILL_RESOURCE_TEMPLATE, SKILL_EXAMPLE_TEMPLATE) == (
        "aicad://skills", "aicad://skills/{name}", "aicad://skills/{name}/resources/{file}",
        "aicad://skills/{name}/example")


def test_the_resources_are_listed_with_their_mime_types(server):
    resources = {str(r.uri): r for r in run(server.list_resources)}
    assert resources[SKILLS_URI].mime_type == "text/plain" and "aicad skill" in resources[SKILLS_URI].description
    templates = {t.uri_template: t for t in run(server.list_resource_templates)}
    assert {uri: templates[uri].mime_type for uri in (SKILL_TEMPLATE, SKILL_RESOURCE_TEMPLATE,
                                                       SKILL_EXAMPLE_TEMPLATE)} == {
        SKILL_TEMPLATE: "text/markdown", SKILL_RESOURCE_TEMPLATE: "text/markdown",
        SKILL_EXAMPLE_TEMPLATE: "text/plain"}


def test_the_four_resources_are_byte_equal_to_the_cli(server, capsys):
    for argv, uri in ((["skill"], SKILLS_URI),
                      (["skill", "alpha"], "aicad://skills/alpha"),
                      (["skill", "alpha", "resources/notes.md"], "aicad://skills/alpha/resources/notes.md"),
                      (["skill", "alpha", "notes.md"], "aicad://skills/alpha/resources/notes.md"),
                      (["skill", "alpha", "--example"], "aicad://skills/alpha/example")):
        code, out, err = cli(capsys, *argv)
        assert code == 0 and err == "", argv
        assert out == read(server, uri).content + "\n", argv
    assert read(server, SKILLS_URI).content == skills.index_text()
    assert read(server, "aicad://skills/beta").content == skills.skill_text("beta")
    assert read(server, "aicad://skills/beta").mime_type == "text/markdown"
    assert read(server, "aicad://skills/alpha/example").content == skills.example_text("alpha")


def test_an_unknown_skill_is_a_not_found_error_listing_the_skills(server):
    from mcp.server.mcpserver.exceptions import ResourceNotFoundError

    for uri in ("aicad://skills/nope", "aicad://skills/nope/resources/notes.md", "aicad://skills/nope/example"):
        with pytest.raises(ResourceNotFoundError) as info:
            run(server.read_resource, uri)
        assert "no skill named 'nope' (skills: alpha, always, beta, gamma)" in str(info.value), uri
    with pytest.raises(ResourceNotFoundError) as info:
        run(server.read_resource, "aicad://skills/alpha/resources/missing.md")
    assert "resources: notes.md" in str(info.value)
    with pytest.raises(ResourceNotFoundError):
        run(server.read_resource, "aicad://skills/beta/example")


def test_a_path_outside_resources_is_refused(server):
    with pytest.raises(ResourceError):
        run(server.read_resource, "aicad://skills/alpha/resources/..%2FSKILL.md")
    with pytest.raises(ResourceError):
        run(server.read_resource, "aicad://skills/alpha/resources/..")


def test_a_skill_that_does_not_load_is_a_resource_error_naming_it(tmp_path, monkeypatch):
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "SKILL.md").write_text("no front matter\n")
    monkeypatch.setenv("AICAD_SKILL_DIRS", os.pathsep.join([str(FIXTURE), str(tmp_path)]))
    server = create_server()
    with pytest.raises(ResourceError) as info:
        run(server.read_resource, "aicad://skills/broken")
    assert not isinstance(info.value, skills.UnknownSkillError)
    assert str(tmp_path / "broken") in str(info.value)
    assert read(server, "aicad://skills/alpha").content == skills.skill_text("alpha")


# --- the CLI's exit codes -----------------------------------------------------------------------------


def test_aicad_skill_exit_codes(tmp_path, monkeypatch, capsys):
    code, out, err = cli(capsys, "skill", "nope")
    assert code == 2 and out == "" and "no skill named 'nope'" in err
    code, out, err = cli(capsys, "skill", "alpha", "missing.md")
    assert code == 2 and "has no resource 'missing.md'" in err
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "SKILL.md").write_text("no front matter\n")
    monkeypatch.setenv("AICAD_SKILL_DIRS", os.pathsep.join([str(FIXTURE), str(tmp_path)]))
    code, out, err = cli(capsys, "skill", "broken")
    assert code == 1 and str(tmp_path / "broken") in err
    code, out, err = cli(capsys, "skill")
    assert code == 0 and out.rstrip("\n").split("\n")[-1].startswith(f"skipped: {tmp_path / 'broken'}")


def test_aicad_guide_prints_a_deprecation_note_on_stderr_only(capsys):
    from aicad.guides import index_text

    code, out, err = cli(capsys, "guide")
    assert code == 0 and out == index_text() + "\n"
    assert "aicad guide is deprecated: use aicad skill (guides are removed in M3)" in err.split("\n")


# --- instructions and prompts -----------------------------------------------------------------------


def test_instructions_name_the_designing_an_object_skill():
    assert " ".join(INSTRUCTIONS.split()).endswith(
        "Start with the designing-an-object skill (aicad://skills/designing-an-object); a build's reply lists the "
        "skills that apply and their Check items: answer each. aicad://reference/frames explains u, v and n; "
        "aicad://reference/lints the lints.")
    assert "aicad://guides" not in INSTRUCTIONS


def prompt_text(server, name: str, arguments: dict) -> str:
    result = run(server.get_prompt, name, arguments)
    [message] = result.messages
    return message.content.text


def test_the_design_prompt_names_the_skill_and_fills_the_object(server):
    text = prompt_text(server, "design", {"object": "a bookshelf", "process": "none", "material": "pine"})
    assert text == design_prompt("a bookshelf", "none", "pine")
    assert text.startswith("Design a bookshelf with aicad.")
    assert "designing-an-object" in text and "aicad://skills/designing-an-object" in text
    assert "Use process none and material pine." in text
    assert "Choose the process and the material that suit it, and say why." in design_prompt("a hook")
    assert "aicad://guides" not in text


def test_the_review_structure_prompt_reviews_against_check_items(server):
    text = prompt_text(server, "review-structure", {"file": "parts/bookshelf.py"})
    assert text == review_structure_prompt("parts/bookshelf.py")
    assert "Check item" in text and "parts/bookshelf.py" in text and "aicad://guides" not in text


def test_the_m2c_design_prompt_is_frozen():
    assert DESIGN_M2C.startswith("Design {object} with aicad.\n\n1. Process and material. {process_line}")
    assert "2. Read the guide. Read aicad://guides" in DESIGN_M2C


def test_serving_the_skills_never_loads_the_kernel():
    code = """
import sys, anyio
from aicad.mcp_server import create_server
server = create_server()
async def go():
    for uri in ("aicad://skills", "aicad://skills/alpha", "aicad://skills/alpha/resources/notes.md",
                "aicad://skills/alpha/example"):
        list(await server.read_resource(uri))
anyio.run(go)
assert 'OCP' not in sys.modules and 'aicad.kernel' not in sys.modules, sorted(sys.modules)
"""
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
