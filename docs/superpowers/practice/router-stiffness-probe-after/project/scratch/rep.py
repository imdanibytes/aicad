import json,sys,re
d=json.load(open(sys.argv[1]))
n=int(sys.argv[2]) if len(sys.argv)>2 else 260
items=[("check",c) for c in d['checks']]+[("diag",x) for x in d['diagnostics'] if x['code'] in ('stiffness-straddles','play-exceeds','low-first-mode','preload-exceeded','decompresses','slips')]
for kind,c in items:
    nm=c.get('name') or c.get('code')
    m=c['message'] or ''
    if kind=='check' and not re.search(r"tip_ok|stiffness|N/µm",m): 
        print(kind,c['status'],nm,m[:120]); continue
    print("==",kind,c.get('status',''),nm)
    for p in m.replace(' ⏎ ','\n').split('\n'):
        ps=p.strip()
        if re.match(r"^(tip_ok|straddles|passes|fails|along|[1-3]\.|cross|decides|first mode|play)",ps) or ps.startswith("tip_ok"):
            print("  ",ps[:n])
