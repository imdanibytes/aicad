"""Write bodies out, read them back, and compare: STEP against the model, STL against the model.

    uv run python stress/exchange.py"""
import re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
CASES = [("solid", "primitives.py", "CrossBores"), ("solid", "primitives.py", "Coil"), ("solid", "primitives.py", "RoundedCube"),
         ("solid", "primitives.py", "FarAway"), ("solid", "primitives.py", "HornTorus"), ("solid", "primitives.py", "Perforated20"),
         ("strength", "bars.py", "HoledBar"), ("unmakeable", "together.py", "Cage"), ("unmakeable", "machined.py", "Doorknob")]


def aicad(root, *args):
    p = subprocess.run(["aicad", *args], cwd=root, capture_output=True, text=True, timeout=300)
    return p.stdout + p.stderr


def snake(name):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


def reading(root, target, name):
    text = aicad(root, "measure", target, f"{name}.volume", f"bbox({name})", f"{name}.area")
    vol = re.search(r"volume = ([\d.e+]+)", text)
    box = re.search(r"min \((.*?)\)  max \((.*?)\)", text)
    return (float(vol.group(1)) if vol else None, box.groups() if box else None, text)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        back = Path(tmp)
        (back / "parts").mkdir()
        (back / "vendor").mkdir()
        (back / "project.toml").write_text('[project]\nprocess = "none"\nmaterial = "steel"\n')
        for obj, file, cls in CASES:
            root, name = HERE / obj, snake(cls)
            v, box, text = reading(root, f"parts/{file}:{cls}", name)
            said = aicad(root, "export", f"parts/{file}:{cls}", "--format", "step", "--no-checks", "--out", str(back / "vendor"))
            made = sorted((back / "vendor").glob("*.step"))
            if not made:
                print(f"FINDING  {cls}: no STEP: {said[-300:]}")
                continue
            made[0].rename(back / "vendor" / f"{name}_in.step")
            (back / "parts" / f"{name}.py").write_text(
                f"from aicad import Part, StepFile\n\n\nclass Back(Part):\n    def build(self):\n"
                f"        self.body = StepFile('vendor/{name}_in.step')\n")
            v2, box2, text2 = reading(back, f"parts/{name}.py", "back")
            shutil.move(back / "vendor" / f"{name}_in.step", back / f"{name}.step")
            same = v and v2 and abs(v2 / v - 1) < 1e-5 and box == box2
            print(f"{'same   ' if same else 'FINDING'}  {cls}: {v} -> {v2} mm3" + ("" if same else f"  {box} -> {box2} {text2[-300:] if not v2 else ''}"), flush=True)


if __name__ == "__main__":
    sys.exit(main())
