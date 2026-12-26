# Aerodynamics

What the air does to wings, fins and round bodies as they move through it, by quick sums that need no mesh: the `aero` kit. Its first check asks whether a rocket or a dart flies straight. The `wing` kit makes the wings and fins. The full reference is `uv run aicad help aero` and `uv run aicad help wing`. [Back to the guide](README.md)

## Does it fly straight?

A rocket knocked off its way turns back only if the air pushes behind its centre of mass. This one is 40mm across and flies at 20m/s.

```toml project.toml
[project]
process = "sls"
material = "pa12"
```

```python
"""A model rocket in sintered nylon: a tube with a pointed nose, and four fins at its foot."""
from math import cos, pi, sin

from aicad import Assembly, Datum, Part, Revolve, Sketch, attach, mm, s
from aicad.kits import aero, wing

RADIUS = 20
AROUND = [k * pi / 2 for k in range(4)]


class Tube(Part):
    def build(self):
        self.half = Datum.axial("+z")
        wall = [(0, 560), (18, 500), (18, 0), (20, 0), (20, 510), (0, 600)]
        self.body = Revolve(Sketch.polygon(points=[(r * mm, z * mm) for r, z in wall]).on(self.half))
        for k, turn in enumerate(AROUND):
            out = (cos(turn), sin(turn), 0)
            seat = Datum.frame(at=(RADIUS * out[0] * mm, RADIUS * out[1] * mm, 62 * mm), normal=out, up="-z")
            setattr(self, f"seat{k}", seat)
            self.port(f"side{k}", seat)

    def in_air(self):
        return [aero.RoundBody([(0, RADIUS), (510, RADIUS), (600, 0)])]


class Rocket(Assembly):
    def build(self):
        self.tube = Tube()
        for k in range(len(AROUND)):
            fin = wing.Wing(root=60 * mm, tip=30 * mm, span=45 * mm, sweep=25 * mm)
            setattr(self, f"fin{k}", fin)
            attach(fin.foot, to=getattr(self.tube, f"side{k}"))

    def checks(self):
        yield aero.flies_straight(nose=(0, 0, 1), speed=20_000 * mm / s, margin=40 * mm)


__main_part__ = Rocket
```

`aero.flies_straight` finds where the air's push acts with the rocket turned 4 degrees off its way, the wind coming from four sides in turn. It fails (`aero-turns-away`) unless that is at least `margin` behind the centre of mass at the worst end of its range. One to two widths of the body is the usual margin.

## How a part says what of it is in the air

A part has a method `in_air()` that gives a list of shapes, in mm and in the part's own axes:

- **`aero.RoundBody`**: a round body, as `(how far along its axis, radius)` pairs.
- **`aero.Vane`**: a thin wing, as its leading and trailing edges, its thickness and its camber.
- **`aero.Wash`**: the air a turning part drives, as the radius and the place of its blades' disc.

`wing.Wing` has one already. The check reads them all off the finished design, each where its part stands, and works them out together: the air speeds up round the tube, so the fins meet it more steeply, and part of their lift lands on the tube. A new shape needs no new sums, only an `in_air()`.

A `propeller.Propeller` has an `aero.Wash`. Everything under it stands in that air, whether it has an `in_air()` or not, and `propeller.flies_ok` takes its push off the lift ([Propellers](propellers.md)).

The check guards what it reads:

- Parts that say nothing are named in its answer.
- A shape that reaches past the part's own body is refused.
- A wing that stands backwards or sideways to the wind fails (`aero-turned`).

## Changing it

- **It turns away:** larger fins, fins further back, or more weight in the nose.
- **It is too fast** (`aero-too-fast`): past 0.3 of the speed of sound the air is squeezed, which these sums leave out.

- **It flies somewhere else:** put it in a sim with `surroundings=`, a height, another gas or another planet ([A whole system](systems.md)). Where the air is so thin that the fins' sections are not known, the check says `aero-thin-air`.

## How far to trust it

Nothing in the sums is fitted. Against wind tunnels, at 2 to 8 degrees:

| Measured | Sideways push, reckoned over measured | Where it acts |
|---|---|---|
| Nine wings on bodies, [NACA Report 1307](https://ntrs.nasa.gov/citations/19930091008) | 0.93 to 1.15 | within 0.02 of the body's length |
| NASA's Trailblazer II rocket with three sets of fins, [TN D-1786](https://ntrs.nasa.gov/citations/19630005431) | 1.10 to 1.17 | 1.2 to 1.5in too far back, on a rocket 50in long |

So on the rocket the likely figure is hopeful, by about half the body's width, and why is not known. The check therefore takes a wing's push as anywhere from 0.8 to 1.1 of what it reckons. That range was set from these same measurements: a rocket that is not among them would be the real test.

The kit does not read the drag of a blunt body, a stall, wings past 10 degrees, gusts, a rocket's exhaust, or one propeller's air on another. For a shape the air breaks away from, solve the flow itself with the `flow` kit (`uv run aicad help flow`). A [propeller](propellers.md)'s blades are worked out by the same wing sums, with what turning adds.
