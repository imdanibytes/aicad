import math
E_al, G_al, E_st = 69000., 26000., 210000.   # MPa
# 1) member stiffness, Wileman (Shigley 9e Table 8-8) aluminium A,B
A,B = 0.79670, 0.63816
for d,l in ((5,10),(5,16),(6,12),(6,20)):
    km = E_al*d*A*math.exp(B*d/l)
    # frustum 30deg, dw=1.5d (Shigley eq 8-22)
    kf = 0.5774*math.pi*E_al*d/(2*math.log(5*(0.5774*l+0.5*d)/(0.5774*l+2.5*d)))
    At = {5:14.2,6:20.1}[d]; Ad = math.pi*d*d/4
    kb = E_st*At/(l+0.4*d)  # fully threaded grip + ~0.4d head (approx)
    print(f"M{d} grip {l}: k_m Wileman {km/1e3:.0f} N/um, frustum {kf/1e3:.0f} N/um, k_b ~{kb/1e3:.0f} N/um, C={kb/(kb+km):.2f}")
# 2) gantry twist: delta = F h^2 L / (4 G J), F=50N h=150 L=400
F,h,L = 50.,150.,400.
prof = {"item 5 20x20":0.07,"Bosch 40x40L":1.3,"item 8 40x40 light":1.36,"item 8 40x40":1.88,
        "Vention 45x45 low":1.94,"Vention 45x45 high":3.97,"Bosch 45x45L 2N":5.5,"item 8 40x40 3N light":8.27,
        "Bosch 45x90 M16":15.4,"Bosch 90x90 F2":118.6}
# Bredt tube 50x50x3: Am = 47^2, perimeter 4*47
J_tube = 4*(47**2)**2*3/(4*47)/1e4
prof["Al tube 50x50x3 (Bredt)"]=J_tube
J_tube2 = 4*(57**2)**2*3/(4*57)/1e4; prof["Al tube 60x60x3 (Bredt)"]=J_tube2
for n,J in prof.items():
    d = F*h*h*L/(4*G_al*J*1e4)
    print(f"{n:28s} It={J:7.2f} cm4  tip {d*1000:7.1f} um  k={F/d/1000:6.3f} N/um")
# 3) twin beams spaced s resisting torque by differential bending (simply supported / fixed-fixed), I=2040 strong? use HFS5-2040 Iy=5.13cm4 per beam (load in strong axis?) 
for nm,I in (("2x HFS5-2040 (I=5.13)",5.13e4),("2x HFS5-2020 (I=0.742)",0.742e4),("2x item 40x40 (13.96)",13.96e4)):
    for s in (60.,100.):
        T = F*h; P = T/s
        for bc,c in (("SS",48.),("fixed",192.)):
            dv = P*L**3/(c*E_al*I); th = 2*dv/s; tip = th*h
            print(f"{nm} s={s:.0f} {bc:5s}: tip {tip*1000:6.1f} um")
# 4) restrained warping reduction factor for both ends warping-fixed, midspan torque: rho = 1 - (2/(k l)) tanh(k l /2) with l = L/2 halves -> rho = 1 - tanh(kL/4)/(kL/4)
for kL in (1,2,4,8,16,32):
    x = kL/4; rho = 1 - math.tanh(x)/x
    print(f"kL={kL:3d}: twist / St Venant twist = {rho:.3f}")
