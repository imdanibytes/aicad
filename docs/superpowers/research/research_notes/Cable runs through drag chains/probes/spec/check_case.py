import sys, math
sys.path.insert(0, "/private/tmp/claude-501/-Users-danibytes-workspace-aicad/83aaa6e8-659e-40a9-882c-8819ae6e58e1/scratchpad/w1-spec")
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from csc2d import csc, draft
print("quarter turn", csc((0, 0), (1, 0), (35, 200), (0, 1), 35), "draft", round(draft((0, 0), (1, 0), (35, 200), (0, 1), 35), 2))
print("U-turn 60mm", csc((0, 0), (1, 0), (0, 60), (-1, 0), 45))
print("U-turn 100mm", csc((0, 0), (1, 0), (0, 100), (-1, 0), 45))
print("R35 sec", 35 * (1 / math.cos(math.pi / 4) - 1))
print("cut", 550 * 1.05 + 500 + 21, 550.5 * 1.05 + 500 + 21)
