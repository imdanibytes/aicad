"""Strength of materials: what aicad knows of a part's stiffness and strength, and the arithmetic a check of them is made
of. The materials' figures (`data`) and how a metal tires (`fatigue`), a section's properties (`sections`), a frame of
beams, ties and springs solved (`frame`), a screw joint's rating (`joints`), elastic supports in bands (`springs`) and
those a kit's parts are (`frame_springs`), and the loads a part publishes (`loading`). `kernel` reads a section off a
built body (`sections_solved`) and solves its warping (`warping`).

The checks built on it (`holds_ok`, `feet_ok`, `stiffness_ok`) are the structure kit's (`aicad.kits.structure`).

Pure Python but for `kernel`: never imports OCP or `aicad.kernel`."""
