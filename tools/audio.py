# Trilha ambiente sintetizada (24 s, estéreo, 48 kHz), acompanhando o roteiro de câmera.
# uso: python3 tools/audio.py tools/timeline.json trilha.wav   (gera também trilha_spin.npy para as legendas)
# Só numpy: filtros por FFT com crossfade entre cortes, reverb por convolução com ruído decaindo.
import json, math, sys, wave
import numpy as np

SR = 48000
T = 24.0
N = int(SR * T)
t = np.arange(N) / SR
rng = np.random.default_rng(7)
keys = json.load(open(sys.argv[1]))
out = sys.argv[2]

def cr(p0, p1, p2, p3, u):
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)

def curve(ch, log=False):
    ts = np.array([k['t'] for k in keys]); out = np.zeros(N)
    for j in range(len(keys) - 1):
        m = (t >= ts[j]) & (t <= ts[j + 1]) if j == len(keys) - 2 else (t >= ts[j]) & (t < ts[j + 1])
        k0, k1, k2, k3 = keys[max(j - 1, 0)], keys[j], keys[j + 1], keys[min(j + 2, len(keys) - 1)]
        f = (lambda v: math.log(v)) if log else (lambda v: v)
        u = (t[m] - ts[j]) / (ts[j + 1] - ts[j])
        out[m] = cr(f(k0[ch]), f(k1[ch]), f(k2[ch]), f(k3[ch]), u)
    return np.exp(out) if log else out

dist = curve('dist', True)
spin = np.clip(curve('spin'), 0, 0.99)
prox = np.clip((70 - dist) / (70 - 15), 0, 1)           # 0 longe, 1 no mergulho

def fft_filter(x, lo=None, hi=None, order=2):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    H = np.ones_like(f)
    if hi: H *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    if lo: H *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    return np.fft.irfft(X * H, len(x))

def swept_lowpass(x, cut):                                # crossfade entre cortes fixos (log)
    cuts = np.array([120, 220, 400, 750, 1400, 2600, 4800])
    bank = [fft_filter(x, hi=c) for c in cuts]
    pos = np.interp(np.log(cut), np.log(cuts), np.arange(len(cuts)))
    i0 = np.clip(np.floor(pos).astype(int), 0, len(cuts) - 2); w = pos - i0
    y = np.zeros_like(x)
    for k in range(len(cuts) - 1):
        m = i0 == k
        y[m] = bank[k][m] * (1 - w[m]) + bank[k + 1][m] * w[m]
    return y

def saw(freq, phase0=0.0):
    ph = np.cumsum(freq / SR) + phase0
    return 2 * (ph % 1.0) - 1

def smooth(x, sec):
    k = int(sec * SR); ker = np.hanning(2 * k + 1); ker /= ker.sum()
    return np.convolve(np.pad(x, k, mode='edge'), ker, mode='valid')

env_in = np.clip(t / 2.5, 0, 1) ** 2
env_out = np.clip((T - t) / 2.2, 0, 1) ** 1.5
spinup = np.clip((t - 17.5) / 3.5, 0, 1)

L = np.zeros(N); R = np.zeros(N)
# 1) sub: lá 1 grave, respira devagar
sub = np.sin(2 * np.pi * 27.5 * t + 0.6 * np.sin(2 * np.pi * 0.07 * t)) * (0.55 + 0.25 * prox)
L += sub; R += sub
# 2) pad de serras desafinadas (A1, E2, A2), filtro abre com a proximidade
f0 = 55.0
for det, pan, mul in [(0.0, 0.5, 1.0), (0.0021, 0.2, 1.0), (-0.0019, 0.8, 1.0), (0.001, 0.35, 1.5), (-0.0012, 0.65, 2.0)]:
    v = saw(f0 * mul * (1 + det) * np.ones(N), rng.random()) * (0.16 if mul == 1.0 else 0.10)
    L += v * math.cos(pan * math.pi / 2); R += v * math.sin(pan * math.pi / 2)
cut = 160 * (1 + 7 * smooth(prox, 0.4) ** 1.6) * (1 + 1.2 * spinup)
L = swept_lowpass(L, cut); R = swept_lowpass(R, cut)
# 3) vento: ruído marrom em banda, cresce no mergulho
brown = np.cumsum(rng.standard_normal(N)); brown -= smooth(brown, 0.05)
brown /= np.abs(brown).max()
wind_amt = 0.05 + 0.5 * smooth(prox, 0.6) ** 2
for side, seed in ((0, 1), (1, 2)):
    w = fft_filter(np.roll(brown, 9000 * seed), lo=180, hi=900) * wind_amt
    if side == 0: L += w * 2.2
    else: R += w * 2.2
# 4) a rotação sobe: um tom que sobe uma oitava e meia, com vibrato lento
f_whine = 110 * 2 ** (1.5 * spinup ** 1.3)
ph = np.cumsum(f_whine * (1 + 0.004 * np.sin(2 * np.pi * 5.1 * t)) / SR)
whine = (np.sin(2 * np.pi * ph) + 0.35 * np.sin(4 * np.pi * ph) + 0.15 * np.sin(6 * np.pi * ph))
whine *= 0.11 * np.clip((t - 16.8) / 1.5, 0, 1) * np.clip((23.8 - t) / 1.2, 0, 1)
L += whine * 0.8; R += whine
# 5) reverb: ruído com decaimento exponencial (3,8 s), um por canal
def reverb(x, seed):
    n = int(3.8 * SR); tt = np.arange(n) / SR
    ir = np.random.default_rng(seed).standard_normal(n) * np.exp(-tt / 0.9)
    ir = fft_filter(ir, hi=5000); ir /= np.sqrt((ir ** 2).sum())
    m = 1 << int(np.ceil(np.log2(len(x) + n)))
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[:len(x)]
L, R = 0.7 * L + 0.55 * reverb(L, 11), 0.7 * R + 0.55 * reverb(R, 12)
env = env_in * env_out
L *= env; R *= env
st = np.stack([L, R], 1)
st = np.tanh(st / np.abs(st).max() * 1.6) / np.tanh(1.6) * 0.84   # -1,5 dBFS de pico
with wave.open(out, 'wb') as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
    wf.writeframes((st * 32767).astype('<i2').tobytes())
np.save(out.replace('.wav', '_spin.npy'), spin[::SR // 30][:720])
print('ok', out, 'pico', np.abs(st).max().round(3))
