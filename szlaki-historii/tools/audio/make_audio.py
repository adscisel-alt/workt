#!/usr/bin/env python3
"""Proceduralne dźwięki interfejsu i tło (numpy) -> assets/audio/*.wav.
Uruchomienie: python3 tools/audio/make_audio.py"""
import wave
from pathlib import Path
import numpy as np

SR = 44100
OUT = Path(__file__).resolve().parents[2] / "assets" / "audio"
rng = np.random.default_rng(7)


def save(name, x, sr=SR):
    x = np.clip(x, -1, 1)
    with wave.open(str(OUT / (name + ".wav")), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32000).astype("<i2").tobytes())


def env(n, attack=0.004, decay=6.0):
    t = np.arange(n) / SR
    return np.minimum(t / attack, 1.0) * np.exp(-t * decay)


def tone(freq, dur, decay=6.0, harmonics=(1.0, 0.35, 0.12)):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * freq * (i + 1) * t) for i, a in enumerate(harmonics))
    return x * env(n, decay=decay)


def mix(*parts):
    n = max(len(p[1]) + int(p[0] * SR) for p in parts)
    out = np.zeros(n)
    for start, x in parts:
        i = int(start * SR)
        out[i:i + len(x)] += x
    return out


def lowpass(x, k):
    return np.convolve(x, np.ones(k) / k, mode="same")


OUT.mkdir(parents=True, exist_ok=True)
# klik: krótkie drewniane stuknięcie
n = int(SR * 0.07)
save("click", 0.5 * lowpass(rng.standard_normal(n), 6) * env(n, 0.001, 70) + 0.25 * tone(620, 0.07, 60))
# otwarcie panelu: szelest papirusu
n = int(SR * 0.32)
t = np.arange(n) / SR
save("open", 0.35 * lowpass(rng.standard_normal(n), 3) * np.sin(np.pi * t / t[-1]) ** 2 * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t)))
# odkrycie: dwa dźwięki harfy w górę (kwinta)
save("discover", 0.4 * mix((0.0, tone(523.25, 0.7, 5)), (0.11, tone(783.99, 0.9, 4))))
# cel ukończony: trzy dźwięki (skala pentatoniczna)
save("complete", 0.38 * mix((0.0, tone(392.0, 0.6, 5)), (0.13, tone(523.25, 0.6, 5)), (0.26, tone(659.25, 1.2, 3))))
# błąd: niski, stłumiony
save("wrong", 0.4 * mix((0.0, tone(196.0, 0.35, 9, (1, 0.5, 0.3))), (0.12, tone(174.6, 0.5, 7, (1, 0.5, 0.3)))))
# tło: ciepły wiatr z powolnymi podmuchami (pętla 12 s, zszyta krzyżowo)
sr = 22050
n = sr * 14
noise = rng.standard_normal(n)
wind = lowpass(lowpass(noise, 40), 25)
wind /= np.abs(wind).max()
t = np.arange(n) / sr
gust = 0.55 + 0.25 * np.sin(2 * np.pi * t / 6.0) + 0.2 * np.sin(2 * np.pi * t / 2.7 + 1.3)
wind = wind * gust
loop = sr * 12
fade = n - loop
ramp = np.linspace(0, 1, fade)
out = wind[:loop].copy()
out[:fade] = wind[:fade] * ramp + wind[loop:loop + fade] * (1 - ramp)
save("ambience", 0.5 * out, sr)
print("zapisano:", ", ".join(sorted(p.name for p in OUT.glob("*.wav"))))
