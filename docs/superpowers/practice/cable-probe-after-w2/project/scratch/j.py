import json, subprocess, sys
args = sys.argv[1:]
show = [a[5:] for a in args if a.startswith("show=")]
args = [a for a in args if not a.startswith("show=")]
r = subprocess.run(["uv", "run", "aicad", "build", *args, "--no-skills", "--json"], capture_output=True, text=True)
try:
    d = json.loads(r.stdout)
except Exception:
    print(r.stdout[-3000:], r.stderr[-3000:]); sys.exit()
print("ok" if d.get("ok") else "NOT OK", "partial" if d.get("partial") else "")
n = 0
for c in d.get("checks", []):
    nm = c["name"]
    if c["status"] != "pass" or any(s in nm for s in show):
        print(c["status"].upper(), nm, "|", c["message"][:int(900 if c["status"]!="pass" else 400)], c.get("code") or "")
        n += 1
for x in d.get("diagnostics", []):
    if isinstance(x, dict):
        print("DIAG", x.get("severity"), x.get("code"), str(x.get("message"))[:600])
