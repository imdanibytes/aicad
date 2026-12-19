"""The MCP prompts (spec §6): `design` has an AI design an object with aicad
by reading and following the `designing-an-object` skill (M2d);
`review-structure` reviews a part file against the Check items of the
skills its build lists. The server wraps these functions
(`aicad.mcp_server.create_server`).

Pure Python: never imports OCP or `aicad.kernel`."""

_DESIGN = """Design {object} with aicad.

{process_line}

Read the designing-an-object skill (aicad://skills/designing-an-object, or aicad skill designing-an-object) and follow it for {object}, step by step: intake, options, pieces, model, check, explain. Its resources and its example show how; aicad://reference/features and aicad://reference/frames give the language.

Build at checkpoints (a sub-assembly done, a batch of edits made, before exporting), not after every edit: between them, inspect, measure and render --no-checks answer in seconds (the skill's when-to-build resource). The build's reply ends with the skills that apply and their Check items: read each skill it lists and answer every item with evidence (a measure, a render, a check). Iterate until the build is ok, every check passes and every item holds. Then say where the design departs from a skill's convention, and why."""  # noqa: E501

_REVIEW = """Review {file} against the Check items of the skills its build lists.

1. Call build on {file}. Its reply ends with the skills that apply (skills: ...) and each one's Check items. Read each skill (aicad://skills/NAME).
2. Call inspect on {file} for the part tree: the parts, each one's process and material, how each is placed, its ports and their loads, and its features.
3. For each Check item, say whether the design holds it, with the evidence: a measure, a render, a check, or the line of code.
4. List each item that does not hold: what the model does, what the skill expects, and the edit that would fix it. Say which departures are deliberate and sound.

Do not edit the file: report only."""  # noqa: E501


def _process_line(process: str | None, material: str | None) -> str:
    if process and material:
        return f"Use process {process} and material {material}."
    if process:
        return f"Use process {process}; choose the material and say why."
    if material:
        return f"Use material {material}; choose the process and say why."
    return "Choose the process and the material that suit it, and say why."


def design_prompt(object: str, process: str | None = None, material: str | None = None) -> str:  # noqa: A002
    """The `design` prompt for `object` (`a bookshelf`), with the process
    and material when given; an empty string counts as not given: read and
    follow the `designing-an-object` skill (M2d)."""
    return _DESIGN.format(object=object, process_line=_process_line(process, material))


def review_structure_prompt(file: str) -> str:
    """The `review-structure` prompt for the part file `file`."""
    return _REVIEW.format(file=file)
