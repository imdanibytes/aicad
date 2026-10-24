# Electrical probe (baseline) report

Status: FULL BUILD PASSES: `ok — 457 checks passed, 1 warning, 87 info` (3m49s; slowest turns 153s, tip_ok 48s). Renders done after the final edit.

## 1. What I built
- lib/electrics.py (new): LimitSwitch, SwitchBracket (6061), TripDog (6061), PowerSupply (250x127x41, material psu_assembly), SpeedController (material controller_box), terminals SWITCH_TAB 3A, PSU_OUT 15.7A, SC_TERM 20A, TRAY_PWR 8A, JST_XH3. All ratings ASSUMED (datasheets unreachable, proxy 403).
- lib/stage.py: switch on each bed rib, dog on each plate, slide rides the switch, limit_checks().
- lib/router_parts.py: tray terminals x_limit, y_limit, z_limit, pwm, drv_pwr; chain riser tongue and zs_join port.
- parts/router.py: base widened 135mm left, five feet; PSU at (-363,-145), speed controller at (-363,48); homing Y -1, X -1, Z +1; cables psu_sc, psu_drv, pwm, y_lim, x_lim, z_lim_a, z_lim; spindle cable now to the speed controller; psu_margin check and power_budget().
- Bought parts in the parts list: PSU, speed controller, three switches, M2/M3/M4 screws.

Checked by aicad (partial builds): screw_fits+reach+cables_ok 374/374; reach 65/65; feet_ok 10.7-11.4 kg on five feet; psu_margin 15.7 A over 12.75 A (10.42 spindle + 2.33 drivers) = x1.23, chosen min x1.2 (load <= 83% of rating). Dog-to-hard-stop distance measured with aicad measure at +/-pos poses: about 152.3 mm X and Y, about +50.5 mm Z top (measured, not a built-in check).
Worked out by me: conductor ampacity, voltage drop, the 2.33 A driver estimate, all part ratings/dimensions (ASSUMED).

Build note: the first full build failed 2 turns checks (Y trip dog hit the Y motor plate at plate +137 mm with dog_x 100); dog_x 80 then hit the table M6 grid (cnc-thin-wall); dog_x 50 passes. Two earlier background builds were killed with no output (an aicad stuck point for long background runs).

## 2. Stuck points
1. No datasheet access (403); want an electrical parts catalogue.
2. No conductor ampacity check (Cable current compared only to end terminals).
3. No voltage-drop check; resistance missing for 0.14mm2.
4. No supply budget primitive (custom psu_margin).
5. No PSU/switch/controller catalogue parts.
6. Terminal conflates ferrule and block.
7. Cable(current=) has no per-core split.
8. Spindle/motor lead ports take no terminal hardware (the "not checked" ferrules).
9. NemaSpec has no electrical data.
10. turns(allow=) cutter-tip only; used Slide(rides=).
11. Stage slide cannot be re-ranged for hard-stop sweeps; gap() reads built pose only.
12. Single-solid rule forced overlapping lever geometry.
13. cnc-small-hole on M2 taps needed an allow.

## 3. Commands that failed
-o which=y (unknown-param); Slide on plate in y (does not export motion); xyz(x=) bad-point; roller invalid-solid; turns allow "no tip port"; cnc-thin-wall (dog_x 120 to 100); cable clear failures (shelf reach 34 to 29, riser tongue); feet_ok 13/12.6 kg (five feet); reach block and psu_sc turn 17.1 vs 17.5 (controller to y=48); several screw_fits failures (tap depths, lengths, hole faces); reach(dog.screws) blocked by bed (without=); curl meanwell.com CONNECT 403.

## 4. Renders
renders/poseA (x=-150, y=-150, z=+40) and renders/poseB (x=+150, y=+150, z=-40), each router-iso.png, router-from-x-y+z.png, router-top.png. The PSU, speed controller and tray are clear in from-x-y+z and top. The limit switches are small and only partly legible at this scale; no close-up was made.

## Controller's note

Two of this run's background full builds were killed by the controller (it took them for leftovers while the planner measured the router's build), so the wall time includes two lost builds. The agent's last full build passed: 457 checks, 1 warning, 87 info, in 3m49s.
