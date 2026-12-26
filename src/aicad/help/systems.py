"""`aicad help sims`: a design as a whole system: what has no shape, what passes between things, what happens to it and what
it must hold to. The text the CLI prints and the MCP resource `aicad://reference/sims` serves.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.connect import FLOWS
from aicad.core.gases import GASES
from aicad.core.surroundings import PLANETS, Surroundings


def sims_text() -> str:
    kinds = "\n".join(f"  {name:<14}{', '.join(kind.across)}; {', '.join(kind.through)}: {kind.help}"
                      for name, kind in sorted(FLOWS.every().items()))
    return f"""a whole system: things, connections, sims and limits (docs/guide/systems.md: a heated tank worked through)

  from aicad import FlowPort, Phase, Sim, Thing, connect, given, limit

What has no shape (a room, a rule, a tank's water): a Thing, assigned in build() as a part is. It takes no part in the BOM,
the build order or any check of a body.
  class Room(Thing):
      temperature = 21 * degC              its values: class attributes, given as Room(temperature=...)
      def build(self):
          self.air = FlowPort("heat")      where it is joined; at=<a port or a face> on a part that has one

What passes between things: connect(a.port, b.port, ...) joins flow ports of one kind. Where they meet the first values are
shared and the second balance to zero:
{kinds}
A kit adds a kind with Kit(flows=(Flow(...),)).

What must hold, whatever happens: a limit, in the build() of the part it is about or of an assembly over it.
  limit(self.pump, "temperature", at_most=74 * degC)
  limit(self.outlet, "pressure", at_least=3.4 * bar, at_most=14 * bar)
  limit(self.food, "temperature", at_most=7 * degC, during="cooling")   only in the sims doing that
It is read at rest and in every sim. A limit nothing can show fails as not-shown; one whose uncertain range crosses it
passes with the warning limit-band.

What happens: an assembly's sims() yields them, each what the outside world does and nothing the design works out itself.
  def sims(self):
      yield Sim("hot day", given(self.room, temperature=43 * degC))                    one settled state
      yield Sim("pump", phases=[Phase("on", given(self.plug, mains=230 * V)), Phase("off")])    several
      yield Sim("door", given(self.room, temperature=24 * degC), over=4 * hour,        in time
                start=given(self.food, temperature=4 * degC), doing="cooling",
                phases=[Phase("open", given(self.door, openness=1.0), at=1 * hour, lasting=2 * minute)])
  given(subject, facet=value)   a facet (aicad help analyses) of a part, a thing or a port, given in that sim
  start=                        what a sim in time begins from; the rest settles round it. Left out, it begins settled.
  surroundings=                 the air and the gravity it all happens in (aicad help surroundings)
  A sim in time is read at the moment that is worst, and the check says when that is.
Every check whose answer rests on something a sim gives runs again in it, named "... in 'hot day'". A given that nothing
reads, or a limit during= what no sim does, is refused as bad-sim.

A sweep is one build run again with one value varied: aicad sim (aicad help sim)."""


def surroundings_text() -> str:
    """`aicad help surroundings`: the air and the gravity a design is worked out in."""
    def ground(planet) -> str:
        here = Surroundings(planet=planet.name)
        if planet.air is None:
            return "no air, and no temperature of its own"
        reach = f"to {planet.high / 1000:g}km up" if planet.high else "at its ground only"
        return f"{here.celsius:.4g}°C, {here.air().pressure / 1000:.4g}kPa of {planet.gas.name}, {reach}"

    planets = "\n".join(f"  {name:<8}{p.gravity:g}m/s²; {ground(p)}" for name, p in PLANETS.items())
    return f"""surroundings: the air and the gravity a design is worked out in

Say nothing and everything is as it always was: Earth, at sea level. Say it for the narrowest place it is true of:
  Sim("on Mars", surroundings=Surroundings(planet="mars"))        one sim (aicad help sims), or a Phase of a settled one
  aicad build FILE -o surroundings.altitude=3km                   one run
  [surroundings] altitude = "3km" in project.toml                 the project
A sim's words go over the run's, and those over the project's. Each changes only itself, but naming a planet starts afresh, and
naming a height drops a wider temperature and pressure.

  planet="mars"          {", ".join(PLANETS)}
  altitude=3000 * m      the air's own temperature and pressure that high
  temperature=-20 * degC
  gas="helium"           {", ".join(GASES)}; pure, at the pressure and temperature that stand
  pressure=60 * kPa      0 for no air at all
  gravity=3.7            m/s²

On the ground:
{planets}

What reads it: aero.flies_straight, propeller.flies_ok and blades_ok, the flow kit's air, the thermal kit's still air, draughts and
joints, and every check that weighs something (holds_ok, stiffness_ok, feet_ok, balance_ok, drives_ok, sag_ok, lifts_ok, the solid
kit's strength and modes). Each runs again in a sim that changes what it reads. One that nothing reads is refused as bad-sim.

What is refused, not guessed (bad-surroundings): no air, or next to none, round what needs it; a gas so cold, hot or thick that
its figures do not hold; a height the planet's air is not known at; the Moon's warmth where nobody says it. Air too thin for a
check's sums fails that check by its own code (aero-thin-air, propeller-thin-air).

In a vacuum or thin air the thermal kit reads hot parts too hot: it takes radiation as at the ambient's temperature, which is
less than a hot part gives off, and where little else cools it the rise can come out over half too large.

What stays as on Earth: making the parts; ratings of cables and supplies, whose makers rate them in ordinary air up to about 2km, so
check theirs for thin air; timber frames; a part's own service_temp; and the weight of a design read when it is declared
(mech.LinkageStand, weld frames), which follows the run and the project but not one sim. Gravity does not weaken with height."""
