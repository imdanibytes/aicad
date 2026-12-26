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
    "    fluid=   what the design stands in, Earth's air at 20°C where nothing is said (aicad help surroundings), unless you give flow.Fluid(density, viscosity, conductivity, specific_heat, ...)",
    "    walls=   °C of every other wall; left out, no heat goes through them",
    "    turbulent=False   for slow or thick flow (a Reynolds number under about 2000)",
    "    turbulence=0.05, eddies=1 * mm   how much the fluid shakes as it comes in: a share of its speed, in eddies this large",
    "  yield flow.wind([self.body], speed=60000 * mm / s, along='+x', ground='-z')",
    "    open air past the parts, no duct to draw: a car, a fin, a mast. along= and ground= are sides of the assembly; the "
    "ground goes by with the air, as under a car that drives, or with ground_moves=False stands still, as in a wind tunnel. "
    "It carries no heat",
    "  yield flow.drag_ok(self.body, at_most=250 * N, area=112000 * mm * mm)",
    "    how hard the fluid of the flow.wind or flow.past round the parts holds them back, along the way it comes in: with its "
    "range, the rub's share, the faces it is on, and with area= as a coefficient. at_most=0.3 is a coefficient too. The whole "
    "range must be within the limit",
    "  yield flow.warms(self.vane, held=30 * degC)",
    "    the temperature through the part; where the fluid does not reach it, it is held at held=",
    "  yield flow.bends_ok(self.vane, at_most=1 * mm, modulus=((23, 1900 * MPa), (70, 1500 * MPa)))",
    "    how far the fluid's push and its own growth bend it, as stiff at each place as its temperature there leaves it",
    "",
    "warms reads the flow.past of the same checks() that goes around its part, bends_ok and drag_ok that or a flow.wind. Together they settle both "
    "ways: a part that bends turns the flow, a part that warms takes less heat and gives way more.",
    "",
    "How finely: grid=flow.Grid(size, at_parts, first, layers) in mm (away from the parts, on them, the first of the "
    "layers on a wall), solid_size= for the parts' own meshes. Left out, the first layer is as thin as the speed needs, and a push read under "
    "thicker ones is said to be unsure. Each flow is "
    "solved on a mesh 1.5 times coarser too, and a push is said with how far the two put it off (Roache's index). That covers "
    "the mesh alone. Where the air breaks away from a blunt body, the turbulence model (k-omega SST, steady) adds an error of "
    "its own that no finer mesh shows.",
    "",
    "Not covered: a part that shakes in the flow, movements over about a tenth of the part's length, flow near the "
    "speed of sound, fluid properties that change with temperature, radiation, fans and other turning parts.",
)


def flow_text() -> str:
    return "\n".join(_LINES)
