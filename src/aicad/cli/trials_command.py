"""`aicad mutate` and `aicad fuzz` (`aicad.trials`, `aicad help trials`): their arguments, and what they print. `add` is
`aicad.cli.parser`'s, which makes a subcommand with its shared options."""
import argparse
import collections
import shlex
import sys
from pathlib import Path

from aicad import trials
from aicad.cli.run_command import print_json
from aicad.levels import DEFAULT, NAMES as LEVEL_NAMES

MUTATE_HELP = ("break the design one small way at a time, in a copy, and list the breaks no check noticed (aicad help "
               "trials)")
FUZZ_HELP = ("build the design at other values of its parameters, in a copy, and show the smallest change that fails "
             "(aicad help trials)")


def _count(text: str) -> int:
    if not text.isdecimal() or int(text) < 1:
        raise argparse.ArgumentTypeError(f"expected a whole number of trials, 1 or more, got {text!r}")
    return int(text)


def add_commands(add, output, limit) -> None:
    for name, handler, text in (("mutate", cmd_mutate, MUTATE_HELP), ("fuzz", cmd_fuzz, FUZZ_HELP)):
        cmd = add(name, handler, text, [output, limit])
        cmd.set_defaults(limited=False)  # --timeout is each build's, and each is a process of its own
        cmd.add_argument("target", help="a part file (FILE or FILE:Class)")
        cmd.add_argument("--root", help="the project root (default: the nearest directory holding project.toml)")
        cmd.add_argument("--count", type=_count, default=20, metavar="N", help="how many trials, each a build "
                         "(default 20)")
        cmd.add_argument("--seed", type=int, default=1, help="which trials: the same seed gives the same ones "
                         "(default 1)")
        cmd.add_argument("--level", choices=LEVEL_NAMES, default=str(DEFAULT), help="the check level of each build "
                         "(aicad help levels; default fast)")
        if name == "fuzz":
            cmd.add_argument("--vary", action="append", default=[], metavar="NAME[=RANGE]", help="a parameter to vary "
                             "(repeatable; default all): wall, wall=2mm..4mm or kind=a,b")


def _bench(args) -> trials.Bench:
    from aicad.project import resolve_target  # it loads the kernel
    target, root = resolve_target(args.target, args.root)
    file = root / (target.rpartition(":")[0] or target)
    if not file.is_file():
        raise trials.TrialError(f"no such file: {file}")
    return trials.Bench(Path(root), target, level=args.level, timeout=args.timeout)


def _refused(args, err: trials.TrialError) -> int:
    print(f"aicad {args.command}: {err}", file=sys.stderr)
    return 2


def cmd_mutate(args) -> int:
    def say(t) -> None:
        by = f"  {t.by}" if t.by else ""
        print(f"{t.how:<8} {t.broken.file}:{t.broken.line}  {t.broken.what}{by}", file=sys.stderr, flush=True)

    try:
        with _bench(args) as bench:
            tried, every = trials.mutate(bench, args.count, args.seed, say)
    except trials.TrialError as err:
        return _refused(args, err)
    how = collections.Counter(t.how for t in tried)
    if args.json:
        print_json({"target": args.target, "level": args.level, "seed": args.seed, "of": every, "counts": dict(how),
                    "breaks": [{"file": t.broken.file, "line": t.broken.line, "what": t.broken.what, "code": t.code,
                                "how": t.how, "by": t.by or None} for t in tried]})
        return 0
    print(f"{len(tried)} of {every} breaks tried at {args.level}: " +
          ", ".join(f"{how[k]} {k}" for k in (trials.CAUGHT, trials.WARNED, trials.NOTED, trials.SILENT,
                                               trials.UNUSED, trials.STOPPED) if how[k]))
    for kind, head in ((trials.NOTED, "only an info finding (read it: is a remark enough?):"),
                       (trials.SILENT, "no check noticed (the change does no harm, or a check is missing):")):
        found = [t for t in tried if t.how == kind]
        if found:
            print(head)
        for t in found:
            print(f"  {t.broken.file}:{t.broken.line}  {t.broken.what}{f'  {t.by}' if t.by else ''}\n      {t.code}")
    return 0


def cmd_fuzz(args) -> int:
    def say(at, got) -> None:
        print(f"{got.state:<8} {_changed(at)}{f'  {got.what}' if got.what else ''}", file=sys.stderr, flush=True)

    asked = [(name.strip(), text.strip()) for name, _, text in (word.partition("=") for word in args.vary)]
    try:
        with _bench(args) as bench:
            over, alone = trials.ranges(bench.params(), asked)
            if not over:
                raise trials.TrialError("no parameter to vary: give one a range, --vary NAME=LOW..HIGH")
            found, passed = trials.fuzz(bench, over, args.count, args.seed, say)
    except trials.TrialError as err:
        return _refused(args, err)
    tried = passed + sum(f.times for f in found)
    if args.json:
        print_json({"target": args.target, "level": args.level, "seed": args.seed, "tried": tried, "passed": passed,
                    "varied": [r.text() for r in over], "left_alone": alone,
                    "found": [{"what": f.what, "why": f.why, "state": f.state, "times": f.times, "at": f.at}
                              for f in found]})
        return 1 if found else 0
    print(f"{passed} of {tried} trials passed at {args.level}, varying {'; '.join(r.text() for r in over)}")
    if alone:
        print(f"left alone: {', '.join(alone)} (--vary NAME=LOW..HIGH)")
    for f in found:
        flags = " ".join(shlex.quote(word) for name, text in f.at.items() for word in ("-o", f"{name}={text}"))
        print(f"{f.what}  {f.state} in {f.times}\n  {f.why[:300]}\n  aicad build {shlex.quote(args.target)} "
              f"--level {args.level} {flags}")
    return 1 if found else 0


def _changed(at: dict) -> str:
    return " ".join(f"{name}={text}" for name, text in at.items())
