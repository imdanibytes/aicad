from common import *
import glob, collections, random
names = sorted(os.path.basename(p)[:-5] for p in glob.glob(f"{HERE}/cases/*.brep"))
names = [n for n in names if json.load(open(f"{HERE}/cases/{n}.json"))["open"]]
order = names * 4
random.Random(sys.argv[1] if len(sys.argv) > 1 else "x").shuffle(order)
res = collections.defaultdict(list)
for n in order:
    s, o, t = load_case(n)
    res[n].append(sig(raw_shell(s, o, t)))
    # same in-memory shape again
    res[n].append(sig(raw_shell(s, o, t)))
for n in names:
    c = collections.Counter(res[n])
    print(("VARIES " if len(c) > 1 else "same   ") + n, dict(c))
