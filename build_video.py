#!/usr/bin/env python3
"""Build Astral Age: One Minute of Star Magic (video.mp4).

A program that writes one vertical MP4, 30-90 seconds long, as the pilot for
an 80s New Age space-magic fantasy series. Everything in it is original:
the eight stills in assets/ were generated for this entry, the captions are
our own script, and the soundtrack is synthesized here from pure math
(no samples, no borrowed music).

How it works
------------
1. Each still becomes an 8-second shot with a slow push-in (zoompan).
2. Shots are joined with 0.6 s crossfades (total 59.8 s).
3. Titles and one caption line per shot are burned in with drawtext.
4. The ambient pad (Am9 - Fmaj7 - Cmaj7 - G, bell arpeggio, wind bed) is
   synthesized deterministically and mixed in as AAC.
5. Output: video.mp4, 1080x1920, 30 fps, H.264 + AAC.

Run:  python3 build_video.py [output.mp4]
Needs: ffmpeg with libx264 and drawtext (system ffmpeg is enough).
"""
import math
import os
import random
import struct
import subprocess
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")

# One line of the pilot's script per shot; the hooded traveller appears in
# shot 1 and is remembered in shot 8 (same cloak, same staff, same sigil).
CAPTIONS = [
    "The stars kept a secret.",
    "Chrome geometry dreams in the dark.",
    "The sigils remember every traveller.",
    "Walk the halls the ancients polished.",
    "Look closer. The mark is already yours.",
    "Every sunset here is a doorway.",
    "Step through. The sky is waiting.",
    "Astral Age. The journey remembers you.",
]

CLIP = 8.0          # seconds per shot
XFADE = 0.6         # crossfade seconds between shots
FPS = 30
WIDTH, HEIGHT = 1080, 1920
TITLE_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BODY_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

CHORDS = [
    [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9
    [87.31, 110.00, 130.81, 164.81],            # Fmaj7
    [130.81, 164.81, 196.00, 246.94],           # Cmaj7
    [98.00, 123.47, 146.83, 185.00],            # G
]
BELLS = [
    (2.0, 440.00), (6.0, 523.25), (11.0, 659.25), (17.0, 587.33),
    (23.0, 523.25), (29.0, 659.25), (34.0, 783.99), (40.0, 659.25),
    (46.0, 587.33), (51.0, 523.25), (56.0, 440.00),
]


def synth_pad(path, duration, seed=1986):
    """Write a deterministic ambient pad WAV (pure sine math + wind noise)."""
    sr = 44100
    n = int(sr * duration)
    chord_len = duration / len(CHORDS)
    rng = random.Random(seed)
    wind, v = [], 0.0
    for _ in range(n):
        v = 0.995 * v + 0.005 * rng.uniform(-1.0, 1.0)
        wind.append(v)
    frames = bytearray()
    for i in range(n):
        t = i / sr
        ci = min(len(CHORDS) - 1, int(t / chord_len))
        chord = CHORDS[ci]
        x = (t - ci * chord_len) / chord_len
        g = min(1.0, x / 0.25) * min(1.0, (1.0 - x) / 0.20)
        s = 0.0
        for f in chord:
            s += 0.055 * math.sin(2 * math.pi * f * t)
            s += 0.035 * math.sin(2 * math.pi * f * 1.003 * t + 0.7)
            s += 0.018 * math.sin(2 * math.pi * f * 2.0 * t)
        s += 0.012 * g * math.sin(2 * math.pi * chord[0] * 4 * t) * (
            0.5 + 0.5 * math.sin(2 * math.pi * 0.11 * t))
        s *= 0.35 + 0.65 * g
        for bt, bf in BELLS:
            dt = t - bt
            if 0.0 <= dt < 6.0:
                env = math.exp(-dt * 0.9)
                s += 0.10 * env * math.sin(2 * math.pi * bf * dt)
                s += 0.03 * env * math.sin(2 * math.pi * bf * 2.0 * dt)
        s += 0.02 * wind[i]
        s = max(-1.0, min(1.0, s))
        val = int(s * 30000)
        frames += struct.pack("<hh", val, val)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes(frames))


def drawtext(text, font, size, x, y, alpha_expr=None):
    """A drawtext filter for one burned-in line (no colons in the text)."""
    fontfile = font if os.path.exists(font) else None
    parts = ["drawtext=text='%s'" % text.replace("'", r"\'")]
    if fontfile:
        parts.append("fontfile=%s" % fontfile)
    parts.append("fontsize=%d" % size)
    parts.append("fontcolor=white")
    parts.append("borderw=2:bordercolor=black@0.8")
    parts.append("x=%s" % x)
    parts.append("y=%s" % y)
    if alpha_expr:
        parts.append("alpha='%s'" % alpha_expr)
    return ":".join(parts)


def fade_alpha(dur):
    """Fade a line in over 0.5 s, out over the last 0.5 s of its shot."""
    return ("if(lt(t,0.5),t/0.5,if(lt(t,%f),1,if(lt(t,%f),(%f-t)/0.5,0)))"
            % (dur - 0.5, dur, dur))


def shot_filter(idx):
    """Filter chain for one still: cover-crop, slow push-in, titles."""
    chain = [
        "scale=%d:%d:force_original_aspect_ratio=increase" % (WIDTH, HEIGHT),
        "crop=%d:%d" % (WIDTH, HEIGHT),
        "zoompan=z='1+0.10*on/%d':d=1:s=%dx%d:fps=%d"
        % (int(CLIP * FPS), WIDTH, HEIGHT, FPS),
        "setsar=1",
    ]
    cap = CAPTIONS[idx]
    chain.append(drawtext(cap, BODY_FONT, 40, "(w-text_w)/2", "h-170",
                          fade_alpha(CLIP)))
    if idx == 0:
        chain.append(drawtext("ASTRAL AGE", TITLE_FONT, 96, "(w-text_w)/2",
                              "h*0.16", fade_alpha(CLIP)))
        chain.append(drawtext("a pilot in one minute", BODY_FONT, 44,
                              "(w-text_w)/2", "h*0.16+130", fade_alpha(CLIP)))
    if idx == len(CAPTIONS) - 1:
        chain.append(drawtext("ASTRAL AGE", TITLE_FONT, 96, "(w-text_w)/2",
                              "h*0.16", fade_alpha(CLIP)))
        chain.append(drawtext("One Minute of Star Magic", BODY_FONT, 44,
                              "(w-text_w)/2", "h*0.16+130", fade_alpha(CLIP)))
    return ",".join(chain)


def build(out_path):
    n = len(CAPTIONS)
    total = n * CLIP - (n - 1) * XFADE
    wav = os.path.join(HERE, ".build-bgm.wav")
    synth_pad(wav, total)
    print("synthesized %0.1fs ambient pad -> %s" % (total, wav))

    cmd = ["ffmpeg", "-v", "error", "-y"]
    for i in range(1, n + 1):
        img = os.path.join(ASSETS, "shot%d.webp" % i)
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", str(CLIP),
                "-i", img]
    cmd += ["-i", wav]

    filters = []
    for i in range(n):
        filters.append("[%d:v]%s[v%d]" % (i, shot_filter(i), i))
    cur = "v0"
    # xfade offset for the k-th join is k * (CLIP - XFADE): the transition
    # must start strictly before the outgoing clip ends (offset < CLIP),
    # otherwise the chain collapses to the first clip only.
    off = CLIP - XFADE
    for i in range(1, n):
        nxt = "x%d" % i
        filters.append("[%s][v%d]xfade=transition=fade:duration=%s:offset=%s[%s]"
                       % (cur, i, XFADE, off, nxt))
        cur = nxt
        off += CLIP - XFADE
    filters.append("[%s]format=yuv420p[vout]" % cur)

    cmd += ["-filter_complex", ";".join(filters),
            "-map", "[vout]", "-map", "%d:a" % n,
            "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-r", str(FPS), "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", "-t", str(total), out_path]
    print("running ffmpeg (%d shots, %0.1fs) ..." % (n, total))
    subprocess.run(cmd, check=True)
    os.remove(wav)
    print(out_path)


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "video.mp4")
    build(target)
