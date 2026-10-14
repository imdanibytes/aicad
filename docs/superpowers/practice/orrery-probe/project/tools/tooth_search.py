T = 365.25/27.32
m=1.5
res=[]
for x in range(12,36):
  for y in range(20,70):
    for y2 in range(12,31):
      for d in range(38,80):
        r=(y/x)*(d/y2)
        err=(r-T)/T*100
        if abs(err)>0.1: continue
        a2=m*(y2+d)/2
        a1=m*(x+y)/2
        ytip=m*(y+2)/2
        dtip=m*(d+2)/2
        if a2 < ytip+19: continue   # Y clears the M tube hub (r17) + 2
        if a2 < 0: continue
        # Y2 and D tubes: D root must clear E tube od 48: root=m*(d-2.5)
        if m*(d-2.5) < 54: continue
        ext=max(a2+ytip, a2+0)  # rough
        res.append((a2+ytip+0,abs(err),x,y,y2,d,r,err,a1,a2,ytip,dtip))
res.sort()
for t in res[:25]:
  print("x=%d y=%d y2=%d d=%d ratio=%.4f err=%+.3f%% a1=%.1f a2=%.1f ytip=%.1f dtip=%.1f extent=%.1f"%(t[2],t[3],t[4],t[5],t[6],t[7],t[8],t[9],t[10],t[11],t[0]))
