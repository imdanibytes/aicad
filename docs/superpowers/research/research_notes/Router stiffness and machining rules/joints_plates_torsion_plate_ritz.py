# Ritz (Legendre polynomials) for a free rectangular Kirchhoff plate on point supports.
import numpy as np
from numpy.polynomial import legendre as L
def solve(ar=1.0, nu=0.3, N=22, supports=None, load="uniform", ng=40):
    a, b = 1.0, ar  # x in [-a/2,a/2], y in [-b/2,b/2]
    xg, wg = L.leggauss(ng)
    X = xg*a/2; Wx = wg*a/2; Y = xg*b/2; Wy = wg*b/2
    def basis(t, half, n):  # P_n(t/half) and derivs wrt t
        s = t/half
        P = np.array([L.legval(s, np.eye(n)[k]) for k in range(n)])
        dP = np.array([L.legval(s, L.legder(np.eye(n)[k]))/half for k in range(n)])
        ddP = np.array([L.legval(s, L.legder(np.eye(n)[k], 2))/half**2 for k in range(n)])
        return P, dP, ddP
    idx = [(i, j) for i in range(N) for j in range(N) if i + j < N]
    Px, dPx, ddPx = basis(X, a/2, N); Py, dPy, ddPy = basis(Y, b/2, N)
    W = np.outer(Wx, Wy)
    def f(A, B): return np.array([np.outer(A[i], B[j]) for i, j in idx])
    w_xx = f(ddPx, Py); w_yy = f(Px, ddPy); w_xy = f(dPx, dPy); w0 = f(Px, Py)
    def inner(U, V): return np.einsum('pxy,qxy,xy->pq', U, V, W)
    K = inner(w_xx, w_xx) + inner(w_yy, w_yy) + nu*(inner(w_xx, w_yy) + inner(w_yy, w_xx)) + 2*(1-nu)*inner(w_xy, w_xy)
    if load == "uniform":
        F = np.einsum('pxy,xy->p', w0, W)
    else:  # unit point at centre
        F = np.array([L.legval(0, np.eye(N)[i])*L.legval(0, np.eye(N)[j]) for i, j in idx])
    def val(x, y): return np.array([L.legval(2*x/a, np.eye(N)[i])*L.legval(2*y/b, np.eye(N)[j]) for i, j in idx])
    C = np.array([val(x, y) for x, y in supports])
    n, m = len(idx), len(C)
    M = np.zeros((n+m, n+m)); M[:n, :n] = K; M[:n, n:] = C.T; M[n:, :n] = C
    rhs = np.concatenate([F, np.zeros(m)])
    c = np.linalg.lstsq(M, rhs, rcond=None)[0][:n]
    return val(0, 0) @ c, (lambda x, y: val(x, y) @ c)
for N in (14, 18, 22):
    corners = [(sx*0.5, sy*0.5) for sx in (-1, 1) for sy in (-1, 1)]
    wc, wf = solve(N=N, supports=corners)
    print(f"N={N} square, corners, uniform: w_centre={wc:.5f} qa^4/D, edge-mid={wf(0.5,0):.5f}")
wc, wf = solve(N=22, supports=[(sx*0.5, sy*0.5) for sx in (-1,1) for sy in (-1,1)], load="point")
print(f"square, corners, centre point load: w={wc:.5f} Pa^2/D")
for ar in (1.5, 2.0):
    sup = [(sx*0.5, sy*ar/2) for sx in (-1,1) for sy in (-1,1)]
    wc, _ = solve(ar=ar, N=22, supports=sup)
    print(f"a x {ar}a, corners, uniform: w_centre={wc:.5f} qa^4/D")
# inset supports (bolt pattern at 0.8 of span)
sup = [(sx*0.4, sy*0.4) for sx in (-1,1) for sy in (-1,1)]
wc, _ = solve(N=22, supports=sup); print(f"square, supports inset to 0.8a square, uniform: w_centre={wc:.5f} qa^4/D")
# beam comparisons (D-based): SS strip (cylindrical) 5/384=0.01302; 
print("SS one-way strip 5/384 =", 5/384)
