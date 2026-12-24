"""The fab pack's blanks: for each part whose process makes a blank that later steps finish (`aicad.steps`: a casting, a
forging), the body as it leaves the foundry or the forge, in the part's own axes, and a page that says what is made from
it. Each process gives a `FormedBlank`: its folder, its words and what else its page says.

**The body** is the part as it stood after its first step (`aicad.kernel.made.Made.body_after`): each face a later step
takes to size grown by what its steps take off (the section's `allowance` where `machined()` gives none), and each hole
it drills left solid. A face OpenCascade can't thicken is not grown, and a hole it can't close not filled: both are said
as gaps."""
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from aicad.core.graph import walk
from aicad.fab.gaps import FabGap
from aicad.kernel.export import write_file, step_bytes
from aicad.kernel.lint_common import face_names
from aicad.kernel.made import Made, said_steps
from aicad.process import process_of


@dataclass(frozen=True)
class FormedBlank:
    """How `process`'s blanks are written: into `folder` as `<id>-<part>-<state>.step` (`state`: "as-cast"), on the page
    titled `title` that opens with `intro(settings)`. `more(node, profile)`: a part's own lines of the page. `extra`: `(name,
    body)`, one more file a part, `body(shape, settings)` made from its blank (a casting's pattern)."""

    process: str
    folder: str
    title: str
    state: str
    intro: Callable
    more: Callable
    extra: tuple | None = None


def blank_of(node, profile) -> tuple:
    """`(shape, grown, filled, skipped)`: `node`'s blank (the module's docstring), the count of machined faces grown, of
    hole walls filled, and the names of the faces it left as finished."""
    names = face_names(node)
    shape, grown, filled, failed = Made(node, profile).body_after(0)
    return shape, grown, filled, sorted({names(f) for f in failed})


def pack_blanks(root, bom, out: Path, profile, blank: FormedBlank) -> tuple:
    """The fab pack's share of `blank`'s process (`aicad.process.Process.pack`): `(its page's text, None: no such part;
    whether the pack's README lists it; gaps)`."""
    by_path = {}
    for node in walk(root):
        by_path.setdefault(node.part.path, node)
    settings, state = profile.settings(blank.process), blank.state.replace("-", " ")
    lines, gaps, found = [f"# {blank.title}", "", blank.intro(settings), ""], [], False
    for row in (r for r in bom.rows if r.kind == "made"):
        path = bom.members[row.id][0]
        node = by_path.get(path)
        if node is None or node.local_body is None or process_of(node.part, profile).value != blank.process:
            continue
        found = True
        shape, _, filled, skipped = blank_of(node, profile)
        files = [(blank.state, state, shape)]
        if blank.extra is not None:
            name, made = blank.extra
            files.append((name, name, made(shape, settings)))
        lines += [f"## {row.id} {row.designation}", "", f"- material: {row.material}",
                  *(f"- {line}" for line in [*blank.more(node, profile), *said_steps(node, profile)]),
                  f"- drilled: {filled} bore{'s' if filled != 1 else ''} left solid"]
        for suffix, words, body in files:
            stem = f"{Path(row.file).stem}-{suffix}"
            write_file(out / blank.folder / f"{stem}.step", step_bytes([(body, f"{row.id} {row.designation} {words}")], stem))
            lines.append(f"- {words}: `{blank.folder}/{stem}.step`")
        lines.append("")
        if skipped:
            gaps.append(FabGap(path, f"{row.id} {state}: faces OpenCascade could not grow, and holes it could not fill, "
                                     f"are drawn as finished: {', '.join(skipped)}",
                               f"grow or fill them by hand on the {blank.process}ing's drawing"))
    return ("\n".join(lines) + "\n" if found else None), found, gaps
