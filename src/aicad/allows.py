"""What a part's `allow()`s cover (split out of `aicad._build`): each diagnostic suppressed by an allow of its own part
or an ancestor (`apply_allows`), a scoped allow (`allow(code, on=, with_=)`) by its targets (`covered`), and the
`unused-allow` of each allow that suppressed nothing."""
from dataclasses import replace

from aicad import verdicts
from aicad.core.graph import Ref
from aicad.core.part import Part, Port
from aicad.core.part_class import FlagSets, same_target, targets_text
from aicad.core.part_joints import allow_covers
from aicad.diagnostics import ERROR, INFO, Diagnostic, Place, allowable, allowable_errors, analysis_codes, pack_codes


def allowing(part: Part, out: dict[str, Part]) -> dict[str, Part]:
    """`part path -> part` for every part in the tree that made an `allow()`, in tree order."""
    if part.allows or part.scoped_allows:
        out[part.path] = part
    for child in part.children.values():
        allowing(child, out)
    return out


def scoped_allows(root: Part, parts: dict[str, Part] | None = None) -> list[tuple[str, object]]:
    """`(part path, scoped allow)` of every `allow(code, on=x)` in the tree, in tree order (the verdict cache keeps
    which covered a stored diagnostic as indices into it: `aicad.verdicts.Covered`)."""
    parts = allowing(root, {}) if parts is None else parts
    return [(path, a) for path, part in parts.items() for a in part.scoped_allows]


def covered(allow, flags: frozenset, code: str) -> bool:
    """Whether the scoped allow `allow` (`ScopedAllow`) covers a diagnostic of `code` flagging `flags`.

    A `Place` flag (where the finding happens: where a hole breaks out) is left aside without `with_` and read as its
    own flags with it.

    Without `with_`: every flag lies in some target of `allow.on` (`allow_covers`; a `FlagSets` flag when either of
    its sets lies wholly in them), or one target covers it by its special case (`_covered_by`).

    With `with_`, the pair rule only (`_pair_covered`): every flag lies in `on` or `with_`, one in `on` and another,
    a different flag, in `with_`."""
    if allow.with_:
        return _pair_covered(allow.on, allow.with_, _placed(flags))
    what = frozenset(f for f in flags if not isinstance(f, Place))  # a place is where, not what (`Place`)
    if what and all(_within(allow.on, flag) for flag in what):
        return True
    return bool(what) and any(_covered_by(on, what, code) for on in allow.on)


def _placed(flags: frozenset) -> frozenset:
    """`flags` with each `Place` read as its own flags (the pair rule counts where a finding happens)."""
    out = set()
    for flag in flags:
        out |= flag.flags if isinstance(flag, Place) else {flag}
    return frozenset(out)


def _within(targets: tuple, flag: object) -> bool:
    """Whether `flag` lies in some target of `targets` (`allow_covers`); a `FlagSets` when every flag of either of
    its sets does (each in any of them)."""
    if isinstance(flag, FlagSets):
        return any(group and all(_within(targets, f) for f in group) for group in (flag.own, flag.cuts))
    return any(allow_covers(t, flag) for t in targets)


def _pair_covered(on: tuple, with_: tuple, flags: frozenset) -> bool:
    """The pair rule of `allow(on=, with_=)`: every flag lies in `on` or `with_`, and two distinct flags meet the
    two sides, one in `on` and another in `with_` (a flag inside both counts for one side only: an allow whose
    `with_` repeats `on`'s targets is not `on=` alone, it still needs a second flag). A `FlagSets` flag is read
    through either of its sets, each of its flags in `on` or `with_`, the set chosen per flag: the rule holds for
    some such choice. So each flag offers readings (a plain flag one, a FlagSets one per set that lies wholly in
    `on` or `with_`), and the finding is covered when every flag has one, and some flag `x` of one reading lies in
    `on` and a different flag `y` of one (the same reading, or another flag's) lies in `with_`."""
    both = on + with_

    def readings(flag) -> list[tuple]:
        groups = [tuple(g) for g in (flag.own, flag.cuts) if g] if isinstance(flag, FlagSets) else [(flag,)]
        return [g for g in groups if all(_within(both, f) for f in g)]

    each = [readings(flag) for flag in flags]
    if not each or not all(each):
        return False
    sides = [(i, g, x) for i, options in enumerate(each) for g, group in enumerate(options) for x in group]
    in_on = [(i, g, x) for i, g, x in sides if _within(on, x)]
    in_with = [(i, g, y) for i, g, y in sides if _within(with_, y)]
    return any(x is not y and x != y and (i != j or g == h) for i, g, x in in_on for j, h, y in in_with)


def _covered_by(on: object, flags: frozenset, code: str) -> bool:
    """The special cases of one target `on` of an `allow(code, on=)` (without `with_`) for a diagnostic flagging
    `flags`: `on` is the port a port
    lint is about (its other flags, the features covering the port, are
    what it measured, not what it is about); or, for `port-obstructed`,
    `on` is the face ref the port is declared on (the port's own face); or,
    for `load-unstated` (flagging both ends of a joint) and `parts-overlap`, `thread-engagement` and `rests-on-edge`
    (flagging both parts), `on` is a direct child holding either; or, for
    `internal-void` (flagging its cut),
    `on` is the part the cut cuts; or, for a lint whose info says `either`
    (`aicad.lints.LintInfo.either`: the mould kit's `mould-inside-corner`,
    flagging the features whose faces meet in the corner), `on` is any of
    them."""
    ports = [f for f in flags if isinstance(f, Port)]
    if isinstance(on, Port):
        return any(allow_covers(on, f) for f in ports)
    if code == "internal-void" and isinstance(on, Part):
        # its flag is the cut: an allow on the part it cuts covers it too (round 2 of the final review, as B4)
        return any(getattr(f, "target", None) is on for f in flags)
    if code == "load-unstated" and isinstance(on, Part):
        # its flags are both ends of the joint, on two parts: a direct child holding either end covers it, as
        # its message and help recommend
        return any(allow_covers(on, f) for f in ports)
    from aicad.lints import lints

    info = lints().get(code)
    if info is not None and info.either:
        # its flags meet (a corner between two features: a wear bar's root in its groove): the one allowed is left
        return any(allow_covers(on, f) for f in flags)
    if code in ("parts-overlap", "thread-engagement", "rests-on-edge") and isinstance(on, Part):
        # its flags are the two parts: a child holding either covers it, as load-unstated's ends
        return any(allow_covers(on, f) for f in flags)
    if code == "port-obstructed" and isinstance(on, Ref):
        return any(isinstance(f.ref, Ref) and (same_target(on, f.ref) or on.tag.matches(f.ref.tag)) for f in ports)
    return False


def apply_allows(root: Part, diagnostics: list[Diagnostic], *, report_unused: bool = True,
                 pack: bool = False) -> list[Diagnostic]:
    """Suppress each diagnostic allowed by its own part or an ancestor, by
    path component (`rack.tray` covers `rack.tray.tip`, not `rack.tray2`);
    the innermost allow wins. A scoped allow (`allow(code, on=x)`, M2d)
    comes first: it suppresses a diagnostic of its code whose every flag
    (`Diagnostic.flags`) is `x` or inside it (`allow_covers`), or one it
    covers by its targets and `with_` (`covered`).

    With `report_unused` (the lints ran), each allow that suppressed nothing,
    including one shadowed by an inner allow of the same code, adds an info
    `unused-allow` at its part and its `allow()` line; each scoped allow on
    its own. F1: an allow for one of `pack_codes()` (raised only by the fab
    pack) is reported unused only with `pack` (the fab export, over the pack's diagnostics), never by a build; P3: one
    for `analysis_codes()` (an analysis kit's, raised only by `aicad analyse` or `--only <kind>`) never."""
    parts = allowing(root, {})
    if not parts:
        return diagnostics
    allowances = {path: part.allows for path, part in parts.items()}
    scoped = scoped_allows(root, parts)
    used: set[tuple[str, str]] = set()
    used_scoped: set[int] = set()
    allowed, by_analyses, errs = allowable(), analysis_codes(), allowable_errors()

    def reason_for(d: Diagnostic) -> str | None:
        if d.code not in allowed or (d.level == ERROR and d.code not in errs):  # R2: a CNC lint's error
            return None
        if isinstance(d.flags, verdicts.Covered) or d.flags:  # a cached one flagged something, if none covered it
            for i, (_, a) in enumerate(scoped):
                # cached verdicts (`aicad.verdicts`) carry which scoped allows covered their flags
                if a.code == d.code and (i in d.flags if isinstance(d.flags, verdicts.Covered)
                                         else covered(a, d.flags, d.code)):
                    used_scoped.add(id(a))
                    return a.reason
        else:
            # a diagnostic that flags nothing narrower than its part (a blank over the stock sheet): a scoped allow on
            # that part, or on a part above it, from an assembly above (a kit's part, whose build() is not the
            # allower's), covers it
            for _, a in scoped:
                if a.code != d.code or a.with_:  # a pair names two sides: a finding with no flags has neither
                    continue
                if any(isinstance(on, Part) and (d.path == on.path or d.path.startswith(on.path + "."))
                       for on in a.on):
                    used_scoped.add(id(a))
                    return a.reason
        path = d.path
        while True:
            reason = allowances.get(path, {}).get(d.code)
            if reason is not None:
                used.add((path, d.code))
                return reason
            if "." not in path:
                return None
            path = path.rpartition(".")[0]

    out = []
    for d in diagnostics:
        reason = reason_for(d)
        out.append(d if reason is None else replace(d, suppressed_reason=reason))
    if report_unused:
        out += [
            Diagnostic(
                INFO, "unused-allow", path,
                f"{path}: allow('{code}') suppressed nothing: no {code} diagnostic on {path} or its descendants; "
                "remove it",
                source=part.__dict__.get("_allow_sources", {}).get(code),
            )
            for path, part in parts.items() for code in allowances[path] if (path, code) not in used
            and (pack or code not in pack_codes()) and code not in by_analyses
        ]
        out += [
            Diagnostic(
                INFO, "unused-allow", path,
                f"{path}: allow('{a.code}', on={a.text}) suppressed nothing: no {a.code} diagnostic "
                + (f"flagged both {targets_text(a.on)} and {targets_text(a.with_)} and "
                   "nothing else" if a.with_ else f"flagged only {a.text}") + "; remove it",
                source=a.source,
            )
            for path, a in scoped if id(a) not in used_scoped and (pack or a.code not in pack_codes())
            and a.code not in by_analyses
        ]
    return out
