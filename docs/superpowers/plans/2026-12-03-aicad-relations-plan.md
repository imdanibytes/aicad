# Relations as data (W1): plan

Spec: `docs/superpowers/specs/2026-12-03-aicad-relations-design.md`. Branch `claude/project-thread-ri1qeb`.
Each task: an implementer subagent, then a review; tests by `tools/affected_tests.py --run` plus the task's own.
Router cold build budget for the milestone: +5s.

1. **The record (core).** `aicad/core/relations.py`: `Relation`, `RelationKind`, `KINDS` (seven), `relate()`, the
   resolver `below`/`holder_child`; `Joint` gains `kind`, `fit`, reserved `play`, `keep`; `joint()`/`attach()` take
   `kind=`, `fit=`; `Part.relations`; `bad-relation` refusals; exports from `aicad`; the existing `_within`/`_below`
   walkers and `ported_parts` closures move onto the resolver. Tests and fuzz (§3).
2. **Resolved and found relations (kernel).** `kernel/relations.py: relations(built)` memoised; threaded ends
   (`Screw` parts, `Thread` features, nut bores) found coaxial in tapped `Holes` instances of their own thread, the
   engaged span; resolved rounds for press/turns/slides; `Kit.relation_kinds`/`relation_finders`; the mech kit's
   bearing-shell finder; `threads_mate`/`screw_fits` declare theirs; `envelope._thread_pair` replaced.
3. **`parts-overlap` zones (§5.1).** Zones per kind, remainder reported; `_overlap` returns bounding features;
   `measured_by_checks` loses threads_mate; `seats_inside` and `_kit_interferes` become relations and go.
4. **`thread-engagement` and `screw_fits` pairing (§5.2).** Lint over thread relations; #64.5 pairing fix.
5. **`fits_ok` (§5.3).** Bearing and stated fits from relations (#40).
6. **Build order (§5.4).** Joins from relations, start-overlap blocks (#75), free directions first (#76.1), the 5mm
   fuzz limit gone.
7. **Linkages and cam drives at any depth (§5.5).** Frame = constructing assembly, `linkage-pose`, nested
   `ported_parts`, A1 acceptance, `place()` refusal (#44, #76.2, #53.2).
8. **`rests()` (§5.6).** Kernel solve (directional distance, exact refine, rocker secant), dependency order,
   `rests-no-contact`, `rests-on-edge`, `rest_points` (#81).
9. **Proofs (§6).** Engine: thread allows, sparks/stud hand checks, coil tap pattern, journal fits, piston+rod set,
   valve sets in the head, valvetrain animation. Lock: `rests()` for followers and beams.
10. **Close-out.** `aicad help relations` (core topic), lints table, roadmap and §10 record, spec Outcome, after-probe
    on the engine and the lock, renders of the router in `/mnt/project-files/renders/w1-relations/`, issues closed.
