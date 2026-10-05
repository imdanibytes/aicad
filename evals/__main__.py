"""`uv run python -m evals <command>`: plan, prepare, collect, retry, gate, status, score-prep, score-collect,
rule, rescore, metrics, report, worst, freeze. Every command prints a short report and exits 1 on a HarnessError
(a TaskError, a VerdictError) with its message on stderr."""
import argparse
import datetime
import json
import sys
from pathlib import Path

from evals import gates, model, report, runner, scoring, tasks
from evals.model import ALL_STATES, FAILED, STATES, HarnessError, Manifest
from evals.verdicts import VerdictError


def _csv(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def _load(run: str) -> tuple[Manifest, Path]:
    rd = model.run_dir(run, model.RUNS)
    path = rd / "manifest.json"
    if not path.is_file():
        raise HarnessError(f"no run {run!r}: {path} does not exist (plan it first)")
    return Manifest.load(path), rd


def _plan(args) -> int:
    manifest = runner.plan(
        sets=_csv(args.set), arm=args.arm, attempts=args.attempts, tasks=_csv(args.tasks) if args.tasks else None,
        checkout=Path(args.checkout) if args.checkout else model.REPO,
        date=args.date or datetime.date.today().isoformat(), agent_model=args.agent_model,
        scorer_model=args.scorer_model, runs=model.RUNS, task_root=tasks.TASKS_DIR)
    print(f"run {manifest.run}: {len(manifest.sessions)} sessions, checkout {manifest.checkout} "
          f"at {manifest.commit[:10]}")
    print(f"  {_counts(manifest)}")
    return 0


def _counts(manifest: Manifest) -> str:
    counts = runner.status(manifest)
    return ", ".join(f"{state}: {counts[state]}" for state in ALL_STATES if state in counts) or "no sessions"


def _prepare(args) -> int:
    manifest, rd = _load(args.run)
    prompts = runner.prepare(manifest, rd, task_root=tasks.TASKS_DIR, session=args.session)
    for session, prompt in prompts:
        print(f"== {session}")
        print(prompt)
    if not prompts:
        print(f"nothing to prepare in {manifest.run}: {_counts(manifest)}", file=sys.stderr)
    return 0


def _collect(args) -> int:
    manifest, rd = _load(args.run)
    entry = manifest.entry(args.session)
    report = ""
    if args.report is not None:
        try:
            report = Path(args.report).read_text(encoding="utf-8")
        except OSError as error:
            raise HarnessError(f"{args.report}: cannot read the report ({error.strerror})") from None
    elif args.failed is None:
        raise HarnessError("collect needs --report FILE (or --failed CAUSE for a session that failed)")
    usage = (args.tokens, args.tool_uses, args.wall_ms)
    if args.failed is None and any(v is None for v in usage):
        raise HarnessError("collect needs --tokens, --tool-uses and --wall-ms (from the Agent result)")
    # for a failed session a figure not given is not known: null, and left out of the token means (not a free 0)
    tokens, tool_uses, wall_ms = usage
    redo = args.force or entry.state == "prepared"
    runner.collect(manifest, rd, args.session, report=report, tokens=tokens, tool_uses=tool_uses, wall_ms=wall_ms,
                   failed=args.failed, force=args.force)
    if not redo:
        print(f"{args.session} is already {entry.state}: its first collection stands (--force redoes it)")
    elif entry.state == FAILED:
        print(f"collected {args.session} as FAILED: {entry.failure}")
        if not tokens:
            print(f"note: {args.session} has no recorded usage; its tokens are left out of the token figures "
                  f"(pass --tokens, --tool-uses, --wall-ms when the Agent result gave them)")
    else:
        print(f"collected {args.session}: {tokens} tokens, {tool_uses} tool uses, {wall_ms}ms")
        task = tasks.find_task(entry.task, tasks.TASKS_DIR)
        for note in runner.collection_notes(rd, args.session, task):
            print(f"note: {note}")
    return 0


def _retry(args) -> int:
    manifest, rd = _load(args.run)
    dest = runner.retry(manifest, rd, args.session, cause=args.cause, reason=args.reason)
    print(f"{args.session}: the first attempt is kept under {dest}; the session is planned again "
          f"(cause {args.cause}: {args.reason.strip()}); prepare it to run it afresh")
    return 0


def _gate(args) -> int:
    manifest, rd = _load(args.run)
    if args.strict_aicad is not None:  # check quality's checkout, for this gating and every later one
        command = ["uv", "run", "--project", str(Path(args.strict_aicad).resolve()), "aicad"]
        manifest.save_fields(rd / "manifest.json", strict_aicad=command)
    if args.strict_only:
        for session in gates.run_strict(manifest, rd, session=args.session):
            print(_strict_line(rd, session))
        return 0
    gated = gates.run_gates(manifest, rd, task_root=tasks.TASKS_DIR, session=args.session, force=args.force)
    for session in gated:
        print(_gate_line(rd, session))
    if not gated:
        print(f"nothing to gate in {manifest.run}: {_counts(manifest)}", file=sys.stderr)
    return 0


def _gate_line(rd: Path, session: str) -> str:
    result = json.loads((model.session_dir(rd, session) / "gates.json").read_text(encoding="utf-8"))
    names = ("build", "test", "export", "determinism")
    parts = " ".join(f"{n}={'ok' if result[n]['passed'] else 'FAIL'}" for n in names)
    keeps = result.get("keeps") or {}
    if keeps:
        parts += " keeps=" + ",".join(f"{k}:{v['equal']}" for k, v in keeps.items())
    return f"gated {session}: {'passed' if result['passed'] else 'FAILED'} ({parts})"


def _strict_line(rd: Path, session: str) -> str:
    strict = json.loads((model.session_dir(rd, session) / "gates.json").read_text(encoding="utf-8"))["strict"]
    line = (f"strict {session}: {strict['never_fail']} of {strict['tested']} tested checks never fail "
            f"({strict['checks']} checks, {strict['rebuilds']} rebuilds)")
    return line + (f"; {strict['note']}" if strict.get("note") else "")


def _score_prep(args) -> int:
    manifest, rd = _load(args.run)
    prompts = scoring.score_prep(manifest, rd, recheck=args.recheck, task_root=tasks.TASKS_DIR)
    for heading, prompt in prompts:
        print(f"== {heading}")
        print(prompt)
    if not prompts:
        print(f"nothing to prepare in {manifest.run}: {_counts(manifest)}", file=sys.stderr)
    return 0


def _score_collect(args) -> int:
    manifest, rd = _load(args.run)
    unreproduced = scoring.score_collect(manifest, rd, args.packet, Path(args.file))
    entry, scorer = scoring.find_packet(manifest, args.packet)
    print(f"collected the {scorer} verdict for {entry.id} ({args.packet}): "
          f"{len(unreproduced)} item(s) not reproduced")
    for ident in unreproduced:
        print(f"  not reproduced: {ident}")
    if entry.state == "scored":
        print(f"{entry.id} is scored")
    else:
        for need in scoring.waiting(rd, entry):
            print(f"{entry.id} is waiting for {need}")
    return 0


def _rule(args) -> int:
    manifest, rd = _load(args.run)
    done = scoring.rule(manifest, rd, args.session, args.item, args.verdict, args.reason, cls=args.cls)
    print(f"ruled {args.item} of {args.session}: {args.verdict}" + (f" ({args.cls})" if args.cls else ""))
    if done:
        print(f"{args.session} is scored")
    else:
        for need in scoring.waiting(rd, manifest.entry(args.session)):
            print(f"{args.session} is waiting for {need}")
    return 0


def _rescore(args) -> int:
    manifest, rd = _load(args.run)
    chosen = [bool(args.sample), bool(args.all), bool(args.session)]
    if sum(chosen) != 1:
        raise HarnessError("rescore needs exactly one of --sample, --all, --session ID")
    if args.sample:
        ids = [e.id for e in manifest.sessions if e.second]
    elif args.all:
        ids = [e.id for e in manifest.sessions if e.state == "scored"]
    else:
        ids = args.session
    rounds = {e.id: e.scoring_round for e in manifest.sessions}
    for session in scoring.rescore(manifest, rd, ids, args.reason):
        print(f"set aside round {rounds[session]} of {session}: now gated")
    return 0


def _status(args) -> int:
    manifest, rd = _load(args.run)
    print(f"run {manifest.run} ({manifest.arm}, checkout {manifest.checkout} at {manifest.commit[:10]})")
    counts = runner.status(manifest)
    for state in STATES:
        print(f"  {state}: {counts.get(state, 0)}")
    if FAILED in counts:
        print(f"  {FAILED}: {counts[FAILED]}")
    todo = [e for e in manifest.sessions if e.state not in ("scored", FAILED)]
    if todo:
        print("still to do:")
        for entry in todo:
            print(f"  {entry.id} ({entry.state})")
    reruns = [e for e in manifest.sessions if e.history]
    if reruns:
        print("kept attempts (attempts/<n>/ under each session):")
        for entry in reruns:
            kept = (f"{h['attempt']} {h['kind']}" + (f" ({h['cause']})" if h["cause"] else "")
                    for h in entry.history)
            print(f"  {entry.id}: " + ", ".join(kept))
    failures = [e for e in manifest.sessions if e.state == FAILED]
    if failures:
        print("failed sessions (unsuccessful; no later step acts on them):")
        for entry in failures:
            print(f"  {entry.id}: {entry.failure}")
    return 0


def _results(run: str) -> tuple[dict, Path]:
    manifest, rd = _load(run)
    return report.results_for(manifest, rd, task_root=tasks.TASKS_DIR), rd


def _agreement_word(results: dict) -> str:
    if results["agreement"]["passes"]:
        return "passes"
    return "does not pass, accepted" if report.agreement_accepted(results) else "DOES NOT PASS"


def _metrics(args) -> int:
    results, rd = _results(args.run)
    path = report.write_results(rd, results)
    rate = results["headline"]["rate"]
    print(f"wrote {path}: {results['scored']} scored, {results['failed']} failed, {results['unscored']} not yet "
          f"scored; headline {'n/a' if rate is None else f'{rate:.0%}'}; agreement "
          f"{_agreement_word(results)}")
    return 0


def _report(args) -> int:
    results, rd = _results(args.run)
    against = _results(args.against)[0] if args.against else None
    found = report.compare(results, against) if against is not None else None  # once, for both outputs
    text = report.report_text(results, against, found=found)
    adoption = report.adoption_record(results, against, found=found) if against is not None else None
    report.write_results(rd, results)  # the report and results.json always describe the same moment
    report.write_text(rd / "REPORT.md", text)
    print(f"wrote {rd / 'REPORT.md'}")
    if adoption is not None:
        verdict = "ships" if adoption["decision"]["ships"] else "does not ship"
        print(f"wrote {report.write_adoption(rd, adoption)}: {verdict}")
        for warning in adoption["warnings"]:
            print(warning, file=sys.stderr)
    return 0


def _worst(args) -> int:
    results, _ = _results(args.run)
    chosen = report.select_worst(results, args.n)
    for key in chosen:
        print(key)
    print("plan --tasks " + ",".join(key.partition("/")[2] for key in chosen), file=sys.stderr)
    return 0


def _accept_agreement(args) -> int:
    results, rd = _results(args.run)
    path = report.accept_agreement(results, rd, args.reason)
    print(f"wrote {path}: accepted the agreement short of 80% on {', '.join(results['agreement']['failing'])}")
    return 0


def _freeze(args) -> int:
    results, _ = _results(args.run)
    print(f"froze {report.freeze(results, args.name, report.BARS)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m evals", description="aicad's eval harness (test tooling).")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)

    plan = sub.add_parser("plan", help="write a run's manifest (or resume the one already planned)")
    plan.add_argument("--set", required=True, help=f"SET[,SET]: {', '.join(tasks.SETS)}")
    plan.add_argument("--arm", required=True, choices=model.ARMS)
    plan.add_argument("--attempts", required=True, type=int, help="sessions per task")
    plan.add_argument("--tasks", help="ID[,ID]: only these tasks")
    plan.add_argument("--checkout", help="the aicad checkout the sessions use (default: this repository)")
    plan.add_argument("--date", help="YYYY-MM-DD (default: today)")
    plan.add_argument("--agent-model", default="sonnet")
    plan.add_argument("--scorer-model", default="opus")
    plan.set_defaults(handler=_plan)

    prepare = sub.add_parser("prepare", help="make each planned session's directory and print its prompt")
    prepare.add_argument("--run", required=True)
    prepare.add_argument("--session")
    prepare.set_defaults(handler=_prepare)

    collect = sub.add_parser("collect", help="save a session's returned report and usage")
    collect.add_argument("--run", required=True)
    collect.add_argument("--session", required=True)
    collect.add_argument("--report", metavar="FILE", help="the agent's final message, saved to a file")
    collect.add_argument("--tokens", type=int)
    collect.add_argument("--tool-uses", type=int)
    collect.add_argument("--wall-ms", "--wall", dest="wall_ms", type=int)
    collect.add_argument("--failed", metavar="CAUSE",
                        help="the agent session itself failed (crashed, timed out, returned nothing): record "
                             "the cause; the session is terminal and counts as unsuccessful")
    collect.add_argument("--force", action="store_true", help="redo one session's collection")
    collect.set_defaults(handler=_collect)

    retry = sub.add_parser("retry", help="run a failed session again for an infrastructure cause, keeping the first "
                                         "attempt under attempts/<n>/")
    retry.add_argument("--run", required=True)
    retry.add_argument("--session", required=True)
    retry.add_argument("--cause", required=True, choices=sorted(runner.RETRY_CAUSES),
                       help="; ".join(f"{k}: {v}" for k, v in runner.RETRY_CAUSES.items())
                            + ". A crash or hang that aicad caused stays a failure.")
    retry.add_argument("--reason", required=True, help="what happened, in words (recorded)")
    retry.set_defaults(handler=_retry)

    gate = sub.add_parser("gate", help="re-run the gates on each collected session")
    gate.add_argument("--run", required=True)
    gate.add_argument("--session")
    gate.add_argument("--force", action="store_true", help="redo one session's gates (with --session)")
    gate.add_argument("--strict-aicad", metavar="DIR",
                      help="a strict-capable checkout: check quality (aicad test --strict) is measured with it, now "
                           "and at every later gating (it is stored in the manifest)")
    gate.add_argument("--strict-only", action="store_true",
                      help="measure check quality alone for sessions already gated, leaving their gates as they are")
    gate.set_defaults(handler=_gate)

    score_prep = sub.add_parser("score-prep", help="make the blind packets for the sessions to be scored")
    score_prep.add_argument("--run", required=True)
    score_prep.add_argument("--recheck", action="store_true",
                            help="packets for the unreproduced items of each primary verdict, for a third scorer")
    score_prep.set_defaults(handler=_score_prep)

    score_collect = sub.add_parser("score-collect", help="validate, re-run and save a scorer's verdict")
    score_collect.add_argument("--run", required=True)
    score_collect.add_argument("--packet", required=True, metavar="BLIND", help="the packet's blind id")
    score_collect.add_argument("--file", required=True, metavar="VERDICT.json", help="the scorer's final message")
    score_collect.set_defaults(handler=_score_collect)

    rule = sub.add_parser("rule", help="the controller's ruling on an item still unreproduced after its recheck")
    rule.add_argument("--run", required=True)
    rule.add_argument("--session", required=True)
    rule.add_argument("--item", required=True, help="e.g. must/knock-down")
    rule.add_argument("--verdict", required=True, help="yes or no")
    rule.add_argument("--class", dest="cls", help="for a no: language, guidance or author")
    rule.add_argument("--reason", required=True)
    rule.set_defaults(handler=_rule)

    rescore = sub.add_parser("rescore", help="set scored sessions' verdicts aside to score them again (a new round of "
                                             "the scorer brief)")
    rescore.add_argument("--run", required=True)
    rescore.add_argument("--sample", action="store_true", help="the sessions in the second scorer's sample")
    rescore.add_argument("--all", action="store_true", help="every scored session")
    rescore.add_argument("--session", action="append", metavar="ID", help="this session (repeatable)")
    rescore.add_argument("--reason", required=True, help="why the round is redone (recorded)")
    rescore.set_defaults(handler=_rescore)

    metrics = sub.add_parser("metrics", help="measure every scored session and write results.json")
    metrics.add_argument("--run", required=True)
    metrics.set_defaults(handler=_metrics)

    report_ = sub.add_parser("report", help="write REPORT.md (and adoption.json with --against)")
    report_.add_argument("--run", required=True)
    report_.add_argument("--against", metavar="BASELINE_RUN", help="the baseline run to compare this arm with")
    report_.set_defaults(handler=_report)

    worst = sub.add_parser("worst", help="the baseline's worst tasks, for the arms (needs scorer agreement)")
    worst.add_argument("--run", required=True)
    worst.add_argument("--n", type=int, default=6)
    worst.set_defaults(handler=_worst)

    accept = sub.add_parser("accept-agreement", help="record the user's acceptance of a failed agreement, with "
                            "their reason (it lets worst and freeze go on while the failing items stay the same)")
    accept.add_argument("--run", required=True)
    accept.add_argument("--reason", required=True)
    accept.set_defaults(handler=_accept_agreement)

    freeze = sub.add_parser("freeze", help="freeze the baseline's tasks and scores as a bar (evals/bars/NAME.json)")
    freeze.add_argument("--run", required=True)
    freeze.add_argument("--as", dest="name", required=True, metavar="NAME")
    freeze.set_defaults(handler=_freeze)

    status = sub.add_parser("status", help="the sessions in each state, and what is still to do")
    status.add_argument("--run", required=True)
    status.set_defaults(handler=_status)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except (HarnessError, tasks.TaskError, VerdictError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
