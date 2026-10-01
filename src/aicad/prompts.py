"""The MCP prompts (spec §6, M2c): `design` walks an AI through designing an
object with aicad, guide first; `review-structure` reviews a part file's
structure against the guides that match it. The server wraps these
functions (`aicad.mcp_server.create_server`).

Pure Python: never imports OCP or `aicad.kernel`."""

_DESIGN = """Design {object} with aicad.

1. Process and material. {process_line} The process decides the structure: a printed part, a CNC part and a piece of furniture of the same size are built differently.
2. Read the guide. Read aicad://guides and the guide for that process and material, then aicad://reference/features and aicad://reference/frames. Follow the guide's structure, joinery and rules of thumb.
3. Decide the pieces before modelling. One Part per physical piece (a board, a leg, a lid), each with its own process and material; an Assembly places them (.at, .on, joint) and holds the checks between them. Write the piece list with each piece's material and how it joins its neighbours.
4. Model. A param for every size someone would change; datums for shared levels; patterns for repeats; sketches and operations for shapes. Build after every edit and read the diagnostics.
5. Check. Add checks(): min_wall for printed parts; fits, no_interference and gap between parts; check() for the design's own rules. Measure the dimensions that matter and render iso and a section.
6. Iterate until the build is ok and every check passes. Then say where the design departs from the guide's conventions, and why."""  # noqa: E501

_REVIEW = """Review the structure of {file} against aicad's design guides.

1. Call build on {file}. Its reply ends with the guides that match its processes and materials (guides: ...). Read each one.
2. Call inspect on {file} for the part tree: the parts, each one's process and material, how each is placed, and its features.
3. Compare the model with the guide. Is each physical piece its own Part, in an Assembly? Does the structure follow the conventional design (continuous posts rather than stacked segments; a pocket over a solid base rather than a shell of everything)? Are the joints, fasteners and rules of thumb respected?
4. List each departure from convention: what the model does, what the guide expects, and the edit that would fix it. Say which departures are deliberate and sound.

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
    and material when given; an empty string counts as not given."""
    return _DESIGN.format(object=object, process_line=_process_line(process, material))


def review_structure_prompt(file: str) -> str:
    """The `review-structure` prompt for the part file `file`."""
    return _REVIEW.format(file=file)
