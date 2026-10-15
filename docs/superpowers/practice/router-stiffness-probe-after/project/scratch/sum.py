import sys,re
for line in sys.stdin:
    l=line.rstrip("\n").replace(" ⏎ ","\n")
    for p in l.split("\n"):
        ps=p.strip()
        if re.match(r"^(scratch|parts)/.*(stiffness|tip|play|low-first|ill)",ps) or ps.startswith(("straddles","passes","fails","fail","1.","2.","3.","4.","5.","cross","decides","first mode","play","omitted","terms")) or "N/µm" in ps[:200]:
            print(ps[:int(sys.argv[1]) if len(sys.argv)>1 else 330])
        elif ps.startswith(("partial","FAILED","OK","passed")): print(ps[:200])
