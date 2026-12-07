# Amplia os quadros para 1080p, escreve legendas discretas e codifica o MP4 com a trilha (precisa de ffmpeg, Pillow e a fonte Inter).
# uso: python3 tools/encode.py quadros trilha.wav trilha_spin.npy buraco-negro.mp4
import subprocess, sys, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FR, W, H = 30, 1920, 1080
frames, audio, spin_npy, out = sys.argv[1:5]
spin = np.load(spin_npy)
font = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Medium.otf', 31)
small = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Regular.otf', 26)

def fade(t, a, b, f=0.55):
    return max(0.0, min(1.0, (t - a) / f, (b - t) / f))

# faixa escura suave atrás das legendas: mais forte embaixo à esquerda, some para cima e para a direita
yy, xx = np.mgrid[0:H, 0:W]
_g = np.clip((yy - (H - 330)) / 330.0, 0, 1) ** 1.6 * np.clip(1.25 - xx / (W * 0.85), 0, 1)
SCRIM_A = [Image.fromarray(np.dstack([np.zeros((H, W, 3), np.uint8), (_g * 150 * k / 20).astype(np.uint8)]), 'RGBA') for k in range(21)]

def caps(i):
    t = i / FR
    a = round(float(spin[min(i, len(spin) - 1)]), 2)
    lines = []
    al = fade(t, 0.9, 5.3)
    if al > 0: lines.append(('Cada pixel é um raio de luz seguindo o espaço-tempo de Kerr', font, al))
    al = fade(t, 7.4, 11.6)
    if al > 0: lines.append(('Os arcos acima e abaixo são a parte de trás do disco, curvada pela gravidade', font, al))
    al = fade(t, 15.2, 23.5)
    if al > 0: lines.append((f'Rotação do buraco: a = {a:.2f}'.replace('.', ','), font, al))
    al = fade(t, 20.9, 23.5)
    if al > 0: lines.append(('A sombra achata do lado que gira na sua direção', small, al))
    return lines

def overlay(i):
    lines = caps(i)
    if not lines: return None
    txt = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(txt)
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    y = H - 84
    for s, f, al in reversed(lines):
        bb = d.textbbox((0, 0), s, font=f); h = bb[3] - bb[1]
        y -= h
        d.text((80, y - bb[1]), s, font=f, fill=(255, 255, 255, int(222 * al)))
        ds.text((80, y - bb[1] + 2), s, font=f, fill=(0, 0, 0, int(200 * al)))
        y -= 16
    sh = sh.filter(ImageFilter.GaussianBlur(5))
    amax = max(al for _, _, al in lines)
    return Image.alpha_composite(Image.alpha_composite(SCRIM_A[int(round(amax * 20))], sh), txt)

cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FR), '-i', '-',
       '-i', audio, '-vf', 'fade=t=in:st=0:d=0.6,fade=t=out:st=22.9:d=1.1,format=yuv420p',
       '-c:v', 'libx264', '-preset', 'slow', '-crf', '20', '-maxrate', '12M', '-bufsize', '24M', '-profile:v', 'high', '-tune', 'film',
       '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', out]
p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
for i in range(720):
    im = Image.open(f'{frames}/f_{i:04d}.png').convert('RGB').resize((W, H), Image.LANCZOS)
    ov = overlay(i)
    if ov is not None: im = Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB')
    if i in (60, 280, 640): im.save(out.replace('.mp4', f'_prev{i}.jpg'), quality=88)
    p.stdin.write(im.tobytes())
p.stdin.close(); p.wait()
print('ok', out, p.returncode)
