# A whole system

A machine is more than its bodies: it stands in a room, holds a liquid, follows a rule, and is switched on and off. This page covers what has no shape (`Thing`), what passes between things (`connect`), the situations a design must live through (`Sim`) and what it must hold to in all of them (`limit`). The full reference is `uv run aicad help sims`. [Back to the guide](README.md)

A 60W heater stands in a tank of water, insulated from a room at 21°C:

```python
"""A tank of water kept warm by a heater, in a room."""
from aicad import *
from aicad.kits import thermal


class Room(Thing):
    temperature = 21 * degC

    def build(self):
        self.air = FlowPort("heat")


class Heater(Part):
    """The heater's aluminium block."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 40 * mm)
        self.edges = Chamfer(1 * mm, edges_of=self.body.top)
        self.skin = FlowPort("heat")


class Tank(Assembly):
    """The heater in its water, insulated from the room."""

    def build(self):
        self.heater = Heater()
        self.room = Room()
        self.water = thermal.HeatMass(holds=4186.0)  # J/K: a litre
        self.film = thermal.HeatPath(passes=12.0, within=0.2)  # W/K, give or take a fifth
        self.wall = thermal.Insulation(area=1 * m * m, thickness=10 * mm, conductivity=0.03)
        connect(self.heater.skin, self.film.a)
        connect(self.film.b, self.water.skin, self.wall.a)
        connect(self.wall.b, self.room.air)
        limit(self.water, "temperature", at_most=60 * degC)

    def checks(self):
        yield thermal.source(self.heater, 60 * W)

    def sims(self):
        yield Sim("heatwave", given(self.room, temperature=38 * degC))
        yield Sim("from cold", given(self.room, temperature=10 * degC), over=1 * hour,
                  start=given(self.water, temperature=10 * degC))


__main_part__ = Tank
```

**Things.** `Room` and the water are things: they have a name, values and flow ports, and no body. No check of a body, no parts list and no build order ever sees them. A part and a thing connect in the same way.

**Connections.** `connect()` joins flow ports of one kind. Everything joined at one place shares a temperature, and the heat that arrives there leaves again. A kit adds a kind of its own: [examples/fridge/](../../examples/fridge/) adds a refrigerant's.

**Limits.** A limit is written once, on the design. It is read at rest and in every sim. A limit that no analysis can show fails with `not-shown`, so a design is never passed on what was not worked out. Where a value is uncertain (the film's fifth), its range is carried through every analysis that reads it, and a range that crosses the limit is the warning `limit-band`.

**Sims.** A sim says what the outside world does, and nothing the design could work out for itself. With `over=` it runs in time, from what `start=` gives, and each check says the moment that was worst. Every check that rests on something a sim gives runs again in it.

**Surroundings.** A design is worked out on Earth at sea level until you say otherwise. A sim can put it somewhere else:

```python
"""An aluminium plate that sheds the heat of an amplifier."""
from aicad import *
from aicad.kits import thermal


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"
    emissivity = 0.8  # anodised

    def build(self):
        self.body = Box(160 * mm, 120 * mm, 8 * mm)


class Amplifier(Assembly):
    def build(self):
        self.plate = Plate()

    def checks(self):
        yield thermal.source(self.plate, 10 * W)
        yield thermal.network()
        yield thermal.temps_ok(self.plate, below=110)

    def sims(self):
        yield Sim("mountain", surroundings=Surroundings(altitude=3000 * m))
        yield Sim("cold", surroundings=Surroundings(temperature=-20 * degC))
        yield Sim("helium", surroundings=Surroundings(gas="helium"))
        yield Sim("Mars", surroundings=Surroundings(planet="mars"))
        yield Sim("vacuum", surroundings=Surroundings(pressure=0 * kPa))


__main_part__ = Amplifier
```

The checks that read the air or gravity run again in each: cooling, wings, propellers, air flow and everything that weighs something. To move a whole run, use `-o surroundings.altitude=3km`; to move the project, use `[surroundings]` in `project.toml`. A place whose air a check's sums do not cover is refused, not guessed. Where little but radiation cools a part, in a vacuum or on Mars, its rise can read over half too large. `uv run aicad help surroundings` lists the planets, the gases and what stays as on Earth.

**What joins the analyses.** Each analysis reads and writes named values, its facets (`aicad help analyses`), and knows no other analysis. The ones that need each other are solved together until they agree, or refused with `analysis-unconverged` where they never do. [Kits, facets and cards](extending.md) shows how to add one.
