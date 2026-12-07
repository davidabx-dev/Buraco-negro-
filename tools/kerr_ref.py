# v2: parte angular como vetor unitario n na esfera (sem singularidade nos polos)
# Equacoes em tempo de Mino (M=1, E=1):
#   u=1/r:  u'' = 2c1 u (1+c1 u^2) - K (u - 3u^2 + 2a^2 u^3),   c1=a^2-ab, K=(b-a)^2+q
#   n'' = -|n'|^2 n + a^2 n_z (z - n_z n)      (movimento na esfera com potencial -a^2 n_z^2/2)
#   + rotacao extra em torno de z com taxa  Om = -a (2r - ab)/Delta   (arrasto de referencial)
# Integracao: Strang splitting (meio chute / rotacao exata em grande circulo / meio chute).
import numpy as np, math

def init(a, rc, thc, nr, nth, nph):
    y0 = math.cos(thc); s0 = math.sin(thc)
    Sig = rc*rc + a*a*y0*y0; Del = rc*rc - 2*rc + a*a
    A = (rc*rc + a*a)**2 - a*a*Del*s0*s0
    alpha = math.sqrt(Sig*Del/A); omega = 2*a*rc/A; varpi = math.sqrt(A/Sig)*s0
    E = alpha - omega*varpi*nph
    b = -varpi*nph/E
    q = (Sig*nth**2 + y0*y0*((A/Sig)*nph**2 - a*a*E*E))/E**2
    vu = -(math.sqrt(Sig*Del)*nr/E)/(rc*rc)
    thd = math.sqrt(Sig)*nth/E                 # dtheta/dlambda (para tras)
    wph = math.sqrt(A/Sig)*nph/E               # componente phi da velocidade angular
    N = nr.shape
    n = np.stack([np.full(N, s0), np.zeros(N), np.full(N, y0)], -1)
    eth = np.array([y0, 0.0, -s0]); eph = np.array([0.0, 1.0, 0.0])
    w = thd[..., None]*eth + wph[..., None]*eph
    return b, q, E, np.full(N, 1.0/rc), vu, n, w

def trace(a, rc, thc, nr, nth, nph, max_steps=20000, step_k=0.06, horizon_eps=0.02, ang_max=0.1):
    rp = 1 + math.sqrt(1 - a*a)
    b, q, E, u, vu, n, w = init(a, rc, thc, nr, nth, nph)
    K = (b - a)**2 + q; c1 = a*a - a*b
    angsp = np.sqrt(q + b*b + a*a)
    alive = np.ones(nr.shape, bool); captured = np.zeros(nr.shape, bool)
    def au(u): return 2*c1*u*(1 + c1*u*u) - K*(u - 3*u*u + 2*a*a*u**3)
    def fang(n):
        nz = n[..., 2:3]; z = np.array([0, 0, 1.0])
        return a*a*nz*(z - nz*n)
    uesc = 1.0/max(2*rc, 60.0); ucap = 1.0/(rp + horizon_eps)
    for i in range(max_steps):
        if not alive.any(): break
        r = 1/u
        Sg = r*r + a*a*n[..., 2]**2
        ds = step_k*(r - rp) + 0.02
        dl = np.minimum(ds/Sg, ang_max/angsp)
        D = r*r - 2*r + a*a
        Om = -a*(2*r - a*b)/D
        dl = np.minimum(dl, ang_max/(np.abs(Om) + 1e-9))
        dl = np.where(alive, dl, 0.0)
        # radial (leapfrog)
        vu = vu + 0.5*dl*au(u); u_mid = u + 0.5*dl*vu; u = u + dl*vu; vu = vu + 0.5*dl*au(u)
        # angular: meio chute
        w = w + 0.5*dl[..., None]*fang(n)
        om = np.linalg.norm(w, axis=-1) + 1e-12
        c = np.cos(om*dl)[..., None]; s = np.sin(om*dl)[..., None]
        wh = w/om[..., None]
        n, w = n*c + wh*s, (wh*c - n*s)*om[..., None]
        # rotacao de arrasto em torno de z (raio no meio do passo)
        rm = 1/u_mid; Dm = rm*rm - 2*rm + a*a
        dlt = dl*(-a*(2*rm - a*b)/Dm)
        cz = np.cos(dlt); sz = np.sin(dlt)
        n = np.stack([n[...,0]*cz - n[...,1]*sz, n[...,0]*sz + n[...,1]*cz, n[...,2]], -1)
        w = np.stack([w[...,0]*cz - w[...,1]*sz, w[...,0]*sz + w[...,1]*cz, w[...,2]], -1)
        w = w + 0.5*dl[..., None]*fang(n)
        # renormaliza
        n = n/np.linalg.norm(n, axis=-1, keepdims=True)
        w = w - np.sum(w*n, -1, keepdims=True)*n
        cap = alive & (u > ucap); esc = alive & (u < uesc)
        captured |= cap; alive &= ~(cap | esc)
    stuck = alive.sum()
    captured |= alive
    return captured, i, stuck

def curve(a, thc, npts=1000):
    if a == 0:
        t = np.linspace(0, 2*math.pi, npts); return 3*math.sqrt(3)*np.cos(t), 3*math.sqrt(3)*np.sin(t)
    rpro = 2*(1 + math.cos(2/3*math.acos(-a))); rret = 2*(1 + math.cos(2/3*math.acos(a)))
    rs = np.linspace(rpro, rret, npts)
    xi = (rs*rs*(3 - rs) - a*a*(rs + 1))/(a*(rs - 1))
    eta = rs**3*(4*a*a - rs*(rs - 3)**2)/(a*a*(rs - 1)**2)
    bet2 = eta + a*a*math.cos(thc)**2 - xi**2/math.tan(thc)**2
    ok = bet2 > 0
    al = -xi[ok]/math.sin(thc); be = np.sqrt(bet2[ok])
    return np.concatenate([al, al]), np.concatenate([be, -be])

if __name__ == "__main__":
    rc = 1000.0
    for a, inc in [(0.0, 90), (0.99, 90), (0.0, 40), (0.99, 17), (0.99, 60), (0.7, 85), (0.9, 2)]:
        thc = math.radians(inc)
        al, be = curve(a, thc, 600)
        row = []
        for f in [0.99, 1.01]:
            nph = al*f/rc; nth = -be*f/rc; nr = -np.sqrt(1 - nph**2 - nth**2)
            cap, nsteps, stuck = trace(a, rc, thc, nr, nth, nph)
            row.append(f"{cap.mean()*100:5.1f}% (presos {stuck})")
        print(f"a={a:4.2f} i={inc:2d}: capturados a 0.99x = {row[0]} | a 1.01x = {row[1]}  [{len(al)} pts]")
