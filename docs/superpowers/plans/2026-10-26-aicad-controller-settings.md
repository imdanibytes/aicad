# Controller settings: plan (2026-10-26)

Spec: `docs/superpowers/specs/2026-10-26-aicad-controller-settings-design.md`. Branch `claude/project-thread-67xiiy`.
OCCT IDs 130-139 are this thread's (none needed: the check reads no shape but the slides' placed directions).

## Tasks

1. **Inputs the model lacks.** `StepperDriver(microsteps=)` (external state, as `LimitSwitch(wiring=)`: the build
   cache keys on it; refused outside 1 to 512); `NemaSpec.full_steps` (200).
2. **The declaration.** `aicad.parts.controller`: the firmware rows with their sources (grbl 1.1's 30kHz, Grbl_Esp32's
   120,000 steps/s, FluidNC's keys), `controller_ok(machine, *, board=None, firmware="grbl_esp32")` and its
   refusals, the arithmetic the check and the pack share (`steps_per_mm`, `max_travel`, `homes_negative`, `mask`),
   `aicad help controller`.
3. **The measure.** `aicad.kernel.controller.measure_controller`: the `drives` and `trips` of the machine's
   `checks()` and of every part below (read again: never cached), the step and motor circuits, the slide's world
   direction and ISO 841's sign, the step rate, the limit input, the wiring; the record's inputs. Dispatch in
   `kernel.measure`, siblings in `check_cache._siblings`.
4. **The pack.** `aicad.fab.controller` (pure writers: `grbl-settings.txt`, `fluidnc-axes.yaml`, `README.md`),
   `aicad.kernel.fab_controller` (the `Settings` from the records, the gaps), `kernel.fab_export` (writes
   `controller/`, the README row, the seek_only notes pointing at the file, the seek_only gaps replaced by the
   controller's own), `aicad help fab`.
5. **The router.** `microsteps=8` on the three DM556Ts, `controller_ok(self)`, its docstring's "The controller".
6. **Tests.** `tests/parts/controller_bed.py`, `test_controller.py`, `test_fuzz_controller.py`.
7. **Review, after-probe, close-out.** A review of the diff; the router's fab pack and its controller files; the
   renders and `STATUS.md`; the full suite in the cloud env; the spec's Outcome, §10, the roadmap, CLAUDE.md.

## Budget

The check is pure Python over records and the tree: under 1s on the router's build (measured: the fixture's whole
build with only this check, about 1s). No cold-build budget beyond that.
