"""`aicad export --format fab` (F1 spec §6, plan Task 10): the fab pack, written under `<out>/fab/` from a checked build
and nothing else. Every fact in it is aicad's: the BOM (`fab_bom`), one file per made part in its shop frame
(`shop_frame`), the XCAF assembly STEP (`xcaf`), the hole tables (`fab_holes`), the cut list (`fab_cuts`), the wiring
to the pin (`wiring.md`, W5: `cable_export.wiring_text`, where any cable has pins), the verified
build order (`build_order`) with its exploded view (`explode-iso.png`, X1: the steps numbered, drawn from the plans
the pack read), a drawing of each made part (`drawings/`, M9: `kernel.drawing_export`, from the pack's own BOM; a part whose
drawing is refused is drawn without what failed and is a gap, its notes in the reply's `drawing_notes` and the
README; each `undimensioned-feature` a drawing finds, M9b, is a gap too, as is each `drawing-tolerance`, M9c), as
SVG, PDF, PNG and DXF (the profile's `[drawing] formats` where set), the assembly drawing (`drawings/assembly.pdf`,
its SVG and PNG pages; one that cannot be drawn is a gap) and the index `drawings/drawings.md` (M9c, spec §14),
and `GAPS.md` for what no writer could fill.

The BOM's path -> row map (`fab_bom.Bom.row_of`) is built once and given to every writer, so a file name, a STEP
product, a hole table, a cut row and a build step all name a part by one id. Alike parts (the four foot brackets) are
one BOM row, one file and one hole table, which names the instances it covers.

The pack is written into a temporary directory beside `fab/` and swapped in at the end, so a failed export leaves no
half pack. Refused: `--no-checks`, `--part` and `--each` (`bad-export-args`, each with its fix, as `--format cables`
does); a build with errors or a failing check (`export-blocked`, naming the first failure: a failing `build_order`
among them, with its own message); a build whose checks ran below heavy with a heavier form unchecked
(`bad-export-args`: check levels); a build order that is not verified, as an assembly's default order is not
(`no-build-order`, with the fix: declare `build_order(self, order=[...])` or `at=`).

Kernel."""
import functools
import os
import re
import shutil
import subprocess
import tempfile
import time
from importlib import metadata
from pathlib import Path

from aicad.diagnostics import INFO, WARNING
from aicad.errors import AicadError
from aicad.fab.bom import bom_csv, bom_json, bom_md
from aicad.fab.gaps import FabGap, gaps_md
from aicad.fab.tables import cuts_md, cuts_tsv, holes_csv, holes_md
from aicad.cables.kernel.harness import _power, wiring_text
from aicad.electrics.wiring_tables import FILE as WIRING_FILE
from aicad.kernel.export import BAD_ARGS_CODE, ExportFailed, _tail, _write, blocked, out_root, safe_path
from aicad.electrics.kernel.fab_electrics import adjusted_notes, electrics_gaps, seek_only_gaps, seek_only_notes
from aicad.core.graph import walk as _walk
from aicad.core.part import _stage
from aicad.traits import has

FAB_DIR = "fab"
NO_CHECKS = ("--format fab reads the checked build (the screws, the build order), so it runs the checks: drop "
             "--no-checks (aicad export FILE --format fab)")
WHOLE_MODEL = ("--format fab writes the whole model's pack: drop {words} (aicad export FILE --format fab "
               "[--out DIR])")
NOT_HEAVY = ("this build ran its checks at {level} and did not check {unchecked} at heavy, which the pack needs: build "
             "with level=\"heavy\" (aicad export FILE --format fab does; aicad build FILE --level heavy runs the same)")


class FabBlocked(AicadError):
    """The build has a failing check: a pack from it would carry what the check found wrong."""

    code = "export-blocked"


def _refuse(result, part, each) -> None:
    """The pack's refusals, in the order a user meets them (module docstring)."""
    words = " and ".join(w for w, given in (("--part", part is not None), ("--each", each)) if given)
    if words:
        raise AicadError(WHOLE_MODEL.format(words=words), code=BAD_ARGS_CODE)
    if getattr(result, "checked", True) is False:
        raise AicadError(NO_CHECKS, code=BAD_ARGS_CODE)
    blocked(result)
    failed = [c for c in result.checks if not c.passed]
    if failed:
        first = failed[0]
        n = len(failed)
        raise FabBlocked(f"export refused: the build has {n} failing check{'s' if n != 1 else ''} to fix first; the "
                         f"first, {first.path}.{first.name}: {first.message}")
    # check levels: a pack never ships on a coarse pass (#50): a build below heavy is one only when a heavier form it
    # declared has no current result (one that is current counts as run, and a current failure failed it above)
    unchecked = [a.name for a in result.above if a.state != "current"] if result.level not in (None, "heavy") else []
    if unchecked:
        raise AicadError(NOT_HEAVY.format(level=result.level, unchecked=", ".join(dict.fromkeys(unchecked))),
                         code=BAD_ARGS_CODE)


def _owed(root) -> list:
    """The paths of the assemblies below `root` with more than one child that is not a cable: a build order is owed
    each (declared, or the default every assembly declares: `kernel.measure.run._default_order`)."""
    from aicad.kernel.measure import _is_wiring

    return [n.part.path for n in _walk(root)
            if n.part.kind == "assembly" and sum(not _is_wiring(c.part) for c in n.children.values()) > 1]


def _needs_order(root) -> bool:
    """Whether an assembly below `root` has more than one child that is not a cable: a build order is owed."""
    return bool(_owed(root))


def _ran(result) -> list:
    """The checks a build's pack reads: those it ran, and (check levels) the current results above its level, which
    count exactly as if it ran them (a programmatic fast build after a heavy one holds its build orders there)."""
    return [*result.checks, *(a.result for a in result.above if a.state == "current" and a.result is not None)]


def _not_run(result, where: str) -> str:
    """Why the build has no build order `where` (" on kit.base", or "" for none at all), and the fix."""
    level = result.level
    why = (f"the build ran its checks at {level} and holds no current build_order{where} (heavy alone)"
           if level not in (None, "heavy") else f"the build ran no build_order{where}")
    return (f"{why}: build at level=\"heavy\" so the pack can order every assembly (aicad export FILE --format fab "
            f"does)")


def _plans(result) -> list:
    """The build orders the build ran (or holds current above its level), sub-assemblies first (post-order of their
    nodes), each verified; a pack never prints a step that is not (`no-build-order`)."""
    from aicad.kernel.build_order import orders_of

    plans = orders_of(_ran(result))
    if not plans:
        if _needs_order(result.built):
            raise AicadError(_not_run(result, ""), code=BAD_ARGS_CODE)
        return []
    missing = sorted(set(_owed(result.built)) - {p.node for p in plans})
    if missing:  # every owed assembly gets its default where it declares none: one missing is a run that skipped it
        raise AicadError(_not_run(result, f" on {', '.join(missing)}"), code=BAD_ARGS_CODE)
    bad = [p.node for p in plans if not p.verified]
    if bad:
        raise AicadError(f"no-build-order: the order of {', '.join(bad)} is not verified, and the pack prints no "
                         f"step that is not; fix: give build_order(self, order=[...]) or at=", code="no-build-order")
    post = {n.part.path: i for i, n in enumerate(_post(result.built))}
    return sorted(plans, key=lambda p: post.get(p.node, len(post)))


def _post(node):
    for child in node.children.values():
        yield from _post(child)
    yield node


def _git_sha(root) -> str:
    """`git rev-parse --short HEAD` of the project root where it is a repo, else "not a git checkout"."""
    try:
        got = subprocess.run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                             timeout=10, check=True)
        return got.stdout.strip() or "not a git checkout"
    except (OSError, subprocess.SubprocessError):
        return "not a git checkout"


def _version() -> str:
    try:
        return metadata.version("aicad")
    except metadata.PackageNotFoundError:
        return "unknown"


# --- the build order ---------------------------------------------------------------------------------------------


def _screw_ids(bom) -> dict:
    """`"<through>|<into>|<screw>"` (a build-order step's joint) to the ids of the rows its screws are: the fastener
    rows' F ids, or a placed bolt's own row (`Bom.placed_on`: the bolt a part of the model, a step of its own)."""
    from aicad.kernel.fab_screws import designation_of

    out: dict = {}
    for key, paths in bom.placed_on.items():
        for path in paths:
            row = bom.row_of.get(path)
            if row is not None and row.id not in out.setdefault(key, []):
                out[key].append(row.id)
    for r in bom.screws:
        ident = bom.fastener_ids.get(designation_of(r))
        key = f"{r.path_a}|{r.path_b}|{r.screw.name}"
        if ident is not None and ident not in out.setdefault(key, []):
            out[key].append(ident)
    return out


def kit_packs(result) -> list:
    """The kits' own folders in the pack `result` has (engine spec §2.7; each kit's `packs`, `aicad.kit.process_section`:
    the CNC kit's controller/, from a passing controller_ok), in the kits' order: each module's `pack_of(result)` that
    is not None, a pack with `settled` (the switches whose settings it writes), `note(note)`, `write(folder, write)`,
    `gaps()` and `row`."""
    from importlib import import_module

    from aicad.kit import kits

    modules = dict.fromkeys(m for k in kits() for m in k.packs)
    return [p for p in (import_module(m).pack_of(result) for m in modules) if p is not None]


def _notes(result, packs=()) -> dict:
    """`{a part's path: its build-order notes}`: each switch's setting at assembly, then its commissioning (W3 fix
    a seek_only switch's controller settings; with `packs`, a kit's folder that holds them, as its note says)."""
    out: dict = {}
    seek = seek_only_notes(result)
    for pack in packs:
        seek = {path: (pack.note(note) if path in pack.settled else note) for path, note in seek.items()}
    for notes in (adjusted_notes(result), seek):
        for path, note in notes.items():
            out.setdefault(path, []).append(note)
    return out


def clip_notes(reached, root_path: str) -> dict:
    """`{a host's path: [notes]}` (fab gaps 2026-11-07): the screwed clips on each part, their screws reached with
    their key in the finished machine (`kernel.clip_reach`), and each one that must be screwed down before a part
    that would block its key goes on. A clip still blocked is a gap, not a note."""
    def short(p):
        return p[len(root_path) + 1:] if p.startswith(root_path + ".") else p

    out: dict = {}
    by_host: dict = {}
    for r in reached.values():
        by_host.setdefault(r.host, []).append(r)
    for host, rs in by_host.items():
        free = [r for r in rs if r.blocked is None and not r.before and not r.bench]
        if free:
            screws = ", ".join(sorted({r.screw for r in free}))
            out.setdefault(host, []).append(
                f"its clips' {screws} screws ({', '.join(short(r.clip) for r in free)}): each one's key reaches it "
                f"in the finished machine (checked)")
        bench = [r for r in rs if r.blocked is None and r.bench]
        if bench:
            out.setdefault(host, []).append(
                f"its clips under it ({', '.join(short(r.clip) for r in bench)}): screw them down at the bench, "
                f"before the machine stands on its feet (their keys reach below its feet's plane; checked)")
        for r in rs:
            if r.blocked is None and r.before:
                out.setdefault(host, []).append(
                    f"screw clip {short(r.clip)} down before {', '.join(r.before)} "
                    f"{'goes' if len(r.before) == 1 else 'go'} on: its {r.screw} key is blocked by "
                    f"{' and '.join(r.before)} once {'it is' if len(r.before) == 1 else 'they are'} (checked)")
    return out


def step_numbers(root, plans) -> dict:
    """`{(assembly path, step index from 1): "n"}`: the steps numbered across the tree, sub-assemblies first, as
    `build-order.md` numbers them (`exploded.number_steps`, which every `--steps` render numbers by too)."""
    from aicad.kernel.exploded import number_steps

    return number_steps(root, plans)[0]


def step_ids(plans, bom) -> dict:
    """`{part path: BOM id}` of each step's part, as `build-order.md` heads its line (`P02 bracket`)."""
    out = {}
    for plan in plans:
        for s in plan.steps:
            row = bom.row_of.get(f"{plan.node}.{s.part}")
            if row is not None:
                out[f"{plan.node}.{s.part}"] = row.id
    return out


def _like(a, b) -> bool:
    """Whether steps `a` and `b` (`build_order_md`'s rows) are like steps: numbered one after the other, the same BOM
    row, the same words (screws, way, how, its companions' count aside) and the same notes (said once)."""
    return (a[1] is not None and a[1] == b[1] and int(b[0]) == int(a[0]) + 1 and a[4] == b[4]
            and [x for x in a[3] if not x.startswith("with ")] == [x for x in b[3] if not x.startswith("with ")]
            and len([x for x in a[3] if x.startswith("with ")]) == len([x for x in b[3] if x.startswith("with ")]))


def _like_runs(rows) -> list:
    """`rows` (`build_order_md`'s) cut into runs of like steps (`_like`), in order."""
    runs: list = []
    for r in rows:
        if runs and _like(runs[-1][-1], r):
            runs[-1].append(r)
        else:
            runs.append([r])
    return runs


def _names(names) -> str:
    """Like steps' part names, as few as say them: `stud_0..stud_3` for a numbered run, else listed."""
    import re

    parts = [re.fullmatch(r"(.*?)(\d+)(\]?)", n) for n in names]  # stud_3, a pattern's bricks[3]
    if len(names) > 2 and all(parts) and len({(m.group(1), m.group(3)) for m in parts}) == 1:
        nums = [int(m.group(2)) for m in parts]
        if nums == list(range(nums[0], nums[0] + len(nums))):
            return f"{names[0]}..{names[-1]}"
    return ", ".join(names)


def build_order_md(plans, bom, root_path: str, setting: dict | None = None, root=None, exact: dict | None = None) -> str:
    """`build-order.md`: the steps numbered across the tree, sub-assemblies first, each tagged `verified`, with the
    BOM ids of the part fitted and of the screws driven (`root` the model's root `Built`: `step_numbers`). `setting`
    (W3, Decision 25) is a path to a note (or a list of notes) for the step that fits the part holding it: a switch
    set at assembly (`fab_electrics.adjusted_notes`), a seek_only switch's commissioning
    (`fab_electrics.seek_only_notes`). `exact` notes go on the step that fits that very part (`clip_notes`: a
    part's clips), not on a sub-assembly holding it."""
    screw_ids = _screw_ids(bom)
    setting = setting or {}
    exact = exact or {}
    total = sum(len(p.steps) for p in plans)
    lines = ["# Build order", ""]
    if not plans:
        return "\n".join(lines + ["No assembly in this model has more than one part to order: there is no build "
                                  "order.", ""])
    lines += [f"{total} steps in {len(plans)} assembl{'y' if len(plans) == 1 else 'ies'}, sub-assemblies first. Every "
              f"step is verified by `states.verify`: its own screws reached with the tool named, a straight way on "
              f"(a part riding a guide, along it), the parts held by `joint()` alone fitting with it. Not checked: "
              f"bent paths, flexing parts, what remains held up. A part is fitted with the screws listed; the ids "
              f"are `bom.csv`'s. Each step goes on with the parts of the steps before it in its section fitted (and "
              f"no others); a step lists what is fitted only where that is not so.", ""]
    numbers = step_numbers(root, plans)
    every_default = all(p.default for p in plans)
    for plan in plans:
        short = plan.node[len(root_path) + 1:] if plan.node.startswith(root_path + ".") else plan.node
        lines += [f"## {short} ({len(plan.steps)} step{'s' if len(plan.steps) != 1 else ''})", ""]
        if plan.default:
            lines += ["Default order: no build_order is declared in this model." if every_default else
                      "Default order: no build_order is declared on this assembly.", ""]
        if plan.opened:  # GitHub #48: sub-assemblies whose parts go on between their siblings'
            lines += [f"Opened: {'; '.join(plan.opened)}.", ""]
        on: list = []  # the parts the section's steps so far fitted
        rows = []  # each step's (number, BOM id or None, part, bits, notes)
        for i, s in enumerate(plan.steps, 1):
            row = bom.row_of.get(f"{plan.node}.{s.part}")
            bits = [s.words.partition(": ")[2] or s.words]
            if s.how:
                bits.insert(0, s.how)
            counts: dict = {}  # each fastener id's count over the step's joints (16 x F04, not 4 x F04 four times)
            for joint, count in s.screws:
                ident = "/".join(screw_ids.get(joint, ["?"]))
                counts[ident] = counts.get(ident, 0) + count
            if counts:
                bits.append("screws " + ", ".join(f"{c} x {i}" for i, c in counts.items()))
            bits.append(f"along {s.way}" if s.way != "no body to sweep" else s.way)
            if s.pose != "as placed":
                bits.append(f"at {s.pose}")
            if s.screws_at and s.screws_at != (s.pose,):
                bits.append(f"its screws driven at {' and '.join(s.screws_at)}")
            if list(s.fitted) != on:  # what is on is the steps before it, said once in the head, but where it is not
                bits.append(f"fitted: {', '.join(s.fitted) or 'none'}")
            on = [*s.fitted, s.part, *s.companions]
            if s.companions:
                bits.append(f"with {', '.join(s.companions)}")
            at = f"{plan.node}.{s.part}"
            # the pack's settings (a switch set at assembly) first: what the step's own record adds (a note on what
            # holds it up) after
            notes = [*(t for path, said in setting.items() if path == at or path.startswith(at + ".")
                       for t in ([said] if isinstance(said, str) else said)), *exact.get(at, ()), *s.notes]
            rows.append((numbers[(plan.node, i)], None if row is None else row.id, s.part, bits, notes))
        for run in _like_runs(rows):
            n, ident, part, bits, notes = run[0]
            if len(run) == 1:
                head = f"{ident} {part}" if ident is not None else part
                lines.append(f"{n}. {head} ({'; '.join(bits)}) — verified")
            else:  # like steps, one line: a course of bricks, a row of studs
                lines.append(f"{n}–{run[-1][0]}. {len(run)} x {ident} {_names([r[2] for r in run])} "
                             f"({'; '.join(bits)}) — verified, each")
            lines += [f"    - note: {t}" for t in notes]
        if plan.last:
            lines.append(f"    - then fitted last (cables, belts): {', '.join(plan.last)} (the cable steps below)")
        lines.append("")
    lines += cable_steps(plans, bom, root_path, root, max((int(v) for v in numbers.values() if str(v).isdigit()), default=0) + 1)
    return "\n".join(lines)


def _find(root, path: str):
    """The `Built` below `root` whose part's path is `path`, or None."""
    if root is None:
        return None
    stack = [root]
    while stack:
        b = stack.pop()
        if b.part.path == path:
            return b
        stack.extend(b.children.values())
    return None


def _port_text(port, root_path: str) -> str:
    owner = getattr(port, "owner", None)
    path = getattr(owner, "path", "?")
    short = path[len(root_path) + 1:] if path.startswith(root_path + ".") else path
    return f"{short}.{port.name}"


def cable_steps(plans, bom, root_path: str, root, first: int) -> list:
    """Fab gaps 2026-11-07: the cables each assembly fits last, as numbered steps after the parts' (the pack used to
    name them in one line): each cable from its first end to its second, through the clips and chains it rides in
    order, its cores landed as `wiring.md` lists; each sheath slid over the cables it bundles. Read from the model's
    `Cable(ends=, via=)`; the route itself is `cables_ok`'s (not re-verified here)."""

    lines: list = []
    n = first
    for plan in plans:
        if not plan.last:
            continue
        short = plan.node[len(root_path) + 1:] if plan.node.startswith(root_path + ".") else plan.node
        cables, sheaths = [], []
        for name in plan.last:
            b = _find(root, f"{plan.node}.{name}")
            part = None if b is None else b.part
            (sheaths if part is not None and has(part, "sheath") else cables).append((name, part))
        lines += [f"## {short}: cables ({len(cables) + len(sheaths)} step{'s' if len(cables) + len(sheaths) != 1 else ''})",
                  "", "Fitted once the parts above are in, in this order; each core lands on the pin `wiring.md` "
                  "gives it.", ""]
        for name, part in cables:
            row = bom.row_of.get(f"{plan.node}.{name}")
            head = f"{row.id} {name}" if row is not None else name
            ends = getattr(part, "_ends", None)
            if not ends:
                lines.append(f"{n}. {head}")
                n += 1
                continue
            bits = [f"from {_port_text(ends[0], root_path)} to {_port_text(ends[1], root_path)}"]
            via = [getattr(v, "path", None) or _port_text(v, root_path) for v in getattr(part, "_via", ())]
            via = [v[len(root_path) + 1:] if v.startswith(root_path + ".") else v for v in via]
            if via:
                bits.append("through " + ", ".join(via))
            if getattr(part, "_pe", None):
                pe = part._pe
                bits.append(f"its green-yellow core from {_port_text(pe[0], root_path)} to "
                            f"{_port_text(pe[1], root_path)}")
            lines.append(f"{n}. {head} ({'; '.join(bits)})")
            n += 1
        for name, part in sheaths:
            clips = [getattr(c, "path", "?") for c in getattr(part, "_clips", ())]
            clips = [c[len(root_path) + 1:] if c.startswith(root_path + ".") else c for c in clips]
            lines.append(f"{n}. {name} (a sleeve over the cables it bundles, at {' to '.join(clips)}: slide it on "
                         f"before their second ends are landed)")
            n += 1
        lines.append("")
    return lines


# --- the pack ----------------------------------------------------------------------------------------------------


def _allowed_and_gaps(result, diags) -> tuple[list, list, list, list]:
    """`(allowed diagnostics, the pack's unallowed ones as gaps, unused pack-code allows, the unallowed diagnostics)`:
    the pack's own diagnostics (`fab-screw-length`, `unlisted-hole`, `fab-rail-end`) go through the model's allows as a
    build's do, and each unallowed warning is a gap (an unallowed info is reported, not a gap); the build's allowed ones
    are listed as they are. The build leaves an allow of a `PACK_CODES` code unjudged, so the pack reports the
    ones its own diagnostics did not use (info `unused-allow`, only for those codes) here."""
    from aicad.diagnostics import PACK_CODES
    from aicad.allows import apply_allows

    applied = apply_allows(result.built.part, list(diags), report_unused=True, pack=True)
    unused = [d for d in applied if d.code == "unused-allow"]
    applied = [d for d in applied if d.code != "unused-allow"]
    unallowed = [d for d in applied if d.suppressed_reason is None]
    gaps = [FabGap(d.path, d.message, f"fix it as the message says, or allow('{d.code}', reason=...) if it is right")
            for d in unallowed if d.level != INFO]
    allowed = [d for d in result.diagnostics if d.suppressed_reason is not None]
    allowed += [d for d in applied if d.suppressed_reason is not None]
    unused = [d for d in unused if _unused_code(d) in PACK_CODES]
    return allowed, gaps, unused, unallowed


def _unused_code(d) -> str | None:
    """The code an `unused-allow` diagnostic names (`allow('<code>'...`)."""
    m = re.search(r"allow\('([^']+)'", d.message)
    return m.group(1) if m else None


def _joined_screw_ids(bom, made, screw_ids: dict) -> dict:
    """`screw_ids` with, for each BOM row's first instance, the fastener ids of every alike instance joined (`F1, F2`),
    so a hole table that covers four brackets does not show the first one's screws only. A graph screw's hole is keyed
    `(part, holes path, index, number)`, matched across instances by what follows the part; a clip's mount
    `(host, clip path)` by the clip's order among the host's clips."""
    by_part: dict = {}
    for key, ident in screw_ids.items():
        by_part.setdefault(key[0], []).append((key, ident))
    out = dict(screw_ids)
    for r in made:
        members = bom.members[r.id]
        rep = members[0]
        if len(members) < 2:
            continue
        rest: dict = {}  # the key below the part -> ids over the members, in member order
        for m in members:
            clips = sorted(k for k, _ in by_part.get(m, ()) if len(k) == 2)
            for key, ident in by_part.get(m, ()):
                tail = ("clip", clips.index(key)) if len(key) == 2 else key[1:]
                ids = rest.setdefault(tail, [])
                if ident not in ids:
                    ids.append(ident)
        rep_clips = sorted(k for k, _ in by_part.get(rep, ()) if len(k) == 2)
        for tail, ids in rest.items():
            key = rep_clips[tail[1]] if tail[0] == "clip" else (rep, *tail)
            out[key] = ", ".join(ids)
    return out


EXPLODE_FILE = "explode-iso.png"  # X1: the exploded view beside the build order
EXPLODE_SIZE = (1600, 1200)  # px: room for the router's markers and its legend


def _exploded_view(result, plans, bom):
    """X1: the exploded iso view with its steps numbered as `build-order.md` numbers them and headed by their BOM ids,
    from the plans the pack read (no build order run again): a `RenderedView`, its `not_exploded` and overlaps for
    the README."""
    from aicad.kernel.render import render

    [view] = render(result, views="iso", size=EXPLODE_SIZE, explode=1.0, steps=True, plans=plans,
                    step_numbers=step_numbers(result.built, plans), step_ids=step_ids(plans, bom))
    return view


def _explode_notes(view, root_path: str) -> list:
    """The README's lines under `explode-iso.png`: what it left in place, drew through each other, or could not
    check, each path from the root."""
    def short(p: str) -> str:
        return p[len(root_path) + 1:] if p.startswith(root_path + ".") else p

    return ([f"- not exploded: {short(p)} ({why})" for p, why in view.not_exploded]
            + [f"- overlaps in the exploded view: {short(a)} / {short(b)}" for a, b in view.overlaps]
            + [f"- overlap not checked: {short(a)} / {short(b)}" for a, b in view.overlaps_unchecked])


def process_packs() -> list:
    """The kernel modules that write each process's own folder of the pack (`aicad.process.Process.pack`: `INDEX`,
    `README`, `pack(root, bom, out, profile)`), in the registry's order, each once."""
    import importlib

    from aicad.process import processes

    return list(dict.fromkeys(importlib.import_module(p.pack) for p in processes().values()
                              if p.pack is not None))


def _readme(root_path: str, head: dict, has_cables: bool, has_holes: bool = True, has_power: bool = False,
            power_checked: bool = True, explode_notes=(), drawing_notes=(), has_assembly: bool = True,
            drawing_formats=("svg", "pdf", "png", "dxf"), assembly_files=("assembly.pdf",),
            process_rows=(), kit_rows=(), has_wiring: bool = False) -> str:
    cables = ("cables: `cuts.tsv` and `cuts.md` carry W1's cable cut list with BOM ids; the harness is `aicad export "
              "FILE --format cables`" if has_cables else
              "no cables in this model: no cable block in cuts")
    files = [("README.md", "this index"),
             ("GAPS.md", "every gap the pack carries and every warning the model allowed, with its reason"),
             ("bom.csv", "the bill of materials, one row per line (also `bom.md` for people, `bom.json` with each "
                         "made part's shop frame)"),
             ("bom.md", "the bill of materials by section, every row's source in its last column"),
             ("bom.json", "the bill of materials as data: the head, the rows, each made part's shop frame"),
             ("parts/", "one file per made part in its shop frame: STEP for a machined part, STL and 3MF for a "
                        "printed one, named by BOM id"),
             (f"{root_path}.step", "the whole machine as an XCAF assembly STEP: products named by BOM id, an instance "
                                   "per placement, colour by process; parts of one BOM row whose shapes differ (one "
                                   "cable designation routed two ways, a lead per motor) are separate products of one "
                                   "name"),
             *([("holes/", "one hole table (CSV) per machined part, named like its file"),
                ("holes.md", "the hole tables for people, a section per part")] if has_holes else
               [("holes.md", "no machined part in this model: no hole tables, and no `holes/`")]),
             ("cuts.tsv", "what is bought by length and how each end is machined, the cables' cut list after it"),
             ("cuts.md", "the same for people"),
             *([("power.tsv", "the power table: each supply with its draw, derated rating and margin, and its loads "
                              "with their volts, amps and sources" if power_checked else
                 "no power table: electrics_ok checks none of the supplies (the file's one line names them)")]
               if has_power else []),
             *([(WIRING_FILE, "the wiring to the pin: per cable each core's colour, its pin at each end, its terminals, "
                              "how it was landed (matched or declared) and the rule; its bridges, spares and the pins "
                              "left open; then per part each pin with what lands there and where it comes from")]
               if has_wiring else []),
             *process_rows,  # each process's own folder (`Process.pack`'s `README`), where it wrote one
             *kit_rows,  # each kit's own folder (`Kit.packs`: the CNC kit's controller/)
             ("build-order.md", "the numbered, verified build order"),
             (EXPLODE_FILE, "the exploded view (iso): each moved part numbered by its step in `build-order.md` and "
                            "named by its BOM id, the legend beside it giving each one's way off and travel"),
             ("drawings/", f"one drawing per made part, named like its file, as {_formats_text(drawing_formats)}: "
                           "its views in its shop frame (hidden lines, centre lines, "
                           "cosmetic threads), its dimensions, callouts and tolerances and the title block (`aicad "
                           "help drawing`); a part whose drawing was refused is drawn without what failed, and is a "
                           "line in `GAPS.md`"),
             *([(f"drawings/{assembly_files[0]}", "the assembly drawing: the machine in iso with a balloon on each "
                                                  "BOM row in view and the BOM table (" +
                 ", ".join(f"`{f}`" for f in assembly_files) + ")")] if has_assembly else
               [("drawings/assembly.pdf", "not written: the assembly could not be drawn (`GAPS.md`)")]),
             ("drawings/drawings.md", "the drawings' index: each drawing's sheet, scale, files, notes and its "
                                      "undimensioned-feature and drawing-tolerance counts, and the assembly's "
                                      "sheets")]
    lines = [f"# Fab pack of {root_path}", "",
             f"Written from {head['sha']} by aicad {head['version']}: {head['passed']} checks passed, "
             f"{head['allowed']} allowed (`GAPS.md`). Every fact in these files is read from the checked model; a "
             f"value the model could not give is a line in `GAPS.md`, never a blank.", "",
             "| file | what it holds |", "|---|---|"]
    lines += [f"| `{name}` | {what} |" for name, what in files]
    if explode_notes:
        lines += ["", f"`{EXPLODE_FILE}` is drawn with these said rather than hidden:", *explode_notes]
    if drawing_notes:
        lines += ["", "The drawings' notes (what each left out, and why):",
                  *(f"- {d['id']} `{d['part']}`: {n}" for d in drawing_notes for n in d["notes"])]
    lines += ["", cables, "", "`aicad help fab` explains each file's columns, the shop frame, the screw-length rule and "
              "how to read a hole table.", ""]
    return "\n".join(lines)


def _formats_text(formats) -> str:
    """The drawings' formats as the README names them: `SVG, PDF, PNG and DXF (the views at 1:1 in model mm, for
    CAM)`, or what was written."""
    names = [f.upper() + (" (the views at 1:1 in model mm, for CAM)" if f == "dxf" else "") for f in formats]
    if not names:
        return "no files (`GAPS.md`)"
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _count(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*") if p.is_file())


def _stage_of(part, step: str) -> None:
    """#67: the progress hook told the fab pack's step (`aicad.client._activity` words it `writing the fab pack's
    <step>`)."""
    _stage(f"export:{step}", part)


def export_fab(result, out_dir=None, profile=None, *, part=None, each: bool = False) -> dict:
    """Write `result`'s fab pack under `<out_dir>/fab/` (the module docstring) and return the reply:
    `{"format": "fab", "dir", "files", "gaps", "warnings", "seconds", "counts", ...}` plus export's tail
    (`failed_checks`, `note`)."""
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.fab_cuts import cables_tsv, cut_rows
    from aicad.drawing.kernel.drawing_export import DIR as DRAWINGS_DIR
    from aicad.drawing.kernel.drawing_export import FORMATS as DRAWING_FORMATS
    from aicad.drawing.kernel.drawing_export import INDEX as DRAWINGS_INDEX
    from aicad.drawing.kernel.drawing_export import index_md, write_assembly, write_drawings, written_formats
    from aicad.hole.kernel.fab_holes import pack_hole_rows, screw_hole_ids
    from aicad.kernel.shop_frame import write_parts
    from aicad.kernel.xcaf import write_xcaf
    from aicad.profile import Profile

    started = time.perf_counter()
    _refuse(result, part, each)
    profile = profile or getattr(result, "profile", None) or Profile()
    plans = _plans(result)
    root = result.built
    root_path = root.part.path
    step = functools.partial(_stage_of, root.part)  # #67: each step said, as a long export runs
    step("BOM")
    bom = bom_build(result, profile)

    made = [r for r in bom.rows if r.kind == "made"]
    reps = {bom.members[r.id][0]: r.id for r in made}  # one file and one hole table per row, from its first instance
    final = out_root(result, out_dir) / FAB_DIR
    try:
        final.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=".fab-", dir=final.parent))
    except OSError as err:
        raise ExportFailed(f"cannot create output directory {final}: {err.strerror or err}") from None
    try:
        step("part files")
        write_parts(root, reps, tmp / "parts", profile)
        missing = [r.file for r in made if not (tmp / r.file).is_file()]
        if missing:
            raise ExportFailed(f"the pack's part files do not match the BOM's file names ({', '.join(missing)}): an "
                               f"aicad bug, report it")
        names = {path: f"{row.id} {row.designation}" for path, row in bom.row_of.items()}
        step("assembly STEP")
        write_xcaf(root, names, safe_path(tmp, f"{root_path}.step"), profile)

        screw_ids = _joined_screw_ids(bom, made, screw_hole_ids(bom.screws, bom.clips, bom.fastener_ids))
        step("hole tables")
        tables, hole_diags = pack_hole_rows(root, profile, screw_ids, only=set(reps))
        sections, hole_count = [], 0
        for r in made:
            rows = tables.get(bom.members[r.id][0])
            if rows is None:  # a printed part has no hole table
                continue
            stem = Path(r.file).stem
            _write(safe_path(tmp, "holes", f"{stem}.csv"), holes_csv(rows).encode())
            alike = bom.members[r.id]
            covers = f" (one table for {len(alike)} alike parts: {', '.join(p[len(root_path) + 1:] for p in alike)})" \
                if len(alike) > 1 else ""
            sections.append((f"{r.id} {r.designation}{covers}", rows, Path(r.file).name))
            hole_count += len(rows)
        tolerance = profile.settings("cnc").tolerance
        _write(tmp / "holes.md", (holes_md(sections, tolerance) if sections else
                                  holes_md([], tolerance) + "\nNo machined part has a hole table.\n")
               .encode())

        stock_ids = {r.designation: r.id for r in bom.rows if r.kind == "stock"}
        step("cut lists")
        cuts, cut_diags, cut_gaps = cut_rows(result, stock_ids, profile)
        cable_text = cables_tsv(result, stock_ids)
        _write(tmp / "cuts.tsv", cuts_tsv(cuts, cable_text).encode())
        _write(tmp / "cuts.md", cuts_md(cuts, cable_text).encode())

        # each process's own folder (`Process.pack`, in the registry's order): the castings' as-cast STEPs and
        # castings.md (`kernel.fab_cast`), the welded tubes' cut list, cope templates and weld schedule
        # (`kernel.fab_welds`), the sheet-metal parts' flat patterns and sheet.md (`kernel.fab_sheet`)
        step("process folders")
        process_rows, process_gaps = [], []
        for module in process_packs():
            text, listed, got = module.pack(root, bom, tmp, profile)
            if text is not None:
                _write(tmp / module.INDEX, text.encode())
            if listed:
                process_rows += module.README
            process_gaps += got
        packs = kit_packs(result)  # the kits' own folders (the controller's settings, from a passing controller_ok)
        step("build order")
        _write(tmp / "build-order.md",
               build_order_md(plans, bom, root_path, _notes(result, packs), root,
                              exact=clip_notes(bom.clip_reach, root_path)).encode())
        power = _power(result, root_path)  # W3: the supplies electrics_ok checks and their loads (else a line)
        if power:
            _write(tmp / "power.tsv", power.encode())
        wiring = wiring_text(result)  # W5: each core on its pins, each part's terminals (with no cables_ok: unread)
        if wiring:
            _write(tmp / WIRING_FILE, wiring.encode())
        for pack in packs:
            pack.write(tmp, _write)
        step("exploded view")
        exploded = _exploded_view(result, plans, bom)
        _write(tmp / EXPLODE_FILE, exploded.png)
        # M9: a sheet per made row; a part whose drawing is refused is drawn short and is a gap, never the pack's end
        drawings = write_drawings(result, profile, tmp / DRAWINGS_DIR, bom=bom, keep_going=True,
                                  default=DRAWING_FORMATS)
        step("assembly drawing")
        assembly, assembly_gap = None, None
        try:  # M9c (spec §12): the assembly sheet; one that cannot be drawn is a gap, never the pack's end
            assembly = write_assembly(result, profile, tmp / DRAWINGS_DIR, bom=bom, default=DRAWING_FORMATS)
        except AicadError as err:
            assembly_gap = f"{err.code}: {err.message}"
        from aicad.electrics.kernel.drawing_wiring import write_wiring  # W5: drawings/wiring.svg and .pdf, where cores land

        write_wiring(result, tmp / DRAWINGS_DIR, formats=("svg", "pdf"), keep_going=True)
        _write(tmp / DRAWINGS_DIR / DRAWINGS_INDEX, index_md(root_path, drawings, assembly, assembly_gap).encode())

        def short(d):
            return d["part"][len(root_path) + 1:] if d["part"].startswith(root_path + ".") else d["part"]

        drawing_gaps = [FabGap(short(d), f"{d['id']} drawing: {d['gap']['what']}", d["gap"]["fill"])
                        for d in drawings if "gap" in d]
        # M9b: each manufacturing feature a sheet neither locates nor sizes (spec §10), a gap the builder asks about
        drawing_gaps += [FabGap(short(d), f"{d['id']} drawing: {f['code']}: {f['message']}",
                             "dimension it in the part's drawing() (a Dim naming it; `aicad help drawing`)"
                             if f["code"] != "drawing-tolerance" else
                             "model the size within the limits, or draw it with the limits it is made to")
                         for d in drawings for f in d.get("diagnostics", ())]
        if assembly_gap is not None:
            drawing_gaps.append(FabGap(root_path, f"assembly drawing: {assembly_gap}",
                                    "check it with `aicad drawing --assembly`"))
        drawing_notes = [{"id": d["id"], "part": d["part"], "notes": d["notes"]} for d in drawings if d["notes"]]

        allowed, pack_gaps, unused, unallowed = _allowed_and_gaps(result, [*bom.diagnostics, *hole_diags,
                                                                            *cut_diags])
        # a seek_only switch's settings are a gap until a kit's folder writes them (controller/)
        settled = {path for pack in packs for path in pack.settled}
        gaps = [*bom.gaps, *cut_gaps, *pack_gaps, *electrics_gaps(result),
                *(g for g in seek_only_gaps(result) if g.where not in settled),
                *(g for pack in packs for g in pack.gaps()), *drawing_gaps, *process_gaps]
        passed = sum(1 for c in result.checks if c.passed)
        head = {"sha": _git_sha(getattr(result, "root", None) or "."), "version": _version(), "root": root_path,
                "passed": passed, "allowed": len(allowed)}
        step("BOM, gaps and CAM index")
        _write(tmp / "bom.csv", bom_csv(bom.rows).encode())
        _write(tmp / "bom.md", bom_md(bom.rows, head).encode())
        _write(tmp / "bom.json", bom_json(bom.rows, head).encode())
        _write(tmp / "GAPS.md", gaps_md(gaps, allowed, root_path).encode())
        # fab gaps 2026-11-08: the CAM index, every made part's files for the shop's CAM, read from what is written
        from aicad.fab import cam

        files = [str(f.relative_to(tmp)).replace(os.sep, "/") for f in tmp.rglob("*") if f.is_file()]
        cam_tables = {r.id: tables[bom.members[r.id][0]] for r in made if bom.members[r.id][0] in tables}
        cam_found = cam.cam_rows(made, cam_tables, files, _yield_text)
        _write(tmp / cam.CAM_FILE, cam.cam_md(cam_found, root_path, profile.settings("cnc").tolerance).encode())
        _write(tmp / cam.CAM_CSV, cam.cam_csv(cam_found).encode())
        process_rows = [*process_rows, *cam.README]
        has_cables = bool(cable_text.strip())
        written = written_formats(drawings)
        assembly_files = sorted((Path(f).name for f in assembly["files"]) if assembly is not None else (),
                                key=lambda n: (not n.endswith(".pdf"), n))  # the PDF (a page a sheet) first
        _write(tmp / "README.md", _readme(root_path, head, has_cables, bool(sections), bool(power),
                                          "\nsupply\t" in power, _explode_notes(exploded, root_path),
                                          drawing_notes, bool(assembly_files), written,
                                          assembly_files, process_rows, [p.row for p in packs],
                                          bool(wiring)).encode())
        aside = None
        try:
            if final.exists():  # the old pack is renamed aside, not deleted, until the new one is in place
                aside = final.with_name(f".fab-old-{os.getpid()}-{time.monotonic_ns()}")
                os.replace(final, aside)
            try:
                os.replace(tmp, final)
            except BaseException:
                if aside is not None:
                    try:
                        os.replace(aside, final)
                    except OSError:
                        pass
                raise
        except OSError as err:
            raise ExportFailed(f"cannot write {final}: {err.strerror or err}") from None
        if aside is not None:
            shutil.rmtree(aside, ignore_errors=True)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    files = [{"path": str(p), "bytes": p.stat().st_size, "format": "fab", "part": root_path} for p in _count(final)]
    kinds = {k: sum(1 for r in bom.rows if r.kind == k) for k in ("made", "bought", "fastener", "stock")}
    out = {"format": "fab", "dir": str(final), "files": files,
           "gaps": [{"where": g.where, "what": g.what, "fill": g.fill} for g in gaps],
           "counts": {**kinds, "holes": hole_count, "plates": len(sections),
                      "steps": sum(len(p.steps) for p in plans), "drawings": sum(1 for d in drawings if d["files"]),
                      "assembly_sheets": assembly["sheets"] if assembly is not None else 0},
           "drawing_notes": drawing_notes,
           "seconds": round(time.perf_counter() - started, 1)}
    out = _tail(result, out)
    # a warning the pack raised and nothing allowed counts with the build's own
    out["warnings"] += sum(1 for d in unallowed if d.level == WARNING and d.suppressed_reason is None)
    out["diagnostics"] = [d.to_dict() for d in [*unused, *(d for d in unallowed if d.level == INFO)]]
    return out


def _yield_text(material: str) -> str:
    """The yield the model reads for `material` (the CAM index's material column), "" for a material without one."""
    from aicad.structure.data import metals

    every = metals()
    metal = every.get(material) or every.get(f"aluminium_{material}")
    if metal is None:
        return ""
    return f"yield {metal.yield_.value / 1e6:g}MPa as the model reads it" if metal.yield_.value > 1e5 else \
        f"yield {metal.yield_.value:g}MPa as the model reads it"
