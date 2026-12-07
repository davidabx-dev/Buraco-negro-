import numpy as np, math, sys
sys.argv = ['x']
from kerr_ref import trace, curve
rc = 1000.0
for a, inc in [(0.0, 90), (0.99, 90), (0.99, 60), (0.99, 17)]:
    thc = math.radians(inc); al, be = curve(a, thc, 400)
    row = []
    for f in [0.997, 1.003]:
        nph = al*f/rc; nth = -be*f/rc; nr = -np.sqrt(1 - nph**2 - nth**2)
        cap, n, st = trace(a, rc, thc, nr, nth, nph)
        row.append(cap.mean()*100)
    print(f"a={a} i={inc}: 0.997x -> {row[0]:.1f}% capturados, 1.003x -> {row[1]:.1f}%")
# Observador estatico a distancia finita (a=0): sin(alpha_sombra) = (3*sqrt(3)/r) sqrt(1-2/r)
for rc in [30.0, 12.0, 6.0]:
    th = math.asin(3*math.sqrt(3)/rc*math.sqrt(1 - 2/rc))
    angs = np.array([th*0.995, th*1.005])
    nph = np.sin(angs); nr = -np.cos(angs); nth = np.zeros(2)
    cap, n, st = trace(0.0, rc, math.pi/2, nr, nth, nph)
    print(f"r_cam={rc}: raio angular teorico da sombra {math.degrees(th):.3f} graus -> 0.995x capturado={cap[0]}, 1.005x capturado={cap[1]}")
# Contagem de passos tipica para camera a r=30 (campo de visao 40 graus)
rc = 30.0; thc = math.radians(84)
g = np.linspace(-0.36, 0.36, 61)
X, Y = np.meshgrid(g, g*0.6)
d = np.stack([X, -Y, np.ones_like(X)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True)
nph = d[...,0].ravel(); nth = d[...,1].ravel(); nr = -d[...,2].ravel()
import kerr_ref as kerr_v2
for a in [0.0, 0.9]:
    cap, n, st = trace(a, rc, thc, nr, nth, nph)
    print(f"a={a}: passos ate todos terminarem = {n}, fracao capturada {cap.mean():.3f}")
