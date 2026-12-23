"""Random formulas of four or five uncertain values (or as many as VALUES says, up to seven), against every combination of
their errors on a grid: a limit just inside the true range must not pass without a word.

    python stress/bands_random.py [SEED] [COUNT] [VALUES]          # in the redesign's environment"""
import random
import sys

from bands import read, truth

NAMES = ("sa", "sb", "sc", "sd", "se", "sf", "sg")
JOIN = (("+", lambda a, b: a + b), ("-", lambda a, b: a - b), ("*", lambda a, b: a * b), ("/", lambda a, b: a / (abs(b) + 1)),
        ("max", max), ("min", min))


def formula(rng, n):
    ways = [rng.choice(JOIN) for _ in range(n - 1)]

    def f(*v):
        got = v[0]
        for (_, j), x in zip(ways, v[1:]):
            got = j(got, x)
        return got
    return f, " ".join(w for w, _ in ways)


def main():
    rng = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    silent = careful = held = 0
    for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 40):
        n = int(sys.argv[3]) if len(sys.argv) > 3 else rng.choice((4, 5))
        f, said = formula(rng, n)
        formulas = {k: ((), (lambda v=round(rng.uniform(-4, 6), 1): v), round(rng.uniform(0.3, 2), 1)) for k in NAMES[:n]}
        middle = [formulas[k][1]() for k in NAMES[:n]]
        errors = [formulas[k][2] for k in NAMES[:n]]
        formulas["sz"] = (NAMES[:n], f, 0)
        low, high = truth(formulas, "sz", steps=3)
        if high - low < 0.1:
            continue
        slack = 0.03 * (high - low)
        under, a = read(formulas, "sz", (), low + slack, None)
        over, b = read(formulas, "sz", (), None, high - slack)
        if under or over:
            silent += 1
            print(f"SILENT {said} of {middle} give or take {errors}: truly {low:.2f} to {high:.2f}; {(a if under else b)[-120:]}", flush=True)
        elif "not shown" in a + b:
            careful += 1
        else:
            held += 1
    print(silent, "silent,", careful, "marked doubtful,", held, "with a range that holds")


if __name__ == "__main__":
    main()
