import json,re,sys
d=json.load(open(sys.argv[1]))
n=int(sys.argv[2]) if len(sys.argv)>2 else 200
for c in d['checks']:
    print("==",c['name'],c['status'])
    for l in c['message'].replace(' ⏎ ','\n').split('\n'):
        if re.match(r"^\s*(tip_ok|straddles|passes|fails)",l): print("  ",l[:n])
