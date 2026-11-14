"""Trial: pistons 0.05mm under the bore and the square seals too thin to touch them: passages_ok should see a leak."""
import parts.caliper as c

c.Piston.d = 15.6
c.Piston18.d = 17.6
c.SEAL_SECTION = (1.40, 1.80)  # the seal's inside 0.15mm off the piston


class LeakTry(c.Caliper):
    pass


__main_part__ = LeakTry
