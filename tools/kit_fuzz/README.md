# Seeded CAD kit checks

Run from the repository root with the project's Python environment.

```sh
uv run python tools/kit_fuzz/run.py
uv run python tools/kit_fuzz/run.py sheet wood --seed 42 --cases 100
uv run python tools/kit_fuzz/machining.py
```

Each module checks one property or a related group of properties. For example,
the sheet check compares the solid's volume with a straight section plus a
bend sector. The machining check rotates an eccentric shaft and compares
the reported stock sizes. These checks cover selected behaviours, not every
operation in a kit.

The runner uses each module's fixed defaults unless overridden. It continues
to the next kit after an exception, prints tracebacks and exits nonzero if any
kit fails. Run without Python optimisation because these checks use assertions.
The case count controls generated samples. Some modules also check fixed
boundary cases or build multiple parts per sample.

To replay a failure, keep the same Python and aicad versions, kit and seed.
Use the default case count or set --cases to at least the reported zero-based
case index plus one. Reduce the failing dimensions to a standalone part
before reporting. Keep expected geometry independent of the operation being
tested.

These are opt-in checks outside pytest collection. On 0.1.0 the default run
reproduced failures in machining (#70), fdm (#71), mech (#72), sewn (#73),
cut (#74) and devices (#76). These assertions intentionally remain active.
