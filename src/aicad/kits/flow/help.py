"""`aicad help flow`: the flow kit's page, the text the CLI prints and the MCP resource `aicad://reference/flow` serves.
Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad flow: air or another fluid through and past parts, solved in detail (from aicad.kits import flow, fluid)",
    "",
    "It needs OpenFOAM on this machine (Ubuntu: apt install openfoam), run as a separate program, and the solid extra "
    "(uv sync --extra solid) for the meshes. Without them the checks fail and say so.",
    "",
    "In an assembly's checks(), all heavy (aicad build --level heavy); a settled answer is kept until something it "
    "depends on changes:",
    "  inlet, outlet = fluid.opening(self.duct.inlet, 40 * mm), fluid.opening(self.duct.outlet, 40 * mm)",
    "  yield flow.past(inlet, outlet, speed=12000 * mm / s, temperature=75 * degC, walls=30 * degC, "
    "around=[self.vane])",
    "    the space the parts leave between the two openings is found and meshed; nobody draws the air. It says the "
    "push and the heat on each part of around=",
    "    fluid=   air(temperature) unless you give flow.Fluid(density, viscosity, conductivity, specific_heat, ...)",
    "    walls=   °C of every other wall; left out, no heat goes through them",
    "    turbulent=False   for slow or thick flow (a Reynolds number under about 2000)",
    "  yield flow.warms(self.vane, held=30 * degC)",
    "    the temperature through the part; where the fluid does not reach it, it is held at held=",
    "  yield flow.bends_ok(self.vane, at_most=1 * mm, modulus=((23, 1900 * MPa), (70, 1500 * MPa)))",
    "    how far the fluid's push and its own growth bend it, as stiff at each place as its temperature there leaves it",
    "",
    "warms and bends_ok read the flow.past of the same checks() that goes around their part. Together they settle both "
    "ways: a part that bends turns the flow, a part that warms takes less heat and gives way more.",
    "",
    "How finely: grid=flow.Grid(size, at_parts, first, layers) in mm (away from the parts, on them, the first of the "
    "layers on a wall), solid_size= for the parts' own meshes. One mesh gives no error band: solve again with "
    "grid=GRID.finer(1.5) and see how far the answer moves before you rely on it.",
    "",
    "Not covered: a part that shakes in the flow, movements over about a tenth of the part's length, flow near the "
    "speed of sound, fluid properties that change with temperature, radiation, fans and other turning parts.",
)


def flow_text() -> str:
    return "\n".join(_LINES)
