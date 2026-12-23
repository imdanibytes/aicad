### Fixed

- `aicad analyse` of a design whose `checks()` is refused, or calls a check with a wrong argument, says so and exits 1. It printed an empty table and exited 0, or a traceback.
