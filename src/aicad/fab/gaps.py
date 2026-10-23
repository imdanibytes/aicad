"""The fab pack's gaps (F1, spec principle 1): a value the pack could not fill, never a blank cell. Each names where
it is, what is missing and what would fill it."""
from dataclasses import dataclass

from aicad.errors import AicadError


class GapNoFill(AicadError, ValueError):
    """A `Gap` with an empty `fill`: a gap that names no fix is a blank cell by another name. Also a `ValueError`."""

    code = "gap-no-fill"


@dataclass(frozen=True)
class Gap:
    """`where` (a joint "x.left–x.bed", a part's path), `what` is missing ("no stock length fits M5 into a 4mm blind
    tap past a 6mm grip: shortest 12 (bottoms by 2)"), `fill` what would fill it (a deeper tap, `screw_fits(...)`)."""

    where: str
    what: str
    fill: str


def _cell(text) -> str:
    return " ".join(str(text).replace("|", "\\|").split()) or " "


def _from_root(where: str, root: str | None) -> str:
    """`where` from the root (`x.rails[0]`, `x.left–x.bed`), as every writer's gaps and allows are listed: a full
    path's root prefix dropped, each end of a joint's; the root itself keeps its name."""
    if not root:
        return where
    return "–".join(w[len(root) + 1:] if w.startswith(root + ".") else w for w in str(where).split("–"))


def gaps_md(gaps, allowed, root: str | None = None) -> str:
    """`GAPS.md` (spec §6): every `Gap` the pack carries, and every warning the model allowed with its reason.
    `allowed` is any objects with `code`, `path` and `suppressed_reason` (a build's allowed `Diagnostic`s). Each gap
    names what would fill it: a `Gap` with an empty `fill` is refused (`ValueError`), since a gap that names no fix
    is a blank cell by another name. Every where is from `root` (the root's path: `x.beam_clip`, not
    `router.x.beam_clip`), whichever writer gave it. Sorted by where, then what, so the same gaps in any order write
    the same text;
    an identical gap is listed once, and allowed warnings of one code and reason on one line, their paths together."""
    for g in gaps:
        if not str(g.fill).strip():
            raise GapNoFill(f"the gap at {g.where} ({g.what}) names no fill; fix: give Gap(fill=...) what would fill "
                             f"it (a deeper tap, screw_fits(...), a Source)")
    found = sorted({(_from_root(g.where, root), g.what, g.fill) for g in gaps})
    allows: dict = {}
    for d in allowed:
        allows.setdefault((d.code, d.suppressed_reason), set()).add(_from_root(d.path, root))
    lines = ["# Gaps and allowed warnings", "",
             "Every value the pack could not fill is a line here with what would fill it, and every warning the model "
             "allowed is listed with the reason it was allowed. Nothing is left blank silently.", "",
             f"## Gaps ({len(found)})", ""]
    if found:
        lines += ["| where | what is missing | what would fill it |", "|---|---|---|"]
        lines += [f"| {_cell(w)} | {_cell(what)} | {_cell(fill)} |" for w, what, fill in found]
    else:
        lines.append("None.")
    lines += ["", f"## Allowed warnings ({len(allows)})", ""]
    if allows:
        lines += ["| code | where | reason |", "|---|---|---|"]
        lines += [f"| {_cell(code)} | {_cell(', '.join(sorted(paths)))} | {_cell(reason)} |"
                  for (code, reason), paths in sorted(allows.items(), key=lambda kv: (kv[0][0], str(kv[0][1])))]
    else:
        lines.append("None.")
    return "\n".join(lines) + "\n"
