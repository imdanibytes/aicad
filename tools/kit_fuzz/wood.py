"""Fuzz wood sheet nesting against independent dimensional and inventory checks."""
from collections import Counter
from itertools import combinations
from random import Random

from aicad.kits.wood.guillotine import Piece, nest

EPS = 1e-8


def check(pieces, stock, kerf):
    sheets, rejected = nest(pieces, stock, kerf)
    sizes = {(max(a, b), min(a, b)) for a, b in stock}
    placed = [item.piece for sheet in sheets for item in sheet.placed]
    assert Counter(placed + rejected) == Counter(pieces), "lost or duplicated piece"
    for p in rejected:
        for x, y in sizes:
            assert p.length > x or p.width > y, ("fits unturned", p)
            assert not p.turns or p.width > x or p.length > y, ("fits turned", p)
    for sheet in sheets:
        assert sheet.size in sizes and sheet.placed
        for item in sheet.placed:
            p = item.piece
            assert not item.turned or p.turns, ("grain", item)
            dims = (p.length, p.width)
            assert (item.dx, item.dy) == (dims[::-1] if item.turned else dims)
            assert item.x >= 0 and item.y >= 0
        right = max(q.x + q.dx for q in sheet.placed)
        top = max(q.y + q.dy for q in sheet.placed)
        areas = [x*y for x, y in sizes if x + EPS >= right and y + EPS >= top]
        assert areas and sheet.size[0]*sheet.size[1] == min(areas), ("stock", sheet)
        assert right <= sheet.size[0] + EPS and top <= sheet.size[1] + EPS
        for a, b in combinations(sheet.placed, 2):
            separation = max(a.x - b.x - b.dx, b.x - a.x - a.dx,
                             a.y - b.y - b.dy, b.y - a.y - a.dy)
            assert separation + EPS >= kerf, ("kerf", a, b)


def main(seed=937, cases=250):
    rng = Random(seed)
    for index in range(cases):
        stock = [(rng.randrange(2, 20)*100, rng.randrange(2, 20)*100)
                 for _ in range(rng.randint(1, 5))]
        kerf = rng.choice([0, 1.6, 3, 3.2])
        edges = [d for pair in stock for d in pair]

        def dimension():
            d = rng.choice(edges)
            return rng.choice([d, d + 0.1, (d - kerf)/2, rng.randrange(20, 600)])

        pieces = [Piece(i, dimension(), dimension(), rng.choice([True, False]))
                  for i in range(rng.randint(0, 20))]
        try:
            check(pieces, stock, kerf)
        except Exception as exc:
            raise AssertionError(f"seed={seed} case={index} {stock=} {kerf=} {pieces=}") from exc


if __name__ == "__main__":
    main()
