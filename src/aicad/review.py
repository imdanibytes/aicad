"""`aicad review` (1e Task 8): every Check item of every skill a build lists,
judged from its machine form (`aicad.skills.ReviewForm`, a `[review.<id>]`
table in the skill's `aicad.toml`) as one of:

- **holds** (`HOLDS`), with the evidence: a lint that is absent, a check
  that passes, a measure within its bounds;
- **fails** (`FAILS`), with the evidence against: the diagnostic, the failed
  check, the measure out of bounds, a web under `min_wall`;
- **needs-judgement** (`JUDGE`), with the evidence found and what to look
  at (the form's `look`; `NO_FORM` for an item without a form).

A form holds only when every condition holds and it `decides`; most items
need more than a lint's absence, so a form that does not decide leaves its
item to judgement, with the evidence. A condition that cannot be shown (no
check of that name, a measure that errs, webs not measured) needs judgement
too. A build with an unallowed error judges every item needs-judgement,
except an `absent` code that is present, which still fails.

From the baseline (1e Decision 35), two conditions measure what the lints
miss: `webs`, the thinnest material between two faces of each made part
(`aicad.kernel.lint.webs`, computed by the action only when a form asks:
`webs_request`), and `unloaded`, every placed part none of whose ports
states a load.

Pure Python: the action (`aicad.actions`) builds, measures and finds the
webs; this module only judges. It never imports OCP or the kernel (the
meta-test checks)."""
from dataclasses import dataclass

from aicad.skills import ReviewForm, Skill, parse_bound

HOLDS = "holds"
FAILS = "fails"
JUDGE = "needs-judgement"
STATUSES = (HOLDS, FAILS, JUDGE)
NO_FORM = ("no machine form: answer it from the model: read the item, render the views it needs (aicad render FILE "
           "--views iso,front, and a --section through what it names), and measure the sizes it names "
           "(aicad measure)")
BUILD_ERRORS = "the build has errors: review it once it builds"
WEB_LOAD = "a screw, insert or clamp load through it needs"
UNLOADED = "no port states a load (it carries or is carried?)"
WEBS_SHOWN = 10  # webs listed under one item, thinnest first; the rest are counted
_EPS = 1e-6  # mm: a web this close to its bound is at it, not under it


@dataclass(frozen=True)
class ItemReview:
    """One Check item, judged: `id` its full id (`skill/item`), `status`
    one of `STATUSES`, `evidence` what was found (for or against), `look`
    what to look at when it needs judgement."""

    id: str
    skill: str
    item: str
    text: str
    status: str
    evidence: tuple[str, ...] = ()
    look: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {"id": self.id, "skill": self.skill, "item": self.item, "text": self.text, "status": self.status,
                "evidence": list(self.evidence), "look": list(self.look)}


def _root(tree: dict | None) -> str | None:
    return tree.get("path") if isinstance(tree, dict) else None


def measure_requests(listed: list[Skill], tree: dict | None) -> list[str]:
    """The expressions the listed skills' forms measure, `{root}` replaced
    by the root part's path, each once, in order; none without a tree."""
    root = _root(tree)
    if root is None:
        return []
    exprs = [f.measure.replace("{root}", root) for s in listed for f in s.review if f.measure is not None]
    return list(dict.fromkeys(exprs))


def _malformed(text: str) -> str:
    """The evidence for a bound a leniently loaded skill gives that is not a
    number and a unit (`at_least = "2"`): its condition needs judgement."""
    return f"bound not a number and a unit: {text}"


def webs_request(listed: list[Skill]) -> float | None:
    """How far, in mm, the webs are searched when a listed form has `webs`:
    twice its largest bound, so a web over the bound is still found as the
    thinnest; None when no form asks (a malformed bound asks nothing)."""
    bounds = [parse_bound(f.webs) for s in listed for f in s.review if f.webs is not None]
    numbers = [b[0] for b in bounds if b is not None]
    return 2 * max(numbers) if numbers else None


def _named(name: str, prefix: str) -> bool:
    """A check named `name` matches `prefix`: equal, or followed by a space
    or a `(` (`min_wall on lip`, `no_interference(lid, case)`)."""
    return name == prefix or name.startswith(prefix + " ") or name.startswith(prefix + "(")


def _num(value: float) -> str:
    return f"{round(value, 3) + 0.0:g}"


def _bounded(value: dict, bounds: list[tuple[str, tuple[float, str]]]) -> tuple[bool | None, str]:
    """`(ok, text)` of a measure reply against its parsed bounds (`("at
    least", (2.0, "mm"))`); `ok` None when it cannot be judged (an error, no
    single quantity, another unit)."""
    if "error" in value:
        return None, value["error"]["message"]
    quantity = value.get("value")
    if not (isinstance(quantity, dict) and isinstance(quantity.get("value"), (int, float))
            and isinstance(quantity.get("unit"), str)):
        return None, "not measured as one quantity" if value else "not measured: the build has no geometry"
    number, unit = float(quantity["value"]), quantity["unit"]
    if any(b_unit != unit for _, (_, b_unit) in bounds):
        return None, "unit differs from the bound's"
    ok = all(number >= b if word == "at least" else number <= b for word, (b, _) in bounds)
    said = ", ".join(f"{word} {_num(b)}{u}" for word, (b, u) in bounds)
    return ok, f"{_num(number)}{unit}" + (f" ({said})" if said else "")


def _where(web: dict) -> str:
    numbers = web.get("numbers") or (None, None)
    a, b = (name if n is None else f"{name} (#{n})" for name, n in zip(web["faces"], numbers))
    return f"between {a} and {b} at ({', '.join(_num(round(c, 2)) for c in web['at'])})"


def _per_pair(found: list[dict]) -> list[dict]:
    """One web per face pair (its part and its two faces' names, either
    way round), at its thinnest, thinnest first."""
    out = {}
    for web in sorted(found, key=lambda w: w["thickness"]):
        out.setdefault((web["part"], *sorted(web["faces"])), web)
    return list(out.values())


def _webs(form: ReviewForm, webs: dict | None, evidence: list, failed: list, missing: list) -> None:
    """The `webs` condition: each web under `min_wall` fails, then each
    under the bound needs judgement, listed after them (the first fixed, the
    next is still shown), at most `WEBS_SHOWN`, thinnest first."""
    bound = parse_bound(form.webs)
    if bound is None:
        missing.append(_malformed(form.webs))
        return
    if webs is None:
        missing.append("webs not measured: the build has no geometry")
        return
    if "error" in webs:
        missing.append(f"webs could not be measured: {webs['error']}")
        return
    found = _per_pair(webs["found"])
    under = [w for w in found if w["thickness"] < bound[0] - _EPS]
    if not under:
        evidence.append(f"thinnest web {_num(found[0]['thickness'])}mm ({_where(found[0])})" if found
                        else f"no web under {_num(webs['limit'])}mm")
        return
    thin = any(w["thickness"] < webs["min_wall"] - _EPS for w in under)
    lines = [f"web {_num(w['thickness'])}mm {_where(w)}: under min_wall {_num(webs['min_wall'])}mm"
             if w["thickness"] < webs["min_wall"] - _EPS
             else f"web {_num(w['thickness'])}mm {_where(w)}: under {form.webs}: {WEB_LOAD} {form.webs}"
             for w in under[:WEBS_SHOWN]]
    rest = len(under) - WEBS_SHOWN
    if rest > 0:
        lines.append(f"and {rest} more {'web' if rest == 1 else 'webs'} under {form.webs}")
    (failed if thin else missing).extend(lines)


def _nodes(node):
    if not isinstance(node, dict):
        return
    yield node
    for child in node.get("children") or ():
        yield from _nodes(child)


def unloaded(tree: dict | None) -> list[str]:
    """The placed parts (kind `part`, not the root, not a `Tool`) none of
    whose ports states a load, in tree order."""
    if not isinstance(tree, dict):
        return []
    return [n["path"] for n in _nodes(tree) if n is not tree and n.get("kind") == "part"
            and not any(p.get("load") is not None for p in n.get("ports") or ())]


def _judge(form: ReviewForm, result: dict, measured: dict[str, dict], root: str | None,
           webs: dict | None) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    """`(status, evidence, look)` of one item from its machine form."""
    unallowed = [d for d in result["diagnostics"] if d.get("suppressed_reason") is None]
    evidence, failed, missing = [], [], []
    for code in form.absent:
        hits = [d for d in unallowed if d["code"] == code]
        failed += [f"{d['code']} on {d['path']}: {d['message']}" for d in hits]
        if not hits:
            evidence.append(f"no {code}")
    for prefix in form.checks:
        found = [c for c in result["checks"] if _named(c["name"], prefix)]
        if not found:
            missing.append(f"no check named {prefix}: add one, or give other evidence")
        for c in found:
            if c["status"] == "pass":
                evidence.append(f"check {c['name']} ({c['path']}) passes")
            else:
                failed.append(f"check {c['name']} ({c['path']}) fails: {c['message']}")
    if form.clean:
        bad = [d for d in unallowed if d["level"] in ("error", "warning")]
        bad_checks = [c for c in result["checks"] if c["status"] != "pass"]
        failed += [f"{d['level']} {d['code']} on {d['path']}" for d in bad]
        failed += [f"check {c['name']} ({c['path']}) fails" for c in bad_checks]
        if not bad and not bad_checks:
            n = len(result["checks"])
            evidence.append(f"the build is ok; {n} of {n} checks pass; no unallowed warning")
    if form.measure is not None:
        expr = form.measure.replace("{root}", root or "")
        bounds = [(word, text, parse_bound(text)) for word, text in (("at least", form.at_least),
                                                                     ("at most", form.at_most)) if text]
        malformed = [text for _, text, bound in bounds if bound is None]
        if malformed:
            missing.append(_malformed(malformed[0]))
        else:
            ok, text = _bounded(measured.get(expr, {}), [(word, bound) for word, _, bound in bounds])
            (evidence if ok else missing if ok is None else failed).append(f"{expr} = {text}")
    if form.webs is not None:
        _webs(form, webs, evidence, failed, missing)
    if form.unloaded:
        listed = unloaded(result.get("tree"))
        missing += [f"{path}: {UNLOADED}" for path in listed]
        if not listed:
            evidence.append("every placed part states a load on a port")
    look = (form.look,) if form.look else ()
    if failed:
        return FAILS, tuple(failed), look
    if missing or not form.decides:
        return JUDGE, tuple(evidence + missing), look
    return HOLDS, tuple(evidence), ()


def build_errors(result: dict) -> bool:
    """Whether the build (`BuildResult.to_dict()`) has an unallowed error:
    its items are not judged, and its webs are not measured."""
    return any(d["level"] == "error" and d.get("suppressed_reason") is None for d in result["diagnostics"])


def _broken(form: ReviewForm | None, result: dict) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    """An item of a build with an unallowed error: needs judgement, unless
    an `absent` code of its form is present."""
    if form is None:
        look = (NO_FORM,)
    else:
        look = (form.look,) if form.look else ()
    failed = [f"{d['code']} on {d['path']}: {d['message']}" for d in result["diagnostics"]
              if form is not None and d["code"] in form.absent and d.get("suppressed_reason") is None]
    return (FAILS, tuple(failed), look) if failed else (JUDGE, (BUILD_ERRORS,), look)


def review(result: dict, listed: list[Skill], measured: dict[str, dict],
           webs: dict | None = None) -> list[ItemReview]:
    """Every Check item of the `listed` skills, in their order, each judged
    from its form. `result` is `BuildResult.to_dict()`; `measured` maps each
    of `measure_requests` to its measure reply; `webs` (when a form asks)
    is `{"limit", "min_wall", "found": [{"part", "thickness", "faces": [a,
    b], "at", "numbers"?: [n_a, n_b]}]}` (lengths in mm; a face's number,
    as `aicad query` numbers its part's faces, where its name is shared by
    other faces, else None), `{"error": message}` when measuring them
    raised, or None when nothing was measured."""
    errors = build_errors(result)
    root = _root(result.get("tree"))
    out = []
    for s in listed:
        forms = {f.item: f for f in s.review}
        for c in s.checks:
            form = forms.get(c.id)
            if errors:
                status, evidence, look = _broken(form, result)
            elif form is None:
                status, evidence, look = JUDGE, (), (NO_FORM,)
            else:
                status, evidence, look = _judge(form, result, measured, root, webs)
            out.append(ItemReview(c.full_id, s.name, c.id, c.text, status, evidence, look))
    return out


def counts(items) -> dict[str, int]:
    """`{"holds", "fails", "needs-judgement"}`: how many items have each status."""
    return {status: sum(i.status == status for i in items) for status in STATUSES}
