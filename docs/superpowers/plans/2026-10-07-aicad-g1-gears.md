# G1: involute gears — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give aicad a smooth-curve segment in the core (`Sketch.path(...).spline_through(...)`) and a pure kit, `aicad.kits.mech`, whose `GearSpec`, profiles, `Mesh`, `Planetary` solver and `meshes`/`turns` checks let an agent design a printed planetary gearbox that provably meshes and turns, with no gear maths of its own.

**Architecture:** The core gains one general segment: a B-spline through points, resolved in pure Python (`core/sketch_path.py`) and built by OCCT's `GeomAPI_Interpolate` (`kernel/sketch.py`). The kit is pure Python, as `aicad.kits.wood`: `GearSpec` is a value (KHK dimensions, auto shift, undercut, top land); `gear_sketch`/`ring_sketch` emit ordinary path sketches (12-point involute splines, true arcs, root fillets); `Mesh` owns a pair's centre distance, phase and flank gap; `Planetary` enumerates, validates, repairs and poses a whole set by Willis's equation. Two generic check declarations in `aicad.checks` (`PartDistance`, `RigidSweep`), measured in `kernel/measure.py`, carry `mech.meshes` and `mech.turns`: the second moves the evaluated solids by rigid transforms, never rebuilding.

**Tech Stack:** Python 3.14, build123d/OCP (kernel only: `GeomAPI_Interpolate`, `BRepExtrema_DistShapeShape`, `gp_Trsf`), the aicad CLI and MCP server, pytest.

**Spec:** `docs/superpowers/specs/2026-10-07-aicad-g1-gears-design.md` (approved 2026-10-07, Decisions 1–7). Research: `docs/superpowers/research/2026-10-07-gears-in-cad.md` ("A few closed-form rules", "Recommendations"); its notes in `docs/superpowers/research/research_notes/Gears in CAD systems/` (formulas and sources in `engineering_and_printing.md`). The first probe: `docs/superpowers/practice/g1-probe/`.

## File structure

- `src/aicad/core/sketch_path.py`: `SketchPath.spline_through`; `_Seg` gains `points`, `t0`, `t1`; splines in the simple-outline check (as their polyline), the area sign, `mirror`, `close`, and the refusals (a fillet next to a spline, a tangent arc after a spline with no end tangent). `_check_simple` gains a bounding-box prefilter, so 400-segment gear outlines check fast.
- `src/aicad/core/sketch.py`: `_span_of` reads a spline's points; `Sketch.kit` (Task 7: which kit drew the sketch, for skill routing).
- `src/aicad/kernel/sketch.py`: `_path_edge` builds `"spline"` entries with `GeomAPI_Interpolate`.
- `src/aicad/kits/mech/` (pure; never imports OCP or `aicad.kernel`):
  - `__init__.py`: the public surface;
  - `spec.py`: `GearSpec`, `GearError` (`bad-gear`), `inv`, `inv_inverse`, `check_of` (a `Check` with its fix);
  - `tooth.py`: `gear_sketch`, `ring_sketch`, the involute generator and its self-test;
  - `mesh.py`: `Mesh`, `planar_motion`;
  - `planetary.py`: `Planetary`, `Options`, `Rejected`;
  - `checks.py`: `meshes`, `turns`;
  - `parts.py`: `SpurGear`, `RingGear`;
  - `help.py`: `gears_text()`.
- `src/aicad/checks.py`: `Check.fix` and `Check.note`; the kit declarations `PartDistance` and `RigidSweep`.
- `src/aicad/kernel/measure.py`: `_check` uses `fix`/`note`; `_part_distance`, `sweep_samples`, `_rigid_sweep`, `_motion_trsf`.
- `src/aicad/core/part.py`: `Part.at(pose)`.
- `src/aicad/profile.py`: `Profile.gear_backlash`, `[fits] gear_backlash`, `gear_backlash_for()`.
- `src/aicad/diagnostics.py`: `bad-gear`, `gear-interference`, `gear-mesh-gap` (stopping); `gears-available` (advisory).
- `src/aicad/_build.py`: the `gears-available` hint (`_gear_hints`).
- `src/aicad/tree.py`: a feature record's `kit` (its sketch's kit).
- `src/aicad/skills/__init__.py`, `skills/working-to-a-standard/`, `skills/designing-for-fdm/`: routing and the gear section.
- `src/aicad/cli.py`, `src/aicad/mcp_server.py`: `aicad help gears`, `aicad://reference/gears`.
- `src/aicad/reference.py`: the path note names `spline_through`.
- `tools/bench_gear_flanks.py`, `tools/render_gear_profiles.py`.
- `examples/gearbox/`: the README's planetary example.
- Tests: `tests/core/test_sketch_spline.py`, `tests/kernel/test_sketch_spline.py`, `tests/core/test_at_pose.py`, `tests/kernel/test_rigid_sweep.py`, `tests/mech/` (`gears.py` helpers, `test_spec.py`, `test_tooth.py`, `test_mesh.py`, `test_planetary.py`, `test_turns.py`, `test_parts.py`, `test_discovery.py`); edits to `tests/test_profile.py`, `tests/test_skills.py`, `tests/test_m2c_examples.py`.
- Docs: the main spec (`docs/superpowers/specs/2026-09-26-aicad-design.md`) §3.3, §3.4, §4.2, §4.4, §6, §10; the G1 spec's benchmark note and outcome; `README.md`; `docs/superpowers/occt-issues.md` when OCCT misbehaves; the roadmap row.

## Global Constraints

From the spec (verbatim):

- "**One source of truth.** Geometry, placement and every check come from one `GearSpec`, so they cannot drift apart."
- "**The agent starts at the top.** A gearbox starts at the planetary solver, which picks valid tooth counts and explains its choice. The agent still designs the carrier, hubs and bores itself, as ordinary aicad parts."
- "**Nothing is computed by hand.** Centre distance, phase and poses at any crank angle all come from aicad."
- "**Every failure names its fix,** for example "sun 12 at module 1.0 undercuts: shift=0.30 (applied automatically) or 17+ teeth"."
- "**The core gains only general capability:** a spline segment. Gears live in a kit, `aicad.kits.mech`, as the wood kit does, built from ordinary visible features."
- "The kit is pure Python, importing neither OCP nor `aicad.kernel`, as `aicad.kits.wood` does."
- "Each flank is one `spline_through` through 12 exact involute points, with true arcs at the tip and root and the root fillet."
- "Backlash is one project setting in mm per gear. That ends the four-convention trap the survey found."
- "Planets are equally spaced. The ring is fixed, the sun is the input and the carrier is the output; this is the only arrangement in G1, and other arrangements are G2 or later."
- "`turns` is a sampled rigid-transform check over one mesh period, not a joint system."
- "Evaluation is one probe session, not a scored harness (user preference, 2026-10-07)."
- Out of scope (spec §5): helical, herringbone, worm and bevel gears, pulleys and racks (G2); strength ratings (M5); other planetary arrangements; a per-part print flip (M3a); moving joints and a general kinematic solver.

Project rules:

- **Kit purity:** `aicad.kits.mech` is pure Python and never imports OCP or `aicad.kernel`, as `aicad.kits.wood` does; `tests/test_meta.py` (`PURE` holds `aicad.kits`) enforces it. Kernel work goes in `src/aicad/kernel/`.
- **Errors:** every refusal is an `AicadError` with a code, reported at the user's source line (`caller_source()`), naming the fix. No stray built-in exceptions (`tests/test_errors.py`). Every new code goes in a set in `aicad.diagnostics` and in main spec §4.2 (`tests/test_meta.py`).
- **Units:** all lengths are `Quantity` (`mm`), angles `deg`. Internals compute in floats (mm, radians) and return Quantities.
- **Interfaces:** the CLI and MCP give the same answers. The reply schema stays 1; new keys are additive.
- **Process:** commit locally only, never push. One full suite at a time (`uv run pytest -q`); task steps run focused tests. Use `uv run python tools/quiet.py` for crash-prone OCCT probes. Add a `docs/superpowers/occt-issues.md` entry for any OpenCascade misbehaviour met (next free ID after OCCT-039), in the same commit as its guard.
- **Commit trailer:** every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Size:** build the product. Keep evals light: one probe session, no scored harness. Once a feature is correct and tested, stop.

## Names used in every task

| name | where | what |
|---|---|---|
| `SketchPath.spline_through(points, *, start_tangent=None, end_tangent=None, key=None)` | `core/sketch_path.py` | the segment; stored `(key, "spline", points, t0, t1)` |
| `GearSpec(teeth, module, pressure_angle=20*deg, shift="auto", backlash=None, internal=False, addendum=1.0, dedendum=1.25, root_fillet=None)` | `mech/spec.py` | fields `teeth, module, pressure_angle, shift, given_backlash, internal, addendum, dedendum, root_fillet` |
| `GearError` (`bad-gear`), `inv(a)`, `inv_inverse(v)`, `check_of(name, ok, measured=None, expected=None, fix=None, note=None)` | `mech/spec.py` | |
| `gear_sketch(spec)`, `ring_sketch(spec)` | `mech/tooth.py` | path sketches; `ring_sketch` is the ring's toothed hole |
| `Mesh(a, b)`, `.pose_b(angle_a=0*deg, at=0*deg)`, `planar_motion(p0, p1)` | `mech/mesh.py` | |
| `Planetary(sun, planet, ring, module, planets, *, pressure_angle=20*deg, backlash=None, ring_wall=2.4*mm)`, `Planetary.options(...)`, `Options`, `Rejected` | `mech/planetary.py` | |
| `meshes(a, b, mesh, *, tol=0.02*mm, name=None)`, `turns(assembly, gb, *, sun, planets, ring, crank=None, steps=5, over=None, name=None)` | `mech/checks.py` | |
| `SpurGear(spec, width=8*mm, bore=None)`, `RingGear(spec, width=8*mm, rim_d=None)` | `mech/parts.py` | ports `bottom`, `top`, `axis` |
| `gears_text()` | `mech/help.py` | `aicad help gears` |
| `PartDistance`, `RigidSweep` | `aicad/checks.py` | kit declarations |
| `sweep_samples(node, decl) -> list[Sample]`, `Sample(label, a, b, distance, location)` | `kernel/measure.py` | |
| `Profile.gear_backlash`, `gear_backlash_for(profile=None)` | `aicad/profile.py` | |
| codes `bad-gear`, `gear-mesh-gap`, `gear-interference`, `gears-available` | `aicad/diagnostics.py` | |

## The formulas (shared by Tasks 2–6)

Notation: z teeth, m module (mm), α pressure angle (rad), x shift, b the gear's backlash (mm, tooth thinning at the reference circle), h_a = `addendum`, h_f = `dedendum`, inv α = tan α − α. Sources: KHK, *Calculation of gear dimensions* (khkgears.net), and the research notes (`engineering_and_printing.md`).

- Reference radius r = zm/2; base radius r_b = r cos α.
- External: tip r_a = r + (h_a + x)m; root r_f = r − (h_f − x)m. Internal: tip r_a = r − (h_a − x)m (the spec's d − 2(1 − x)m); root r_f = r + (h_f + x)m. Tips are each gear's own, not KHK's pair-shortened ones (a pair keeps a root clearance of (0.25 − (x₁ + x₂ − y))m; the sweep judges it).
- Tooth thickness at r: external s = πm/2 + 2xm tan α − b; internal (the ring's tooth) s = πm/2 − 2xm tan α − b. The ring's space e = πm/2 + 2xm tan α + b, so backlash widens a ring's space.
- Half-angle at radius r ≥ r_b, α_r = acos(r_b/r): external tooth ψ(r) = s/(2r) + inv α − inv α_r; ring space η(r) = e/(2r) + inv α − inv α_r; the ring's tooth spans π/z − η(r). Top land = 2 r_a × (tooth half-angle at r_a).
- Auto shift: external x = max(0, h_a − z sin²α / 2) (the spec's 1 − z sin²α/2 at h_a = 1); internal 0. Undercut: external and x < x_min − 0.07 (see Decisions).
- External pair: inv α_w = 2 tan α (x₁ + x₂)/(z₁ + z₂) + inv α. Internal pair (b the ring): inv α_w = 2 tan α (x_ring − x_pinion)/(z_ring − z_pinion) + inv α. y = (n/2)(cos α / cos α_w − 1), a = (n/2 + y)m, with n = z₁ + z₂ or z_ring − z_pinion.
- Contact ratio: external ε = [√(r_a1² − r_b1²) + √(r_a2² − r_b2²) − a sin α_w]/(π m cos α); internal ε = [√(r_a1² − r_b1²) − √(r_a2² − r_b2²) + a sin α_w]/(π m cos α), r_a2 the ring's (smaller) tip.
- Flank gap: (b_a + b_b)/2 · cos α (see Decisions: cos α, not cos α_w).
- Phase (a tooth of an external gear, a space of a ring, on +u at turn 0): external b at direction θ from a: φ_b = θ + π − π/z_b + (z_a/z_b)(θ − φ_a); internal (b the ring), β = θ + π the direction from the ring's centre to a: φ_b = β − (z_a/z_b)(β − φ_a).
- Planetary (ring fixed at turn 0, carrier turn c = the crank): sun φ_s = π(z_p − 1)/z_s + c(1 + z_r/z_s); planet i at θ_i = 2πi/N + c, distance a, turn φ_i = θ_i(1 − z_r/z_p); the carrier turns c. Coaxial z_r = z_s + 2z_p, x_r = x_s + 2x_p (so both meshes share α_w and a); assembly (z_s + z_r) mod N = 0; neighbour d_a,planet < 2a sin(π/N); ratio 1 + z_r/z_s; mesh period 360°/z_r of carrier.

---

### Task 1: The spline segment (core and kernel), and the benchmark

**Files:**
- Modify: `src/aicad/core/sketch_path.py` (`_Seg`, `SketchPath.spline_through`, `tangent_arc_to`, `mirror`, `_crosses_square`, `_round`, `_finish`, `_check_simple`, `_meet`, module docstring), `src/aicad/core/sketch.py` (`_span_of`, the module docstring's table), `src/aicad/kernel/sketch.py` (`_path_edge`, `_vec`), `src/aicad/reference.py` (`_KEY_NOTES["path"]`), `README.md` (the generated features section), main spec §3.4 (the Paths paragraph), the G1 spec (success criterion 1's benchmark note).
- Create: `tests/core/test_sketch_spline.py`, `tests/kernel/test_sketch_spline.py`, `tools/bench_gear_flanks.py`.

**Interfaces:**
- *Consumes:* `SketchPath`, `_Seg`, `_finish`, `_check_simple` (`core/sketch_path.py`); `_path_edge`, `sketch_face` (`kernel/sketch.py`).
- *Produces:*
  - `SketchPath.spline_through(points, *, start_tangent=None, end_tangent=None, key=None) -> SketchPath`. `points`: a list of at least 2 points `(u, v)` of lengths after the current point. Tangents: `None` or a pair of plain numbers, normalised.
  - The stored entry `(key, "spline", points, t0, t1)`: `points` a tuple of `(u, v)` mm floats from the current point to the last point; `t0`, `t1` unit `(u, v)` floats or `None`. Stored counterclockwise like every segment (a clockwise outline's spline is reversed: points reversed, `t0, t1 = -t1, -t0`).
  - `_Seg.points`, `_Seg.t0`, `_Seg.t1` (None for lines and arcs); `_Seg.is_spline`.

- [ ] **Step 1: Write the failing core tests** in `tests/core/test_sketch_spline.py`:

```python
"""`Sketch.path(...).spline_through(...)` as recorded (G1 Task 1, spec §1): the
stored segment, its key, tangents, mirror, a clockwise outline, and every
refusal (`invalid-sketch` naming the segment and the point). Pure Python;
evaluation is in `tests/kernel/test_sketch_spline.py`."""
import pytest

from aicad.core.graph import ModelError
from aicad.core.sketch import InvalidSketchError, Sketch
from aicad.core.units import mm


def P(u, v):
    return (u * mm, v * mm)


def seg(sketch, key):
    return next(e for e in sketch.dims["segments"] if e[0] == key)


def _sketch_error(make) -> InvalidSketchError:
    with pytest.raises(InvalidSketchError) as exc:
        make()
    assert exc.value.code == "invalid-sketch"
    assert exc.value.source is not None and exc.value.source.startswith(__file__)
    return exc.value


def base():
    return Sketch.path(start=P(0, 0)).line_to(P(30, 0), key="base").line_to(P(30, 5))


def test_a_spline_runs_from_the_current_point_through_its_points():
    s = base().spline_through([P(20, 12), P(10, 12), P(0, 5)], start_tangent=(-0.6, 0.8),
                              end_tangent=(-0.6, -0.8), key="crest").close(key="back")
    assert s.keys == ("base", 1, "crest", "back")
    entry = seg(s, "crest")
    assert entry[1] == "spline"
    assert entry[2] == ((30.0, 5.0), (20.0, 12.0), (10.0, 12.0), (0.0, 5.0))
    assert entry[3] == pytest.approx((-0.6, 0.8)) and entry[4] == pytest.approx((-0.6, -0.8))


def test_tangents_are_normalised_and_optional():
    entry = seg(base().spline_through([P(15, 12), P(0, 5)], start_tangent=(-3, 4), key="crest").close(), "crest")
    assert entry[3] == pytest.approx((-0.6, 0.8)) and entry[4] is None


def test_the_span_counts_the_spline_points():
    s = base().spline_through([P(20, 12), P(10, 12), P(0, 5)], key="crest").close()
    assert s.span("u") == pytest.approx((0.0, 12.0))


def test_a_clockwise_outline_keeps_its_spline_reversed():
    s = (Sketch.path(start=P(0, 0)).line_to(P(0, 5))
         .spline_through([P(10, 12), P(20, 12), P(30, 5)], start_tangent=(1, 1), key="crest")
         .line_to(P(30, 0)).close())
    entry = seg(s, "crest")
    assert entry[2][0] == (30.0, 5.0) and entry[2][-1] == (0.0, 5.0)
    assert entry[3] is None and entry[4] == pytest.approx((-0.7071067811865476, -0.7071067811865476))


def test_mirror_mirrors_a_splines_points_and_tangents():
    s = (Sketch.path(start=P(0, 0)).line_to(P(20, 0), key="foot").line_to(P(20, 4))
         .spline_through([P(12, 9), P(0, 10)], end_tangent=(-1, 0), key="crown").mirror("v"))
    m = seg(s, "mirror[crown]")
    assert m[1] == "spline"
    assert m[2] == ((0.0, 10.0), (-12.0, 9.0), (-20.0, 4.0))
    assert m[3] == pytest.approx((-1.0, 0.0)) and m[4] is None  # its image leaves the axis heading on in -u


@pytest.mark.parametrize("points, words", [
    ([P(10, 10)], "at least 2 points"),
    ([P(30, 5), P(10, 12)], "repeats the current point"),
    ([P(20, 12), P(20, 12), P(0, 5)], "point 1 (20mm, 12mm) repeats point 0"),
    ([P(20, 12), (float("nan") * mm, 3 * mm)], "point 1 is not a finite number"),
])
def test_bad_points_are_invalid_sketch_naming_the_point(points, words):
    err = _sketch_error(lambda: base().spline_through(points, key="crest"))
    assert "segment crest" in err.message and words in err.message, err.message


def test_a_spline_meeting_another_segment_is_invalid_sketch():
    err = _sketch_error(lambda: base().spline_through([P(15, -5), P(0, 5)], key="dip").close())
    assert "segment dip meets segment base" in err.message


def test_a_spline_crossing_itself_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path(start=P(0, 0)).line_to(P(30, 0)).line_to(P(30, 10))
                        .spline_through([P(10, 20), P(20, 20), P(5, 12), P(0, 10)], key="loop"))
    assert "segment loop crosses itself" in err.message


def test_a_zero_tangent_is_invalid_sketch():
    err = _sketch_error(lambda: base().spline_through([P(15, 12), P(0, 5)], start_tangent=(0, 0), key="crest"))
    assert "start_tangent" in err.message


def test_a_tangent_that_is_not_two_numbers_is_bad_feature_args():
    with pytest.raises(ModelError) as exc:
        base().spline_through([P(15, 12), P(0, 5)], end_tangent=(1 * mm, 0 * mm))
    assert exc.value.code == "bad-feature-args"


def test_a_fillet_next_to_a_spline_is_invalid_sketch():
    err = _sketch_error(lambda: base().spline_through([P(15, 12), P(0, 5)], key="crest").fillet(1 * mm).close())
    assert "fillet[0]" in err.message and "crest is a spline" in err.message


def test_a_tangent_arc_after_a_spline_needs_its_end_tangent():
    err = _sketch_error(lambda: base().spline_through([P(15, 12), P(5, 10)], key="crest").tangent_arc_to(P(0, 5)))
    assert "end_tangent" in err.message


def test_a_tangent_arc_follows_a_splines_end_tangent():
    s = (base().spline_through([P(15, 12), P(5, 10)], end_tangent=(-1, 0), key="crest")
         .tangent_arc_to(P(0, 5), key="nose").close())
    nose = seg(s, "nose")
    # tangent to -u at (5, 10), ending at (0, 5): centre straight below, (5, 5), radius 5
    assert nose[3] == pytest.approx((5.0, 5.0)) and nose[4] == pytest.approx(5.0)
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/core/test_sketch_spline.py -q` gives `AttributeError: 'SketchPath' object has no attribute 'spline_through'`.

- [ ] **Step 3: Implement the core.** In `core/sketch_path.py`:
  - `_Seg` gains `points: tuple[Point, ...] | None = None`, `t0: Point | None = None`, `t1: Point | None = None`, and `is_spline` (`points is not None`). For a spline:
    - `tangent(p)` at `a`: `t0`, else the unit chord `points[1] - points[0]`; at `b`: `t1`, else the unit chord `points[-1] - points[-2]` (it is only asked at the ends);
    - `length`: the polyline's length;
    - `reversed()`: points reversed, `t0, t1 = -t1, -t0`;
    - `mirrored(axis, key, name)`: each point mirrored, the order reversed, `t0' = -m(t1)`, `t1' = -m(t0)` (`m` mirrors a vector as a point);
    - `with_ends(a, b)`: the first and last points replaced;
    - `entry()`: `(key, "spline", points, t0, t1)`.
  - `spline_through`:

```python
    def spline_through(self, points, *, start_tangent=None, end_tangent=None, key: str | None = None) -> "SketchPath":
        """A B-spline from the current point through `points` [(u, v), ...]
        (at least 2), ending at the last, which becomes the current point.
        `start_tangent`/`end_tangent`: optional (u, v) directions (plain
        numbers, normalised); without them the kernel's interpolation
        (`GeomAPI_Interpolate`) sets the ends. A fillet next to a spline is
        refused; so is a tangent arc after one with no `end_tangent`."""
        source = caller_source()
        key, name = self._key(key, source)
        if not isinstance(points, (list, tuple)):
            raise _args(f"path {name}: spline_through needs a list of points [(u, v), ...], got {value_text(points)}",
                        source)
        if len(points) < 2:
            raise InvalidSketchError(
                f"path {name}: spline_through needs at least 2 points after the current one, got {len(points)}; "
                "a spline to one point is a line: use line_to", source=source)
        pts = [self._current]
        for i, p in enumerate(points):
            q = self._point(p, "spline_through", name, source, f"point {i}")
            if not all(math.isfinite(c) for c in q):
                raise InvalidSketchError(f"path {name}: spline point {i} is not a finite number: {value_text(p)}",
                                         source=source)
            if math.dist(pts[-1], q) <= self._eps(pts[-1], q):
                before = "the current point" if i == 0 else f"point {i - 1}"
                raise InvalidSketchError(f"path {name}: spline point {i} {_pt(q)} repeats {before}; drop it",
                                         source=source)
            pts.append(q)
        t0 = _direction(start_tangent, "start_tangent", name, source)
        t1 = _direction(end_tangent, "end_tangent", name, source)
        _own_crossing(pts, name, source)
        return self._with(_Seg(key, name, source, pts[0], pts[-1], points=tuple(pts), t0=t0, t1=t1))
```

  - `_direction(value, what, name, source)`: `None` → `None`; a 2-tuple or list of `int`/`float` (not `bool`, not `Quantity`), else `bad-feature-args` (`path {name}: {what} is a direction (u, v) of plain numbers, like (1, 0), got ...`); non-finite or zero length → `invalid-sketch` (`path {name}: {what} (0, 0) has no direction`); returns the unit pair.
  - `_own_crossing(pts, name, source)`: the polyline's non-adjacent pieces must not meet (`_segments_meet`), else `invalid-sketch` `path {name} crosses itself between points {i} and {j}`.
  - `tangent_arc_to` after a spline whose `t1` is None: `invalid-sketch` `path {name}: tangent_arc_to after the spline {before.label} needs its end direction: give the spline end_tangent=(u, v)`.
  - `_round`: when `a` or `b` is a spline, `invalid-sketch` `path {f.name}: segment {s.label} is a spline; a fillet rounds only lines and arcs: draw the round with arc_to(..., center=), or end the spline where the round starts`.
  - `mirror()`: the "lies on the mirror line" refusal is for lines only (`not s.is_arc and not s.is_spline`); `_crosses_square` returns False for a spline (a spline end never merges with its image).
  - `_finish`: a spline's area term is its polyline's `sum(_cross(p, q) / 2)`.
  - `_check_simple`: a prefilter first: each segment's axis-aligned box (a line's ends; an arc's whole circle, `centre ± r`; a spline's points), widened by `eps`; a pair that is not adjacent and whose boxes do not touch is skipped. Then `_meet` sees a spline as its polyline:

```python
def _pieces(s: _Seg) -> list[_Seg]:
    """A spline as the lines of its polyline; any other segment as itself."""
    if not s.is_spline:
        return [s]
    return [_Seg(s.key, s.name, s.source, p, q) for p, q in zip(s.points, s.points[1:])]


def _meet_any(s: _Seg, t: _Seg, shared: list[Point], eps: float) -> bool:
    """`_meet`, a spline taken as its polyline (the kernel's curve passes
    through the same points; a curve that strays across another segment
    between them is not caught here)."""
    if not (s.is_spline or t.is_spline):
        return _meet(s, t, shared, eps)
    for p in _pieces(s):
        for q in _pieces(t):
            here = [v for v in shared if v in (p.a, p.b) and v in (q.a, q.b)]
            if _meet(p, q, here, eps):
                return True
    return False
```

    `_check_simple` calls `_meet_any` where it called `_meet`.
  - The module docstring gains the step and its stored form.

  In `core/sketch.py`, `_span_of`'s `"path"` branch reads a `"spline"` entry's points (`lo, hi` over `entry[2]`), before the arc branch. Its table row for `Sketch.path` names `spline_through`.

- [ ] **Step 4: Run the core tests;** expect PASS. Then the existing path tests: `uv run pytest tests/core/test_sketch_path.py tests/core/test_sketch.py -q`.

- [ ] **Step 5: Write the failing kernel tests** in `tests/kernel/test_sketch_spline.py`:

```python
"""A path with a spline, evaluated (G1 Task 1, spec §1): one smooth face per
spline named by its key, the curve through its points, the volume, a pocket
cut by it, STEP export, min_wall and rendering. The oracle is a quarter disc:
its arc as a spline through 17 points of the circle, with its end tangents."""
import math
from pathlib import Path

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_BSplineCurve, GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader

from aicad import Box, Extrude, Part, Sketch, build, min_wall, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.export import export
from aicad.kernel.faces import edges_of, faces_of, is_valid, volume
from aicad.kernel.render import render
from tests.kernel.invariants import assert_all_faces_tagged

R, N = 20.0, 17
QUARTER = math.pi * R * R / 4


def quarter():
    pts = [(R * math.cos(math.pi / 2 * i / (N - 1)) * mm, R * math.sin(math.pi / 2 * i / (N - 1)) * mm)
           for i in range(1, N)]
    return (Sketch.path(start=(0 * mm, 0 * mm)).line_to((R * mm, 0 * mm), key="x_edge")
            .spline_through(pts, start_tangent=(0, 1), end_tangent=(-1, 0), key="arc").close(key="y_edge"))


class Quarter(Part):
    def build(self):
        self.body = Extrude(quarter(), 10 * mm)

    def checks(self):
        yield min_wall(1 * mm)


class Pocketed(Part):
    def build(self):
        self.block = Box(50 * mm, 50 * mm, 20 * mm)
        self.pocket = Extrude(quarter().on(self.block.top, offset=(-10 * mm, -10 * mm)), 5 * mm, cut=True)


def test_a_spline_sweeps_one_smooth_face_named_by_its_key():
    p = Quarter()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)
    face = built.faces(p.body.side["arc"]).one().face
    assert BRepAdaptor_Surface(face).GetType() != GeomAbs_Plane
    assert len(faces_of(built.body.shape)) == 5  # start, end, the two flat sides, the spline


def test_the_spline_follows_its_circle():
    p = Quarter()
    face = evaluate(p).faces(p.body.side["arc"]).one().face
    worst, seen = 0.0, 0
    for edge in edges_of(face):
        c = BRepAdaptor_Curve(edge)
        if c.GetType() != GeomAbs_BSplineCurve:
            continue
        seen += 1
        for k in range(201):
            q = c.Value(c.FirstParameter() + (c.LastParameter() - c.FirstParameter()) * k / 200)
            worst = max(worst, abs(math.hypot(q.X(), q.Y()) - R))
    assert seen == 2 and worst < 1e-4


def test_the_volume_is_the_quarter_discs():
    assert volume(evaluate(Quarter()).body.shape) == pytest.approx(QUARTER * 10, rel=1e-5)


def test_a_spline_pocket_cuts_its_area_and_names_its_wall():
    p = Pocketed()
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(50 * 50 * 20 - QUARTER * 5, rel=1e-6)
    assert built.faces(p.pocket.side["arc"]).one()


def _step_volume(path: Path) -> float:
    reader = STEPControl_Reader()
    assert reader.ReadFile(str(path)) == IFSelect_RetDone
    reader.TransferRoots()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(reader.OneShape(), props)
    return props.Mass()


def test_export_min_wall_and_render_work_on_a_spline_face(tmp_path):
    result = build(Quarter())
    assert result.ok, str(result)
    reply = export(result, "step", out_dir=tmp_path)
    assert "error" not in reply, reply
    assert _step_volume(Path(reply["files"][0]["path"])) == pytest.approx(QUARTER * 10, rel=1e-4)
    (view,) = render(result, views=("top",), size=(160, 120))
    assert view.png
```

- [ ] **Step 6: Run them; see them fail:** `uv run pytest tests/kernel/test_sketch_spline.py -q` fails in `_path_edge` (it builds a `"spline"` entry as an arc).

- [ ] **Step 7: Implement the kernel.** In `kernel/sketch.py`:

```python
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.collections import Array1_gp_Vec, HArray1_bool, HArray1_gp_Pnt
from OCP.gp import gp_Vec

_INTERPOLATE_TOL = 1e-7  # mm: points closer than this are one to GeomAPI_Interpolate (the DSL refuses repeats)


def _vec(frame: Frame, d: Point2) -> gp_Vec:
    """An in-plane direction (u, v) as a world vector."""
    return gp_Vec(*(d[0] * a + d[1] * b for a, b in zip(frame.u, frame.v)))


def _spline_edge(frame: Frame, entry: tuple, owner: str) -> TopoDS_Edge:
    """A `"spline"` path segment, `(key, "spline", points, t0, t1)`: the
    B-spline `GeomAPI_Interpolate` makes through its points, with the end
    tangents given (both at once with `Load(t0, t1)`; one alone through the
    per-point form, the other ends unconstrained)."""
    key, _, points, t0, t1 = entry
    pts = HArray1_gp_Pnt(1, len(points))
    for i, p in enumerate(points):
        pts.SetValue(i + 1, _pnt(frame, p))
    interp = GeomAPI_Interpolate(pts, False, _INTERPOLATE_TOL)
    if t0 is not None and t1 is not None:
        interp.Load(_vec(frame, t0), _vec(frame, t1), True)
    elif t0 is not None or t1 is not None:
        tangents, given = Array1_gp_Vec(1, len(points)), HArray1_bool(1, len(points))
        for i in range(1, len(points) + 1):
            tangents.SetValue(i, gp_Vec(0, 0, 0))
            given.SetValue(i, False)
        for i, t in ((1, t0), (len(points), t1)):
            if t is not None:
                tangents.SetValue(i, _vec(frame, t))
                given.SetValue(i, True)
        interp.Load(tangents, given, True)
    interp.Perform()
    if not interp.IsDone():
        raise AicadError(f"{owner}.side[{key}]: the kernel could not interpolate this spline", code="feature-failed")
    return BRepBuilderAPI_MakeEdge(interp.Curve()).Edge()
```

  `_path_edge` returns `_spline_edge(frame, entry, owner)` for `entry[1] == "spline"`, before the line/arc code, and its docstring names the third form. `sketch_face`'s `convex_arcs` already reads arcs only.

- [ ] **Step 8: Run the kernel tests;** expect PASS. Then the neighbours: `uv run pytest tests/kernel/test_sketch_path.py tests/kernel/test_fuzz_path.py tests/core/test_sketch_path.py -q`. Any OCCT misbehaviour met (a failed interpolation, a boolean that does not finish on spline faces, a STEP or mesh fault): an `occt-issues.md` entry, OCCT-040 onward, with its guard.

- [ ] **Step 9: The reference and the specs.**
  - `reference.py`'s `_KEY_NOTES["path"]` lists `.spline_through(points, start_tangent=None, end_tangent=None, key=)` among the steps, with "a spline is one smooth face; no fillet next to it".
  - Regenerate the README's `<!-- features:start -->` section from `aicad.reference.features_markdown()`.
  - Main spec §3.4, the Paths paragraph, gains after `.fillet(r)`: "`.spline_through(points, start_tangent=None, end_tangent=None, key=)` *(G1)* a B-spline through the current point and at least 2 more, ending at the last; tangents are optional (u, v) directions, and without them the kernel's interpolation sets the ends. It is one smooth face; mirror mirrors its points; a fillet next to it is `invalid-sketch`, and so is a tangent arc after one with no `end_tangent`. `invalid-sketch` also for fewer than 2 points, a repeated point, a non-finite value, or a spline crossing itself or another segment (checked as its polyline). The kernel builds it with `GeomAPI_Interpolate`."
  - Run `uv run pytest tests/test_reference.py tests/test_meta.py -q`; expect PASS.

- [ ] **Step 10: The benchmark.** Create `tools/bench_gear_flanks.py`:

```python
"""Benchmark (G1 Task 1, spec §1): a spline-flank gear against the first
probe's polygon gear, for build and boolean time.

    uv run python tools/quiet.py tools/bench_gear_flanks.py

Both versions use the probe's own involute (its `gearmath.half_angle`): a
15-tooth planet and a 42-tooth ring's toothed hole, module 1.2, 25deg,
0.1mm thinning, addendum 0.9m (docs/superpowers/practice/g1-probe). The
polygon version is the probe's (`gear_points`, 8 points per flank); the
spline version draws each flank with one `spline_through` of 12 points and
the tip and root with arcs. It prints, per version, the median of 3 runs of:
the planet's build, the ring's build (its hole cut from a disc), and the
checks a gearbox runs on the meshed pair: `BRepAlgoAPI_Common` and
`BRepExtrema_DistShapeShape` between the planet at (16.2, 0)mm and the ring."""
import math
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "docs/superpowers/practice/g1-probe/project/parts"))
from gearmath import gear_points, half_angle  # noqa: E402  (the probe's maths)
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common  # noqa: E402
from OCP.BRepExtrema import BRepExtrema_DistShapeShape  # noqa: E402
from OCP.gp import gp_Trsf, gp_Vec  # noqa: E402
from OCP.TopLoc import TopLoc_Location  # noqa: E402

from aicad import Extrude, Part, Sketch, mm  # noqa: E402
from aicad.kernel.evaluate import evaluate  # noqa: E402

M, PA, ADD, CUT = 1.2, math.radians(25), 0.9 * 1.2, 0.1
DED = ADD + 0.25 * M
A = M * (42 - 15) / 2  # 16.2mm: the planet-ring centre distance (the sun-planet one too)


def spline_outline(z, ha, hf, t_cut):
    """The probe's outline as a path: per tooth a root arc, a radial line
    where the root is below the base circle, a 12-point spline per flank, a
    tip arc. Tooth 0 on angle 0, counterclockwise."""
    r0 = M * z / 2
    rb, ra, rf = r0 * math.cos(PA), r0 + ha, r0 - hf
    rs = max(rf, rb)
    q = lambda r, a: (r * math.cos(a) * mm, r * math.sin(a) * mm)  # noqa: E731
    hs = half_angle(rs, z, M, PA, t_cut)
    path = Sketch.path(start=q(rf, -2 * math.pi / z + hs))
    for j in range(z):
        c = 2 * math.pi * j / z
        path = path.arc_to(q(rf, c - hs), center=(0 * mm, 0 * mm))
        if rf < rb:
            path = path.line_to(q(rs, c - hs))
        radii = [rs + (ra - rs) * i / 11 for i in range(12)]
        path = path.spline_through([q(r, c - half_angle(r, z, M, PA, t_cut)) for r in radii[1:]])
        path = path.arc_to(q(ra, c + half_angle(ra, z, M, PA, t_cut)), center=(0 * mm, 0 * mm))
        path = path.spline_through([q(r, c + half_angle(r, z, M, PA, t_cut)) for r in reversed(radii[:-1])])
        if rf < rb:
            path = path.line_to(q(rf, c + hs))
    return path.close()


def polygon_outline(z, ha, hf, t_cut):
    return Sketch.polygon(points=[(x * mm, y * mm) for x, y in gear_points(z, M, PA, ha, hf, t_cut)])


def parts(outline):
    class Planet(Part):
        def build(self):
            self.teeth = Extrude(outline(15, ADD, DED, CUT / 2), 8 * mm)

    class Ring(Part):
        def build(self):
            self.body = Extrude(Sketch.circle((M * 21 + DED + 2.4) * mm), 8 * mm)
            self.teeth = Extrude(outline(42, DED, ADD, -CUT / 2).on(self.body.end), cut=True)

    return Planet, Ring


def timed(fn):
    runs = []
    for _ in range(3):
        start = time.perf_counter()
        out = fn()
        runs.append(time.perf_counter() - start)
    return statistics.median(runs), out


def main():
    print("| version | planet build s | ring build s | common s | distance s | distance mm |")
    print("|---|---|---|---|---|---|")
    for name, outline in (("polygon (probe, 8 pts/flank)", polygon_outline), ("spline (12 pts/flank)", spline_outline)):
        planet_cls, ring_cls = parts(outline)
        t_planet, planet = timed(lambda: evaluate(planet_cls()))
        t_ring, ring = timed(lambda: evaluate(ring_cls()))
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(A, 0, 0))
        placed = planet.body.shape.Moved(TopLoc_Location(move))
        t_common, _ = timed(lambda: BRepAlgoAPI_Common(placed, ring.body.shape).Shape())
        t_dist, dist = timed(lambda: BRepExtrema_DistShapeShape(placed, ring.body.shape).Value())
        print(f"| {name} | {t_planet:.3f} | {t_ring:.3f} | {t_common:.3f} | {t_dist:.3f} | {dist:.4f} |")


if __name__ == "__main__":
    main()
```

  Run `uv run python tools/quiet.py tools/bench_gear_flanks.py`. If the probe's maths needs a fix to run as a module (it should not), fix it in the bench only. Paste the table into the G1 spec, after success criterion 1, as a note: `*Benchmark (G1 Task 1, tools/bench_gear_flanks.py, <date>, <machine>): <the table>. <one sentence: which is faster and by how much>.*`

- [ ] **Step 11: Commit:**

```bash
git add src/aicad/core/sketch_path.py src/aicad/core/sketch.py src/aicad/kernel/sketch.py src/aicad/reference.py \
  README.md tests/core/test_sketch_spline.py tests/kernel/test_sketch_spline.py tools/bench_gear_flanks.py \
  docs/superpowers/specs/2026-09-26-aicad-design.md docs/superpowers/specs/2026-10-07-aicad-g1-gears-design.md
git commit -m "G1 Task 1: spline_through on Sketch.path (GeomAPI_Interpolate), its refusals, and the flank benchmark

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

  (add `docs/superpowers/occt-issues.md` if Step 8 added an entry).

---

### Task 2: `GearSpec`, `[fits] gear_backlash`, `bad-gear`, and checks with fixes

**Files:**
- Create: `src/aicad/kits/mech/__init__.py`, `src/aicad/kits/mech/spec.py`, `tests/mech/__init__.py` (empty), `tests/mech/test_spec.py`.
- Modify: `src/aicad/profile.py` (`Profile.gear_backlash`, `load_profile`, `gear_backlash_for`, the module docstring), `src/aicad/checks.py` (`Check.fix`, `Check.note`), `src/aicad/kernel/measure.py` (`_check`), `src/aicad/diagnostics.py` (`bad-gear` in `STOPPING`, commented), `tests/test_profile.py`, main spec §4.2 (`bad-gear`) and §4.4 (`[fits] gear_backlash`).

**Interfaces:**
- *Consumes:* `active_profile`, `Profile` (`aicad.profile`); `Check` (`aicad.checks`); `caller_source` (`aicad.errors`); `require`, `value_text`, `mm`, `deg` (`aicad.core.units`).
- *Produces:*
  - `Profile.gear_backlash: Quantity | None = None` (from `[fits] gear_backlash`, a length ≥ 0; not in `Profile.fits`, whose keys are `fit()` modes).
  - `gear_backlash_for(profile: Profile | None = None) -> Quantity`: the profile's `gear_backlash`, else `0.05*mm` when its process is `"cnc"`, else `0.1*mm`.
  - `Check.fix: str | None` and `Check.note: str | None` (keyword-only, default None): a failed check's message ends `": <fix>"`; a passed check's message is its `note`, else `"passed"`.
  - `mech.GearError(AicadError)`, `code = "bad-gear"`.
  - `mech.GearSpec(...)` as in "Names". Fields: `teeth: int`, `module: Quantity`, `pressure_angle: Quantity`, `shift: float` (resolved), `given_backlash: Quantity | None`, `internal: bool`, `addendum: float`, `dedendum: float`, `root_fillet: Quantity | None` (None: 0.38·module, cut to fit by the profile). Class attribute `kind = "gear"` (so a `spec: mech.GearSpec = ...` annotation makes a Part param, as catalog types do). Properties: `backlash` (resolved now: `given_backlash` or `gear_backlash_for()`), `pitch_d`, `base_d`, `tip_d`, `root_d`, `tooth_thickness`, `space_width`, `top_land` (Quantities), `min_shift: float`, `undercut: bool`, `label: str` (`"12T m1.5mm"`, `" internal"` appended for a ring). Methods: `radii() -> (r, rb, ra, rf)` in mm, `tooth_half_angle(r: float) -> float`, `space_half_angle(r: float) -> float` (radians, r in mm ≥ the base radius), `with_shift(x) -> GearSpec`, `checks(name=None)` (yields `Check`s), `to_plain() -> dict`.
  - `mech.inv(a)`, `mech.inv_inverse(v)`, `mech.check_of(name, ok, measured=None, expected=None, fix=None, note=None) -> Check` (its source the user's line).

- [ ] **Step 1: Write the failing tests** in `tests/mech/test_spec.py`:

```python
"""GearSpec (G1 Task 2, spec §2.1, §2.7): KHK's dimensions, the auto shift,
undercut, tooth thickness and top land, the refusals with their fixes, the
project's gear backlash read when used, and the spec's own checks. Expected
values are KHK's worked examples ("Calculation of gear dimensions",
khkgears.net) or computed here from the formulas in
docs/superpowers/research/research_notes/Gears in CAD systems/engineering_and_printing.md."""
import math

import pytest

from aicad import Part, Extrude, Sketch, build, deg, mm
from aicad.core.units import UnitError
from aicad.kits import mech
from aicad.profile import Profile, using

A20 = math.radians(20)


def inv(a):
    return math.tan(a) - a


def test_a_standard_gear_has_khks_dimensions():
    """KHK's standard spur pair (m 3, 20deg): the 24-tooth gear's d 72, db 67.658, da 78, df 64.5."""
    s = mech.GearSpec(24, 3 * mm)
    assert s.shift == 0.0 and s.undercut is False
    assert s.pitch_d.value == pytest.approx(72.0)
    assert s.base_d.value == pytest.approx(67.658, abs=5e-4)
    assert s.tip_d.value == pytest.approx(78.0)
    assert s.root_d.value == pytest.approx(64.5)


def test_a_shifted_gear_has_khks_root_and_its_own_tip():
    """KHK's profile-shifted pair (m 3, z 12, x 0.6): df1 32.100; the tip is d + 2(1 + x)m, before the pair's
    tip shortening (KHK's da1 44.84 is the pair's)."""
    s = mech.GearSpec(12, 3 * mm, shift=0.6)
    assert s.root_d.value == pytest.approx(32.1)
    assert s.tip_d.value == pytest.approx(36 + 2 * 1.6 * 3)


def test_an_internal_gear_has_khks_dimensions():
    """KHK's internal pair (m 3, ring 24, x 0.5): da2 = d2 - 2(1 - x)m = 69, df2 = 82.5."""
    r = mech.GearSpec(24, 3 * mm, shift=0.5, internal=True, backlash=0 * mm)
    assert r.tip_d.value == pytest.approx(69.0) and r.root_d.value == pytest.approx(82.5)
    assert r.tooth_thickness.value == pytest.approx(math.pi * 3 / 2 - 2 * 0.5 * 3 * math.tan(A20))
    assert r.space_width.value == pytest.approx(math.pi * 3 / 2 + 2 * 0.5 * 3 * math.tan(A20))


def test_auto_shift_removes_undercut_on_a_small_external_gear():
    """Gear Solutions: x = 1 - z sin^2(a) / 2 avoids undercut; 0.298 for 12 teeth at 20deg."""
    s = mech.GearSpec(12, 1.5 * mm)
    assert s.shift == pytest.approx(1 - 12 * math.sin(A20) ** 2 / 2)
    assert s.min_shift == pytest.approx(s.shift) and s.undercut is False
    assert mech.GearSpec(18, 1.5 * mm).shift == 0.0
    assert mech.GearSpec(42, 1.5 * mm, internal=True).shift == 0.0


def test_an_explicit_shift_that_undercuts_is_bad_gear_naming_both_fixes():
    with pytest.raises(mech.GearError) as exc:
        mech.GearSpec(12, 1 * mm, shift=0)
    err = exc.value
    assert err.code == "bad-gear" and err.source.startswith(__file__)
    assert err.message == ('a 12-tooth gear at module 1mm undercuts at shift 0: shift="auto" applies 0.30 '
                           '(or give shift >= 0.30), or use 16+ teeth')


def test_a_slight_undercut_is_accepted_as_khks_own_examples_do():
    assert mech.GearSpec(16, 3 * mm, shift=0).undercut is False  # KHK's internal-pair pinion is 16 teeth, unshifted
    assert mech.GearSpec(17, 1 * mm, shift=0).undercut is False


def test_tooth_thickness_and_top_land_are_thinned_by_the_backlash():
    s = mech.GearSpec(12, 1.2 * mm, backlash=0.1 * mm)
    m, x = 1.2, s.shift
    thick = math.pi * m / 2 + 2 * x * m * math.tan(A20) - 0.1
    assert s.tooth_thickness.value == pytest.approx(thick)
    r, rb, ra = 12 * m / 2, 12 * m / 2 * math.cos(A20), 12 * m / 2 + (1 + x) * m
    land = 2 * ra * (thick / (2 * r) + inv(A20) - inv(math.acos(rb / ra)))
    assert s.top_land.value == pytest.approx(land)
    assert s.top_land.value == pytest.approx(0.40, abs=0.01)  # the research's figure for the probe's sun


@pytest.mark.parametrize("kwargs, words", [
    (dict(teeth=5, module=1 * mm), "at least 6"),
    (dict(teeth=12.0, module=1 * mm), "whole number"),
    (dict(teeth=20, module=0 * mm), "more than 0mm"),
    (dict(teeth=20, module=1 * mm, pressure_angle=35 * deg), "14.5deg to 30deg"),
    (dict(teeth=20, module=1 * mm, backlash=-0.1 * mm), "backlash"),
    (dict(teeth=20, module=1 * mm, dedendum=0.9), "dedendum"),
    (dict(teeth=12, module=1 * mm, shift=1.2), "pointed"),
    (dict(teeth=20, module=1 * mm, shift="lots"), "shift"),
    (dict(teeth=20, module=1 * mm, root_fillet=-1 * mm), "root_fillet"),
])
def test_bad_specs_are_bad_gear_at_the_line(kwargs, words):
    with pytest.raises(mech.GearError) as exc:
        mech.GearSpec(**kwargs)
    assert exc.value.code == "bad-gear" and exc.value.source.startswith(__file__)
    assert words in exc.value.message, exc.value.message


def test_a_module_that_is_not_a_length_is_unit_mismatch():
    with pytest.raises(UnitError):
        mech.GearSpec(20, 1.5)


def test_the_backlash_is_the_projects_when_used():
    s = mech.GearSpec(20, 1 * mm)
    assert s.given_backlash is None and s.backlash == 0.1 * mm
    with using(Profile(process="cnc")):
        assert s.backlash == 0.05 * mm
    with using(Profile(process="fdm", gear_backlash=0.15 * mm)):
        assert s.backlash == 0.15 * mm
    assert mech.GearSpec(20, 1 * mm, backlash=0.2 * mm).backlash == 0.2 * mm


class Wheel(Part):
    spec: mech.GearSpec = mech.GearSpec(20, 1 * mm)

    def build(self):
        self.body = Extrude(Sketch.circle(self.spec.root_d / 2), 3 * mm)


def test_the_tree_shows_the_backlash_used_and_where_it_came_from():
    result = build(Wheel(), Profile(process="cnc"))
    spec = result.tree["params"]["spec"]
    assert spec["backlash"] == {"value": 0.05, "unit": "mm"} and spec["backlash_from"] == "project"
    assert spec["teeth"] == 20 and spec["shift"] == 0.0


def test_the_specs_checks_on_fdm():
    with using(Profile(process="fdm")):
        checks = list(mech.GearSpec(12, 0.8 * mm).checks())
    module = next(c for c in checks if "module" in c.label)
    assert module.ok and module.note.startswith("warning")
    land = next(c for c in checks if "top land" in c.label)
    assert not land.ok and "fewer, larger teeth" in land.fix
    assert next(c for c in checks if "undercut" in c.label).ok
    assert all(c.source.startswith(__file__) for c in checks)


def test_a_bad_spec_at_module_level_is_bad_gear_at_its_line(tmp_path):
    from aicad import build_file

    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "g.py").write_text(
        "from aicad import Box, Part, mm\nfrom aicad.kits import mech\n\nSUN = mech.GearSpec(12, 1 * mm, shift=0)\n\n\n"
        "class G(Part):\n    def build(self):\n        self.body = Box(1 * mm, 1 * mm, 1 * mm)\n")
    result = build_file("parts/g.py", root=tmp_path)
    [error] = result.diagnostics
    assert error.code == "bad-gear" and error.source.endswith("g.py:4")
```

  In `tests/test_profile.py`, add:

```python
def test_gear_backlash_defaults_by_process_and_reads_from_fits(tmp_path):
    from aicad.profile import gear_backlash_for

    assert gear_backlash_for(Profile()) == 0.1 * mm
    assert gear_backlash_for(Profile(process="fdm")) == 0.1 * mm
    assert gear_backlash_for(Profile(process="cnc")) == 0.05 * mm
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n[fits]\ngear_backlash = "0.15mm"\n')
    p = load_profile(tmp_path / "project.toml")
    assert p.gear_backlash == 0.15 * mm and gear_backlash_for(p) == 0.15 * mm
    assert "gear_backlash" not in p.fits  # the fits are fit() modes


def test_a_negative_gear_backlash_is_bad_profile(tmp_path):
    (tmp_path / "project.toml").write_text('[fits]\ngear_backlash = "-0.1mm"\n')
    with pytest.raises(ProfileError) as exc:
        load_profile(tmp_path / "project.toml")
    assert exc.value.path == "fits.gear_backlash"
```

  (use the file's existing imports of `Profile`, `load_profile`, `ProfileError`, `mm`, `pytest`; add what is missing).

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_spec.py tests/test_profile.py -q` fails on `ModuleNotFoundError: aicad.kits.mech` and the missing profile field.

- [ ] **Step 3: Implement the profile.** `Profile` gains `gear_backlash: Quantity | None = None`, after `fits`. In `load_profile`'s `[fits]` loop, `gear_backlash` is parsed apart (`_parse_quantity(raw, "length", ...)`; below 0 is `bad-profile` at `fits.gear_backlash`, "a gear's backlash is 0mm or more (0.1mm suits FDM)") into `kwargs["gear_backlash"]`, never into `fits`; the unknown-key message lists `gear_backlash` too. Then:

```python
def gear_backlash_for(profile: "Profile | None" = None) -> Quantity:
    """The per-gear backlash (tooth thinning at the pitch circle, summed per
    mesh; G1 spec §2.7): `[fits] gear_backlash`, else 0.1mm (FDM: Sovol 0.1 to
    0.2 per gear, Product Design Online 0.15) or 0.05mm for CNC (typical).
    aicad has no resin process; SLS and "none" take the FDM value. Reading
    it through the profile records the read, so a part's cache key holds it."""
    p = profile if profile is not None else active_profile()
    if p.gear_backlash is not None:
        return p.gear_backlash
    return 0.05 * mm if p.process == "cnc" else 0.1 * mm
```

  The module docstring's `[fits]` line names `gear_backlash`.

- [ ] **Step 4: Implement `Check.fix` and `Check.note`.** In `aicad/checks.py`, `Check` gains `fix: str | None = field(default=None, kw_only=True)` and `note: str | None = field(default=None, kw_only=True)`. In `kernel/measure.py`:

```python
def _check(node: Built, decl: Check) -> CheckResult:
    if decl.ok:
        return _result(node, decl, PASS, decl.note or "passed", decl.measured, decl.expected)
    parts = []
    if decl.measured is not None:
        parts.append(f"measured {_text(decl.measured)}")
    if decl.expected is not None:
        parts.append(f"expected {_text(decl.expected)}")
    message = ", ".join(parts) or "failed"
    return _result(node, decl, FAIL, f"{message}: {decl.fix}" if decl.fix else message, decl.measured,
                   decl.expected)
```

- [ ] **Step 5: Implement `mech/spec.py`.** The core (fill every validation listed in the test, each a `GearError` at `caller_source()` naming the fix):

```python
"""`GearSpec` (G1 spec §2.1): one gear as a value, no geometry. Pure Python."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.checks import Check
from aicad.core.units import Quantity, deg, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.profile import active_profile, gear_backlash_for

# A shift this far (in modules) below the undercut limit is a slight undercut, accepted: 16 teeth unshifted at 20deg,
# as KHK's own internal-pair example uses (Gear Solutions: "16 teeth or less can be usable").
UNDERCUT_SLACK = 0.07
ROOT_FILLET = 0.38  # of the module, the default root fillet (FreeCAD; Sovol 0.3 to 0.5m)


class GearError(AicadError):
    """A GearSpec, Mesh or Planetary refused at its line, with the fix (`bad-gear`)."""

    code = "bad-gear"


def inv(a: float) -> float:
    """The involute function, tan a - a (radians)."""
    return math.tan(a) - a


def inv_inverse(v: float) -> float:
    """The angle a in (0, pi/2) with inv(a) = v > 0, by Newton's method from (3v)^(1/3)."""
    a = (3 * v) ** (1 / 3)
    for _ in range(60):
        step = (math.tan(a) - a - v) / math.tan(a) ** 2
        a -= step
        if abs(step) < 1e-15:
            break
    return a


def check_of(name: str, ok: bool, measured=None, expected=None, fix: str | None = None,
             note: str | None = None) -> Check:
    """A kit's analytic check at the user's line (`yield from gb.checks()`)."""
    return Check(bool(ok), measured, expected, name=name, source=caller_source(), fix=fix, note=note)


@dataclass(frozen=True, init=False)
class GearSpec:
    """One involute spur gear: teeth, module, pressure angle, profile shift,
    backlash, internal or not, and the tooth-depth coefficients. KHK's
    dimensions (spec §2.1); every geometry, placement and check reads it."""

    kind: ClassVar[str] = "gear"  # a Part param type, as catalog items are (`core.part` reads `kind`)

    teeth: int
    module: Quantity
    pressure_angle: Quantity
    shift: float
    given_backlash: Quantity | None
    internal: bool
    addendum: float
    dedendum: float
    root_fillet: Quantity | None

    def __init__(self, teeth, module, pressure_angle=20 * deg, shift="auto", backlash=None, internal=False,
                 addendum=1.0, dedendum=1.25, root_fillet=None):
        source = caller_source()
        ...  # validate each argument (the test's table), then:
        x = (0.0 if internal else self._min_shift(teeth, addendum, pressure_angle)) if shift == "auto" else float(shift)
        for name, value in (("teeth", teeth), ("module", module), ("pressure_angle", pressure_angle), ("shift", x),
                            ("given_backlash", backlash), ("internal", bool(internal)),
                            ("addendum", float(addendum)), ("dedendum", float(dedendum)),
                            ("root_fillet", root_fillet)):
            object.__setattr__(self, name, value)
        if self.undercut:
            raise GearError(self._undercut_message(), source=source)
        if self.top_land.value <= 0:
            raise GearError(f"{self.label} has pointed teeth: its top land is {self.top_land}; less shift "
                            f"(shift={self.shift:.2f} now), a smaller addendum, or more teeth", source=source)

    @staticmethod
    def _min_shift(teeth, addendum, pressure_angle) -> float:
        a = math.radians(pressure_angle.value)
        return max(0.0, addendum - teeth * math.sin(a) ** 2 / 2)

    def radii(self) -> tuple[float, float, float, float]:
        """(reference, base, tip, root) radii in mm."""
        m, a = self.module.value, math.radians(self.pressure_angle.value)
        r = self.teeth * m / 2
        if self.internal:
            return r, r * math.cos(a), r - (self.addendum - self.shift) * m, r + (self.dedendum + self.shift) * m
        return r, r * math.cos(a), r + (self.addendum + self.shift) * m, r - (self.dedendum - self.shift) * m

    @property
    def backlash(self) -> Quantity:
        """The tooth thinning in force: the one given, else the project's `[fits] gear_backlash` (read now)."""
        return self.given_backlash if self.given_backlash is not None else gear_backlash_for()

    @property
    def tooth_thickness(self) -> Quantity:
        m, a = self.module.value, math.radians(self.pressure_angle.value)
        sign = -1 if self.internal else 1
        return (math.pi * m / 2 + sign * 2 * self.shift * m * math.tan(a) - self.backlash.value) * mm

    @property
    def space_width(self) -> Quantity:
        return math.pi * self.module.value * mm - self.tooth_thickness

    def tooth_half_angle(self, r: float) -> float:
        """Half the angle a tooth spans at radius r mm (radians); r at least the base radius."""
        if self.internal:
            return math.pi / self.teeth - self.space_half_angle(r)
        ref, rb, _, _ = self.radii()
        a = math.radians(self.pressure_angle.value)
        return self.tooth_thickness.value / (2 * ref) + inv(a) - inv(math.acos(min(1.0, rb / r)))

    def space_half_angle(self, r: float) -> float:
        if not self.internal:
            return math.pi / self.teeth - self.tooth_half_angle(r)
        ref, rb, _, _ = self.radii()
        a = math.radians(self.pressure_angle.value)
        return self.space_width.value / (2 * ref) + inv(a) - inv(math.acos(min(1.0, rb / r)))

    @property
    def top_land(self) -> Quantity:
        ra = self.radii()[2]
        return 2 * ra * self.tooth_half_angle(max(ra, self.radii()[1])) * mm
    # pitch_d, base_d, tip_d, root_d: 2 * radii() as Quantities; min_shift; undercut:
    # not self.internal and self.shift < self.min_shift - UNDERCUT_SLACK; label; with_shift; to_plain; checks
```

  `_undercut_message()` gives exactly the test's text: `a {z}-tooth gear at module {m} undercuts at shift {x:g}: shift="auto" applies {min:.2f} (or give shift >= {min:.2f}), or use {n}+ teeth`, with `n = ceil(2 (h_a - UNDERCUT_SLACK) / sin²α)`.
  `with_shift(x)` returns `GearSpec(self.teeth, self.module, self.pressure_angle, x, self.given_backlash, self.internal, self.addendum, self.dedendum, self.root_fillet)`.
  `to_plain()` returns `{"teeth", "module", "pressure_angle", "shift", "backlash" (resolved), "backlash_from" ("given" | "project"), "internal", "addendum", "dedendum", "root_fillet" (None reads 0.38·module)}`.
  `checks(name=None)` yields, labelled `f"{name or self.label}: ..."`:
  - `no undercut` (fails with the undercut message as fix);
  - `top land`: on an FDM project (`active_profile().process == "fdm"`) at least the profile's `nozzle` (`expected=">= 0.4mm (one extrusion width, typical)"`), else more than 0mm; fix `"fewer, larger teeth (a larger module), or less shift; the top land is the tip's width after the backlash"`;
  - on FDM only, `module at least 1mm`: always passes; below 1mm its note is `"warning: module 0.8mm is under 1mm, the FDM floor for a well-calibrated printer (Sovol); 1.5 to 2mm suits a 0.4mm nozzle"`.

  `mech/__init__.py` exports `GearSpec`, `GearError`, `inv`, `inv_inverse`, `check_of` and has the kit's docstring (spec §2, "Pure Python: never imports OCP or `aicad.kernel`").

- [ ] **Step 6: Codes and spec.** `bad-gear` goes in `STOPPING` with the comment `# a GearSpec, Mesh or Planetary refused at its line, with the fix (G1, aicad.kits.mech)`. Main spec §4.2, "Errors from values and inputs", gains: `` - `bad-gear` (error): a `GearSpec`, `Mesh` or `Planetary` (`aicad.kits.mech`) refused at its line, naming the fix: a tooth count under 6 or not whole, a module of 0 or less, a pressure angle outside 14.5deg to 30deg, undercut at an explicit shift, pointed teeth, two gears that cannot mesh, tooth counts that cannot form a planetary set (with the nearest valid sets) *(G1)* ``. §4.4's `[fits]` block gains `gear_backlash = "0.1mm"   # per gear, thinned at the pitch circle (G1)`, and its bullet: "`gear_backlash` is each gear's tooth thinning at the pitch circle, summed per mesh; default 0.1mm, 0.05mm for `cnc` *(G1)*".

- [ ] **Step 7: Run** `uv run pytest tests/mech/test_spec.py tests/test_profile.py tests/test_meta.py tests/test_errors.py tests/kernel/test_checks.py -q`; expect PASS.

- [ ] **Step 8: Commit:**

```bash
git add src/aicad/kits/mech/__init__.py src/aicad/kits/mech/spec.py src/aicad/profile.py src/aicad/checks.py \
  src/aicad/kernel/measure.py src/aicad/diagnostics.py tests/mech/__init__.py tests/mech/test_spec.py tests/test_profile.py \
  docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "G1 Task 2: GearSpec (KHK dimensions, auto shift, undercut, top land, bad-gear), [fits] gear_backlash, checks with fixes

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Tooth profiles: `gear_sketch` and `ring_sketch`

**Files:**
- Create: `src/aicad/kits/mech/tooth.py`, `tests/mech/gears.py` (test parts shared by Tasks 3–6), `tests/mech/test_tooth.py`, `tools/render_gear_profiles.py`.
- Modify: `src/aicad/kits/mech/__init__.py` (export `gear_sketch`, `ring_sketch`).

**Interfaces:**
- *Consumes:* `GearSpec.radii()`, `.tooth_half_angle(r)`, `.space_half_angle(r)`, `.root_fillet`, `GearError`, `inv` (Task 2); `Sketch.path`, `spline_through`, `arc_to(center=)` (Task 1).
- *Produces:*
  - `gear_sketch(spec) -> Sketch`: an external gear's closed outline, centred on the origin, tooth k centred at 360k/z deg (tooth 0 on +u). Keys per tooth k, counterclockwise: `root_k` (the root arc before tooth k), `fillet_k_cw`, `radial_k_cw` (only when the root is below the base circle), `flank_k_cw` (spline), `tip_k`, `flank_k_ccw`, `radial_k_ccw`, `fillet_k_ccw`. `cw`/`ccw`: the flank on the clockwise or counterclockwise side of the tooth.
  - `ring_sketch(spec) -> Sketch`: an internal gear's toothed hole (the region to cut from a disc), tooth space k centred at 360k/z (space 0 on +u). Keys per space k: `tip_k` (the ring tooth's tip arc on the space's clockwise side), `radial_k_cw` (only when the ring's tip is inside its base circle), `flank_k_cw`, `fillet_k_cw`, `root_k` (the space's floor), `fillet_k_ccw`, `flank_k_ccw`, `radial_k_ccw`.
  - `involute(rb, t, centre, base_half, side) -> (u, v)`: the flank point at roll angle t of a lobe centred at `centre` with half-angle `base_half` at the base circle; `side` −1 its clockwise flank, +1 its counterclockwise one.
  - `FLANK_POINTS = 12`, `FILLET_FIT = 0.9`, `SELF_TEST_TOL = 1e-6`.
  - `tests/mech/gears.py`: `Gear(Part)` (`spec: mech.GearSpec`, `width: Length = 5*mm`; `Extrude(gear_sketch(spec), width)`), `Ring(Part)` (a disc of `spec.root_d + 10mm` with `ring_sketch(spec)` cut through from its `end`), `distance(result, a, b) -> float` (`BRepExtrema_DistShapeShape` between two children's placed shapes).

**Design:**
- **Points.** Each flank is 12 exact involute points, evenly spaced in radius from the flank's start radius r_s to its end, with the exact unit tangents at both ends passed to `spline_through`. The point at roll angle t = √((r/r_b)² − 1): radius r_b√(1 + t²), polar angle `centre + side·(base_half − (t − atan t))`. The unit tangent, outward, is (ê_r − side·t·ê_θ)/√(1 + t²) at the point's polar angle (radial at t = 0). Planning measured a 12-point spline within 0.002mm of the involute at module 2 (even radius spacing; even roll-angle spacing gave 0.0065mm near the tip).
- **External gear** (ψ the tooth half-angle, r_s = max(r_b, r_t), r_t = √((r_f + ρ)² − ρ²), γ = asin(ρ/(r_f + ρ)), β = φ_k − ψ(r_s)):
  1. `root_k`: the root circle, counterclockwise about the origin, to polar(r_f, β − γ);
  2. `fillet_k_cw`: about polar(r_f + ρ, β − γ), clockwise (`ccw=False`), to polar(r_t, β): tangent to the root circle and to the radial line;
  3. `radial_k_cw`: a line to polar(r_s, β), when r_s > r_t;
  4. `flank_k_cw`: the spline out to r_a;
  5. `tip_k`: the tip circle, counterclockwise, to φ_k + ψ(r_a);
  6. the mirror image down the counterclockwise side (`flank_k_ccw`, `radial_k_ccw`, `fillet_k_ccw`, which ends on the root circle at φ_k + ψ(r_s) + γ).

  The path starts at tooth z−1's last point, polar(r_f, −2π/z + ψ(r_s) + γ), and `close()` finds it back there.
- **Ring (the hole):** lobes are the spaces, η the space half-angle, r_i the ring's tip radius (inner), r_o its root (outer), r_s = max(r_b, r_i). Per space k: `tip_k` (the circle r_i, counterclockwise, to φ_k − η(r_s)); `radial_k_cw` (up to r_b, when r_i < r_b); `flank_k_cw` (the spline out to the fillet's tangent point); `fillet_k_cw` (counterclockwise: the hole's convex corner); `root_k` (the circle r_o, counterclockwise); then mirrored down the other side.
  - The fillet's tangent point is found by bisection on the roll angle t: the centre c(t) = P(t) + ρ·N(t), N = −(side·ê_θ + t·ê_r)/√(1 + t²) (the normal into the space), until |c| = r_o − ρ. The root's tangent point is c·r_o/|c|.
- **Root fillet** ρ: `spec.root_fillet`, else 0.38·module. The largest that fits is found by bisection: the fillet's centre must stay on its side of the space's (external) or lobe's (ring) centre line. A defaulted fillet is cut to `FILLET_FIT` of that, silently. A given one over it is `GearError` at the `gear_sketch`/`ring_sketch` line: `root_fillet 1mm does not fit the 15-tooth gear's tooth space: at most 0.62mm (or leave it out: 0.38m, cut to fit)`. ρ = 0 draws no fillet.
- **Self-test** (spec §2.2), every flank point before drawing: the normal to the involute through P, its direction from a central difference of `involute` in t (h = 1e-5), passes at r_b from the centre within 1e-6mm (`|P · d| / |d|`). The point at t = 0 is skipped. A failure is `AicadError(code="error")` (an aicad bug): `gear profile self-test: flank_3_cw's normal passes 14.0956mm from the centre, not the base radius 14.0954mm`.
- **Refusals:** an internal spec passed to `gear_sketch`, or an external one to `ring_sketch`, is `bad-gear` naming the other function.

- [ ] **Step 1: Write the test parts** in `tests/mech/gears.py`:

```python
"""Test parts for the gear tests (G1 Tasks 3-6): a gear, a ring, and the
distance between two placed children, measured by OCCT directly."""
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from aicad import Extrude, Length, Part, Sketch, mm
from aicad.kits import mech


class Gear(Part):
    spec: mech.GearSpec = mech.GearSpec(20, 1.5 * mm)
    width: Length = 5 * mm

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(self.spec), self.width)


class Ring(Part):
    spec: mech.GearSpec = mech.GearSpec(60, 1.5 * mm, internal=True)
    width: Length = 5 * mm

    def build(self):
        self.body = Extrude(Sketch.circle(self.spec.root_d / 2 + 5 * mm), self.width)
        self.teeth = Extrude(mech.ring_sketch(self.spec).on(self.body.end), cut=True)


def distance(result, a: str, b: str) -> float:
    d = BRepExtrema_DistShapeShape(result.built.children[a].shape, result.built.children[b].shape)
    return d.Value()
```

- [ ] **Step 2: Write the failing tests** in `tests/mech/test_tooth.py`:

```python
"""Tooth profiles (G1 Task 3, spec §2.2): a tooth on +u, a ring's space on +u,
12 exact involute points per flank (checked against the tooth thickness, so
the backlash's sign too), tangent fillets, the self-test, and the built
splines within 0.005mm of the involute."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_BSplineCurve

from aicad import mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import centroid, edges_of, is_valid
from aicad.kits import mech
from tests.mech.gears import Gear, Ring

A20 = math.radians(20)


def inv(a):
    return math.tan(a) - a


def seg(sketch, key):
    return next(e for e in sketch.dims["segments"] if e[0] == key)


def arc_length(entry):
    (a, _, b), c, r = entry[2], entry[3], entry[4]
    turn = (math.atan2(b[1] - c[1], b[0] - c[0]) - math.atan2(a[1] - c[1], a[0] - c[0])) % (2 * math.pi)
    return r * (turn if entry[5] else 2 * math.pi - turn)


def test_an_external_gear_has_a_tooth_on_plus_u():
    s = mech.GearSpec(12, 2 * mm)
    tip = seg(mech.gear_sketch(s), "tip_0")
    mid = tip[2][1]
    assert math.atan2(mid[1], mid[0]) == pytest.approx(0.0, abs=1e-12)
    assert math.hypot(*mid) == pytest.approx(s.tip_d.value / 2)


def test_a_ring_has_a_space_on_plus_u():
    s = mech.GearSpec(42, 2 * mm, internal=True)
    root = seg(mech.ring_sketch(s), "root_0")
    mid = root[2][1]
    assert math.atan2(mid[1], mid[0]) == pytest.approx(0.0, abs=1e-12)
    assert math.hypot(*mid) == pytest.approx(s.root_d.value / 2)


@pytest.mark.parametrize("make, side", [("external", -1), ("external", +1), ("internal", -1), ("internal", +1)])
def test_every_flank_is_12_points_on_the_involute_of_its_thickness(make, side):
    """Each point P on the flank of lobe k satisfies: polar(P) + side * inv(acos(rb/|P|)) = 360k/z + side *
    half-angle at the base circle, the half-angle from KHK's tooth (or space) thickness thinned by the backlash."""
    internal = make == "internal"
    z, m, b = (42, 1.5, 0.1) if internal else (15, 1.5, 0.1)
    s = mech.GearSpec(z, m * mm, internal=internal, backlash=b * mm)
    r, rb = z * m / 2, z * m / 2 * math.cos(A20)
    if internal:
        width = math.pi * m / 2 + 2 * s.shift * m * math.tan(A20) + b  # the space widens
    else:
        width = math.pi * m / 2 + 2 * s.shift * m * math.tan(A20) - b  # the tooth thins
    base_half = width / (2 * r) + inv(A20)
    sketch = mech.ring_sketch(s) if internal else mech.gear_sketch(s)
    for k in (0, 7):
        entry = seg(sketch, f"flank_{k}_{'cw' if side < 0 else 'ccw'}")
        assert entry[1] == "spline" and len(entry[2]) == 12
        for p in entry[2]:
            got = math.atan2(p[1], p[0]) + side * inv(math.acos(min(1.0, rb / math.hypot(*p))))
            want = 2 * math.pi * k / z + side * base_half
            assert math.remainder(got - want, 2 * math.pi) == pytest.approx(0.0, abs=1e-9)


def test_backlash_thins_an_external_tooth_and_widens_a_ring_space():
    thin, full = (mech.gear_sketch(mech.GearSpec(20, 2 * mm, backlash=b * mm)) for b in (0.2, 0))
    assert arc_length(seg(thin, "tip_0")) < arc_length(seg(full, "tip_0"))
    wide, tight = (mech.ring_sketch(mech.GearSpec(40, 2 * mm, internal=True, backlash=b * mm, root_fillet=0 * mm))
                   for b in (0.2, 0))
    assert arc_length(seg(wide, "root_0")) > arc_length(seg(tight, "root_0"))  # the space's floor
    assert arc_length(seg(wide, "tip_0")) < arc_length(seg(tight, "tip_0"))  # the ring tooth's tip


def test_the_external_root_fillet_is_tangent_to_the_root_circle_and_the_radial_line():
    s = mech.GearSpec(15, 2 * mm)  # its root circle is inside its base circle
    sketch = mech.gear_sketch(s)
    fillet = seg(sketch, "fillet_0_cw")
    c, rho = fillet[3], fillet[4]
    assert rho == pytest.approx(0.38 * 2)
    assert math.hypot(*c) == pytest.approx(s.root_d.value / 2 + rho)
    q = seg(sketch, "radial_0_cw")[2][1]
    assert abs(c[0] * q[1] - c[1] * q[0]) / math.hypot(*q) == pytest.approx(rho)


def test_the_ring_fillet_is_tangent_to_its_root_circle_and_its_flank():
    s = mech.GearSpec(42, 2 * mm, internal=True)
    sketch = mech.ring_sketch(s)
    c, rho = seg(sketch, "fillet_0_cw")[3], seg(sketch, "fillet_0_cw")[4]
    assert 0 < rho <= 0.38 * 2
    assert math.hypot(*c) == pytest.approx(s.root_d.value / 2 - rho)
    rb, half = s.radii()[1], s.space_half_angle(s.radii()[1])

    def flank(t):  # the space's clockwise flank, written out
        rr, a = rb * math.hypot(1, t), -(half - (t - math.atan(t)))
        return rr * math.cos(a), rr * math.sin(a)

    t_top = math.sqrt((s.radii()[3] / rb) ** 2 - 1)
    nearest = min(math.dist(c, flank(t_top * i / 20000)) for i in range(20001))
    assert nearest == pytest.approx(rho, abs=1e-5)


def test_a_given_root_fillet_too_big_is_bad_gear():
    with pytest.raises(mech.GearError) as exc:
        mech.gear_sketch(mech.GearSpec(15, 2 * mm, root_fillet=3 * mm))
    assert "does not fit" in exc.value.message and exc.value.source.startswith(__file__)


def test_the_wrong_sketch_for_the_gear_is_bad_gear():
    with pytest.raises(mech.GearError) as exc:
        mech.gear_sketch(mech.GearSpec(42, 2 * mm, internal=True))
    assert "ring_sketch" in exc.value.message


def test_the_self_test_catches_a_flank_that_is_not_an_involute(monkeypatch):
    from aicad.kits.mech import tooth

    real = tooth.involute
    monkeypatch.setattr(tooth, "involute", lambda rb, t, c, h, side: real(rb, t, c + 1e-3 * t, h, side))
    with pytest.raises(Exception) as exc:  # an aicad bug: AicadError, code "error"
        mech.gear_sketch(mech.GearSpec(15, 2 * mm))
    assert exc.value.code == "error" and "self-test" in exc.value.message


def test_a_gear_builds_one_face_per_flank():
    p = Gear(spec=mech.GearSpec(12, 1.5 * mm))
    built = evaluate(p)
    assert is_valid(built.body.shape)
    for k in range(12):
        for side in ("cw", "ccw"):
            assert built.faces(p.teeth.side[f"flank_{k}_{side}"]).one()


def test_a_rings_space_is_on_plus_x_in_its_parts_frame():
    p = Ring(spec=mech.GearSpec(42, 1.5 * mm, internal=True))
    built = evaluate(p)
    assert is_valid(built.body.shape)
    c = centroid(built.faces(p.teeth.side["root_0"]).one().face)
    assert c[0] > 0 and abs(c[1]) < 1e-6


def test_the_built_flank_is_the_involute_within_5um():
    s = mech.GearSpec(15, 2 * mm)
    p = Gear(spec=s)
    face = evaluate(p).faces(p.teeth.side["flank_0_cw"]).one().face
    rb, half = s.radii()[1], s.tooth_half_angle(s.radii()[1])
    worst = 0.0
    for edge in edges_of(face):
        curve = BRepAdaptor_Curve(edge)
        if curve.GetType() != GeomAbs_BSplineCurve:
            continue
        for k in range(101):
            q = curve.Value(curve.FirstParameter() + (curve.LastParameter() - curve.FirstParameter()) * k / 100)
            rr = math.hypot(q.X(), q.Y())
            want = -half + inv(math.acos(min(1.0, rb / rr)))  # the clockwise flank's polar angle at that radius
            worst = max(worst, rr * abs(math.remainder(math.atan2(q.Y(), q.X()) - want, 2 * math.pi)))
    assert worst < 0.005
```

- [ ] **Step 3: Run them; see them fail:** `uv run pytest tests/mech/test_tooth.py -q` fails on the missing `gear_sketch`.

- [ ] **Step 4: Implement `mech/tooth.py`** as designed. The point generator and its self-test:

```python
def involute(rb: float, t: float, centre: float, base_half: float, side: int) -> tuple[float, float]:
    """The flank point at roll angle t (radians) of a lobe (a tooth, or a ring's space) centred at angle `centre`
    whose half-angle at the base circle is `base_half`: side -1 its clockwise flank, +1 its counterclockwise one."""
    r = rb * math.hypot(1.0, t)
    a = centre + side * (base_half - (t - math.atan(t)))
    return (r * math.cos(a), r * math.sin(a))


def _tangent(p: tuple[float, float], t: float, side: int) -> tuple[float, float]:
    """The unit tangent, outward, at flank point p of roll angle t: (e_r - side t e_theta) / sqrt(1 + t^2)."""
    a = math.atan2(p[1], p[0])
    er, et = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    k = math.hypot(1.0, t)
    return ((er[0] - side * t * et[0]) / k, (er[1] - side * t * et[1]) / k)


def _self_test(rb, t, centre, base_half, side, key):
    if t == 0:
        return
    h = 1e-5
    p = involute(rb, t, centre, base_half, side)
    a, b = involute(rb, t + h, centre, base_half, side), involute(rb, t - h, centre, base_half, side)
    d = (a[0] - b[0], a[1] - b[1])
    passes = abs(p[0] * d[0] + p[1] * d[1]) / math.hypot(*d)
    if abs(passes - rb) > SELF_TEST_TOL:
        raise AicadError(f"gear profile self-test: {key}'s normal passes {passes:.7f}mm from the centre, not the base "
                         f"radius {rb:.7f}mm (an aicad bug)", code="error")
```

  Draw each outline with the path builder (`arc_to(..., center=(0*mm, 0*mm))` for the circles, `arc_to(..., center=c, ccw=...)` for the fillets, `line_to` for the radial lines, `spline_through(points[1:], start_tangent=..., end_tangent=...)` for the flanks), points in mm wrapped as `(u * mm, v * mm)`, each segment keyed as in Interfaces. A flank drawn inward (the counterclockwise side of an external tooth; the counterclockwise side of a ring's space) has its points reversed and its tangents negated.

- [ ] **Step 5: Run the tests;** expect PASS: `uv run pytest tests/mech/test_tooth.py -q`. A 51-tooth ring's sketch should record in well under a second; if `_check_simple` is slow, profile it before changing anything else.

- [ ] **Step 6: The renders.** Create `tools/render_gear_profiles.py`: it builds `Gear(spec=GearSpec(12, 2mm))` and `Ring(spec=GearSpec(42, 2mm, internal=True))` (importing `tests.mech.gears`), renders each `top` view at 800×800 with `aicad.kernel.render.render`, and writes `docs/superpowers/practice/g1-renders/external-12-top.png` and `ring-42-top.png`. Run `uv run python tools/quiet.py tools/render_gear_profiles.py` and look at both images: a tooth on +x, a ring space on +x, fillets at the roots, no facets.

- [ ] **Step 7: Commit:**

```bash
git add src/aicad/kits/mech/tooth.py src/aicad/kits/mech/__init__.py tests/mech/gears.py tests/mech/test_tooth.py \
  tools/render_gear_profiles.py docs/superpowers/practice/g1-renders/
git commit -m "G1 Task 3: gear_sketch and ring_sketch: 12-point involute splines, tangent root fillets, the self-test

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: `Mesh`, and `Part.at(pose)`

**Files:**
- Create: `src/aicad/kits/mech/mesh.py`, `tests/mech/test_mesh.py`, `tests/core/test_at_pose.py`.
- Modify: `src/aicad/kits/mech/__init__.py` (export `Mesh`, `planar_motion`), `src/aicad/core/part.py` (`Part.at`), main spec §3.3 (the `.at()` line).

**Interfaces:**
- *Consumes:* `GearSpec`, `GearError`, `inv`, `inv_inverse`, `check_of` (Task 2); `gear_sketch`, `ring_sketch` and `tests/mech/gears.py` (Task 3); `Pose` (`aicad.core.pattern`).
- *Produces:*
  - `Part.at(x, y=None, z=None, turn=None)`: as before, or `.at(pose)` with one `Pose` (its u, v, n and turn); a Pose with anything else, or x without y, is `bad-feature-args`.
  - `Mesh(a: GearSpec, b: GearSpec)`; b may be a ring (an internal pair). Attributes `a`, `b`, `internal`; properties `centre_distance` (Quantity mm), `working_pressure_angle` (Quantity deg), `ratio` (float, z_b/z_a), `contact_ratio` (float), `flank_gap` (Quantity mm, read now from both specs' backlash); `pose_b(angle_a=0*deg, at=0*deg) -> Pose` (b's centre at distance `centre_distance` in direction `at` from a, a at the origin turned `angle_a`; b's turn from the phase formula, reduced mod 360deg; n = 0mm); `checks(name=None)` (both specs' checks, then `pair_checks`); `pair_checks(name=None)`.
  - `planar_motion(p0: Pose, p1: Pose) -> tuple[float, float, float]`: `(turn_deg, du_mm, dv_mm)`, the rigid motion about the frame's z axis taking p0 to p1: turn by `turn_deg` about the origin, then shift by `(du, dv)`.

- [ ] **Step 1: Write the failing tests.** `tests/core/test_at_pose.py`:

```python
"""`Part.at(pose)` (G1 Task 4): one Pose places a child as .at(u, v, n, turn=) does."""
import pytest

from aicad import Assembly, Box, Part, Pose, build, deg, mm
from aicad.core.graph import ModelError


class Peg(Part):
    def build(self):
        self.body = Box(10 * mm, 4 * mm, 2 * mm)


class ByPose(Assembly):
    def build(self):
        self.peg = Peg().at(Pose(20 * mm, 5 * mm, 3 * mm, 90 * deg))


class ByNumbers(Assembly):
    def build(self):
        self.peg = Peg().at(20 * mm, 5 * mm, 3 * mm, turn=90 * deg)


def test_at_takes_one_pose():
    a, b = build(ByPose()), build(ByNumbers())
    assert a.ok and b.ok
    pa, pb = a.tree["children"][0]["placement"], b.tree["children"][0]["placement"]
    assert pa["at"] == pb["at"] and pa["turn"] == pb["turn"]


@pytest.mark.parametrize("call, words", [
    (lambda: Peg().at(Pose(1 * mm, 2 * mm), 3 * mm), "one Pose"),
    (lambda: Peg().at(20 * mm), "x and y"),
])
def test_a_pose_with_more_or_x_alone_is_bad_feature_args(call, words):
    with pytest.raises(ModelError) as exc:
        call()
    assert exc.value.code == "bad-feature-args" and words in exc.value.message
```

  `tests/mech/test_mesh.py`:

```python
"""Mesh (G1 Task 4, spec §2.3): KHK's centre distances and working pressure
angles, the contact ratio, the flank gap, the phase formula verified on
built gears (the measured distance is the flank gap within 0.02mm), a
misphase that the distance sees, and the pair's checks."""
import math

import pytest

from aicad import Angle, Assembly, Pose, build, deg, mm
from aicad.kits import mech
from tests.mech.gears import Gear, Ring, distance

A20 = math.radians(20)


def test_a_shifted_external_pair_follows_khk():
    """KHK's profile-shifted pair: m 3, z 12 and 24, x 0.6 and 0.36: aw 26.0886deg, a 56.4999mm."""
    m = mech.Mesh(mech.GearSpec(12, 3 * mm, shift=0.6), mech.GearSpec(24, 3 * mm, shift=0.36))
    assert m.working_pressure_angle.value == pytest.approx(26.0886, abs=1e-4)
    assert m.centre_distance.value == pytest.approx(56.4999, abs=1e-4)
    assert m.ratio == 2.0 and m.internal is False


def test_an_internal_pair_follows_khk():
    """KHK's internal pair: m 3, z 16 and 24, x 0 and 0.5: aw 31.0937deg, a 13.1683mm."""
    m = mech.Mesh(mech.GearSpec(16, 3 * mm, shift=0), mech.GearSpec(24, 3 * mm, shift=0.5, internal=True))
    assert m.internal is True
    assert m.working_pressure_angle.value == pytest.approx(31.0937, abs=1e-4)
    assert m.centre_distance.value == pytest.approx(13.1683, abs=1e-4)


def contact(ra1, rb1, ra2, rb2, a, aw, m, internal):
    sign = -1 if internal else 1
    return (math.sqrt(ra1 ** 2 - rb1 ** 2) + sign * math.sqrt(ra2 ** 2 - rb2 ** 2) - sign * a * math.sin(aw)) / (
        math.pi * m * math.cos(A20))


def test_the_contact_ratio_follows_the_textbook_forms():
    """The probe's set at module 1.2 with auto shifts: sun-planet about 1.34, planet-ring about 1.66 (IIT Kharagpur
    notes' form; the internal form with the ring's smaller tip)."""
    sun, planet = mech.GearSpec(12, 1.2 * mm), mech.GearSpec(15, 1.2 * mm)
    ring = mech.GearSpec(42, 1.2 * mm, internal=True, shift=sun.shift + 2 * planet.shift)
    for a, b, internal, want in ((sun, planet, False, 1.342), (planet, ring, True, 1.659)):
        m = mech.Mesh(a, b)
        (_, rb1, ra1, _), (_, rb2, ra2, _) = a.radii(), b.radii()
        aw = math.radians(m.working_pressure_angle.value)
        assert m.contact_ratio == pytest.approx(contact(ra1, rb1, ra2, rb2, m.centre_distance.value, aw, 1.2, internal))
        assert m.contact_ratio == pytest.approx(want, abs=2e-3)


def test_the_flank_gap_is_half_the_summed_backlash_along_the_normal():
    m = mech.Mesh(mech.GearSpec(20, 1.5 * mm, backlash=0.1 * mm), mech.GearSpec(30, 1.5 * mm, backlash=0.1 * mm))
    assert m.flank_gap.value == pytest.approx(0.1 * math.cos(A20))


@pytest.mark.parametrize("a, b, words", [
    (mech.GearSpec(20, 1.5 * mm), mech.GearSpec(30, 2 * mm), "different modules"),
    (mech.GearSpec(20, 1.5 * mm), mech.GearSpec(30, 1.5 * mm, pressure_angle=25 * deg), "pressure angle"),
    (mech.GearSpec(42, 1.5 * mm, internal=True), mech.GearSpec(18, 1.5 * mm), "ring as b"),
    (mech.GearSpec(30, 1.5 * mm), mech.GearSpec(28, 1.5 * mm, internal=True), "more teeth"),
])
def test_pairs_that_cannot_mesh_are_bad_gear(a, b, words):
    with pytest.raises(mech.GearError) as exc:
        mech.Mesh(a, b)
    assert words in exc.value.message and exc.value.source.startswith(__file__)


class Pair(Assembly):
    a_spec: mech.GearSpec = mech.GearSpec(12, 1.5 * mm)
    b_spec: mech.GearSpec = mech.GearSpec(30, 1.5 * mm)
    direction: Angle = 0 * deg  # pose_b's at= (a part may not have a param named at)
    angle_a: Angle = 0 * deg
    misphase: Angle = 0 * deg

    def build(self):
        pose = mech.Mesh(self.a_spec, self.b_spec).pose_b(angle_a=self.angle_a, at=self.direction)
        self.a = Gear(spec=self.a_spec).at(0 * mm, 0 * mm, turn=self.angle_a)
        maker = Ring(spec=self.b_spec) if self.b_spec.internal else Gear(spec=self.b_spec)
        self.b = maker.at(Pose(pose.u, pose.v, pose.n, pose.turn + self.misphase))


PAIRS = [
    (mech.GearSpec(12, 1.5 * mm), mech.GearSpec(30, 1.5 * mm), 0 * deg, 0 * deg),
    (mech.GearSpec(12, 1.5 * mm), mech.GearSpec(30, 1.5 * mm), 37 * deg, 11 * deg),
    (mech.GearSpec(17, 2 * mm, shift=0.2), mech.GearSpec(23, 2 * mm, shift=0.1), 200 * deg, 4 * deg),
    (mech.GearSpec(18, 1.5 * mm), mech.GearSpec(42, 1.5 * mm, internal=True), 0 * deg, 0 * deg),
    (mech.GearSpec(14, 2 * mm), mech.GearSpec(40, 2 * mm, internal=True, shift=0.3), 125 * deg, 7 * deg),
]


@pytest.mark.parametrize("a, b, at, angle_a", PAIRS)
def test_pose_b_meshes_at_the_flank_gap(a, b, at, angle_a):
    result = build(Pair(a_spec=a, b_spec=b, direction=at, angle_a=angle_a))
    assert result.built is not None, str(result)
    assert distance(result, "a", "b") == pytest.approx(mech.Mesh(a, b).flank_gap.value, abs=0.02)


def test_a_small_misphase_closes_one_flank_by_rb_times_the_angle():
    a, b = mech.GearSpec(12, 1.5 * mm), mech.GearSpec(30, 1.5 * mm)
    gap = mech.Mesh(a, b).flank_gap.value
    rb = b.radii()[1]
    got = distance(build(Pair(a_spec=a, b_spec=b, misphase=0.2 * deg)), "a", "b")
    assert got == pytest.approx(gap - rb * math.radians(0.2), abs=0.005)


def test_half_a_pitch_off_puts_tooth_on_tooth():
    a, b = mech.GearSpec(12, 1.5 * mm), mech.GearSpec(30, 1.5 * mm)
    assert distance(build(Pair(a_spec=a, b_spec=b, misphase=6 * deg)), "a", "b") == pytest.approx(0.0, abs=1e-6)


def test_the_pairs_checks():
    sun, planet = mech.GearSpec(12, 1.2 * mm), mech.GearSpec(15, 1.2 * mm)
    low = mech.Mesh(planet, mech.GearSpec(42, 1.2 * mm, internal=True))  # ring shift 0 under the planet's 0.12
    by = {c.label.split(": ", 1)[1]: c for c in low.pair_checks()}
    assert not by["ring shift at least the mate's"].ok and by["ring shift at least the mate's"].fix
    tight = mech.Mesh(sun, planet)
    contact = next(c for c in tight.pair_checks() if "contact ratio" in c.label)
    assert contact.ok and contact.note is None
    unshifted = mech.Mesh(mech.GearSpec(18, 1 * mm), mech.GearSpec(34, 1 * mm, internal=True))
    rule = next(c for c in unshifted.pair_checks() if "above 34 teeth" in c.label)
    assert not rule.ok and "35" in rule.fix
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/core/test_at_pose.py tests/mech/test_mesh.py -q`.

- [ ] **Step 3: Implement `Part.at`:**

```python
    def at(self, x, y=None, z=None, turn=None) -> "Part":
        """Place this child with its origin at (x, y, z) in its owner's
        origin frame, turned `turn` about +z: `.on(<owner>.origin,
        offset=(x, y), lift=z, turn=turn)`; or `.at(pose)` with one `Pose`
        (its u, v, n and turn: `.at(gb.sun_pose(self.crank))`). Returns the part."""
        from aicad.core.pattern import Pose  # pattern imports nothing of this module's users

        source = caller_source()
        if isinstance(x, Pose):
            if (y, z, turn) != (None, None, None):
                raise ModelError(f"{self.path}.at(pose) takes one Pose (its u, v, n and turn), nothing more",
                                 code="bad-feature-args", source=source)
            x, y, z, turn = x.u, x.v, x.n, x.turn
        elif y is None:
            raise ModelError(f"{self.path}.at() needs x and y (lengths), or one Pose like Pose(10*mm, 0*mm, turn=90*deg)",
                             code="bad-feature-args", source=source)
        z = 0 * mm if z is None else z
        turn = 0 * deg if turn is None else turn
        placement = Placement(
            None, (to_mm(x, "at x", source), to_mm(y, "at y", source)), to_mm(z, "at z", source),
            require(turn, "angle", "turn", source).value, source,
        )
        return self._place(placement, ".at()")
```

  Main spec §3.3's `.at()` line gains: "`.at(pose)` takes one `Pose(u, v, n, turn)` *(G1: the gear poses)*".

- [ ] **Step 4: Implement `mech/mesh.py`** with the formulas above. The core:

```python
class Mesh:
    """Two meshing gears (spec §2.3): a and b, b a ring for an internal
    pair. It owns the pair's centre distance (shift-aware), working pressure
    angle, ratio, contact ratio, flank gap, b's pose and the pair's checks."""

    def __init__(self, a: GearSpec, b: GearSpec):
        source = caller_source()
        ...  # each refusal of the test, a GearError at `source`, naming the fix:
        # "... have different modules (1.5mm and 2mm); gears mesh only at one module: give both 1.5mm"
        # "... different pressure angles (20deg and 25deg): give both 20deg"
        # "a is a ring: put the ring as b, Mesh(a=<pinion>, b=<ring>)"; two rings: "two internal gears do not mesh"
        # "the ring 28T m1.5mm internal needs more teeth than 30T m1.5mm: at least 40 (a difference above 9, KHK)"
        self.a, self.b, self.internal = a, b, b.internal
        alpha = math.radians(a.pressure_angle.value)
        z1, z2 = a.teeth, b.teeth
        if self.internal:
            n, inv_w = z2 - z1, 2 * math.tan(alpha) * (b.shift - a.shift) / (z2 - z1) + inv(alpha)
        else:
            n, inv_w = z1 + z2, 2 * math.tan(alpha) * (a.shift + b.shift) / (z1 + z2) + inv(alpha)
        if inv_w <= 0:
            raise GearError(f"{a.label} and {b.label}: their shifts leave no working pressure angle; raise the "
                            f"{'ring' if self.internal else 'smaller gear'}'s shift", source=source)
        self._aw = inv_inverse(inv_w)
        self._a = (n / 2 + n / 2 * (math.cos(alpha) / math.cos(self._aw) - 1)) * a.module.value

    @property
    def contact_ratio(self) -> float:
        (_, rb1, ra1, _), (_, rb2, ra2, _) = self.a.radii(), self.b.radii()
        alpha = math.radians(self.a.pressure_angle.value)
        s1, s2 = math.sqrt(max(ra1 ** 2 - rb1 ** 2, 0)), math.sqrt(max(ra2 ** 2 - rb2 ** 2, 0))
        line = s1 - s2 + self._a * math.sin(self._aw) if self.internal else s1 + s2 - self._a * math.sin(self._aw)
        return line / (math.pi * self.a.module.value * math.cos(alpha))

    @property
    def flank_gap(self) -> Quantity:
        """(b_a + b_b)/2 cos a: rotating an involute by d moves it rb*d along its normal, and thinning a tooth by
        b at the reference circle turns each flank b/(2r), so each flank moves (b/2) cos a."""
        alpha = math.radians(self.a.pressure_angle.value)
        return (self.a.backlash + self.b.backlash) / 2 * math.cos(alpha)

    def pose_b(self, angle_a=0 * deg, at=0 * deg) -> Pose:
        source = caller_source()
        phi_a = math.radians(require(angle_a, "angle", "Mesh.pose_b angle_a", source).value)
        theta = math.radians(require(at, "angle", "Mesh.pose_b at", source).value)
        za, zb = self.a.teeth, self.b.teeth
        if self.internal:
            back = theta + math.pi  # the direction from the ring's centre to a
            phi_b = back - za / zb * (back - phi_a)
        else:
            phi_b = theta + math.pi - math.pi / zb + za / zb * (theta - phi_a)
        return Pose(self._a * math.cos(theta) * mm, self._a * math.sin(theta) * mm, 0 * mm,
                    (math.degrees(phi_b) % 360) * deg)


def planar_motion(p0: Pose, p1: Pose) -> tuple[float, float, float]:
    """(turn deg, du mm, dv mm): turn about the frame's origin, then shift, taking pose p0 to p1."""
    t = p1.turn.value - p0.turn.value
    c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
    u0, v0 = p0.u.value, p0.v.value
    return t, p1.u.value - (c * u0 - s * v0), p1.v.value - (s * u0 + c * v0)
```

  `centre_distance`, `working_pressure_angle` and `ratio` read `_a`, `_aw`, the tooth counts. `pair_checks(name)` yields, labelled `f"{name or 'mesh ' + a.label + ' / ' + b.label}: ..."`:
  - `same module and pressure angle`: always passes; `Mesh` refuses otherwise;
  - for a ring:
    - `ring has more teeth than its mate` (passes; `Mesh` refuses otherwise);
    - `ring shift at least the mate's` (fix `give the ring shift >= 0.123`);
    - only when both shifts are 0 and α is 20deg: `ring above 34 teeth (KHK, 20deg unshifted)` (fix `35+ ring teeth, or shift the ring`) and `tooth difference above 9 (KHK, 20deg unshifted)` (fix `a ring at least 10 teeth larger than its mate`);
  - `contact ratio at least 1.2`: measured rounded to 3 places, expected `">= 1.2 (1.3 typical for smooth running)"`, fix `"more teeth at a smaller module, or 20deg with automatic shift"`. When 1.2 ≤ ε < 1.3, its note is `"warning: contact ratio 1.25 is under 1.3, typical for smooth running (backlash and print error lower it further); more teeth at a smaller module raise it"`.

- [ ] **Step 5: Run** `uv run pytest tests/core/test_at_pose.py tests/mech/test_mesh.py tests/core/test_assembly.py -q`; expect PASS. If a pair misses the flank gap, the phase convention or the profile's lobe placement is wrong: find which with a single pair before touching the formula (the formula reproduces BOSL2's half-pitch rule and the planetary assembly condition).

- [ ] **Step 6: Commit:**

```bash
git add src/aicad/kits/mech/mesh.py src/aicad/kits/mech/__init__.py src/aicad/core/part.py \
  tests/mech/test_mesh.py tests/core/test_at_pose.py docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "G1 Task 4: Mesh (centre distance, phase, flank gap, contact ratio, pair checks) verified on built gears; Part.at(pose)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: `Planetary`: solve, validate, repair, pose

**Files:**
- Create: `src/aicad/kits/mech/planetary.py`, `tests/mech/test_planetary.py`.
- Modify: `src/aicad/kits/mech/__init__.py` (export `Planetary`, `Options`, `Rejected`).

**Interfaces:**
- *Consumes:* `GearSpec`, `GearError`, `check_of` (Task 2); `Mesh` (Task 4); `Pose`; `active_profile`.
- *Produces:*
  - `Planetary(sun: int, planet: int, ring: int, module: Quantity, planets: int, *, pressure_angle=20*deg, backlash=None, ring_wall=2.4*mm)`.
  - Attributes: `sun`, `planet`, `ring` (GearSpecs: sun and planet auto-shifted, the ring's shift `sun.shift + 2 * planet.shift`), `planets` (int), `module`, `ring_wall`, `sun_planet = Mesh(sun, planet)`, `planet_ring = Mesh(planet, ring)`, `changes: tuple[str, ...]` (the repairs made), `target: float | None` (the ratio asked of `options()`).
  - Properties: `ratio` (float, 1 + z_r/z_s), `mesh_period` (Quantity deg, 360/z_r), `centre_distance` (Quantity), `rim_d` (Quantity, the ring's root diameter + 2 `ring_wall`), `summary` (str; also `str(gb)`).
  - Poses: `sun_pose(crank=0*deg, n=0*mm)`, `planet_poses(crank=0*deg, n=0*mm) -> list[Pose]`, `ring_pose(n=0*mm)`, `carrier_pose(crank=0*deg, n=0*mm)`. Turns are reduced mod 360deg. `n` lifts the pose along the axis.
  - `checks()`: every spec's checks (sun, planet, ring, each once), both meshes' `pair_checks`, then `coaxial`, `assembly`, `neighbour`, and a passing `repairs` check whose note lists `changes` (only when there are some).
  - `Planetary.options(ratio, planets, fits_in=None, *, ring_wall=2.4*mm, ratio_tol=0.05, modules=MODULES, pressure_angle=20*deg, backlash=None, min_top_land=None, explain=False) -> Options`: ranked; `MODULES` = 1.0 to 2.0mm in 0.25mm steps; `min_top_land` None means the active profile's `nozzle` (one extrusion width, typical).
  - `Options(list)`: `rejected: tuple[Rejected, ...]` (filled with `explain=True`: every set within the ratio tolerance that failed, with its reason, sorted by ratio error then module); `str()` numbers the options, one `summary` per line, then `rejected:` lines.
  - `Rejected(sun, planet, ring, module, ratio, reason)`, frozen; `str()` is `"sun 12, planet 15, ring 42 at module 1mm: 4.5:1, <reason>"`.

**Design:**
- **Validation of explicit counts, in order:**
  1. Whole numbers: the gear counts at least 6, `planets` at least 1, else `bad-gear`.
  2. Coaxial. When `ring != sun + 2·planet`: within `REPAIR = 2` teeth, the ring becomes `sun + 2·planet`, and `changes` gets `"ring 41 -> 42 so ring = sun + 2·planet (the planets reach both)"`. Further off, refused.
  3. Assembly. When `(sun + ring) % planets`: the sun moves by the smallest |d| ≤ 2 (ties toward the ratio closest to the original), the ring following as `sun + 2·planet`. `changes` gets `"sun 11 -> 12 and ring 41 -> 42 so (sun + ring)/3 is whole"`. Else refused.
  4. Neighbour, refused when it fails: `"planets clash: each planet's tips span 32mm, but neighbours' centres are 30.1mm apart; use 3 planets, a larger sun or smaller planets"`.

  Refusals end `"; nearest valid: <up to 3 summaries>"`. Those come from `options(ratio=1 + (sun + 2·planet)/sun, planets=planets, modules=(module,), ratio_tol=0.1)`, sorted by how far they are from the counts given: first |Δsun| + |Δplanet|, then |Δring|, then ratio error. So the set the user's sun and planet imply comes first when it is valid. Without any, the refusal ends `"none within 10% at module <m>"`. Undercut cannot happen (auto shift). Pointed teeth stay `GearSpec`'s refusal. The contact ratio and ring rules are checks.
- **`options()` enumerates** each module, then suns from 9 upward. The sun loop stops when the smallest ring for the ratio, `(ceil(z_s(lo − 1)) + 2.5)·m + 2·ring_wall`, exceeds `fits_in`, or at sun 60 without `fits_in`. Every ring with 1 + z_r/z_s in [ratio(1 − tol), ratio(1 + tol)] is tried. Rejections, first failure wins:
  - an odd sun–ring difference: `"sun and ring differ by an odd count: no whole planet"`;
  - a planet under 6 teeth;
  - assembly: `"(sun + ring)/3 is not whole: the planets cannot be equally spaced"`;
  - a `GearError` from a spec (its message);
  - neighbour (as above);
  - the smallest top land of the three under `min_top_land`: `"the sun's top land 0.32mm is under 0.4mm (one extrusion width, typical)"`;
  - the ring's tip inside its base circle: `"the ring's tips sit inside its base circle (involute interference)"`;
  - at 20deg unshifted only, ring ≤ 34 or difference ≤ 9 (KHK);
  - envelope: `"rim 61.8mm is wider than fits_in 60mm"`;
  - contact ratio under 1.2: `"contact ratio 1.17 is under 1.2"`.
- **Ranking:** by ratio error (rounded to 1e-9, so mirror errors tie), then module, larger first (the envelope is already met; bigger teeth print better), then the smaller of the two contact ratios, larger first, then the smallest top land, larger first.
- **No survivor** is `bad-gear`: `"no tooth set gives 4.5:1 ±5% with 3 planets inside fits_in 30mm; the nearest fail: <3 rejected sets with reasons>; widen fits_in or ratio_tol, or allow a smaller module"`.
- **Poses** (radians inside, deg out): phase0 = π(z_p − 1)/z_s.
  - The sun's turn: phase0 + c(1 + z_r/z_s).
  - Planet i: centre at a·(cos θ_i, sin θ_i) with θ_i = 2πi/N + c; turn θ_i(1 − z_r/z_p).
  - The ring's turn 0; the carrier's c.
- **`summary`:** `"sun 15, planet 18 ×3, ring 51, module 1mm: 4.4:1 (-2.2% of 4.5), rim 58.55mm, contact 1.46 sun-planet / 1.92 planet-ring, smallest top land 0.48mm"`. Without a target there is no `(...)`.

- [ ] **Step 1: Write the failing tests** in `tests/mech/test_planetary.py`:

```python
"""Planetary (G1 Task 5, spec §2.4): options() on the probe's brief, ranked and
explained; explicit counts validated, repaired and refused with nearby sets;
poses from Willis's equation; and the poses built: every planet meshes the
sun and the ring at the flank gap at any crank. The expected sets were
computed for this plan from the formulas; if the code disagrees, find out
why before changing the test."""
import math

import pytest

from aicad import Angle, Assembly, build, deg, mm
from aicad.kits import mech
from aicad.profile import Profile, using
from tests.mech.gears import Gear, Ring, distance


def test_options_for_the_probe_brief_are_ranked_valid_sets():
    with using(Profile(process="fdm")):
        opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm)
        got = [(g.sun.teeth, g.planet.teeth, g.ring.teeth, g.module.value) for g in opts]
        assert got == [(15, 18, 51, 1.0), (14, 19, 52, 1.0), (14, 16, 46, 1.0)]
        for gb in opts:
            assert abs(gb.ratio - 4.5) / 4.5 <= 0.05 and gb.rim_d <= 60 * mm
            assert all(c.ok for c in gb.checks()), [c.label for c in gb.checks() if not c.ok]
    assert "sun 15, planet 18 ×3, ring 51, module 1mm: 4.4:1 (-2.2% of 4.5)" in str(opts[0])


def test_explain_lists_the_rejected_sets_with_their_reasons():
    opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, explain=True)
    why = {(r.sun, r.planet, r.ring, r.module.value): r.reason for r in opts.rejected}
    assert "top land" in why[(12, 15, 42, 1.0)]
    assert "wider than fits_in 60mm" in why[(12, 15, 42, 1.25)]
    assert "is not whole" in why[(10, 12, 34, 1.0)]
    assert "rejected:" in str(opts)
    assert mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm).rejected == ()


def test_no_survivor_is_bad_gear_naming_the_nearest():
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary.options(ratio=4.5, planets=3, fits_in=30 * mm)
    assert "fits_in 30mm" in exc.value.message and "widen" in exc.value.message
    assert exc.value.source.startswith(__file__)


def test_explicit_counts_are_validated_and_shifted():
    gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.2 * mm, planets=3)
    assert gb.changes == ()
    assert gb.ring.internal and gb.ring.shift == pytest.approx(gb.sun.shift + 2 * gb.planet.shift)
    assert gb.ratio == pytest.approx(4.5) and gb.mesh_period.value == pytest.approx(360 / 42)
    assert gb.sun_planet.centre_distance.value == pytest.approx(gb.planet_ring.centre_distance.value, abs=1e-9)
    assert gb.centre_distance.value == pytest.approx(16.66, abs=5e-3)  # the research's 16.66mm


def test_a_ring_off_by_one_is_repaired_and_said():
    gb = mech.Planetary(sun=12, planet=15, ring=41, module=1.2 * mm, planets=3)
    assert gb.ring.teeth == 42
    assert gb.changes == ("ring 41 -> 42 so ring = sun + 2·planet (the planets reach both)",)


def test_an_assembly_fault_is_repaired_by_the_nearest_sun():
    gb = mech.Planetary(sun=11, planet=15, ring=41, module=1.2 * mm, planets=3)
    assert (gb.sun.teeth, gb.ring.teeth) == (12, 42)
    assert gb.changes == ("sun 11 -> 12 and ring 41 -> 42 so (sun + ring)/3 is whole",)
    with using(Profile(process="fdm")):
        repairs = next(c for c in gb.checks() if "repairs" in c.label)
    assert repairs.ok and "sun 11 -> 12" in repairs.note


def test_counts_too_far_off_are_refused_with_nearby_sets():
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary(sun=12, planet=15, ring=50, module=1.2 * mm, planets=3)
    assert "nearest valid" in exc.value.message and "sun 12, planet 15 ×3, ring 42" in exc.value.message


def test_planets_that_clash_are_refused():
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary(sun=12, planet=30, ring=72, module=1 * mm, planets=4)
    assert "planets clash" in exc.value.message and "3 planets" in exc.value.message


def test_the_poses_follow_willis():
    gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.2 * mm, planets=3)
    c = 5.0
    turned = gb.sun_pose(c * deg).turn.value - gb.sun_pose(0 * deg).turn.value
    assert math.remainder(turned - c * 4.5, 360) == pytest.approx(0, abs=1e-9)  # the sun turns ratio times the carrier
    p0, p1 = gb.planet_poses(0 * deg)[0], gb.planet_poses(c * deg)[0]
    assert math.degrees(math.atan2(p1.v.value, p1.u.value)) == pytest.approx(c)  # the planets ride the carrier
    assert math.remainder(p1.turn.value - p0.turn.value - c * (1 - 42 / 15), 360) == pytest.approx(0, abs=1e-9)
    assert gb.carrier_pose(c * deg).turn.value == pytest.approx(c) and gb.ring_pose().turn.value == 0
    assert gb.sun_pose(0 * deg, n=-3 * mm).n == -3 * mm


GB = mech.Planetary(sun=12, planet=15, ring=42, module=1.5 * mm, planets=3)


class Train(Assembly):
    crank: Angle = 0 * deg

    def build(self):
        self.sun = Gear(spec=GB.sun).at(GB.sun_pose(self.crank))
        self.planets = Gear(spec=GB.planet).at_each(GB.planet_poses(self.crank))
        self.ring = Ring(spec=GB.ring).at(GB.ring_pose())


@pytest.mark.parametrize("crank", [0 * deg, 3 * deg, 47 * deg])
def test_every_planet_meshes_the_sun_and_the_ring_at_any_crank(crank):
    result = build(Train(crank=crank))
    assert result.built is not None, str(result)
    gap = GB.sun_planet.flank_gap.value
    for i in range(3):
        assert distance(result, "sun", f"planets[{i}]") == pytest.approx(gap, abs=0.02)
        assert distance(result, f"planets[{i}]", "ring") == pytest.approx(gap, abs=0.02)
```

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_planetary.py -q`.

- [ ] **Step 3: Implement `mech/planetary.py`** as designed. Build specs with the user's source (the `GearSpec` constructor finds it by `caller_source()`). `options()` builds candidates through a private `Planetary._make(z_s, z_p, z_r, module, planets, pressure_angle, backlash, ring_wall, target)` that skips the repair. `_fault(fits_in, min_land) -> str | None` returns the first rejection reason after the counts' own rules.

- [ ] **Step 4: Run the tests;** expect PASS. Then `uv run pytest tests/mech -q`.

- [ ] **Step 5: Commit:**

```bash
git add src/aicad/kits/mech/planetary.py src/aicad/kits/mech/__init__.py tests/mech/test_planetary.py
git commit -m "G1 Task 5: Planetary: options() ranked and explained, explicit counts validated and repaired, Willis poses

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: `meshes` and `turns`: the kernel's distance and rigid sweep

**Files:**
- Create: `src/aicad/kits/mech/checks.py`, `tests/kernel/test_rigid_sweep.py`, `tests/mech/test_turns.py`.
- Modify: `src/aicad/checks.py` (`PartDistance`, `RigidSweep`), `src/aicad/kernel/measure.py` (`_run_one`, `_part_distance`, `Sample`, `sweep_samples`, `_rigid_sweep`, `_motion_trsf`, the module docstring), `src/aicad/kits/mech/__init__.py` (export `meshes`, `turns`), `src/aicad/diagnostics.py` (`gear-mesh-gap`, `gear-interference` in `STOPPING`), main spec §4.2 ("Errors from checks", and the Part tests paragraph).

**Interfaces:**
- *Consumes:* `Declaration`, `_part`, `_short` (`aicad.checks`); `_child`, `_units`, `_shape`, `_solutions`, `_result`, `_EPS` (`kernel/measure.py`); `Built.placement` (`gp_Trsf`, local to world); `Mesh.flank_gap` (Task 4); `Planetary` poses and `planar_motion` (Tasks 4–5).
- *Produces:*
  - `PartDistance(Declaration)`: `a`, `b` (direct child `Part`/`PartPattern`), `expected: Quantity`, `tol: Quantity`, `code: str`, `fix: str`. Each unit of a against each unit of b (one pattern against itself: each pair once): the smallest distance, as placed, is `expected ± tol`. Else failed with `code`, naming each pair off, the message ending `: <fix>`.
  - `RigidSweep(Declaration)`: `steps: tuple[(label: str, ((unit: Part, (turn_deg, du_mm, dv_mm)), ...)), ...]`, `pairs: tuple[(a, b), ...]`, `clear: Quantity = 1e-6*mm`, `code: str`, `fix: str`. At each step, the named units of direct children move by their planar motion in the checking part's own frame: turn about its z axis through its origin, then shift in its xy plane. Each pair's units must stay more than `clear` apart; touching counts as a clash. The first clashing step fails with `code`: `at <label>, <a> and <b> touch or overlap: <fix>`.
  - Neither is exported from `aicad` (kit declarations). `mech.meshes` makes a `PartDistance`, `mech.turns` a `RigidSweep`.
  - `kernel.measure.Sample(label, a, b, distance, location)`, frozen; `sweep_samples(node: Built, decl: RigidSweep) -> list[Sample]` (every pair at every step, step-major).
  - `mech.meshes(a, b, mesh, *, tol=0.02*mm, name=None) -> PartDistance`. Its code is `gear-mesh-gap`; its default name `meshes(<a>, <b>)`; its fix `"the gears are misplaced or misphased: place each at the gearbox's pose for one crank (gb.sun_pose(crank), gb.planet_poses(crank), gb.ring_pose()) or mesh.pose_b(), built from the same GearSpecs"`.
  - `mech.turns(assembly, gb, *, sun, planets, ring, crank=None, steps=5, over=None, name=None) -> RigidSweep`.
    - `crank` None means the assembly's `crank` param when it is an angle, else 0deg; `over` None means `gb.mesh_period`.
    - Step k is at c0 + k·over/steps, labelled `f"crank {c:g}deg"`. The sun and each planet move by `planar_motion(pose at c0, pose at c)`; the ring stays.
    - Pairs `(sun, planets)` and `(planets, ring)`; code `gear-interference`; default name `turns(<sun>, <planets>, <ring>)`; fix `"the train binds as it turns: build each gear from gb's GearSpecs and place it at gb's pose for the assembly's crank; gb.checks() names a rule that fails"`.
    - `planets` must be a `PartPattern` of `gb.planets` instances, else `bad-check-args`. `steps` must be a whole number of at least 1.

- [ ] **Step 1: Write the failing kernel tests** in `tests/kernel/test_rigid_sweep.py`:

```python
"""The kit declarations' measuring (G1 Task 6): PartDistance and RigidSweep on
boxes, where every distance is known: the first clashing step is the one
reported, motions turn about the checking part's own z axis and shift in its
own plane, whatever places that part."""
import math

import pytest

from aicad import Assembly, Box, Part, build, deg, mm
from aicad.checks import PartDistance, RigidSweep
from aicad.kernel.measure import sweep_samples


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Pair(Assembly):
    def build(self):
        self.a = Block().at(0 * mm, 0 * mm)
        self.b = Block().at(30 * mm, 0 * mm)

    def checks(self):
        steps = (("step 0", ()),
                 ("step 1", ((self.b, (0.0, -10.0, 0.0)),)),
                 ("step 2", ((self.b, (0.0, -25.0, 0.0)),)),
                 ("step 3", ((self.b, (90.0, -30.0, 0.0)),)))
        yield RigidSweep(steps=steps, pairs=((self.a, self.b),), code="gear-interference", fix="move b", name="sweep")
        yield PartDistance(a=self.a, b=self.b, expected=20 * mm, tol=0.01 * mm, code="gear-mesh-gap",
                           fix="place b 20mm away", name="gap")


class Outer(Assembly):
    def build(self):
        self.pair = Pair().at(100 * mm, 50 * mm, turn=30 * deg)


def _sweep(part):
    return next(d for d in part.checks() if isinstance(d, RigidSweep))


def test_the_sweep_fails_at_the_first_step_that_clashes():
    result = build(Pair())
    sweep = next(c for c in result.checks if c.name == "sweep")
    assert sweep.status == "fail" and sweep.code == "gear-interference"
    assert sweep.message == "at step 2, pair.a and pair.b touch or overlap: move b"
    gap = next(c for c in result.checks if c.name == "gap")
    assert gap.status == "pass" and gap.measured.value == pytest.approx(20.0)


def test_the_samples_turn_about_the_assemblys_axis():
    result = build(Pair())
    got = [s.distance for s in sweep_samples(result.built, _sweep(result.built.part))]
    # step 3: b turned 90deg about the origin to (0, 30), then shifted to (-30, 30)
    assert got == pytest.approx([20.0, 10.0, 0.0, math.hypot(20, 20)], abs=1e-9)


def test_motions_are_in_the_checking_parts_own_frame():
    result = build(Outer())
    node = result.built.children["pair"]
    got = [s.distance for s in sweep_samples(node, _sweep(node.part))]
    assert got == pytest.approx([20.0, 10.0, 0.0, math.hypot(20, 20)], abs=1e-9)


def test_a_distance_off_its_tolerance_fails_with_its_code_and_fix():
    class Near(Pair):
        def checks(self):
            yield PartDistance(a=self.a, b=self.b, expected=19 * mm, tol=0.5 * mm, code="gear-mesh-gap",
                               fix="place b 19mm away", name="gap")

    [gap] = build(Near()).checks
    assert gap.status == "fail" and gap.code == "gear-mesh-gap"
    assert gap.message == "near.a and near.b are 20mm apart; expected 19mm ± 0.5mm: place b 19mm away"
```

- [ ] **Step 2: Write the failing gear tests** in `tests/mech/test_turns.py`:

```python
"""meshes and turns (G1 Task 6, spec §2.6): a good planetary passes gb.checks(),
meshes and turns, the sweep measuring the flank gap at every step; a sweep
over two mesh periods repeats the first period's distances (the period
claim); a misphased planet fails meshes (gear-mesh-gap) and turns
(gear-interference) at the first crank, naming it."""
import pytest

from aicad import Angle, Assembly, Pose, build, deg, mm
from aicad.checks import RigidSweep
from aicad.kernel.measure import sweep_samples
from aicad.kits import mech
from tests.mech.gears import Gear, Ring

GB = mech.Planetary(sun=12, planet=15, ring=42, module=1.5 * mm, planets=3)


class Train(Assembly):
    crank: Angle = 0 * deg
    misphase: Angle = 0 * deg  # planets[1] turned this far off its pose

    def build(self):
        poses = GB.planet_poses(self.crank)
        p = poses[1]
        poses[1] = Pose(p.u, p.v, p.n, p.turn + self.misphase)
        self.sun = Gear(spec=GB.sun).at(GB.sun_pose(self.crank))
        self.planets = Gear(spec=GB.planet).at_each(poses)
        self.ring = Ring(spec=GB.ring).at(GB.ring_pose())

    def checks(self):
        yield from GB.checks()
        yield mech.meshes(self.sun, self.planets, GB.sun_planet)
        yield mech.meshes(self.planets, self.ring, GB.planet_ring)
        yield mech.turns(self, GB, sun=self.sun, planets=self.planets, ring=self.ring, steps=5)


@pytest.fixture(scope="module")
def good():
    return build(Train(crank=2 * deg))


def test_a_good_planetary_passes_every_check(good):
    assert good.ok, str(good)
    names = [c.name for c in good.checks]
    assert "meshes(sun, planets)" in names and "meshes(planets, ring)" in names
    assert "turns(sun, planets, ring)" in names


def test_turns_starts_at_the_built_crank_and_sees_the_flank_gap_throughout(good):
    sweep = next(d for d in good.built.part.checks() if isinstance(d, RigidSweep))
    assert [label for label, _ in sweep.steps][:2] == ["crank 2deg", f"crank {2 + 360 / 42 / 5:g}deg"]
    samples = sweep_samples(good.built, sweep)
    assert len(samples) == 5 * 6
    for s in samples:
        assert s.distance == pytest.approx(GB.sun_planet.flank_gap.value, abs=0.02), s


def test_one_mesh_period_covers_every_phase(good):
    part = good.built.part
    sweep = mech.turns(part, GB, sun=part.sun, planets=part.planets, ring=part.ring, steps=10,
                       over=2 * GB.mesh_period)
    samples = sweep_samples(good.built, sweep)
    per_step = 6
    for k in range(5):
        for j in range(per_step):
            first, second = samples[k * per_step + j], samples[(k + 5) * per_step + j]
            assert (first.a, first.b) == (second.a, second.b)
            assert second.distance == pytest.approx(first.distance, abs=1e-5), (first, second)


def test_a_misphased_planet_fails_meshes_and_turns_naming_it():
    result = build(Train(misphase=180 / 15 * deg))
    gap = next(c for c in result.checks if c.name == "meshes(sun, planets)")
    assert gap.status == "fail" and gap.code == "gear-mesh-gap"
    assert "train.planets[1]" in gap.message and "train.planets[0]" not in gap.message
    sweep = next(c for c in result.checks if c.name == "turns(sun, planets, ring)")
    assert sweep.status == "fail" and sweep.code == "gear-interference"
    assert sweep.message.startswith("at crank 0deg, train.sun and train.planets[1] touch or overlap")


def test_turns_refuses_planets_that_are_not_the_pattern():
    class Bad(Train):
        def checks(self):
            yield mech.turns(self, GB, sun=self.sun, planets=self.sun, ring=self.ring)

    [failed] = [c for c in build(Bad()).checks if c.status == "fail"]
    assert failed.code == "bad-check-args" and "gb.planet_poses" in failed.message
```

- [ ] **Step 3: Run them; see them fail:** `uv run pytest tests/kernel/test_rigid_sweep.py tests/mech/test_turns.py -q`.

- [ ] **Step 4: Implement the declarations** in `aicad/checks.py`:

```python
@dataclass(frozen=True, eq=False)
class PartDistance(Declaration):
    """A kit's check (G1, `mech.meshes`; not exported): the smallest distance
    between each unit of `a` and each of `b` (direct children; a pattern's
    instances), as placed, is `expected` within `tol`, else failed with
    `code`, its message ending in `fix`."""

    a: object = None
    b: object = None
    expected: Quantity | None = None
    tol: Quantity | None = None
    code: str = ""
    fix: str = ""

    def default_name(self) -> str:
        return f"distance({_short(self.a)}, {_short(self.b)})"


@dataclass(frozen=True, eq=False)
class RigidSweep(Declaration):
    """A kit's check (G1, `mech.turns`; not exported): at each step,
    `(label, ((unit, (turn_deg, du_mm, dv_mm)), ...))`, those units of
    direct children turn about the checking part's z axis through its
    origin, then shift in its xy plane; every unit of each pair in `pairs`
    must stay more than `clear` apart (touching is a clash, and no boolean
    is run: OCCT-039). The first clashing step fails with `code`."""

    steps: tuple = ()
    pairs: tuple = ()
    clear: Quantity = 1e-6 * mm
    code: str = ""
    fix: str = ""

    def default_name(self) -> str:
        return "sweep"
```

- [ ] **Step 5: Implement the kernel** in `kernel/measure.py`. `_run_one` resolves `PartDistance` parts through `_child` as it does `NoInterference`'s, and dispatches both:

```python
def _pairs(a: Built, b: Built) -> list[tuple[Built, Built]]:
    ua, ub = _units(a), _units(b)
    same = a.part is b.part
    return [(x, y) for i, x in enumerate(ua) for j, y in enumerate(ub) if not same or i < j]


def _part_distance(node: Built, decl: PartDistance, a: Built, b: Built) -> CheckResult:
    """Each pair's smallest distance (0 when they touch or overlap) against
    `expected` ± `tol`; the measured value and location are the pair
    furthest from `expected`."""
    want, tol = decl.expected.value, decl.tol.value
    off, worst = [], None
    for x, y in _pairs(a, b):
        value, pairs = _solutions(_shape(x), _shape(y))
        value = 0.0 if value <= _EPS else value
        where = tuple((i + j) / 2 for i, j in zip(*pairs[0]))
        if abs(value - want) > tol + _EPS:
            off.append(f"{x.part.path} and {y.part.path} are {value * mm} apart")
        if worst is None or abs(value - want) > abs(worst[0] - want):
            worst = (value, where)
    expected = f"{decl.expected} ± {decl.tol}"
    if off:
        return _result(node, decl, FAIL, f"{'; '.join(off)}; expected {expected}: {decl.fix}", worst[0] * mm,
                       expected, code=decl.code, location=worst[1])
    return _result(node, decl, PASS, f"{a.part.path} and {b.part.path} are {expected} apart", worst[0] * mm,
                   expected, location=worst[1])


@dataclass(frozen=True)
class Sample:
    """One pair at one step of a `RigidSweep`: its smallest distance (mm) and where."""

    label: str
    a: str
    b: str
    distance: float
    location: tuple


def _motion_trsf(node: Built, motion) -> gp_Trsf:
    """A planar motion `(turn_deg, du, dv)` in `node`'s own frame, as a
    world transform: P · (shift ∘ turn) · P⁻¹, P the node's placement."""
    turn, du, dv = motion
    rot, shift = gp_Trsf(), gp_Trsf()
    rot.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(turn))
    shift.SetTranslation(gp_Vec(du, dv, 0))
    local = shift.Multiplied(rot)  # turn first, then shift
    if node.placement is None:
        return local
    return node.placement.Multiplied(local).Multiplied(node.placement.Inverted())


def sweep_samples(node: Built, decl: RigidSweep) -> list[Sample]:
    """Every pair's smallest distance at every step of `decl`, step by
    step: the evaluated solids moved rigidly (`TopoDS_Shape.Moved`), never rebuilt."""
    groups = [(_child(node, a, decl), _child(node, b, decl)) for a, b in decl.pairs]
    out = []
    for label, motions in decl.steps:
        moves = {}
        for unit, motion in motions:
            if node.children.get(unit.name) is None:
                raise EncapsulationError(f"{decl.label} moves {unit.path}, which is not a direct child of "
                                         f"{node.part.path}", path=node.part.path, source=decl.source)
            moves[unit.name] = TopLoc_Location(_motion_trsf(node, motion))

        def placed(u: Built):
            loc = moves.get(u.part.name)
            return _shape(u) if loc is None else _shape(u).Moved(loc)

        for a, b in groups:
            for x, y in _pairs(a, b):
                value, pairs = _solutions(placed(x), placed(y))
                out.append(Sample(label, x.part.path, y.part.path, value,
                                  tuple((i + j) / 2 for i, j in zip(*pairs[0]))))
    return out


def _rigid_sweep(node: Built, decl: RigidSweep) -> CheckResult:
    samples = sweep_samples(node, decl)
    expected = f"> {decl.clear} at every step"
    clash = next((s for s in samples if s.distance <= decl.clear.value), None)
    if clash is not None:
        return _result(node, decl, FAIL, f"at {clash.label}, {clash.a} and {clash.b} touch or overlap: {decl.fix}",
                       clash.distance * mm, expected, code=decl.code, location=clash.location)
    near = min(samples, key=lambda s: s.distance)
    return _result(node, decl, PASS, f"clear at {len(decl.steps)} steps, {decl.steps[0][0]} to {decl.steps[-1][0]}; "
                   f"closest {near.a} and {near.b}, {near.distance * mm} at {near.label}", near.distance * mm,
                   expected, location=near.location)
```

  (imports: `gp_Ax1`, `gp_Dir`, `gp_Pnt`, `gp_Trsf`, `gp_Vec` from `OCP.gp`; `TopLoc_Location` from `OCP.TopLoc`; `dataclass`; `math`). The module docstring names the two declarations. If one sweep step on the 12/15/42 train takes over 2s, measure where the time goes before optimising; a candidate is distances between only the faces whose boxes lie within 1mm of the other unit's box.

- [ ] **Step 6: Implement `mech/checks.py`** (`meshes`, `turns`) as in Interfaces. Validate with `aicad.checks._part` (`not-a-child`, a `Tool` refused). Raise a `ModelError(code="bad-check-args")` for a bad `planets`, `steps`, `tol`, `crank` or `over`, at `caller_source()`. A `Mesh` or `Planetary` of the wrong type is `GearError`.

- [ ] **Step 7: Codes and spec.** `gear-mesh-gap` and `gear-interference` go in `STOPPING`, commented `# the gear checks' failures (G1, mech.meshes and mech.turns), as follows-rule is a card rule's`. Main spec §4.2, "Errors from checks", gains:
  - `` - `gear-mesh-gap` (error): `mech.meshes(a, b, mesh)` measured a gear pair off the mesh's predicted flank gap ((b_a + b_b)/2 · cos α) by more than its tolerance (0.02mm): the gears are misplaced or misphased; the message names each pair and its distance *(G1)* ``
  - `` - `gear-interference` (error): `mech.turns(...)` moved the evaluated gears rigidly to sampled crank angles over one mesh period (360deg/z_ring of carrier) and two touched or overlapped; the message names the first angle and pair *(G1)* ``
  - The Part tests paragraph gains a sentence: kits may yield `PartDistance` and `RigidSweep` declarations (`mech.meshes`, `mech.turns`).

- [ ] **Step 8: Run** `uv run pytest tests/kernel/test_rigid_sweep.py tests/mech/test_turns.py tests/kernel/test_checks.py tests/test_meta.py -q`; expect PASS.

- [ ] **Step 9: Commit:**

```bash
git add src/aicad/checks.py src/aicad/kernel/measure.py src/aicad/kits/mech/checks.py src/aicad/kits/mech/__init__.py \
  src/aicad/diagnostics.py tests/kernel/test_rigid_sweep.py tests/mech/test_turns.py docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "G1 Task 6: meshes and turns: PartDistance and RigidSweep in the kernel, gear-mesh-gap and gear-interference, the period claim confirmed

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Ready-made parts, discovery and docs

**Files:**
- Create: `src/aicad/kits/mech/parts.py`, `src/aicad/kits/mech/help.py`, `examples/gearbox/project.toml`, `examples/gearbox/.gitignore`, `examples/gearbox/parts/gearbox.py`, `tests/mech/test_parts.py`, `tests/mech/test_discovery.py`.
- Modify:
  - `src/aicad/kits/mech/__init__.py` (export `SpurGear`, `RingGear`, `gears_text`), `src/aicad/kits/mech/tooth.py` (sketches carry `kit="mech"`);
  - `src/aicad/core/sketch.py` (`Sketch.kit`), `src/aicad/tree.py` (`feature_args`: `kit`);
  - `src/aicad/skills/__init__.py` (`HINTS`, `_facts`), `src/aicad/_build.py` (`_gear_hints`), `src/aicad/diagnostics.py` (`gears-available` in `ADVISORY`);
  - `src/aicad/cli.py` (`help gears`), `src/aicad/mcp_server.py` (`GEARS_URI`);
  - `src/aicad/skills/working-to-a-standard/aicad.toml`, its `SKILL.md` and `resources/sounds-like.md`; `src/aicad/skills/designing-for-fdm/SKILL.md`, its `resources/numbers.md` and `resources/sounds-like.md`;
  - `README.md` (a "Gears" section; `Pose` and `.at()` in "An assembly"), `tests/test_skills.py` (`MATCHES`), `tests/test_m2c_examples.py` (the five examples);
  - main spec §4.2 (`gears-available`), §6 (the `aicad help gears` row, the resource), §10 (a G1 row in the milestone table).

**Interfaces:**
- *Consumes:* everything above.
- *Produces:*
  - `SpurGear(spec=None, width=None, bore=None, **params)`: a `Part` with params `spec: GearSpec = GearSpec(20, 1.5*mm)` and `width: Length = 8*mm`, and external state `bore` (None, a diameter `Quantity`, or a `Sketch`).
    - Its build: `self.teeth = Extrude(gear_sketch(spec), width)`; with a bore, `self.hole = Extrude(<circle or sketch>.on(self.teeth.end), cut=True)`.
    - Ports `bottom` (`teeth.start`), `top` (`teeth.end`), `axis` (`self.origin`).
    - `checks()`: with a bore, `bore inside the root`: its largest radius plus the profile's `min_wall` must be at most the root radius (fix `"a smaller bore or a larger gear"`).
    - An internal spec, or a bore that is neither, is `bad-gear` at the constructing line.
  - `RingGear(spec=None, width=None, rim_d=None, **params)`: params `spec: GearSpec = GearSpec(60, 1.5*mm, internal=True)` and `width: Length = 8*mm`, and external `rim_d` (None: `root_d + 2 × 2.4mm`).
    - Its build: `self.body = Extrude(Sketch.circle(rim_d / 2), width)`, then `self.teeth = Extrude(ring_sketch(spec).on(self.body.end), cut=True)` (on the top face, so +u is +x).
    - Ports `bottom`, `top` (the body's faces), `axis`.
    - `checks()`: `rim wall`: (rim_d − root_d)/2 at least the profile's `min_wall`.
  - `gears_text() -> str` (no trailing newline): `aicad help gears` and `aicad://reference/gears`.
  - `Sketch.kit: str | None = None` (a dataclass field after `placement`); the tree's feature record gains `"kit": "mech"` for an `Extrude` or `Revolve` whose sketch has one; skill matching counts it as kit `mech`.
  - The `gears-available` hint: info, advisory, at the first place a user part file the build loaded names `gear`, `gears`, `gearbox` or `planetary` in prose (a docstring, comment or string). It fires when none of those files imports `aicad.kits.mech` (`import aicad.kits.mech`, `from aicad.kits.mech import ...`, `from aicad.kits import mech`), and only for a build that evaluated, as `card-available`. Message: `<file:line> names gearbox: aicad has involute gears (aicad help gears): mech.Planetary.options(ratio=, planets=, fits_in=) picks the tooth counts, mech.gear_sketch and mech.ring_sketch draw them, mech.meshes and mech.turns prove they mesh and turn`.

- [ ] **Step 1: Write the failing tests.** `tests/mech/test_parts.py`:

```python
"""SpurGear and RingGear (G1 Task 7, spec §2.5), and the README's planetary
example, which is examples/gearbox verbatim."""
import re
from pathlib import Path

import pytest

from aicad import Assembly, Sketch, build, fit, mm
from aicad.kits import mech

REPO = Path(__file__).parents[2]


class Pair(Assembly):
    def build(self):
        gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.5 * mm, planets=3)
        self.sun = mech.SpurGear(gb.sun, 6 * mm, bore=Sketch.d_shape(fit(5 * mm, "clearance"), 4.5 * mm)).at(
            gb.sun_pose())
        self.ring = mech.RingGear(gb.ring, 6 * mm, gb.rim_d).at(gb.ring_pose())


def test_ready_made_gears_build_with_their_ports_and_bore():
    result = build(Pair())
    assert result.ok, str(result)
    sun, ring = result.tree["children"]
    assert {p["name"] for p in sun["ports"]} == {"bottom", "top", "axis"}
    assert sun["params"]["spec"]["teeth"] == 12 and sun["params"]["width"] == {"value": 6.0, "unit": "mm"}
    assert [f["name"] for f in sun["features"]] == ["teeth", "hole"]
    assert any(f.get("kit") == "mech" for f in sun["features"])
    assert any(c.name.endswith("bore inside the root") and c.passed for c in result.checks)


def test_a_bore_too_big_for_the_root_fails_its_check():
    class Big(Assembly):
        def build(self):
            self.gear = mech.SpurGear(mech.GearSpec(12, 1 * mm), 4 * mm, bore=9 * mm)

    [check] = [c for c in build(Big()).checks if "bore" in c.name]
    assert not check.passed and "a smaller bore" in check.message


def test_the_wrong_spec_or_bore_is_bad_gear_at_the_line():
    with pytest.raises(mech.GearError) as exc:
        mech.SpurGear(mech.GearSpec(42, 1 * mm, internal=True), 4 * mm)
    assert "RingGear" in exc.value.message and exc.value.source.startswith(__file__)
    with pytest.raises(mech.GearError):
        mech.SpurGear(mech.GearSpec(20, 1 * mm), 4 * mm, bore="5mm")


def test_the_readme_gears_block_is_the_example():
    text = (REPO / "README.md").read_text(encoding="utf-8")
    section = text[text.index("## Gears"):]
    block = re.search(r"```python\n(.*?)```", section, re.DOTALL).group(1)
    assert block == (REPO / "examples" / "gearbox" / "parts" / "gearbox.py").read_text(encoding="utf-8")
```

  `tests/mech/test_discovery.py`:

```python
"""Finding the gears (G1 Task 7, spec §3): the gears-available hint, routing
to working-to-a-standard, and aicad help gears equal over the CLI and MCP."""
import pytest

from aicad import build_file, skills
from aicad.cli import main
from aicad.kits import mech


@pytest.fixture(autouse=True)
def package_skills(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv(skills.ENV, str(skills.PACKAGE_DIR))
    monkeypatch.setenv(skills.ENV_ONLY, "1")


def _project(tmp_path, code):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "p.py").write_text(code)
    return build_file("parts/p.py", root=tmp_path)


def test_a_file_naming_a_gearbox_without_mech_gets_the_hint(tmp_path):
    result = _project(tmp_path, '"""A holder for a planetary gearbox."""\nfrom aicad import Box, Part, mm\n\n\n'
                                "class Holder(Part):\n    def build(self):\n"
                                "        self.body = Box(10 * mm, 10 * mm, 10 * mm)\n")
    [hint] = [d for d in result.diagnostics if d.code == "gears-available"]
    assert hint.level == "info" and hint.source.endswith("p.py:1")
    assert "names planetary gearbox" not in hint.message and "names planetary" in hint.message
    assert "aicad help gears" in hint.message
    assert "working-to-a-standard" in [s["name"] for s in result.skills]


def test_a_file_using_mech_gets_no_hint_and_is_routed_by_its_kit(tmp_path):
    result = _project(tmp_path, '"""One spur gear."""\nfrom aicad import Extrude, Part, mm\nfrom aicad.kits import mech\n\n\n'
                                "class Gear(Part):\n    def build(self):\n"
                                "        self.teeth = Extrude(mech.gear_sketch(mech.GearSpec(20, 1.5 * mm)), 5 * mm)\n")
    assert result.ok, str(result)
    assert not [d for d in result.diagnostics if d.code == "gears-available"]
    [standard] = [s for s in result.skills if s["name"] == "working-to-a-standard"]
    assert "kit mech" in standard["why"]


def test_help_gears_is_the_text_the_mcp_resource_serves(capsys):
    assert main(["help", "gears"], supervise=False) == 0
    assert capsys.readouterr().out.rstrip("\n") == mech.gears_text()
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import GEARS_URI, create_server

    assert GEARS_URI == "aicad://reference/gears"
    server = create_server()
    [content] = list(anyio.run(server.read_resource, GEARS_URI))
    assert content.content == mech.gears_text()


def test_help_gears_covers_the_layers_conventions_checks_and_fixes():
    text = mech.gears_text()
    for words in ("Planetary.options", "GearSpec", "gear_sketch", "ring_sketch", "Mesh", "pose_b", "SpurGear",
                  "RingGear", "a tooth on +u", "a tooth space on +u", "gear_backlash", "meshes", "turns",
                  "gear-mesh-gap", "gear-interference", "bad-gear", ".at(", "crank"):
        assert words in text, words
```

  Note: `_first_keyword` takes the longest keyword at the first place, and "planetary gearbox" is two keywords, so the hint names `planetary`. `test_skills.py`'s `MATCHES["working-to-a-standard"]` becomes `skills.Match(follows=True, kits=("mech",), lints=("card-available", "gears-available"))`.

- [ ] **Step 2: Run them; see them fail:** `uv run pytest tests/mech/test_parts.py tests/mech/test_discovery.py -q`.

- [ ] **Step 3: Implement the parts** (`mech/parts.py`): the core of `SpurGear`:

```python
class SpurGear(Part):
    """An external spur gear (G1 spec §2.5): an Extrude of `gear_sketch(spec)`,
    `width` along +z from its origin, a tooth on +x; an optional bore, a
    diameter or a Sketch (`Sketch.d_shape` for a D-shaft), cut through.
    Ports `bottom` and `top` (its faces) and `axis` (its origin, on the gear's
    axis). It follows the project's process and material. Place it at a
    gearbox's pose: `.at(gb.sun_pose(self.crank))`."""

    spec: GearSpec = GearSpec(20, 1.5 * mm)
    width: Length = 8 * mm

    def __init__(self, spec=None, width=None, bore=None, **params):
        if spec is not None:
            params["spec"] = spec
        if width is not None:
            params["width"] = width
        super().__init__(**params)
        if self.spec.internal:
            raise GearError(f"{self.spec.label} is a ring: use mech.RingGear", source=caller_source())
        self.bore = _bore(bore, caller_source())

    def build(self):
        self.teeth = Extrude(gear_sketch(self.spec), self.width)
        if self.bore is not None:
            hole = Sketch.circle(self.bore / 2) if isinstance(self.bore, Quantity) else self.bore
            self.hole = Extrude(hole.on(self.teeth.end), cut=True)
        self.port("bottom", self.teeth.start)
        self.port("top", self.teeth.end)
        self.port("axis", self.origin)
```

  `_bore(value, source)` accepts None, a length (`require`) or a `Sketch`, else `bad-gear` (`bore is a diameter like 5*mm or a Sketch like Sketch.d_shape(5*mm, 4.5*mm), got '5mm'`). A sketch bore's largest radius is the largest of `|span("u")|` and `|span("v")|` ends. `RingGear` follows the same shape.

- [ ] **Step 4: Implement routing and the hint.**
  - `Sketch.kit` (dataclass field `kit: str | None = None` after `placement`, before `source`); `gear_sketch` and `ring_sketch` return `dataclasses.replace(sketch, kit="mech")`.
  - `tree.feature_args` adds `"kit": sketch.kit` for an `Extrude` or `Revolve` whose sketch has one, and its docstring says so.
  - `skills._facts` appends each feature record's string `kit` to `kits`.
  - `skills.HINTS = ("card-available", "gears-available")`.
  - `_build._with_guides` adds `result.diagnostics += _gear_hints(result.tree)` beside the card hints, for an evaluated build:

```python
GEAR_WORDS = ("gear", "gears", "gearbox", "planetary")


def _gear_hints(tree: dict | None) -> list[Diagnostic]:
    """The `gears-available` hint (G1): an info at the first place the
    user's part files (`_source_files`) name a gear word in prose, when none
    of them imports aicad.kits.mech. Never breaks a build."""
    from aicad.profile import find_root

    if tree is None:
        return []
    try:
        files = _source_files(tree)
        if any(_uses_mech(f) for f in files):
            return []
        found = _first_keyword(list(GEAR_WORDS), [s for f in files for s in _text_segments(f)])
    except Exception:  # builtin-ok: the hint is advice, never a fault of the build
        return []
    if found is None:
        return []
    file, line, named = found
    source = f"{file}:{line}"
    return [Diagnostic(INFO, "gears-available", tree["path"],
                       f"{display_source(source, find_root(file))} names {named}: aicad has involute gears (aicad help "
                       "gears): mech.Planetary.options(ratio=, planets=, fits_in=) picks the tooth counts, "
                       "mech.gear_sketch and mech.ring_sketch draw them, mech.meshes and mech.turns prove they mesh "
                       "and turn", source=source)]


def _uses_mech(file: str) -> bool:
    try:
        module = ast.parse(Path(file).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return False
    for node in ast.walk(module):
        if isinstance(node, ast.Import) and any(a.name == "aicad.kits.mech" or a.name.startswith("aicad.kits.mech.")
                                                for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module and (
                node.module == "aicad.kits.mech" or node.module.startswith("aicad.kits.mech.")
                or (node.module == "aicad.kits" and any(a.name == "mech" for a in node.names))):
            return True
    return False
```

  - `gears-available` joins `ADVISORY`, and the comment above it says what it is.
  - `working-to-a-standard/aicad.toml`:

```toml
# Listed when a part follows a spec card (follows()), or a part file names a
# card's standard without following it (the card-available hint, M2e); when a
# part draws gears with aicad.kits.mech, or a part file names gears without it
# (the gears-available hint, G1). For a standard with no card,
# designing-for-fdm, machining-parts and designing-an-object point here; read
# it by name.
[match]
follows = true
kits = ["mech"]
lints = ["card-available", "gears-available"]
```

- [ ] **Step 5: Implement help.** `mech/help.py`'s `gears_text()` returns these lines joined by `"\n"`:

```text
aicad gears: involute spur and internal gears and planetary sets (aicad.kits.mech; from aicad.kits import mech)

Start at the top
  a gearbox (ring fixed, sun in, carrier out): GB = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60*mm)[0]
    ranked tooth sets that fit, each with its numbers (print(opts)); explain=True also lists the rejected sets near the ratio and why
    or mech.Planetary(sun=12, planet=15, ring=42, module=1.5*mm, planets=3): validated; a small fault is repaired and GB.changes says what
  GB.sun, GB.planet, GB.ring: GearSpecs, shifts set (ring = sun + 2·planet); GB.sun_planet, GB.planet_ring: Meshes
  GB.ratio = 1 + ring/sun; GB.mesh_period = 360deg/ring of carrier; GB.centre_distance; GB.rim_d (the ring's outside)
  poses for any crank (the carrier's turn): GB.sun_pose(crank), GB.planet_poses(crank), GB.ring_pose(), GB.carrier_pose(crank); n= lifts any of them
  a pair: m = mech.Mesh(a, b) (a ring as b: an internal pair): m.centre_distance, m.working_pressure_angle, m.ratio, m.contact_ratio, m.flank_gap
    m.pose_b(angle_a=0*deg, at=0*deg): b's Pose, a at the origin turned angle_a, b in direction at
  one gear: mech.GearSpec(teeth, module, pressure_angle=20*deg, shift="auto", backlash=None, internal=False, addendum=1.0, dedendum=1.25, root_fillet=None)
    .pitch_d .base_d .tip_d .root_d .tooth_thickness .top_land .shift .undercut .backlash

Draw and place
  mech.gear_sketch(spec): an external gear's outline, centred, a tooth on +u: Extrude(mech.gear_sketch(GB.sun), 6*mm)
  mech.ring_sketch(spec): a ring's toothed hole, a tooth space on +u: cut it from a disc on its top face,
    Extrude(mech.ring_sketch(GB.ring).on(self.body.end), cut=True)
  keys per tooth k: root_k, fillet_k_cw, radial_k_cw, flank_k_cw (one spline through 12 involute points), tip_k, then the _ccw side
  ready-made parts: mech.SpurGear(spec, width, bore=None) (bore: a diameter, or Sketch.d_shape(...) for a D-shaft); mech.RingGear(spec, width, rim_d)
    ports bottom, top, axis; they follow the project's process and material
  place with .at(pose): self.sun = mech.SpurGear(GB.sun, 6*mm).at(GB.sun_pose(self.crank));
    self.planets = mech.SpurGear(GB.planet, 6*mm).at_each(GB.planet_poses(self.crank)); a crank: Angle param turns the train (-o crank=3deg)

Conventions
  turn 0: an external gear has a tooth on +u (+x as placed), a ring a tooth space; every turn is about +z, counterclockwise
  phase: b at direction θ from a turns θ + 180deg - 180deg/z_b + (z_a/z_b)(θ - φ_a); a ring as b turns β - (z_a/z_b)(β - φ_a), β = θ + 180deg
  backlash: [fits] gear_backlash in project.toml (default 0.1mm, 0.05mm for cnc) thins every tooth at the pitch circle; a mesh's flank gap is (b_a + b_b)/2 · cos(pressure angle)
  shift="auto": x = max(0, 1 - z·sin²(α)/2) on an external gear (no undercut); a planetary's ring takes sun + 2·planet, so both meshes share one centre distance
  defaults (typical for a 0.4mm nozzle): module 1.5mm (1 to 2mm; under 1mm warns), 20deg, root fillet 0.38m, top land at least the nozzle's width

Checks, in an assembly's checks()
  yield from GB.checks()   analytic, milliseconds: undercut, top land, module, contact ratio (under 1.2 fails, under 1.3 warns), ring shift, coaxial, assembly, neighbour
  yield mech.meshes(self.sun, self.planets, GB.sun_planet)   distance() of each pair is the flank gap within 0.02mm, else gear-mesh-gap: misplaced or misphased
  yield mech.turns(self, GB, sun=self.sun, planets=self.planets, ring=self.ring)   the solids moved rigidly to 5 crank angles over one mesh period; a touch is gear-interference, naming the angle and pair

Refusals (bad-gear, at the line) and their fixes
  undercut at an explicit shift: shift="auto", or more teeth
  pointed teeth (top land 0 or less): less shift, a smaller addendum, more teeth
  a Mesh of different modules or pressure angles, a ring as a, a ring no larger than its mate
  counts that are not a planetary set: the ring is repaired to sun + 2·planet, or the sun by a tooth or two for (sun + ring)/planets; otherwise the nearest valid sets are listed
  options() with no survivor: the nearest rejected sets with their reasons; widen fits_in or ratio_tol

Printing (designing-for-fdm, Gears): print gears flat; a D-shaft bore, not a round press fit; planets slide in axially; raise gear_backlash if they bind
```

  `cli.py`: `help` choices gain `"gears"` (its help text: `'gears' the gear kit: layers, conventions, checks and fixes`), and `cmd_help` maps it to `gears_text`. `mcp_server.py`: `GEARS_URI = "aicad://reference/gears"  # aicad help gears (G1)`, registered as `text/plain` with the description `"the gear kit (aicad.kits.mech): the layers, conventions, checks and fixes (the text of aicad help gears)"`.

- [ ] **Step 6: The skills' text.**
  - `designing-for-fdm/SKILL.md`, before "## Known limits":

```markdown
## Gears

- **Start from the solver**, never from involute maths: `mech.Planetary.options(ratio=, planets=, fits_in=)` for a gearbox, `mech.GearSpec` for one gear (`aicad help gears`).
- **Module** 1.5mm suits a 0.4mm nozzle; 1mm is the floor (`resources/numbers.md`). Every top land at least one extrusion width.
- **Backlash** is `[fits] gear_backlash`, each tooth's thinning (0.1mm on FDM); raise it toward 0.2mm if printed gears bind.
- **Print flat**, the gear's face on the bed (its axis along Z).
- **Shafts** go in a D-shaft bore (`Sketch.d_shape` with `fit()`), not a round press fit, for torque.
- **Planets slide in axially:** a ring traps its planets radially, so leave the ring open on one side.
```

  - `designing-for-fdm/resources/numbers.md` gains these rows:
    - module for a 0.4mm nozzle: 1.5 to 2mm, 1mm the floor for a well-calibrated printer (https://www.sovol3d.com/blogs/news/3d-printing-gears-that-actually-work-backlash-orientation-and-material-tips);
    - backlash per gear: 0.1 to 0.2mm, 0.2 to 0.4mm per mesh (the same Sovol URL);
    - root fillet: 0.3 to 0.5 times the module (Sovol);
    - top land: at least the nozzle's width, 0.4mm, typical (aicad's rule).
  - Its `sounds-like.md`: `| "the gears bind", "too tight", "they seize" | backlash: raise [fits] gear_backlash; check the flank gap with mech.meshes |` and `| "the teeth skip", "it jumps a tooth" | contact ratio and centre distance: GB.checks(); a stiffer ring wall |`.
  - `working-to-a-standard/SKILL.md`'s "Decide first" table: `| involute gears: spur, internal, a planetary set | KHK's gear dimensions and the planetary conditions, in aicad.kits.mech (aicad help gears) | mech.Planetary.options(...) first; mech.SpurGear/RingGear or gear_sketch/ring_sketch; mech.meshes and mech.turns in checks() |`.
  - Its `sounds-like.md`: `| "a 4:1 gearbox", "planetary", "sun and planets" | mech.Planetary.options(ratio=4, planets=3, fits_in=...) |`.
  - Keep each `SKILL.md` within 130 lines (`tests/test_skills.py`).

- [ ] **Step 7: The example and the README.**
  - `examples/gearbox/project.toml`: `[project]` `process = "fdm"`, `material = "petg"`.
  - `examples/gearbox/.gitignore`: `out/` and `.aicad/` on two lines.
  - `examples/gearbox/parts/gearbox.py`:

```python
"""A planetary gearbox printed in PETG: the sun turns on a 5mm D-shaft, the ring is held, and the carrier turns
4.4 times slower. mech.Planetary.options picks the tooth counts (aicad help gears), and every gear sits at its pose
for the crank, so `aicad build parts/gearbox.py -o crank=3deg` turns the whole train."""
from aicad import Angle, Assembly, Extrude, Part, Sketch, deg, fit, mm, no_interference
from aicad.kits import mech

GB = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm)[0]  # sun 15, planets 18, ring 51, module 1mm
WIDTH = 6 * mm
PIN = 3 * mm


class Carrier(Part):
    """A plate under the gears, a pin up through each planet, and a hole for the sun's shaft."""

    def build(self):
        self.plate = Extrude(Sketch.circle(GB.centre_distance + 5 * mm), 3 * mm)
        self.shaft_hole = Extrude(Sketch.circle(4 * mm).on(self.plate.end), cut=True)
        pins = [(p.u, p.v) for p in GB.planet_poses(0 * deg)]
        self.pins = Extrude(Sketch.circle(PIN / 2).on(self.plate.end).at_each(pins), WIDTH + 0.5 * mm)


class Gearbox(Assembly):
    crank: Angle = 0 * deg  # the carrier's turn: every pose follows it

    def build(self):
        shaft = Sketch.d_shape(fit(5 * mm, "clearance"), 4.5 * mm)
        self.sun = mech.SpurGear(GB.sun, WIDTH, bore=shaft).at(GB.sun_pose(self.crank))
        self.planets = mech.SpurGear(GB.planet, WIDTH, bore=fit(PIN, "clearance")).at_each(GB.planet_poses(self.crank))
        self.ring = mech.RingGear(GB.ring, WIDTH, GB.rim_d).at(GB.ring_pose())
        self.carrier = Carrier().at(GB.carrier_pose(self.crank, n=-3.5 * mm))

    def checks(self):
        yield from GB.checks()
        yield mech.meshes(self.sun, self.planets, GB.sun_planet)
        yield mech.meshes(self.planets, self.ring, GB.planet_ring)
        yield mech.turns(self, GB, sun=self.sun, planets=self.planets, ring=self.ring)
        yield no_interference(self.carrier, self.planets)


__main_part__ = Gearbox
```

  - README: a "## Gears" section after "## Modelling" (before "## Features"):
    - one paragraph: the agent starts at `mech.Planetary.options`, the kit returns specs and poses, the agent designs the carrier;
    - a `toml project.toml` block, `[project] process = "fdm"` and `material = "petg"`;
    - the `python` block, the example file verbatim (`README.md`'s python blocks build clean in `tests/test_m2c_examples.py`);
    - a paragraph on the three checks and `[fits] gear_backlash`, ending "`aicad help gears` has the rest".

    "An assembly" gains a sentence: "`.at()` also takes one `Pose(u, v, n, turn)`: `Peg().at(Pose(20*mm, 5*mm, turn=90*deg))`; `turn=` turns a child about +z (`.at(x, y, z, turn=)`), which is how a gear is phased".
  - `tests/test_m2c_examples.py`: `PROJECTS` gains `"gearbox"`, and the examples test expects the five tops (`gearbox` added). Rename it to `test_the_examples_are_exactly_these`.

- [ ] **Step 8: The specs.** Main spec:
  - §4.2, *Advisory*: `` - `gears-available` (info): a part file the build loaded names a gear word (`gear`, `gears`, `gearbox`, `planetary`) in prose and none of the files imports `aicad.kits.mech`: it points to `aicad help gears` (the `card-available` mechanism; G1) ``.
  - §6: the commands table gains `` | `aicad help gears` | | the gear kit's reference (`aicad.kits.mech.gears_text()`): layers, conventions, checks and fixes; the MCP resource `aicad://reference/gears` (`text/plain`) serves the same text (G1) | ``, and the resources list names `aicad://reference/gears`.
  - §10's milestone table gains a row after M2f: `` | **G1 Gears I** | `docs/superpowers/specs/2026-10-07-aicad-g1-gears-design.md`: `Sketch.path(...).spline_through` in the core; `aicad.kits.mech`: `GearSpec`, `gear_sketch`/`ring_sketch`, `Mesh`, the `Planetary` solver, `SpurGear`/`RingGear`, the `meshes` and `turns` checks, `[fits] gear_backlash` | an agent designs a printed planetary gearbox that provably meshes and turns | ``.

- [ ] **Step 9: Run** `uv run pytest tests/mech tests/test_skills.py tests/test_meta.py tests/test_reference.py tests/test_m2d_help_lints.py tests/test_m2c_examples.py tests/test_tree.py tests/test_schema.py -q`; expect PASS.

- [ ] **Step 10: Commit:**

```bash
git add src/aicad/kits/mech/ src/aicad/core/sketch.py src/aicad/tree.py src/aicad/skills/ src/aicad/_build.py \
  src/aicad/diagnostics.py src/aicad/cli.py src/aicad/mcp_server.py examples/gearbox/ README.md tests/mech/ \
  tests/test_skills.py tests/test_m2c_examples.py docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "G1 Task 7: SpurGear and RingGear, aicad help gears (CLI and MCP), the gears-available hint and kit routing, the README's gearbox

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: The probe and the close (controller-run)

**Files:**
- Create: `docs/superpowers/practice/g1-probe-after/BRIEF.md`, `docs/superpowers/practice/g1-probe-after/project/` (the session's work), `docs/superpowers/practice/g1-probe-after/REPORT.md` (the session's report, then the controller's comparison).
- Modify: the G1 spec (status, an `## Outcome` section), `docs/superpowers/roadmap-backcast-cnc-router.md` (the G1 row's status), main spec §10 (the G1 row's status, "Milestone G1: done" and carry-overs).

- [ ] **Step 1: The brief.** Write `BRIEF.md`, the first probe's "given" intake (its `gearbox.py` docstring) as a user would ask:

  > Design a small planetary reduction gearbox to 3D print in PETG on an FDM printer, turned smoothly by hand. It has a sun gear, three planet gears, a ring gear and a carrier. The reduction should be about 4:1 to 5:1, and the whole thing must fit inside a 60mm circle. The sun is driven by a 5mm D-shaft. Work in `docs/superpowers/practice/g1-probe-after/project/` (an aicad project; `project.toml` is there). When you are done, write `REPORT.md` there with four sections, as the first probe did: 1. What I built; 2. Stuck points (each: wanted, had to, what would have helped); 3. Commands that failed; 4. Renders and exports.

  Create `project/project.toml` with `[project]` `process = "fdm"` and `material = "petg"`, as the first probe's.
- [ ] **Step 2: One session.** Dispatch one fresh agent (model sonnet, as the first probe), with only the brief and the checkout at the G1 head. Nothing about the kit's internals, the spec or this plan. Its working directory is the project; it may use the CLI, `aicad help`, the skills and the README. Keep its transcript's commands and timings in the report. If it ends without a gearbox that builds, record that; do not rescue it.
- [ ] **Step 3: Compare.** Append to `REPORT.md` a section "Against the first probe":
  - a table of the first probe's nine stuck points (`docs/superpowers/practice/g1-probe/REPORT.md`), each marked gone, reduced or remaining, with the evidence;
  - the new stuck points;
  - whether the build passes `gb.checks()`, `meshes` and `turns`;
  - whether any gear maths was hand-written;
  - build times.

  Spec success criterion 5 is judged from this. No scoring.
- [ ] **Step 4: Close.**
  - The G1 spec: `**Status:** done (<date>, branch g1)` and an `## Outcome` section, each success criterion with its test or evidence, the benchmark, the probe's result and the carry-overs.
  - The roadmap's G1 row: status `done (<date>)`.
  - Main spec §10: the G1 row ends `**Done** (<date>; "Milestone G1: done", below)`; a "**Milestone G1: done**" paragraph after M2e's carry-overs; "**Milestone G1 carry-overs:**" for what the probe and the review left (for example the probe's stuck points 5 to 7 belong to M3a and M2f).
- [ ] **Step 5: Review and the suite.**
  - The final whole-branch review (opus) against the spec and this plan, and its fixes, each committed.
  - Then one full suite: `uv run pytest -q`; expect all to pass. Sweep any stray python processes afterwards (`pgrep -fl python`, your own only).
- [ ] **Step 6: Commit:**

```bash
git add docs/superpowers/practice/g1-probe-after/ docs/superpowers/specs/2026-10-07-aicad-g1-gears-design.md \
  docs/superpowers/roadmap-backcast-cnc-router.md docs/superpowers/specs/2026-09-26-aicad-design.md
git commit -m "G1 close: the probe after (report against the first probe), spec outcome, roadmap and Milestone G1: done

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

## Success criteria → their tests or evidence

| Spec §6 | Where |
|---|---|
| 1. The spline builds, names its face, measures, exports, booleans; refusals; benchmark recorded | Task 1: `tests/core/test_sketch_spline.py`, `tests/kernel/test_sketch_spline.py`, the spec's benchmark note |
| 2. KHK dimensions; flank normals tangent to the base circle; profiles render | Task 2 `test_spec.py`; Task 3 `test_tooth.py` (the involute and self-test tests), `docs/superpowers/practice/g1-renders/` |
| 3. `meshes` at the flank gap within 0.02mm; `turns` passes, a misphase fails; the period claim | Task 4 `test_mesh.py`; Task 5 `test_planetary.py`; Task 6 `test_turns.py`, `test_rigid_sweep.py` |
| 4. `options(ratio=4.5, planets=3, fits_in=60mm)` ranked, each built set passes; explicit counts repaired or refused | Task 5 `test_planetary.py`; Task 7's example (built clean in `test_m2c_examples.py`) |
| 5. One probe session; its stuck points against the first nine | Task 8 `g1-probe-after/REPORT.md` |
| 6. No regression | Task 8's full suite |

## Decisions this plan makes where the spec is open

1. **`ring_sketch(spec)` returns the ring's toothed hole, not an annulus.** A `Sketch` is one simple closed region, with no holes. The ring is a disc with the hole cut through it from its top face (`RingGear` does it), as the first probe did. `rim_d` belongs to `RingGear` and `Planetary.rim_d`.
2. **The flank gap is (j/2)·cos α, not cos α_w.** Turning an involute by δ moves it r_b·δ along its normal. Thinning a tooth by b at the reference circle turns each flank by b/(2r), so each flank moves (b/2)·cos α, whatever the centre distance. The two agree for unshifted pairs, which is all the probe measured.
3. **The internal pair's working pressure angle uses x_ring − x_pinion.** The research note's `(x1 − x2)` is a sign slip. KHK's internal example (inv α_w = 0.060401 with x₂ = 0.5) needs x_ring − x_pinion. So do BOSL2's "ring shift ≥ mate's" and the report's claim that the two meshes of a planetary share α_w.
4. **"Natural" spline ends are OCCT's own.** `GeomAPI_Interpolate` without tangents does not give zero end curvature (measured while planning). Without tangents, the kernel's interpolation sets the ends. A tangent arc after a spline needs its `end_tangent`. "Fewer than 2 points" counts the points after the current one.
5. **Spec warnings are passing checks with a note.** Checks only pass or fail. A contact ratio under 1.3, and a module under 1mm on FDM, pass with a `warning: ...` message (`Check.note`). Failures end with their fix (`Check.fix`).
6. **`gear_backlash` is its own profile field.** It is not a `fits` mode (`fit()` iterates those). It defaults by process: 0.05mm for `cnc`; 0.1mm for `fdm`, `sls` and `none` (aicad has no resin process).
7. **A spec's backlash is read when used.** `GearSpec(backlash=None)` reads the active profile at the moment of use, not at construction. A module-level spec then still builds with the project's value, and the read lands in the part's cache key. The tree's `to_plain()` shows the value used and where it came from.
8. **A slight undercut is accepted:** up to 0.07 modules below the limit. KHK's own internal example uses a 16-tooth unshifted pinion, so "16+ teeth" is the unshifted floor at 20°. The auto shift still applies the full theoretical value.
9. **`Part.at(pose)`.** The research's API and the README place gears with `.at(gb.sun_pose(crank))`, and `.at()` took only numbers. This is one general addition to the core. The pose methods take `n=` for an axial offset.
10. **Ranking "size" means module, larger first, then the smaller rim.** The envelope is already a filter, and bigger teeth print better. *(Final fix I2: after the module, the smaller rim ranks before the contact ratio, so `options()` without `fits_in` puts the 12/15/42 class first, not the largest set; its suns stop at 40 teeth without `fits_in`, and a refusal's nearest sets search round the given sun.)* The default `ring_wall` is 2.4mm (typical: six 0.4mm lines; the first probe's wall). The top-land minimum is the profile's nozzle.
11. **No surviving option is `bad-gear`**, naming the nearest rejected sets and their reasons, not an empty list.
12. **`Mesh` refuses what has no geometry.** Module or pressure-angle mismatch, a ring as `a`, and a ring no larger than its mate are refused at construction; the rest are checks.
13. **`turns` moves gears by the delta between the built crank and each sample.** The built crank is the assembly's `crank` param, or 0deg. A gear lifted along the axis keeps its lift. Touching counts as a clash, and no boolean is run (OCCT-039: `BRepAlgoAPI_Common` can hang on the coincident faces of meshed gears).
14. **The default root fillet (0.38m) is cut to fit.** A given one that does not fit is refused with the largest that does. A narrow ring space at its root needs this.
15. **Repairs:** a ring within 2 teeth of sun + 2·planet; the sun moved by up to 2 teeth (the ring following) for the assembly condition. Anything further is refused with the nearest sets.
16. **Routing "a part that uses mech":** the kit's sketches carry `kit="mech"`, the tree's feature record shows it, and skill matching reads it as kit `mech`, as wood's kit calls are read.
17. **The checks' machinery is generic.** `PartDistance` and `RigidSweep` live in `aicad.checks` and the kernel, with no gear knowledge. The kit supplies the expected gap, the motions and the messages.
18. **Tips are each gear's own:** KHK's pair tip shortening is not applied. A planetary's sun–planet root clearance stays positive (0.21m for the probe's set), and the sweep proves the rest.

## Self-review

- **Spec coverage.**
  - §1 (the spline, its refusals, OCCT, the benchmark): Task 1.
  - §2.1 `GearSpec`: Task 2. §2.2 profiles: Task 3. §2.3 `Mesh`: Task 4. §2.4 `Planetary`: Task 5. §2.5 parts: Task 7. §2.6 `meshes`/`turns`: Task 6. §2.7 `gear_backlash` and the sourced defaults: Tasks 2 and 7.
  - §3 discovery (README, help, both skills, the hint, CLI/MCP parity): Task 7.
  - §4 codes: Tasks 2, 6 and 7.
  - §5 out of scope: nothing here does it.
  - §6 criteria: the table above.
  - Decisions 1–7: the Global Constraints and Tasks 3, 5, 6 and 8.
- **Placeholders.** Formulas, signatures, defaults, messages and test code are given. The probe session's result and the benchmark's numbers are measured in their tasks, by design.
- **Type consistency.** These names are the same in every task: `GearSpec.radii()`, `tooth_half_angle`, `space_half_angle`, `given_backlash`, `backlash`, `check_of`, `GearError`, `gear_sketch`, `ring_sketch`, `Mesh.pose_b`, `pair_checks`, `planar_motion`, `Planetary.sun_pose`/`planet_poses`/`ring_pose`/`carrier_pose`, `mesh_period`, `rim_d`, `changes`, `Options.rejected`, `Rejected`, `PartDistance`, `RigidSweep`, `Sample`, `sweep_samples`, `meshes`, `turns`, `SpurGear`, `RingGear`, `gears_text`, `GEARS_URI`, `Sketch.kit`, `gear_backlash_for`, `bad-gear`, `gear-mesh-gap`, `gear-interference`, `gears-available`.
