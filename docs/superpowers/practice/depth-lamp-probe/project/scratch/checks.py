    # ---- the engineering checks aicad has no kit for: the balance, the springs, the tip
    def _side(self, *parts):
        """Mass (kg) and side-view centre (x, z mm) of `parts`, as built."""
        m = mass(*parts)
        c = centre_of_mass(*parts)
        return m.to("kg").magnitude, (c[0].to("mm").magnitude, c[2].to("mm").magnitude)

    def _groups(self):
        """The masses that move together: still, rotating with each bar about its pivot, carried level by the
        elbow block, carried level by the head block (kg, side-view centres as built)."""
        th1 = self.th1()
        sh = self._shift(th1)
        g = {
            "still": self._side(self.base, self.pin_g1, self.pin_g2),
            "l1a": self._side(self.l1a) + (G1,),
            "l1b": self._side(self.l1b) + (G2,),
            "elbow": self._side(self.elbow_end, self.pin_e1, self.pin_e2, self.pin_u1, self.pin_u2),
            "l2a": self._side(self.l2a) + (add(U1, sh),),
            "l2b": self._side(self.l2b) + (add(U2, sh),),
            "head": self._side(self.head_end, self.pin_h1, self.pin_h2, self.pin_t),
        }
        if self.DRAW_SPRINGS:  # a spring's weight: half on each end (taken here with the block it is anchored on)
            g["springs"] = self._side(self.spring_lower, self.spring_upper)
        return g

    @staticmethod
    def _rot(p, c, d):
        a = math.radians(d)
        x, z = p[0] - c[0], p[1] - c[1]
        return (c[0] + x * math.cos(a) - z * math.sin(a), c[1] + x * math.sin(a) + z * math.cos(a))

    def _weight_torques(self, th1, th2):
        """The weight's moment (N.mm, lowering) about the lower arm's drive and the upper arm's at (th1, th2):
        virtual work, each bar turning about its own pivot, the blocks moving level."""
        g = self._groups()
        b1, b2 = self.th1(), self.th2()
        lower = upper = 0.0
        for k, piv in (("l1a", G1), ("l1b", G2)):
            m, c, p = g[k]
            r = self._rot(c, p, th1 - b1)
            lower += m * (r[0] - p[0])
        beyond = sum(g[k][0] for k in ("elbow", "l2a", "l2b", "head"))
        lower += beyond * L1 * math.cos(math.radians(th1))
        for k in ("l2a", "l2b"):
            m, c, p = g[k]
            r = self._rot(c, p, th2 - b2)
            upper += m * (r[0] - p[0])
        upper += g["head"][0] * L2 * math.cos(math.radians(th2))
        return G * lower, G * upper

    @staticmethod
    def _spring_torque(s, pivot, tail, anchor):
        """The spring's moment about `pivot` (N.mm, raising), its length and force."""
        k, F0, L0 = spring_data(s)
        dx, dz = anchor[0] - tail[0], anchor[1] - tail[1]
        L = math.hypot(dx, dz)
        F = F0 + k * (L - L0)
        rx, rz = tail[0] - pivot[0], tail[1] - pivot[1]
        return F / L * (rx * dz - rz * dx), L, F

    def _balance(self, arm, th):
        b1, b2 = self.th1(), self.th2()
        if arm == "lower":
            tg = self._weight_torques(th, b2)[0]
            ts, L, F = self._spring_torque(SPRINGS["lower"], G1, self.tail1(th), A1)
        else:
            tg = self._weight_torques(b1, th)[1]
            sh = self._shift(b1)
            ts, L, F = self._spring_torque(SPRINGS["upper"], add(U1, sh), self.tail2(b1, th), self.anchor2(b1))
        return tg, ts, L, F

    @staticmethod
    def _seg_dist(p, a, b):
        ax, az = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * az) / (ax * ax + az * az)))
        return math.hypot(a[0] + t * ax - p[0], a[1] + t * az - p[1])

    def checks(self):
        yield from grips_ok(self)
        yield mech.fits_ok(self)
        if not self.DRAW_SPRINGS:
            return
        # the balance: five poses of each arm, folded to reaching
        for arm, rng in (("lower", RANGE1), ("upper", RANGE2)):
            worst, rows = 0.0, []
            for i in range(5):
                th = rng[0] + (rng[1] - rng[0]) * i / 4
                tg, ts, L, F = self._balance(arm, th)
                e = ts / tg - 1
                worst = max(worst, abs(e))
                rows.append(f"{th:.0f}deg {ts / 1000:.3f}/{tg / 1000:.3f}N.m ({e * 100:+.1f}%)")
                yield check(f"{arm} arm balanced at {th:.0f}deg: spring moment within 3% of the weight's",
                            abs(e) <= 0.03, measured=f"{e * 100:+.2f}% (spring {ts / 1000:.3f}N.m, weight "
                            f"{tg / 1000:.3f}N.m, spring {L:.1f}mm at {F:.1f}N)", expected="within +-3%")
        # the springs over their range: never slack, body and hooks within EN 13906-2's / Shigley's static limits
        for arm, rng in (("lower", RANGE1), ("upper", RANGE2)):
            s = SPRINGS[arm]
            k, F0, L0 = spring_data(s)
            Ls, Fs = [], []
            for i in range(41):
                th = rng[0] + (rng[1] - rng[0]) * i / 40
                _, _, L, F = self._balance(arm, th)
                Ls.append(L)
                Fs.append(F)
            spec = mech.CompressionSpring(s["d"] * mm, s["D"] * mm, s["n"], L0 * mm, material="music_wire")
            Rm = spec.Rm if isinstance(spec.Rm, float) else spec.Rm.to("MPa").magnitude
            d, D, F = s["d"], s["D"], max(Fs)
            tau = spec.k * 8 * F * D / (math.pi * d ** 3)
            C1 = D / d  # the hook's bend radius is the coil's
            KA = (4 * C1 ** 2 - C1 - 1) / (4 * C1 * (C1 - 1))
            sigma = F * (KA * 16 * D / (math.pi * d ** 3) + 4 / (math.pi * d ** 2))
            yield check(f"{arm} spring stays stretched past its free length {L0:.1f}mm (never slack)",
                        min(Ls) > L0 + 1, measured=f"{min(Ls):.1f} to {max(Ls):.1f}mm", expected=f"> {L0 + 1:.1f}mm")
            yield check(f"{arm} spring body shear at its longest under 0.45 Rm (EN 13906-2, static)",
                        tau < 0.45 * Rm, measured=f"{tau:.0f}MPa at {F:.1f}N (k {k:.3f}N/mm, F0 {F0:.1f}N)",
                        expected=f"< {0.45 * Rm:.0f}MPa (Rm {Rm:.0f})")
            yield check(f"{arm} spring hook bending at its longest under 0.75 Rm (Shigley 10-35, static)",
                        sigma < 0.75 * Rm, measured=f"{sigma:.0f}MPa", expected=f"< {0.75 * Rm:.0f}MPa")
        # the springs' lines clear of the pivots' nuts in their layers (turns_ok cannot sweep a stretching spring)
        nut = 4.5 + 4.6  # the spring's outside radius + an M5 nyloc's across corners / 2
        lo = min(self._seg_dist(p, A1, self.tail1(th))
                 for th in [RANGE1[0] + (RANGE1[1] - RANGE1[0]) * i / 40 for i in range(41)]
                 for p in (G2, add(G2, u(th, L1))))
        yield check("lower spring clear of the nuts in its layer over the range", lo > nut,
                    measured=f"{lo:.1f}mm", expected=f"> {nut:.1f}mm")
        b1 = self.th1()
        sh = self._shift(b1)
        lo = min(self._seg_dist(p, self.anchor2(b1), self.tail2(b1, th))
                 for th in [RANGE2[0] + (RANGE2[1] - RANGE2[0]) * i / 40 for i in range(41)]
                 for p in (add(U2, sh),))
        yield check("upper spring clear of the nuts in its layer over the range", lo > nut,
                    measured=f"{lo:.1f}mm", expected=f"> {nut:.1f}mm")
        # the tip: the whole lamp's centre inside its feet at every pose, any swivel, with 5N pressed down on the head
        g = self._groups()
        b1, b2 = self.th1(), self.th2()
        total = sum(v[0] for v in g.values())
        apothem = FEET_R * math.cos(math.radians(180 / FEET_N))
        worst = None
        for i in range(14):
            th1 = RANGE1[0] + (RANGE1[1] - RANGE1[0]) * i / 13
            for j in range(20):
                th2 = RANGE2[0] + (RANGE2[1] - RANGE2[0]) * j / 19
                d1 = sub(u(th1, L1), u(b1, L1))
                d2 = sub(u(th2, L2), u(b2, L2))
                mx = g["still"][0] * g["still"][1][0]
                if "springs" in g:
                    mx += g["springs"][0] * g["springs"][1][0]
                for k in ("l1a", "l1b"):
                    m, c, p = g[k]
                    mx += m * self._rot(c, p, th1 - b1)[0]
                mx += g["elbow"][0] * (g["elbow"][1][0] + d1[0])
                for k in ("l2a", "l2b"):
                    m, c, p = g[k]
                    mx += m * (self._rot(c, p, th2 - b2)[0] + d1[0])
                head_x = g["head"][1][0] + d1[0] + d2[0]
                mx += g["head"][0] * head_x
                x = mx / total
                # moments about the feet's edge on the head's side: weight holding, the 5N push tipping
                hold = total * G * (apothem - abs(x))
                push = PUSH * (abs(head_x) - apothem)
                ratio = hold / push if push > 0 else float("inf")
                if worst is None or ratio < worst[0]:
                    worst = (ratio, th1, th2, x, head_x)
        ratio, th1, th2, x, hx = worst
        yield check(f"lamp stands with {PUSH:.0f}N pressed down on the head at its worst pose, any swivel "
                    f"(feet's apothem {apothem:.0f}mm)", ratio >= 1.5,
                    measured=f"{ratio:.2f}x at lower {th1:.0f}deg, upper {th2:.0f}deg (centre {x:.0f}mm out, head "
                    f"{hx:.0f}mm out, {total:.2f}kg)", expected=">= 1.5x")
        yield check("lamp under 7kg", total < 7.0, measured=f"{total:.2f}kg", expected="< 7kg")
