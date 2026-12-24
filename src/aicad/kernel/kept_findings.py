"""Each part's body findings (the making rules of its process: `aicad.kernel.lint.body_findings`) kept in the build
cache, so a build makes only those of the parts an edit changed, whatever process they are made by.

**The key** is what the part is, not the file it came from: its path (the messages name it), its identity as the check
cache knows it (`aicad.check_cache._Identities.node`: its classes, its state by value, its body's bytes), each cut its
assembly made in it with the parts that cut, and aicad's and the kits' code. So a part made again to the same body, by
an edit anywhere else in its file, keeps its findings.

**What they read of the profile and of the parts above** (the shop, the material, `[cnc] cutter`) is not listed by the
lints: it is what they were seen to read (`aicad.profile.recording_reads`). An entry under the part's key names it, and
the findings lie under a second key over the values it has now: any of them changed is a miss, and findings made under
one shop do not push out another's.

**The contract**: a body lint reads its part's body and state, the profile and what the part inherits, and nothing of
the parts beside or below it (a lint that does is a `TREE_LINTS`, run on each build). Findings are not kept when any
of the user's code ran or a project file was read while they were made, when the part names one above it other than by
its cuts, when its owner solves its body (a belt, a cable), or when a finding has no exact stored form.

A finding is stored with its flags by name (a face tag by its feature's place in the part, a cut by its name) and its
source line by what was made there (`aicad.source_lines`), so an `allow(on=)` and an edit that moves lines see a kept
finding as they see a new one."""
import json

from aicad import flexible, source_lines, verdicts
from aicad.cache import Unkeyable, _profile_dump
from aicad.check_cache import _WATCH, CheckStore, CheckUnkeyable, _canon, _classes, _Context, _digest, _feature, _state
from aicad.core.boolean import cuts_of
from aicad.core.graph import Feature
from aicad.core.part import Part, Port
from aicad.core.part_class import FlagSets
from aicad.core.part_fields import optional
from aicad.diagnostics import Diagnostic, Place
from aicad.errors import AicadError
from aicad.kernel.serialize import SerializeError, _tag, _tag_json, graph_paths
from aicad.profile import _reads, recording_reads
from aicad.refs.tags import Tag

FORMAT = 1


class KeptFindings:
    """One build's view of them, in the check cache's store (`aicad.check_cache.CheckStore`): its cache and its
    identities."""

    def __init__(self, store: CheckStore):
        self.store = store
        self.cache = store.cache

    def of(self, node, profile, make) -> list[Diagnostic]:
        """`node`'s findings: those kept, else `make()`'s, kept."""
        known = self._known(node)
        if known is None:
            return make()
        key, lines = known
        fields = self._fields(key)
        if fields is not None:
            found = self._replayed(node, profile, key, fields, lines)
            if found is not None:
                return found
        files: list = []
        token = verdicts._reads.set(files)
        try:
            with recording_reads() as reads:
                found, clean = _WATCH.watch(make)
        finally:
            verdicts._reads.reset(token)
            for outer, inner in ((_reads.get(), reads), (verdicts._reads.get(), files)):
                if outer is not None:  # what records round the lints still sees what they read
                    outer += inner if isinstance(outer, list) else ()
                    if isinstance(outer, set):
                        outer |= inner
        if clean and not files and self.store.same_kits():
            self._keep(node, profile, key, reads | (fields or set()), lines, found)
        return found

    def _known(self, node) -> tuple[str, list] | None:
        """`(key, the source lines it leaves out)`, or None for a part whose findings are not kept."""
        part = node.part
        if self.store.code is None or optional(type(part), "solved_by_owner") or flexible.of(part) is not None:
            return None
        own = self.store.ids.node(node)
        if isinstance(own, str) or own.reach > 0:
            return None
        ctx = _Context(part)
        try:
            cuts = [[_feature(cut, ctx), [_cutter(tool, ctx) for tool in cut.tools]] for cut in cuts_of(part)]
            key = _digest(["findings", FORMAT, self.store.code, part.path, own.form, cuts,
                           source_lines.pattern(ctx.lines)])
        except (CheckUnkeyable, RecursionError):
            return None
        return key, [own.lines, ctx.lines]

    def _fields(self, key: str) -> set | None:
        """The profile fields and inherited values the findings under `key` were seen to read, or None."""
        data = self.cache.get(key)
        try:
            return None if data is None else set(json.loads(data)["reads"])
        except (ValueError, KeyError, TypeError):
            self.cache.discard(key)
            return None

    @staticmethod
    def _under(node, profile, key: str, fields: set) -> str | None:
        """The key of the findings made with `fields` as they are for `node` now."""
        try:
            return _digest([key, _profile_dump(profile, sorted(fields), node.part)])
        except Unkeyable:
            return None

    def _replayed(self, node, profile, key: str, fields: set, lines: list) -> list[Diagnostic] | None:
        at = self._under(node, profile, key, fields)
        data = self.cache.get(at) if at is not None else None
        if data is None:
            return None
        laid = source_lines.laid(data, lines)
        try:
            _, node_of = _names(node.part)
            return [_back(row, node_of) for row in json.loads(laid)["findings"]]
        except Exception:  # builtin-ok: an entry that does not read is a miss
            self.cache.discard(at)
            return None

    def _keep(self, node, profile, key: str, fields: set, lines: list, found: list[Diagnostic]) -> None:
        at = self._under(node, profile, key, fields)
        try:
            path_of, _ = _names(node.part)
            data = json.dumps({"findings": [_row(d, path_of) for d in found]}, separators=(",", ":")).encode()
        except (verdicts._Unstorable, AicadError):
            return
        data = source_lines.lifted(data, lines)
        if at is not None and data is not None:
            self.cache.put(at, data)
            self.cache.put(key, json.dumps({"reads": sorted(fields)}).encode())


def _cutter(tool, ctx: _Context) -> object:
    """What cuts a part, by content: a cut names it, and a lint reads it off the cut (a clip's mount)."""
    if not isinstance(tool, Part):
        return _canon(tool, ctx)
    own = _Context(tool)
    form = [_canon(tool, ctx), _classes(type(tool), own), _state(tool, own)]
    ctx.lines += own.lines
    return form


def _names(part: Part) -> tuple:
    """`(name of, named)`: the features of `part`'s tree by their paths in it, and its assembly's cuts in it as
    `@<name>`."""
    path_of, node_of = graph_paths(part)
    cuts = {f"@{c.name}": c for c in cuts_of(part)}
    names = {id(c): name for name, c in cuts.items()}
    return (lambda node: names.get(id(node)) or path_of(node)), \
        (lambda name: cuts.get(name) or node_of(name))


def _flag(flag, path_of) -> list:
    if isinstance(flag, Tag):
        return ["tag", _tag_json(flag, path_of)]
    if isinstance(flag, FlagSets):
        return ["sets", *([_flag(f, path_of) for f in group] for group in (flag.own, flag.cuts))]
    if isinstance(flag, Place):
        return ["place", [_flag(f, path_of) for f in flag.flags]]
    if isinstance(flag, Port):
        if flag.owner.ports.get(flag.name) is not flag:
            raise verdicts._Unstorable(str(flag))
        return ["port", path_of(flag.owner), flag.name]
    if isinstance(flag, (Part, Feature)):
        return ["node", path_of(flag)]
    raise verdicts._Unstorable(type(flag).__name__)


def _flagged(row: list, node_of) -> object:
    kind, *held = row
    if kind == "tag":
        return _tag(held[0], node_of)
    if kind == "sets":
        return FlagSets(*(frozenset(_flagged(f, node_of) for f in group) for group in held))
    if kind == "place":
        return Place(frozenset(_flagged(f, node_of) for f in held[0]))
    if kind == "port":
        return node_of(held[0]).ports[held[1]]
    if kind == "node":
        return node_of(held[0])
    raise SerializeError(f"not a flag: {row!r}")


def _row(d: Diagnostic, path_of) -> dict:
    return {**{f: verdicts._value(getattr(d, f)) for f in verdicts._DIAGNOSTIC},
            "flags": [_flag(f, path_of) for f in d.flags]}


def _back(row: dict, node_of) -> Diagnostic:
    return Diagnostic(**{f: verdicts._back(row[f]) for f in verdicts._DIAGNOSTIC},
                      flags=frozenset(_flagged(f, node_of) for f in row["flags"]))
