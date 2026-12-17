"""
Genera gli effetti sonori di Bit (sintetizzati da zero, niente file esterni).  Uso:  py tools/gen_sounds.py
Scrive sounds/<nome>.wav (mono, 22 kHz, 16 bit).
"""
import math
import random
import struct
import wave
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "sounds"
SR = 22050
VOL = 0.38


def save(name, samples):
    OUT.mkdir(exist_ok=True)
    peak = max(1e-6, max(abs(x) for x in samples))
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x / peak * VOL)) * 32767)) for x in samples))


def env(t, dur, attack=0.005, release=None):
    a = min(1.0, t / attack) if attack else 1.0
    r = release or dur
    return a * max(0.0, 1 - max(0.0, t - (dur - r)) / r)


def noise_lp(n, k):
    """rumore filtrato passa-basso (k vicino a 1 = più cupo)"""
    y, out = 0.0, []
    for _ in range(n):
        y = k * y + (1 - k) * random.uniform(-1, 1)
        out.append(y)
    return out


random.seed(7)


def thwip():
    d = 0.2
    n = int(SR * d)
    nz = noise_lp(n, 0.3)
    out, ph = [], 0.0
    for i in range(n):
        t = i / SR
        f = 2600 * math.exp(-t * 14) + 350
        ph += 2 * math.pi * f / SR
        out.append((0.55 * math.sin(ph) + 0.6 * nz[i]) * math.exp(-t * 16) * min(1, t / 0.003))
    return out


def whoosh():
    d = 0.7
    n = int(SR * d)
    nz = noise_lp(n, 0.92)
    return [nz[i] * math.sin(math.pi * i / n) ** 1.5 for i in range(n)]


def boing():
    d = 0.4
    out, ph = [], 0.0
    for i in range(int(SR * d)):
        t = i / SR
        f = 180 + 140 * math.sin(2 * math.pi * 11 * t) * math.exp(-5 * t) + 120 * math.exp(-8 * t)
        ph += 2 * math.pi * f / SR
        out.append(math.sin(ph) * math.exp(-6 * t) * min(1, t / 0.004))
    return out


def crunch():
    out = []
    for _ in range(4):
        b = int(SR * random.uniform(0.025, 0.045))
        nz = noise_lp(b, 0.45)
        out += [nz[i] * (1 - i / b) for i in range(b)]
        out += [0.0] * int(SR * random.uniform(0.02, 0.04))
    return out


def pop():
    d = 0.16
    out, ph = [], 0.0
    for i in range(int(SR * d)):
        t = i / SR
        ph += 2 * math.pi * (350 + 9000 * t) / SR
        out.append(math.sin(ph) * math.exp(-t * 14) * min(1, t / 0.002))
    return out


def ding():
    d = 1.0
    return [(math.sin(2 * math.pi * 880 * i / SR) + 0.5 * math.sin(2 * math.pi * 1320 * i / SR)
             + 0.25 * math.sin(2 * math.pi * 1760 * i / SR)) * math.exp(-3.5 * i / SR) * min(1, i / 60)
            for i in range(int(SR * d))]


def blip():
    d = 0.09
    return [(1 if math.sin(2 * math.pi * (900 + 3000 * i / SR) * i / SR) > 0 else -1) * 0.5 * (1 - i / (SR * d))
            for i in range(int(SR * d))]


def punch():
    d = 0.18
    n = int(SR * d)
    nz = noise_lp(n, 0.7)
    out = []
    for i in range(n):
        t = i / SR
        swish = nz[i] * math.sin(math.pi * min(1, t / 0.09)) * (1 if t < 0.09 else 0)
        thud = math.sin(2 * math.pi * 85 * t) * math.exp(-(t - 0.09) * 30) if t >= 0.09 else 0
        out.append(0.8 * swish + thud)
    return out


def buzz():
    d = 0.35
    return [(1 if math.sin(2 * math.pi * 110 * i / SR) > 0 else -1) * 0.6 * env(i / SR, d, release=0.08)
            for i in range(int(SR * d))]


def zap():
    """Cannone al plasma: «piuuu» elettrico che scende + scoppiettio."""
    d = 0.42
    n = int(SR * d)
    nz = noise_lp(n, 0.2)
    out, ph, ph2 = [], 0.0, 0.0
    for i in range(n):
        t = i / SR
        f = 1900 * math.exp(-t * 7) + 220
        ph += 2 * math.pi * f / SR
        ph2 += 2 * math.pi * f * 1.5 / SR
        tone = 0.6 * math.sin(ph) + 0.3 * (1 if math.sin(ph2) > 0 else -1)
        crackle = nz[i] * (0.5 if t > 0.12 else 0.15)
        out.append((tone + crackle) * math.exp(-t * 6) * min(1, t / 0.003))
    return out


if __name__ == "__main__":
    for name, fn in (("thwip", thwip), ("whoosh", whoosh), ("boing", boing), ("crunch", crunch), ("pop", pop),
                     ("ding", ding), ("blip", blip), ("punch", punch), ("buzz", buzz), ("zap", zap)):
        save(name, fn())
    print("Suoni generati in", OUT)
