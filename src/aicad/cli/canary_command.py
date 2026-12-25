"""`aicad canary` (`aicad.canary`, `aicad help canary`): writes the sheet of what to read on the first machine made, and says
what a filled-in one means. `add` is `aicad.cli.parser`'s, which makes a subcommand with its shared options."""
import collections
import sys
from dataclasses import asdict
from pathlib import Path

from aicad import canary
from aicad.cli.run_command import print_json, project_cache
from aicad.core.foretold import STAGES
from aicad.errors import AicadError
from aicad.levels import NAMES as LEVEL_NAMES

HELP = ("the first machine made, against its design: write the sheet of what to read on it (FILE --out SHEET.toml), then "
        "read it back filled in (SHEET.toml) (aicad help canary)")


def add_command(add, output, limit) -> None:
    cmd = add("canary", cmd_canary, HELP, [output, limit])
    cmd.add_argument("target", help="a part file (FILE or FILE:Class) to write a sheet of, or a sheet (.toml) to read")
    cmd.add_argument("--out", metavar="SHEET.toml", help="where to write the sheet; never over a file that is there")
    cmd.add_argument("--debug", action="store_true", help="a failing build's Python traceback too")
    cmd.add_argument("--root", help="the project root (default: the nearest directory holding project.toml)")
    cmd.add_argument("--level", choices=LEVEL_NAMES, default="heavy", help="the check level its numbers come from (aicad "
                     "help levels; default heavy, the exact one)")


def cmd_canary(args) -> int:
    try:
        if args.target.endswith(".toml"):
            if args.out is not None:
                raise canary.CanaryError("--out is for writing a sheet from a part file; reading one writes nothing")
            return _read(args)
        return _write(args)
    except AicadError as err:
        print(f"aicad canary: {err}", file=sys.stderr)
        return 2


def _write(args) -> int:
    from aicad.project import build_file, resolve_target  # they load the kernel

    if args.out is None or not args.out.endswith(".toml"):
        raise canary.CanaryError("say where the sheet goes: --out canary/first.toml")
    out = Path(args.out)
    if out.exists():
        raise canary.CanaryError(f"{out} is there already, and may hold readings: give another name")
    target, root = resolve_target(args.target, args.root)
    result = build_file(target, root=root, cache=project_cache(root), level=args.level, spread=True, debug=args.debug)
    sheet = canary.sheet(result, target, root, args.level)
    if not sheet.rows:
        raise canary.CanaryError(f"{target} foretells nothing to read: ask for a reading in its checks() (aicad help canary)")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(canary.written(sheet), encoding="utf-8")
    if args.json:
        print_json({"sheet": str(out), "target": target, "level": args.level, "untried": list(sheet.untried),
                    "readings": [asdict(r.foretold) for r in sheet.rows]})
        return 0
    print(f"{out}: {len(sheet.rows)} readings, from {target} at {args.level}")
    count = collections.Counter(r.foretold.stage for r in sheet.rows)
    for stage, what in STAGES.items():
        if count[stage]:
            print(f"  {stage:<9} {count[stage]:>4}  {what}")
    if sheet.untried:
        print(f"passed, and no reading tries them: {', '.join(sheet.untried)}")
    print(f"fill in got and within, in order, then: aicad canary {out}")
    return 0


def _root_of(args, path: Path) -> Path | None:
    from aicad.profile import PROJECT_FILE

    if args.root is not None:
        return Path(args.root)
    return next((d for d in path.resolve().parents if (d / PROJECT_FILE).is_file()), None)


def _changed(args, path: Path, sheet) -> str:
    """Whether the design has moved on since the sheet was written, "" where it has not."""
    root = _root_of(args, path)
    try:
        now = None if root is None else canary.digest_of(root, sheet.target)
    except (OSError, SyntaxError):
        now = None
    if now is None:
        return f"{sheet.target} is not to be found from here, so whether it has changed since is not known (--root)"
    return "" if now == sheet.sources else (f"the design's files have changed since {sheet.written}: this says how the machine "
                                            f"compares with the design it was made from, not with today's")


def _read(args) -> int:
    path = Path(args.target)
    try:
        sheet = canary.read(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as err:
        raise canary.CanaryError(f"cannot read {path}: {getattr(err, 'strerror', None) or err}") from None
    found, changed = canary.judged(sheet.rows), _changed(args, path, sheet)
    wrong, after = canary.next_up(found)
    done = not wrong and not after
    if args.json:
        print_json({"sheet": str(path), "target": sheet.target, "written": sheet.written, "changed": changed or None, "ok": done,
                    "counts": dict(collections.Counter(j.how for j in found)), "untried": list(sheet.untried),
                    "readings": [{**asdict(j.row.foretold), "got": j.row.got, "within": j.row.within, "how": j.how,
                                  "words": j.words or None, "why": j.why or None} for j in found],
                    "next": [j.row.foretold.what for j in after]})
        return 0 if done else 1
    how = collections.Counter(j.how for j in found)
    print(f"{sheet.target}, as designed on {sheet.written}: {len(found) - how[canary.UNTAKEN]} of {len(found)} readings taken")
    if changed:
        print(f"note: {changed}")
    for j in found:
        if j.how != canary.UNTAKEN:
            print(f"  {j.how:<13}  {j.row.foretold.what}: {j.words}")
            if j.why:
                print(f"{'':<17}{j.why}")
    if wrong:
        print(f"{len(wrong)} wrong: settle {'it' if len(wrong) == 1 else 'them'} before the machine does more"
              + ("" if after or not how[canary.UNTAKEN] else "; the stages after are held back"))
    if after:
        stage = after[0].row.foretold.stage
        print(f"next, {stage} ({STAGES[stage]}):")
        for j in after:
            print(f"  {j.row.foretold.what}: {j.row.foretold.how}; {canary.foretold_text(j.row.foretold)}")
    if done:
        print("every reading was taken and none is wrong" + (f". Never tried: {', '.join(sheet.untried)}" if sheet.untried else ""))
    return 0 if done else 1
