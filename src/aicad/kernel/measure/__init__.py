"""Run part tests (spec §4.2): call `checks()` on every part of an evaluated
tree and measure each declaration from `aicad.checks` on the placed solids.

A kernel failure while measuring is reported as a failed `CheckResult`
naming the check, never a raw OCCT exception.

Errors are isolated per part and per declaration. A `checks()` method that
raises becomes one failed result named `checks` for that part, after
whatever it had already yielded; a declaration that fails (e.g. it names a
part that is not a direct child: `EncapsulationError`) becomes a failed
result for that check. Every other result, and every other part, still runs.

Which exceptions count is decided by `on_error(err) -> (message, source) |
(message, source, code) | None`: None means "not handled", and the
exception propagates. The default handles `AicadError`s only. `aicad.build()`
passes one that also handles exceptions raised by the user's own code,
which the kernel cannot tell apart from aicad bugs. A failed result carries
the error's `code`; its message names the error's path only when the
check's own path or the message does not already.

Printed as modelled: `min_wall` and `max_overhang` measure each body as its
part modelled it (`Built.local_body`), before any mate moved it, like the
lints. `no_interference`, `fits` and `gap` measure the placed assembly.

Two declarations are kits' (G1, not exported from `aicad`): `PartDistance`
(`mech.meshes_ok`) holds each pair's smallest distance, as placed, to an
expected value within a tolerance; `RigidSweep` (`mech.turns_ok`) moves the
evaluated solids rigidly through a list of steps, never rebuilding, and
fails at the first step where a pair touches or overlaps. Both measure
distances only: no boolean runs per sample (OCCT-039, and cost).

A spec-made `Holes` adds its own checks (`HoleCheck`, M6a: insert wall,
pilot wall, under seat, panel) to its part's, after the part's own; they
read its body as modelled, along rays (`kernel.hole_checks`).
`no_interference(allow=)` (M6a) passes an overlap up to the declared volume; `screw_fits` (`ScrewFits`) reads the
screw stack from the placed holes (`kernel.hole_checks`).
`threads_mate` (`ThreadsMate`, G2a) turns the evaluated screw about its thread's axis at 36 phases and reads the
distance between the two threads' faces (`kernel.thread_checks`).

`StackCheck` (L1, `levels.check`) reads a child's span along a stack's axis in the checking part's frame.

Failures say where (L1): a `gap` end may be a datum or frame port, or a datum of the checking part (its infinite
plane: `plane_distance`, `frame_separation`), and a failing gap names its nearest points and the face each lies on
(`face_at`, which `aicad measure`'s `distance()` names them with too); a failing `no_interference` gives the overlap's
box and centre in the checking part's frame (each piece's, largest first, when it is in pieces) and the faces of
each part that bound it, and puts a world point on each of those faces in `CheckResult.marks` for `render
--highlight diagnostics`. A failed result's location is also given
in the checking part's frame (`CheckResult.local_location`) for the text form.

All lengths are in mm; `location` and `marks` are world points, and the points a message names are in the checking
part's frame.

**The package.** The runner and its parts are split by what they do: `base` (what they all share: a result, a
node's unit and bodies), `distance` (OCCT's extrema and the measuring units, `PartDistance`), `static` (the checks on
the parts as placed or modelled), `sweep` (the rigid sweep's engine), `grid` (the sweep's entry and its grid of
poses, `Swept`) and `run` (`run_checks` and each declaration's `run_*` function). The names other modules and the
tests read are re-exported here; a test that patches a function patches it in the module that calls it."""
from aicad.kernel.measure.base import (OnError, _EPS, _KernelFailure, _is_wiring, _local_text, _measured, _own_message,
                                       _placed_bodies, _result, _shape, _unit_of, _units, aicad_errors_only,
                                       circuits_for, landings_for, nets_for)
from aicad.kernel.measure.distance import (_Pieces, _Unit, _box_gap, _closest, _common, _compound, _extrema, _loose_box,
                                           _nearest, _node_axis, _planar_about, _solutions, _unit, volume_props)
from aicad.kernel.measure.static import (FramesMeet, PlacedPairs, _bounding, _clearance, _faces_text, _gap, _overlap,
                                         _volume, _walk, face_at, frame_separation, plane_distance)
from aicad.kernel.units import rel
from aicad.kernel.measure.sweep import (FOLLOW_TOL, MOTION_SAFETY, REFINE, RigidSweep, SPAN_POINTS, SWEPT_MARGIN,
                                        Sample, _BandBroken, _Bands, _Moves, _allowed, _by_path, _cable_moved,
                                        _chain_bound, _followed, _leaf_keys, _motion_trsf, _mount_end, _mounted,
                                        _placed_points, _probe, _refine, _rests, _second_reading, _span_points,
                                        _step_moves, _swept_gap, _touched_end, follower_up, rides_hint, sweep_samples)
from aicad.kernel.measure.grid import grid_lines
from aicad.kernel.measure.run import (_child, _declare, _exported, _home, _reported, _resolved, _run_declared,
                                      _run_part, name_fits, name_pair, name_stack, name_sweep, records_of, run_apart,
                                      run_check, run_checks, run_fits, run_gap, run_max_overhang, run_min_wall,
                                      run_no_interference, run_part_distance, run_refused, run_rigid_sweep, run_smooth,
                                      run_stack_check, run_swept, run_threads_mate)
