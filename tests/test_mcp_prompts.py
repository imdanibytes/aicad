"""The MCP resource `aicad://reference/frames`, the prompts `design` and `review-structure`, and the server's
instructions. The server runs in-process, as in `tests/test_reference.py`."""
import subprocess
import sys

import pytest

pytest.importorskip("mcp")

import anyio  # noqa: E402

from aicad.mcp_server import FRAMES_URI, INSTRUCTIONS, create_server  # noqa: E402
from aicad.prompts import design_prompt, review_structure_prompt  # noqa: E402
from aicad.reference import frames_text  # noqa: E402

@pytest.fixture(scope="module")
def server():
    return create_server()


def run(fn, *args):
    return anyio.run(fn, *args)


def read(server, uri: str):
    [content] = list(run(server.read_resource, uri))
    return content


# --- resources --------------------------------------------------------------------------------------


def test_the_uris():
    assert FRAMES_URI == "aicad://reference/frames"


def test_the_resources_are_listed_with_their_mime_types(server):
    resources = {str(r.uri): r for r in run(server.list_resources)}
    assert {uri: resources[uri].mime_type for uri in
            ("aicad://reference/features", FRAMES_URI)} == {
        "aicad://reference/features": "text/plain", FRAMES_URI: "text/plain"}
    assert "default-pose frames" in resources[FRAMES_URI].description
    assert not any(uri.startswith("aicad://guides") for uri in resources)


def test_the_frames_resource_is_the_cli_text(server):
    content = read(server, FRAMES_URI)
    assert content.content == frames_text()
    assert content.mime_type == "text/plain"


def test_the_resource_texts_are_the_cli_texts(capsys):
    from aicad.cli import main

    server = create_server()
    assert main(["help", "frames"]) == 0
    assert capsys.readouterr().out.rstrip("\n") == read(server, FRAMES_URI).content.rstrip("\n")


# --- prompts ----------------------------------------------------------------------------------------


def test_the_prompts_are_listed_with_their_arguments(server):
    prompts = {p.name: p for p in run(server.list_prompts)}
    assert {(a.name, a.required) for a in prompts["design"].arguments} == {
        ("object", True), ("process", False), ("material", False)}
    assert {(a.name, a.required) for a in prompts["review-structure"].arguments} == {("file", True)}
    assert prompts["design"].description and prompts["review-structure"].description


def prompt_text(server, name: str, arguments: dict) -> str:
    result = run(server.get_prompt, name, arguments)
    [message] = result.messages
    assert message.role == "user"
    return message.content.text


def test_the_design_prompt_with_process_and_material(server):
    text = prompt_text(server, "design", {"object": "a bookshelf", "process": "none", "material": "pine"})
    assert text == design_prompt("a bookshelf", "none", "pine")
    assert text.startswith("Design a bookshelf with aicad.\n\nUse process none and material pine.\n\n"
                           "Read the designing-an-object skill")  # M2d
    assert "Use process none and material pine." in text


def test_the_design_prompt_text_exactly():  # M2d: the designing-an-object skill
    assert design_prompt("a hook") == """Design a hook with aicad.

Choose the process and the material that suit it, and say why.

Read the designing-an-object skill (aicad://skills/designing-an-object, or aicad skill designing-an-object) and follow it for a hook, step by step: intake, options, pieces, model, check, explain. Its resources and its example show how; aicad://reference/features and aicad://reference/frames give the language.

Build at checkpoints (a sub-assembly done, a batch of edits made, before exporting), not after every edit: between them, inspect, measure and render --no-checks answer in seconds (the skill's when-to-build resource). The build's reply ends with the skills that apply and their Check items: read each skill it lists and answer every item with evidence (a measure, a render, a check). Iterate until the build is ok, every check passes and every item holds. Then say where the design departs from a skill's convention, and why."""  # noqa: E501


def test_the_design_prompt_without_process_or_material(server):
    text = prompt_text(server, "design", {"object": "a bookshelf"})
    assert text == design_prompt("a bookshelf")
    assert "Choose the process and the material that suit it, and say why." in text


def test_the_design_prompt_with_only_one(server):
    text = prompt_text(server, "design", {"object": "a box", "process": "fdm"})
    assert text == design_prompt("a box", "fdm")
    assert "Use process fdm; choose the material and say why." in text
    text = prompt_text(server, "design", {"object": "a box", "material": "oak"})
    assert text == design_prompt("a box", material="oak")
    assert "Use material oak; choose the process and say why." in text


def test_the_review_structure_prompt(server):
    text = prompt_text(server, "review-structure", {"file": "parts/bookshelf.py"})
    assert text == review_structure_prompt("parts/bookshelf.py")
    assert text == """Review parts/bookshelf.py against the Check items of the skills its build lists.

1. Call build on parts/bookshelf.py. Its reply ends with the skills that apply (skills: ...) and each one's Check items. Read each skill (aicad://skills/NAME).
2. Call inspect on parts/bookshelf.py for the part tree: the parts, each one's process and material, how each is placed, its ports and their loads, and its features.
3. For each Check item, say whether the design holds it, with the evidence: a measure, a render, a check, or the line of code.
4. List each item that does not hold: what the model does, what the skill expects, and the edit that would fix it. Say which departures are deliberate and sound.

Do not edit the file: report only."""  # noqa: E501  (M2d)


def test_instructions_point_to_the_skills():
    assert " ".join(INSTRUCTIONS.split()).endswith(  # the text wraps at 120 columns
        "Start with the designing-an-object skill (aicad://skills/designing-an-object); a build's reply lists the "
        "skills that apply and their Check items: answer each. aicad://reference/frames explains u, v and n; "
        "aicad://reference/lints the lints.")  # M2d


def test_no_old_spellings():
    texts = [INSTRUCTIONS, design_prompt("x"), design_prompt("x", "fdm", "pla"), review_structure_prompt("f.py")]
    assert not any("mate(" in t for t in texts)


# --- the kernel stays out ---------------------------------------------------------------------------


def test_serving_the_new_resources_and_prompts_never_loads_the_kernel():
    code = f"""
import sys, anyio
from aicad.mcp_server import create_server
server = create_server()
async def go():
    for uri in ("aicad://reference/features", "aicad://reference/frames"):
        list(await server.read_resource(uri))
    await server.get_prompt("design", {{"object": "a shelf"}})
    await server.get_prompt("review-structure", {{"file": "parts/a.py"}})
anyio.run(go)
assert 'OCP' not in sys.modules and 'aicad.kernel' not in sys.modules, sorted(sys.modules)
"""
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
