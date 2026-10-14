"""The MCP prompts (spec §6): `design` has an AI design an object with aicad
by reading and following the `designing-an-object` skill (M2d);
`review-structure` reviews a part file against the Check items of the
skills its build lists. The server wraps these functions
(`aicad.mcp_server.create_server`). `DESIGN_M2C` is the M2c `design`
prompt (guide first), frozen: the M2c practice brief quotes it.

Pure Python: never imports OCP or `aicad.kernel`."""

DESIGN_M2C = """Design {object} with aicad.

1. Process and material. {process_line} The process decides the structure: a printed part, a CNC part and a piece of furniture of the same size are built differently.
2. Read the guide. Read aicad://guides and the guide for that process and material, then aicad://reference/features and aicad://reference/frames. Follow the guide's structure, joinery and rules of thumb.
3. Decide the pieces before modelling. One Part per physical piece (a board, a leg, a lid), each with its own process and material; an Assembly places them (.at, .on, joint) and holds the checks between them. Write the piece list with each piece's material and how it joins its neighbours.
4. Model. A param for every size someone would change; datums for shared levels; patterns for repeats; sketches and operations for shapes. Build after every edit and read the diagnostics.
5. Check. Add checks(): min_wall for printed parts; fits, no_interference and gap between parts; check() for the design's own rules. Measure the dimensions that matter and render iso and a section.
6. Iterate until the build is ok and every check passes. Then say where the design departs from the guide's conventions, and why."""  # noqa: E501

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
