"""`aicad feedback` (`aicad.feedback`): draft an issue on aicad, scrubbed of private details, and send it only when a
person reads it and submits it on GitHub.

- `aicad feedback draft --kind KIND --title TITLE [--area AREA]... [--body-file FILE|-] [--include FILE]...`: scrub,
  check and save a draft; print it, what was scrubbed, and the command that sends it. Sends nothing.
- `aicad feedback` (or `list`): the drafts, newest first. `show ID`: one draft as it would be sent. `delete ID`.
- `aicad feedback send ID`: print the draft and, at a terminal and after a yes, open GitHub's new-issue page with it
  filled in. The person presses Submit there; nothing is sent before that. Without a terminal (an agent's shell) it
  refuses and says to ask the person.

`--json`: `{"drafts": [<draft>]}`, a draft's record (`{"id", "kind", "title", "areas", "fields", "replaced",
"created", "opened"}`), with `"url"` and `"search_url"` for show and send.

`AICAD_FEEDBACK=off` (or 0, false, no) turns the command off: it refuses every verb.

Exit codes: 0; 1 when the person said no at `send`; 2 for bad usage (a bad kind, area or body, a missing heading,
what still looks like a secret, no such draft, `send` without a terminal)."""
import os
import sys
import webbrowser
from dataclasses import asdict
from pathlib import Path

from aicad import feedback
from aicad.cli.run_command import print_json
from aicad.profile import find_root

HELP = ("draft an issue on aicad (ISSUES.md's format), scrubbed of paths, names, emails and keys; send ID opens it on "
        "GitHub for a person to read and submit (agents draft, people send); AICAD_FEEDBACK=off turns it off")
VERBS = ("list", "draft", "show", "send", "delete")


def add_arguments(cmd) -> None:
    """`aicad feedback`'s arguments (its `--json` comes from the parser's shared parent)."""
    cmd.add_argument("verb", nargs="?", choices=VERBS, default="list", help="what to do (default: list the drafts)")
    cmd.add_argument("id", nargs="?", type=int, help="the draft's id (show, send, delete)")
    cmd.add_argument("--kind", choices=feedback.KINDS, help="draft: bug, gap, slow or test (ISSUES.md: The kinds)")
    cmd.add_argument("--title", help="draft: a plain statement of the problem, under about 90 characters")
    cmd.add_argument("--area", action="append", default=[], choices=feedback.AREAS, metavar="AREA",
                     help="draft: an area (repeatable): " + ", ".join(feedback.AREAS))
    cmd.add_argument("--body-file", metavar="FILE", help="draft: the body in ISSUES.md's format ('## Where it was "
                     "found', '## What happens', '## Expected', '## Why it matters', optional '## Options' and "
                     "'## Related'); - reads stdin (the default)")
    cmd.add_argument("--include", action="append", default=[], metavar="FILE",
                     help=f"draft: attach a file under What happens, scrubbed like the rest (at most "
                     f"{feedback.INCLUDE_MAX} characters; repeatable). Nothing of the project is attached unless named")
    cmd.add_argument("--root", help="the project root, whose .aicad/feedback holds the drafts (default: the nearest "
                     "directory holding project.toml)")


def _record(draft: feedback.FeedbackDraft, urls: bool = False) -> dict:
    out = asdict(draft)
    if urls:
        out |= {"url": draft.url(), "search_url": draft.search_url()}
    return out


def _fail(verb: str, message: str) -> int:
    print(f"aicad feedback {verb}: {message}", file=sys.stderr)
    return 2


def cmd_feedback(args) -> int:
    """`aicad feedback ...` (see the module docstring)."""
    if not feedback.enabled():
        return _fail(args.verb, f"feedback is turned off on this machine (${feedback.ENV}={os.environ[feedback.ENV]})")
    root = Path(args.root).resolve() if args.root else find_root(Path.cwd())
    if args.verb == "list":
        found = feedback.listing(root)
        if args.json:
            print_json({"drafts": [_record(d) for d in found]})
        else:
            print("\n".join(d.line() for d in found) if found else "no feedback drafts (aicad feedback draft makes one)")
        return 0
    if args.verb == "draft":
        return _draft(args, root)
    if args.id is None:
        return _fail(args.verb, f"which draft? (aicad feedback {args.verb} ID; aicad feedback lists them)")
    draft = feedback.load(root, args.id)
    if draft is None:
        return _fail(args.verb, f"no draft {args.id} in {root / feedback.DIR} (aicad feedback lists them)")
    if args.verb == "delete":
        feedback.delete(root, args.id)
        print_json({"deleted": args.id}) if args.json else print(f"draft {args.id} deleted")
        return 0
    if args.verb == "show":
        if args.json:
            print_json(_record(draft, urls=True))
        else:
            print(draft.text())
            print(f"\n{feedback.replaced_line(draft)}")
        return 0
    return _send(args, root, draft)


def _draft(args, root: Path) -> int:
    if args.kind is None or args.title is None:
        return _fail("draft", "give --kind and --title, and the body on stdin or with --body-file (ISSUES.md)")
    try:
        body = sys.stdin.read() if args.body_file in (None, "-") else Path(args.body_file).read_text()
    except OSError as err:
        return _fail("draft", f"can't read the body: {err.strerror}: {args.body_file}")
    except UnicodeDecodeError:
        return _fail("draft", f"can't read the body: not a text file: {args.body_file or 'stdin'}")
    includes = []
    for name in args.include:
        try:
            includes.append((name, Path(name).read_text()))
        except OSError as err:
            return _fail("draft", f"can't attach {name}: {err.strerror}")
        except UnicodeDecodeError:
            return _fail("draft", f"can't attach {name}: not a text file")
    try:
        draft = feedback.make(root, kind=args.kind, title=args.title, body=body, areas=args.area, includes=includes)
    except feedback.FeedbackError as err:
        return _fail("draft", str(err))
    if args.json:
        print_json(_record(draft, urls=True))
        return 0
    print(draft.text())
    print(f"\n{feedback.replaced_line(draft)}")
    print(f"saved as draft {draft.id}; nothing was sent. A person sends it with: aicad feedback send {draft.id}")
    return 0


def _send(args, root: Path, draft: feedback.FeedbackDraft) -> int:
    if not feedback.at_terminal():
        return _fail("send", f"a person sends feedback, at a terminal: ask them to read draft {draft.id} "
                     f"(aicad feedback show {draft.id}) and run aicad feedback send {draft.id} themselves")
    stream = sys.stderr if args.json else sys.stdout
    print(draft.text(), file=stream)
    print(f"\n{feedback.replaced_line(draft)}", file=stream)
    print(f"\nLook for the same issue first: {draft.search_url()}", file=stream)
    prompt = ("\nOpen this on GitHub, for you to read and submit? Nothing is sent until you press Submit "
              "there. [y/N] ")
    try:
        if args.json:
            print(prompt, end="", file=sys.stderr, flush=True)
            answer = input("")
        else:
            answer = input(prompt)
    except (EOFError, KeyboardInterrupt):
        print("not opened", file=stream)
        return 1
    if answer.strip().lower() not in ("y", "yes"):
        print("not opened", file=stream)
        return 1
    url = draft.url()
    opened = webbrowser.open(url)
    feedback.mark_opened(root, draft)
    if args.json:
        print_json(_record(draft, urls=True) | {"browser": opened})
    else:
        print(("opened in your browser; if it didn't appear, open: " if opened else "open this page: ") + url)
    return 0
