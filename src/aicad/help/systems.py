"""`aicad help sims`: a design as a whole system: what has no shape, what passes between things, what happens to it and what
it must hold to. The text the CLI prints and the MCP resource `aicad://reference/sims` serves.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.connect import FLOWS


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
  A sim in time is read at the moment that is worst, and the check says when that is.
Every check whose answer rests on something a sim gives runs again in it, named "... in 'hot day'". A given that nothing
reads, or a limit during= what no sim does, is refused as bad-sim.

A sweep is one build run again with one value varied: aicad sim (aicad help sim)."""
