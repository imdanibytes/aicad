"""A part's marks (`Part`'s, split out of `aicad.core.part`): what its checks may allow (`allow`), what follows what
(`follows`), and the manufacturing marks: machined and cored faces, declared fits, mould slides and lifters, and its
actions.

Pure Python: never imports OCP or `aicad.kernel`."""
import difflib
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from aicad.core.graph import Feature, FeatureInstance, ModelError, Ref
from aicad.core.iso286 import Tolerance, ToleranceError, fit_name, grades_text, is_shaft, parse_fit
from aicad.core.units import deg, positive, require, value_text
from aicad.diagnostics import ADVISORY, allowable, can_allow, scopable, stopping
from aicad.errors import caller_source

if TYPE_CHECKING:
    from aicad.cards import Role, Spec
    from aicad.core.part_class import Follows, ScopedAllow


@dataclass(frozen=True)
class DeclaredFit:
    """One `Part.fit()`: its `target` (the feature, instance or face ref that makes the diameter), its `cls` (an ISO
    286 class text or a `Tolerance` with a side), the kinds its mates ask for (`needs`, None: by rule), the declaring
    `source`, and its `grades` (None: made to the band; a count: made by selection, sorted into that many grades)."""

    target: object
    cls: object
    needs: tuple | None
    source: object
    grades: int | None = None

    @property
    def shaft(self) -> bool:
        return is_shaft(self.cls)


class PartMarks:
    def sims(self):
        """What happens to the design (`aicad.core.situation`): override to yield `Sim`s, each a named situation of the
        outside world every limit is read in. The default has none: it is checked at rest."""
        return ()

    def allow(self, code: str, reason: str | None = None, *, on: object = None, with_: object = None) -> None:
        """Inside `build()`: accept diagnostic `code` on this part and its
        descendants, e.g. `self.allow("potential-overhang", reason="printed
        on its side")`. Matching diagnostics keep their level but carry the
        reason and do not fail the build. A reason is required. Only the
        lints (`aicad.diagnostics.allowable()`) can be allowed: errors that stop the build cannot,
        but a CNC lint's error can (R2: `allowable_errors()`; it fails the build
        until allowed).
        An allow that suppresses nothing in a build is reported there as an
        info `unused-allow` at this line.

        `on` (M2d) narrows it to one thing of this part: a feature, a
        feature-pattern instance (`self.fins[1]`), a face ref
        (`self.lip.side`), a port (what `self.port(...)` returned), a
        direct child part (a `Tool`, for `opening-too-small`; or any child,
        for whatever its features and ports are flagged with and the faces
        cut into it), or a `Cut` of this assembly (`self.usb`,
        `self.usb.cut_by("plug")`: the faces that cut made in its target,
        L1). It then suppresses a `code` diagnostic only when everything the
        diagnostic flagged (`Diagnostic.flags`: the features behind a body
        lint's faces, a port lint's port) is `on` or inside it (a pattern's
        instances, a face ref's faces, a port's forwarders). A wall between
        a face of the part's own and a face a cut made is flagged by both:
        an allow on the feature or on the cut covers it. Several scoped
        allows of one code coexist, each reported on its own when unused.
        Anything not of this part is `bad-allow`.

        `on` takes a list (or tuple) of targets too, `on=[self.lugs[0],
        self.lugs[3]]`: it covers a diagnostic whose every flag lies in one
        of them. `with_` (one target or a list, needing `on`) names the other
        side of a two-sided finding: the other feature at a corner, the
        feature a hole breaks into, the other part of an overlap. With it,
        the allow covers a diagnostic whose every flag lies in `on` or
        `with_` and that flags something in `on` and something else in
        `with_` (two distinct flags: one inside both meets one side only):
        `allow("cast-inside-corner", on=self.bosses, with_=self.jacket)`,
        `allow("parts-overlap", on=self.plug, with_=self.host)` (not the
        plug's overlap with a third part); the special cases above (a port,
        an `either` lint, either part of an overlap) are for `on` alone. An
        identical allow (the same code and the same targets, in any order)
        replaces the earlier one."""
        source = caller_source()
        if _part._recording.get() is not self:
            raise ModelError(
                "allow() can only be called inside build(), on the part being built (self.allow(...)); "
                "an allow covers that part and its descendants",
                path=self.path, code="bad-allow", source=source,
            )
        if not isinstance(code, str) or not can_allow(code):
            if isinstance(code, str) and code in stopping():
                why = f"'{code}': it is an error that stops the build; fix the model instead"
            elif code == "unused-allow":
                why = f"'{code}': it reports on allow() itself; remove the allow it names instead"
            elif isinstance(code, str) and code in ADVISORY:
                why = f"'{code}': it is advice that never fails the build; act on it instead"
            else:
                why = f"{code!r}: not a diagnostic code that can be allowed"
            raise ModelError(
                f"cannot allow {why} (allowable: {', '.join(allowable())})",
                path=self.path, code="cannot-allow", source=source,
            )
        if not isinstance(reason, str) or not reason.strip():
            raise ModelError(
                f"allow('{code}') needs a reason, e.g. self.allow('{code}', reason=\"printed on its side\")",
                path=self.path, code="allow-needs-reason", source=source,
            )
        if with_ is not None and on is None:
            raise ModelError(
                f"allow('{code}', with_=...) names the other side of a finding: give its first side too, "
                f"self.allow('{code}', on=..., with_=..., reason=...)",
                path=self.path, code="bad-allow", source=source,
            )
        if on is not None:
            scoped = scopable()
            if code not in scoped:
                raise ModelError(
                    f"allow('{code}', on=...): a {code} diagnostic flags nothing narrower than its part, so it is "
                    f"allowed on the whole part: self.allow('{code}', reason=...) without on= (on= takes "
                    f"{', '.join(scoped)})",
                    path=self.path, code="bad-allow", source=source,
                )
            targets = self._allow_targets(code, "on", on, source)
            others = () if with_ is None else self._allow_targets(code, "with_", with_, source)
            # an identical allow (the same code on the same things, in any order, even through fresh refs) replaces
            # the earlier
            self._scoped_allows[:] = [a for a in self._scoped_allows if not a.same(code, targets, others)]
            self._scoped_allows.append(part_class.ScopedAllow(code, reason.strip(), targets, others, source))
            return
        self._allows[code] = reason.strip()
        self._allow_sources[code] = source

    def machined(self, *on: object, by: str | None = None, step: str | None = None, allowance: object = None,
                 varies: object = None) -> None:
        """Inside `build()`: the faces a later step takes to size after the part's own process has made it (a casting's
        deck, a forging's journals) or, in an assembly, once its parts are joined (`self.machined(self.foot.plate.bottom)` on
        a weldment: the mark is the assembly's, and the foot alone is still cut to size without it), each a feature, a feature-pattern instance or a face ref of this part
        (`self.machined(self.ways.top, self.jaw.right)`), as `allow(on=)` names them. `by` is the process that does it
        (`"turn"`, the shop's machine by default): its lints read those faces, and the first process's leave them out.
        `step` names the step (`"machined"`, or `by`, by default); steps are done in the order `build()` first names
        them (`aicad.steps`), and a face may be in several. `allowance` is what the step takes off, give or take
        `varies`; a casting's is `[cast] allowance` by default. A casting's `Holes` are drilled in the shop's step
        without being named; a moulded part's are cored by pins (`mould-core-pin`) unless named here. Anything not of
        this part or one below it is `bad-allow`."""
        source = caller_source()
        targets = self._own_targets("machined", "self.base.bottom", on, source, below=True)
        self._later_process(by, step, source)
        name = step.strip() if step is not None else by or "machined"
        if any(m.step == name and m.by != by for m in self._machined):
            raise ModelError(f"machined(): the step {value_text(name)} is already done by another process: give this one a step= "
                             f"of its own", path=self.path, code="bad-allow", source=source)
        off, spread = (None if v is None else positive(v, f"machined() {word}", source)
                       for v, word in ((allowance, "allowance"), (varies, "varies")))
        if spread is not None and (off is None or spread >= off):
            raise ModelError("machined() varies= is less than its allowance=, or the cutter runs out of metal on the low "
                             "side", path=self.path, code="bad-allow", source=source)
        self._machined += [part_class.Mark(t, by, name, off, spread, source) for t in targets]

    def _later_process(self, by: object, step: object, source: str | None) -> None:
        """Refuse a `machined()` whose `by` is no process that machines a part after its first, or whose `step` is no
        name."""
        from aicad.process import later_kinds, processes

        found = processes().get(by) if isinstance(by, str) else None
        if by is not None and not (found is not None and found.later):
            raise ModelError(f"machined() by= is a process that works on a part already made ({later_kinds()}), got "
                             f"{value_text(by)}", path=self.path, code="bad-allow", source=source)
        if step is not None and (not isinstance(step, str) or not step.strip()):
            raise ModelError(f"machined() step= names the step, like \"ground\", got {value_text(step)}",
                             path=self.path, code="bad-allow", source=source)

    def fit(self, on: object, cls, *, needs=None, grades: int | None = None) -> None:
        """Inside `build()`: the tolerance of a round diameter of this part, on the feature, instance or face ref
        that makes it: an ISO 286 class (`self.fit(self.seat_a, "k6")` on a turned step, `self.fit(self.bore, "H7")`
        on a bore; any class ISO 286 has, IT01 to IT18) or explicit deviations (`self.fit(self.main_1,
        Tolerance.shaft(0*mm, -0.007*mm))`). Metadata only: the model stays at its nominal size. `mech.fits_ok(self)`
        in an assembly's checks() reads each declared fit against what sits on it there (a bearing's ring by ISO 492,
        a bore's class) and names the fit's kind; the drawing's diameter reads `⌀15 k6 (+0.012/+0.001)`. A lower-case
        class (a `Tolerance.shaft`) is a shaft's, an upper-case one (a `Tolerance.hole`) a hole's. `needs`
        (`"clearance"`, `"transition"`, `"interference"` or a tuple of them) is the kind this diameter's mates ask for
        when no rule of `fits_ok` knows it (a bearing's inner ring: transition or interference; a hub on a keyed
        seat: transition; anything else: clearance), a pressed-on hub's `needs="interference"`. `grades` (2 to 9)
        declares it made by selection: measured and sorted into that many equal grades of the band, each paired with
        its mate's grade (`fits_ok`; `mech.PlainBearing` picks the shells' wall grade); the drawing adds `3 GRADES`
        and the BOM lists them. Anything not of this part is `bad-allow`."""

        source = caller_source()
        self._own_targets("fit", 'self.seat_a, "k6"', (on,), source, code="bad-fit")
        if isinstance(cls, Tolerance):
            if cls.side is None:
                raise ModelError(f"fit() takes a Tolerance with its side: Tolerance.shaft({cls.upper:g}*mm, "
                                 f"{cls.lower:g}*mm) on an outside diameter, Tolerance.hole(...) on a bore",
                                 path=self.path, code="bad-fit", source=source)
        else:
            try:
                parse_fit(cls)
            except ToleranceError as err:
                raise ModelError(f"fit(): {err.message}", path=self.path, code="bad-fit", source=source) from None
            cls = cls.strip()
        kinds = ("clearance", "transition", "interference")
        wanted = None if needs is None else tuple(needs) if isinstance(needs, (tuple, list)) else (needs,)
        if wanted is not None and (not wanted or any(k not in kinds for k in wanted)):
            raise ModelError(f"fit() needs= is {', '.join(map(repr, kinds))} or a tuple of them, got "
                             f"{value_text(needs)}", path=self.path, code="bad-fit", source=source)
        if grades is not None and (isinstance(grades, bool) or not isinstance(grades, int) or not 2 <= grades <= 9):
            raise ModelError(f"fit() grades= is how many grades the band is sorted into, a whole number 2 to 9, got "
                             f"{value_text(grades)}", path=self.path, code="bad-fit", source=source)
        # a later declaration of the same case replaces: one tube carries a shaft class (its outside) and a hole's
        made = DeclaredFit(on, cls, wanted, source, grades)
        self._fits[:] = [f for f in self._fits if not (part_class.same_target(f.target, on) and f.shaft == made.shaft)]
        self._fits.append(made)

    def declared_fit(self, feature, *, shaft: bool) -> DeclaredFit | None:
        """What `fit()` declared on `feature` (a feature, or a feature's or an instance's path), a shaft's or a hole's,
        else None."""
        path = feature if isinstance(feature, str) else getattr(feature, "path", None)
        for made in self.declared_fits:
            if made.shaft == shaft and (made.target is feature or (
                    path is not None and getattr(made.target, "path", None) == path)):
                return made
        return None

    def graded_note(self) -> str:
        """The BOM's note on what this part is made by selection (tolerance values: graded fits): each graded
        `fit()`, `main_1 h4 in 3 grades` (a Tolerance's grades by their limits); empty where none is."""
        out = []
        for f in self.declared_fits:
            if not f.grades:
                continue
            target = f.target.node if isinstance(f.target, Ref) else f.target  # a face ref: its feature
            name = str(target.path).rsplit(".", 1)[-1] + (f".{f.target.role}" if target is not f.target else "")
            limits = f": {grades_text(f.cls, 0, f.grades)}" if isinstance(f.cls, Tolerance) else ""
            out.append(f"{name} {fit_name(f.cls)} in {f.grades} grades{limits}")
        return ("graded: " + "; ".join(out)) if out else ""

    @property
    def declared_fits(self) -> list:
        """`[DeclaredFit]`: every `fit()` of this part's `build()`, in order."""
        return list(self.record()._fits)

    @property
    def machining(self) -> list:
        """`[Mark]`: every `machined()` target of this part's `build()`, in order (`aicad.steps.steps_of` groups them)."""
        return list(self.record()._machined)

    def cored(self, *on: object, core: str = "core") -> None:
        """Inside `build()` of a cast or moulded part: the faces a core forms, not the mould's outer pieces (a tire's
        inside, formed by its curing bladder; a casting's cored passage), each a feature, a feature-pattern instance or
        a face ref of this part, as `allow(on=)` names them. `core` names it (`"bladder"`). The casting and moulding
        lints read no draft or way out for these faces: the core is collapsed, pulled or broken out. Anything not of
        this part is `bad-allow`."""
        source = caller_source()
        if not isinstance(core, str) or not core.strip():
            raise ModelError(f"cored() core= names the core, like \"bladder\", got {value_text(core)}", path=self.path,
                             code="bad-allow", source=source)
        targets = self._own_targets("cored", 'self.body.side["inner"], core="bladder"', on, source)
        self._cored += [(t, core.strip(), source) for t in targets]

    @property
    def cored_faces(self) -> list:
        """`[(target, core, source)]`: every `cored()` target of this part's `build()`, in order."""
        return list(self.record()._cored)

    def mould_slide(self, *on: object, toward: object, name: str = "slide") -> None:
        """Inside `build()` of a moulded part: the faces a side action forms (a slide: a hole or window across the
        pull), each a feature, a feature-pattern instance or a face ref of this part, as `allow(on=)` names them. The
        slide is drawn out along `toward` (`"+x"` ... or (x, y, z), in the part's own axes); the moulding lints read
        those faces' draft and way out against it, and the fab pack cuts it as a piece of the mould. `name` names
        it."""
        from aicad.core.directions import direction

        source = caller_source()
        way = direction(toward, "mould_slide() toward", source)
        self._action("slide", on, name, source, way=way, toward=way, angle=0.0)

    def mould_lifter(self, *on: object, toward: object, angle: object = 8 * deg, name: str = "lifter") -> None:
        """Inside `build()` of a moulded part in a two-plate mould: the faces a lifter forms (an undercut inside the
        part, a snap's catch), each as `mould_slide()` names them. The lifter rides the ejection out of the half drawn
        against the pull, its rod `angle` (2deg to 20deg) off the pull, so against the part it moves only sideways:
        its faces are read for draft against `toward` made square to the pull (`aicad.kits.formed.mould.lifter_way`), and the fab
        pack gives the ejector stroke that frees them (`aicad.kits.formed.mould.lifter_stroke`)."""
        from aicad.core.directions import direction

        source = caller_source()
        side = direction(toward, "mould_lifter() toward", source)
        a = float(require(angle, "angle", "mould_lifter() angle", source).value)
        if not 2 <= a <= 20:
            raise ModelError(f"mould_lifter() angle is the lifter's angle off the pull, from 2deg to 20deg, got {a:g}deg",
                             path=self.path, code="bad-allow", source=source)
        self._action("lifter", on, name, source, way=None, toward=side, angle=a)

    def _action(self, kind: str, on: tuple, name: object, source, **kw) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ModelError(f"mould_{kind}() name= names it, like \"{kind}\", got {value_text(name)}", path=self.path,
                             code="bad-allow", source=source)
        targets = self._own_targets(f"mould_{kind}", 'self.entry, toward="+x"', on, source)
        self._actions += [part_class.Action(kind, t, name.strip(), source, **kw) for t in targets]

    def _own_targets(self, call: str, example: str, on: tuple, source: str | None, code: str = "bad-allow",
                     below: bool = False) -> tuple:
        """`on`, the things a manufacturing mark (`machined()`, `fit()` ...) names: at least one, each a feature, a
        pattern's instance or a face ref of this part (or, `below`, of a part under it), while its own `build()` runs;
        else `code`."""
        from aicad.core.part_joints import _allow_owner

        if _part._recording.get() is not self:
            raise ModelError(f"{call}() can only be called inside build(), on the part being built "
                             f"(self.{call}({example}))", path=self.path, code=code, source=source)
        for target in on or (None,):
            if not isinstance(target, (Feature, FeatureInstance, Ref)):
                raise ModelError(f"{call}() names this part's own features, instances or faces, at least one, as in "
                                 f"self.{call}({example}), got {'nothing' if not on else _part._what(target)}"
                                 + (f"; a port's face is {target}.ref" if isinstance(target, _part.Port) and target.kind == "face" else ""),
                                 path=self.path, code=code, source=source)
            owner = _allow_owner(target)
            held = owner
            while below and held is not None and held is not self:
                held = held._owner
            if self not in (owner, held):
                whose = "not assigned to self.<name> yet" if owner is None else (
                    f"{owner.path}'s: put it in the build() of the part that owns it")
                raise ModelError(f"{call}(): {part_class._allow_text(target)} is {whose}", path=self.path, code=code,
                                 source=source)
        return on

    @property
    def actions(self) -> list:
        """`[Action]`: every `mould_slide()` and `mould_lifter()` target of this part's `build()`, in order."""
        return list(self.record()._actions)

    def _allow_targets(self, code: str, word: str, value: object, source: str | None) -> tuple:
        """`allow(on=value)`'s (or `with_=`'s, `word`) targets as a tuple: one target, or each of a list or tuple,
        each checked (`_check_allow_target`); an empty list is `bad-allow`."""
        # A1: a part port stands for the part it exports
        targets = tuple(map(_part.export_target, value if isinstance(value, (list, tuple)) else (value,)))
        if not targets:
            raise ModelError(
                f"allow('{code}', {word}=[]): name at least one feature, instance, face ref, port or part",
                path=self.path, code="bad-allow", source=source,
            )
        for target in targets:
            self._check_allow_target(code, target, source)
        return targets

    def _check_allow_target(self, code: str, on: object, source: str | None) -> None:
        """`allow(on=on)` names a feature, an instance, a face ref or a port of this part, or a part below it (a
        child, or a part deeper down: a kit sub-assembly's own part, whose build() the caller cannot edit):
        `bad-allow` otherwise."""
        from aicad.core.part_joints import _allow_owner

        owner = _allow_owner(on)
        if owner is self:
            return
        if isinstance(on, _part.Part):
            up = on._owner
            while up is not None and up is not self:
                up = up._owner
            if up is self:
                return
            owner = on._owner if on._owner is not None else on  # a part elsewhere: named by where it is
        if owner is None:
            raise ModelError(
                f"allow('{code}', on=...) takes a feature, a pattern instance, a face ref, a port or a part below "
                f"of {self.path}, got {_part._what(on)}",
                path=self.path, code="bad-allow", source=source,
            )
        child = owner
        while child is not None and child._owner is not self:
            child = child._owner
        whole = (f", or allow it on that whole child from here: self.allow('{code}', on=self.{child._name}, "
                 "reason=...)") if child is not None and child._name else ""
        raise ModelError(
            f"allow('{code}', on={part_class._allow_text(on)}): {part_class._allow_text(on)} is not of {self.path}; "
            f"an allow on= narrows "
            f"to this part's own features, faces and ports: put it in the build() of the part that owns it "
            f"({owner.path}){whole}",
            path=self.path, code="bad-allow", source=source,
        )

    def follows(self, spec: "Spec", **roles: object) -> "Follows":
        """Inside `build()`: state that this part follows the spec card `spec` (M2e), binding the card's roles to
        this part's things: `self.follows(vesa.MIS_D(100), pad=self.back, holes=self.holes)`. A role takes what
        its kind says: `face` a face ref or a face port, `pattern` a `Holes` feature (or one hole of it) or a
        hole-pattern port, `feature` a feature or one pattern instance, `part` a part (this one, or an
        assembly's child). A part binds only its own features, faces and ports; an assembly binds its own ports,
        a direct child's ports, a direct child's face for a face role and its `Holes` (or one hole of it) for a
        pattern role, as it would the child's port of them (M2e card gaps A4), or the child itself; never a
        grandchild's. Every required role must be bound; `follows()` may be called again for another spec. The
        build then checks the card's rules against what is bound (M2e). Anything wrong is `bad-follows`, at this
        line."""
        from aicad.core.sources import SpecBase

        source = caller_source()

        def bad(message: str) -> ModelError:
            return ModelError(message, path=self.path, code="bad-follows", source=source)

        if _part._recording.get() is not self:
            raise bad("follows() can only be called inside build(), on the part being built (self.follows(spec, "
                      "role=...)); a part states what it follows as it is recorded")
        if not isinstance(spec, SpecBase):
            raise bad(f"follows() takes a Spec, a card's spec such as vesa.MIS_D(100), as its first argument, got "
                      f"{_part._what(spec)}; the cards are listed by `aicad card`")
        by_name = {role.name: role for role in spec.roles}
        for name, value in roles.items():
            role = by_name.get(name)
            if role is None:
                close = difflib.get_close_matches(name, list(by_name), n=3, cutoff=0.5)
                hint = f"; did you mean {', '.join(repr(c) for c in close)}?" if close else ""
                raise bad(f"{spec} has no role '{name}'{hint} (roles: {', '.join(by_name) or 'none'})")
            self._check_follows_binding(spec, role, value, bad)
        missing = [role for role in spec.roles if not role.optional and role.name not in roles]
        if missing:
            listed = "; ".join(f"'{r.name}' ({r.doc})" for r in missing)
            raise bad(f"{spec}: required role(s) not bound: {listed}; bind them, as in self.follows(spec, "
                      f"{missing[0].name}=...)")
        ordered = {role.name: roles[role.name] for role in spec.roles if role.name in roles}
        record = part_class.Follows(spec, ordered, source)
        self._follows.append(record)
        return record

    def _check_follows_binding(self, spec: "Spec", role: "Role", value: object, bad: Callable) -> None:
        """`value` for `role` of `spec`: the right kind of thing, and this part's to bind: `bad-follows` otherwise."""
        from aicad.core.features import Holes  # features imports this module
        from aicad.core.part_joints import _allow_owner

        name, kind = role.name, role.kind
        takes = {
            "face": (isinstance(value, Ref) or (isinstance(value, _part.Port) and value.kind == "face"),
                     "a face (self.base.top) or a face port"),
            "pattern": ((isinstance(value, Holes) or (isinstance(value, FeatureInstance)
                                                       and isinstance(value.feature, Holes))
                         or (isinstance(value, _part.Port) and value.kind == "pattern")),
                        "a Holes feature (or one hole of the pattern, self.holes[1]) or a hole-pattern port"),
            "feature": (isinstance(value, (Feature, FeatureInstance)),
                        "a feature (self.rib) or one instance of a feature pattern"),
            "part": (isinstance(value, _part.Part), "a part: this one, or a child of this assembly"),
        }
        # a role may take several kinds ("face or part"): any of them
        ok = any(takes[k][0] for k in role.kinds)
        wants = "; or ".join(takes[k][1] for k in role.kinds)
        if not ok:
            raise bad(f"{spec}: role '{name}' ({role.doc}) is a {kind} role and takes {wants}, got {_part._what(value)}")
        if isinstance(value, _part.Part):
            if value is self or value._owner is self:
                return
            raise bad(f"{spec}: role '{name}' got {_part._what(value)} ({value.path}), which is neither {self.path} nor "
                      f"one of its children; a part role takes this part or a direct child")
        owner = _allow_owner(value)
        if owner is None:
            raise bad(f"{spec}: role '{name}' got {_part._what(value)}, which no part owns yet; assign it to self.<name> "
                      f"first")
        if owner is self:
            return
        child = isinstance(self, _part.Assembly) and owner._owner is self
        # an assembly binds a direct child's ports, its faces for a face role and its Holes for a pattern role, as
        # it would the child's port of them (M2e card gaps A4)
        if child and (isinstance(value, _part.Port) or any(takes[k][0] for k in ("face", "pattern") if k in role.kinds)):
            return
        if child:
            ports = ", ".join(owner.ports) or "none"
            what = (f"; bind one of its ports ({ports}), its face for a face role, its Holes feature for a pattern "
                    f"role, or the child itself for a part role")
        else:
            what = (f"; a part binds only its own features, faces and ports: call follows() in the build() of the "
                    f"part that owns it ({owner.path})")
        raise bad(f"{spec}: role '{name}' got {_part._what(value)}, which belongs to {owner.path}, not {self.path}{what}")

    @property
    def follows_records(self) -> list["Follows"]:
        """Every `follows()` made in this part's `build()`, in order."""
        return list(self.record()._follows)

    @property
    def scoped_allows(self) -> list["ScopedAllow"]:
        """Every `allow(..., on=...)` made in this part's `build()`, in order."""
        return list(self.record()._scoped_allows)

    @property
    def allows(self) -> dict[str, str]:
        """`code -> reason` for every `allow()` made in this part's `build()`."""
        return dict(self.record()._allows)


import aicad.core.part as _part  # noqa: E402  (last: the Part module imports this one while it loads)
from aicad.core import part_class  # noqa: E402  (beside it)
