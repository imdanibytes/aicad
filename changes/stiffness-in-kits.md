### Changed

- A dial test's calibration (`tip_ok(measured=)`), a spindle nose's deflection and the machine-tool figures are in the cnc kit: `aicad.kits.cnc.kernel.tip_calibrate` (was the mech kit's), `aicad.kits.cnc.tool_springs.shaft_nose_deflection` (`aicad.structure.springs`), and `CALIBRATION` and its sources in `aicad.kits.cnc.tip_data` (`aicad.structure.stiffness_data`).
- More of aicad a kit may import (`aicad/kit/public.txt`): strength and stiffness (`aicad.structure`), meshes and elements, the rigid sweep, masses and members, and what a hole reads.
