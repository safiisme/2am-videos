#!/usr/bin/env python3
"""2AM 3D video maker.  Usage: python3 engine/make.py episodes/<id>.json [--stills]
Builds out/<id>.mp4 (1080x1350, 31 s, voice + music + captions)."""
import sys, os, json, subprocess, asyncio, base64, shutil, math, wave
import numpy as np, soundfile as sf
import cairocffi as cairo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENG = os.path.join(ROOT, "engine")
W, H, FPS, DUR = 1080, 1350, 30, 31.0
SR = 48000
# voice slots: (start, latest end)
SLOTS = [(0.8, 4.3), (4.6, 8.1), (8.3, 12.7), (12.9, 16.6), (16.8, 21.8), (22.0, 25.9), (27.0, 30.4)]
MODEL = os.environ.get("KOKORO_DIR", os.path.join(ROOT, "models"))

def hx(s): return tuple(int(s[i:i+2], 16) / 255 for i in (1, 3, 5))
INK, LILAC, WHITE = hx("#1B1A3D"), hx("#A9A6E8"), (1, 1, 1)
clamp = lambda x, a=0, b=1: max(a, min(b, x))
def ramp(t, a, b):
    x = clamp((t - a) / (b - a)); return 1 - (1 - x) ** 3

# ---------------- voice ----------------
def tts(ep, work):
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(MODEL, "kokoro.onnx"), os.path.join(MODEL, "voices.bin"))
    voice = ep.get("voice", "af_heart")
    subs, clips = [], []
    for i, ((a, b), ln) in enumerate(zip(SLOTS, ep["lines"])):
        say = ln.get("say", ln["text"])
        room = b - a
        for speed in (0.95, 1.02, 1.1, 1.18):
            aud, sr = k.create(say, voice=voice, speed=speed, lang="en-us")
            d = len(aud) / sr
            if d <= room: break
        else:
            raise SystemExit(f"LINE {i} TOO LONG ({d:.1f}s > {room:.1f}s): shorten: {say!r}")
        if sr != SR:
            idx = np.linspace(0, len(aud) - 1, int(len(aud) * SR / sr)); aud = np.interp(idx, np.arange(len(aud)), aud)
        clips.append((a, aud)); subs.append((a, a + d, ln["text"]))
    v = np.zeros(int(SR * DUR))
    for a, aud in clips:
        i = int(a * SR); v[i:i + len(aud)] += aud[:len(v) - i]
    sf.write(os.path.join(work, "voice.wav"), v.astype(np.float32), SR)
    return subs

# ---------------- music + sfx (seeded variation) ----------------
def music_sfx(ep, work):
    seed = int(ep.get("look", {}).get("seed", 1))
    rng = np.random.default_rng(seed); N = int(SR * DUR); tt = np.arange(N) / SR
    def env(n, a, d):
        t = np.arange(n) / SR; return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)
    def add(buf, sig, t0, g=1.0):
        i = int(t0 * SR); j = min(N, i + len(sig))
        if i < N: buf[i:j] += sig[:j - i] * g
    def lp(x, a):  # one-pole low-pass, vectorised via lfilter-free recursion in chunks
        from scipy.signal import lfilter
        return lfilter([a], [1, -(1 - a)], x)
    music = np.zeros(N); sfx = np.zeros(N)
    PROGS = [[[50, 57, 60, 64, 65], [43, 53, 59, 62, 64], [48, 55, 59, 62, 64], [45, 55, 60, 64, 67]],
             [[45, 52, 55, 60, 64], [41, 48, 52, 57, 60], [43, 50, 53, 59, 62], [40, 47, 52, 55, 59]],
             [[48, 55, 59, 62, 64], [45, 52, 55, 60, 64], [41, 48, 52, 57, 60], [43, 50, 55, 59, 62]],
             [[46, 53, 57, 60, 62], [43, 50, 53, 58, 62], [39, 46, 50, 55, 58], [41, 48, 53, 57, 60]]]
    chords = PROGS[seed % len(PROGS)]; bpm = [80, 76, 84, 78][seed % 4]; beat = 60 / bpm; bar = 4 * beat
    def note(f, dur):
        n = int(dur * SR); t = np.arange(n) / SR
        s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) * np.exp(-t * 3) + 0.12 * np.sin(6 * np.pi * f * t) * np.exp(-t * 5)
        return s * env(n, 0.01, 1.6) * (1 + 0.15 * np.sin(2 * np.pi * 4.5 * t))
    m = lambda n: 440 * 2 ** ((n - 69) / 12)
    t = 0.0; k = 0
    while t < DUR - 0.5:
        for nn in chords[k % 4]: add(music, note(m(nn), bar), t + 0.012 * (nn % 3), 0.11)
        add(music, note(m(chords[k % 4][0] - 12), bar), t, 0.16); t += bar; k += 1
    n = int(0.35 * SR); t2 = np.arange(n) / SR; f = 50 + 90 * np.exp(-t2 * 30)
    K = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t2 * 9)
    n = int(0.25 * SR); t2 = np.arange(n) / SR; x = rng.normal(0, 1, n); x = x - lp(x, 0.3)
    Sn = (x * 0.6 + 0.4 * np.sin(2 * np.pi * 190 * t2)) * np.exp(-t2 * 16)
    n = int(0.06 * SR); t2 = np.arange(n) / SR; x = rng.normal(0, 1, n); x = x - lp(x, 0.6); Hh = lp(x * np.exp(-t2 * 70), 0.35)
    t = 0.0; i = 0
    while t < DUR:
        if (8.3 <= t < 21.4) or (22.0 <= t < 29.0):
            pos = i % 8
            if pos in (0, 5): add(music, K, t, 0.55)
            if pos in (2, 6): add(music, Sn, t + 0.02, 0.22)
            add(music, Hh, t + (0.03 if i % 2 else 0), 0.05 if i % 2 else 0.07)
        t += beat / 2; i += 1
    cr = np.zeros(N); idx = rng.integers(0, N, int(DUR * 25)); cr[idx] = rng.uniform(-1, 1, len(idx))
    music += np.convolve(cr, np.exp(-np.arange(60) / 8), 'same') * 0.03 + rng.normal(0, 1, N) * 0.002
    music *= np.clip(tt / 1.5, 0, 1) * np.clip((DUR - tt) / 2.0, 0, 1) * np.where(tt < 8.3, 0.7, 1.0)
    music = lp(music, 0.35)
    def ding(f=1320):
        n = int(0.8 * SR); t2 = np.arange(n) / SR; return (np.sin(2 * np.pi * f * t2) + 0.5 * np.sin(3 * np.pi * f * t2)) * np.exp(-t2 * 6)
    def click():
        n = int(0.03 * SR); t2 = np.arange(n) / SR; x = rng.normal(0, 1, n); x = x - lp(x, 0.5); return x * np.exp(-t2 * 250) + 0.3 * np.sin(2 * np.pi * 2200 * t2) * np.exp(-t2 * 300)
    def pop(f=600):
        n = int(0.12 * SR); t2 = np.arange(n) / SR; fr = f * (1 + 1.5 * np.exp(-t2 * 40)); return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t2 * 35)
    def whoosh(d=0.6):
        n = int(d * SR); t2 = np.arange(n) / SR; x = lp(rng.normal(0, 1, n), 0.08); return x * np.sin(np.pi * t2 / d) ** 2 * 3
    n = int(8.5 * SR); t2 = np.arange(n) / SR
    add(sfx, lp(rng.normal(0, 1, n), 0.01) * 3 * np.clip(t2 / 1.5, 0, 1) * np.clip((8.5 - t2) / 1.5, 0, 1), 0.0, 0.25)
    if ep.get("look", {}).get("rain"):
        r = lp(rng.normal(0, 1, N), 0.25) * np.clip(tt / 1.0, 0, 1) * np.clip((26.0 - tt) / 2, 0, 1); sfx += r * 0.05
    else:
        crk = np.sin(2 * np.pi * 4300 * t2) * (np.sin(2 * np.pi * 22 * t2) > 0.6) * (np.sin(2 * np.pi * 0.7 * t2) > 0) * np.clip(t2, 0, 1) * np.clip(8.5 - t2, 0, 1); add(sfx, crk, 0.0, 0.015)
    for x_ in [4.3, 7.8, 8.95, 13.5, 16.1, 21.3, 25.5]: add(sfx, whoosh(), x_, 0.16)
    add(sfx, pop(520), 8.45, 0.12)
    for j in range(14): add(sfx, click(), 9.0 + j * 0.1, 0.2)
    add(sfx, pop(700), 10.75, 0.15)
    n = int(0.5 * SR); t2 = np.arange(n) / SR; add(sfx, lp(np.sign(np.sin(2 * np.pi * 100 * t2)) * 0.3 * (np.sin(2 * np.pi * 30 * t2) > 0), 0.15), 13.0, 0.08)
    add(sfx, ding(990), 13.4, 0.12)
    for j in range(5): add(sfx, pop(520 + j * 90), 14.15 + j * 0.35, 0.1)
    for k in range(3): add(sfx, ding(1320 + k * 120), 22.2 + k * 0.6, 0.11)
    ch = np.zeros(int(0.9 * SR))
    for j, f in enumerate([1047, 1319, 1568]):
        o = int(j * 0.08 * SR); seg = ding(f)[:len(ch) - o]; ch[o:o + len(seg)] += seg
    add(sfx, ch, 26.3, 0.14)
    sf.write(os.path.join(work, "music.wav"), music.astype(np.float32), SR)
    sf.write(os.path.join(work, "sfx.wav"), sfx.astype(np.float32), SR)

def mix(work):
    out = os.path.join(work, "mix.m4a")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{work}/voice.wav", "-i", f"{work}/music.wav", "-i", f"{work}/sfx.wav",
                    "-filter_complex",
                    "[1:a]volume=0.55[m];[m][0:a]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[md];"
                    "[0:a]volume=1.0[v];[v][md][2:a]amix=inputs=3:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aformat=channel_layouts=stereo[a]",
                    "-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", out], check=True)
    return out

# ---------------- frames ----------------
async def _grab(ep_rel, frames, outdir, stills=False):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        exe = shutil.which("google-chrome") or shutil.which("chromium") or None
        kw = {"executable_path": exe} if exe else {}
        b = await p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"], **kw)
        pg = await b.new_page(viewport={"width": W, "height": H})
        pg.on("pageerror", lambda e: print("pageerror:", e))
        await pg.goto(f"http://localhost:8765/engine/scene.html?ep=../{ep_rel}")
        await pg.wait_for_function("window.READY===true", timeout=120000)
        for n in frames:
            t = n if stills else n / FPS
            await pg.evaluate(f"renderAt({t})")
            d = await pg.evaluate("grab()")
            name = f"st_{t}.jpg" if stills else f"{n:05d}.jpg"
            open(os.path.join(outdir, name), "wb").write(base64.b64decode(d.split(",")[1]))
        await b.close()

def grab_parallel(ep_rel, outdir, workers=2):
    total = int(DUR * FPS); chunks = [list(range(i, total, workers)) for i in range(workers)]
    async def run(): await asyncio.gather(*[_grab(ep_rel, c, outdir) for c in chunks])
    asyncio.run(run())

# ---------------- captions + finishing ----------------
def wrap(c, s, size, maxw):
    c.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size)
    lines, cur = [], ""
    for wd in s.split():
        t = (cur + " " + wd).strip()
        if c.text_extents(t)[4] > maxw and cur: lines.append(cur); cur = wd
        else: cur = t
    lines.append(cur); return lines

def rrect(c, x, y, w, h, r):
    c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2); c.close_path()

def subtitle(c, t, subs):
    for (a, b, s) in subs:
        if a - 0.05 <= t <= b + 0.3:
            al = ramp(t, a - 0.05, a + 0.15) * (1 - ramp(t, b + 0.1, b + 0.3))
            lines = wrap(c, s, 38, 900); n_words = len(s.split()); spoken = (t - a) / max(0.1, b - a) * n_words
            y = 1235 - (len(lines) - 1) * 26; wi = 0
            space = c.text_extents("a b")[4] - c.text_extents("ab")[4]
            for k, ln in enumerate(lines):
                w = c.text_extents(ln)[4]
                c.set_source_rgba(*INK, 0.72 * al); rrect(c, W / 2 - w / 2 - 20, y + k * 54 - 40, w + 40, 54, 14); c.fill()
                x = W / 2 - w / 2
                for wd in ln.split():
                    lit = clamp(spoken - wi + 0.6); col = tuple(WHITE[j] * lit + LILAC[j] * (1 - lit) for j in range(3))
                    c.set_source_rgba(*col, al * (0.6 + 0.4 * lit)); c.move_to(x, y + k * 54); c.show_text(wd)
                    x += c.text_extents(wd)[4] + space; wi += 1

def compose(frdir, subs, out):
    from PIL import Image
    rng = np.random.default_rng(5); grain = []
    for _ in range(8):
        v = np.clip(128 + rng.normal(0, 1, (H // 2, W // 2)) * 60, 0, 255).astype(np.uint16); a = 14
        arr = np.zeros((H // 2, W // 2, 4), np.uint8); pm = (v * a // 255).astype(np.uint8)
        arr[..., 0] = arr[..., 1] = arr[..., 2] = pm; arr[..., 3] = a
        grain.append((cairo.ImageSurface.create_for_data(bytearray(arr.tobytes()), cairo.FORMAT_ARGB32, W // 2, H // 2), arr))
    N = int(DUR * FPS); tmp = out[:-4] + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for n in range(N):
        t = n / FPS
        arr = np.array(Image.open(f"{frdir}/{n:05d}.jpg").convert("RGBA"))[:, :, [2, 1, 0, 3]].copy()
        s = cairo.ImageSurface.create_for_data(bytearray(arr.tobytes()), cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
        if t < 25.5: subtitle(c, t, subs[:6])
        elif t >= 26.9: pass  # end card carries its own text
        rg = cairo.RadialGradient(W / 2, H / 2, 420, W / 2, H / 2, 980); rg.add_color_stop_rgba(0, 0, 0, 0, 0); rg.add_color_stop_rgba(1, 0, 0, 0, 0.32); c.set_source(rg); c.paint()
        fi = 1 - min(1, t / 0.6); fo = max(0, (t - (DUR - 0.7)) / 0.7)
        if fi > 0 or fo > 0: c.set_source_rgba(0.05, 0.06, 0.19, max(fi, fo)); c.paint()
        c.save(); c.scale(2, 2); c.set_source_surface(grain[n % 8][0]); c.paint(); c.restore()
        s.flush(); p.stdin.write(bytes(s.get_data()))
    p.stdin.close()
    if p.wait() != 0: raise SystemExit("encode failed")
    os.replace(tmp, out)

def serve():
    return subprocess.Popen([sys.executable, "-m", "http.server", "8765", "--bind", "127.0.0.1"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def main():
    ep_path = os.path.abspath(sys.argv[1]); ep = json.load(open(ep_path))
    ep_rel = os.path.relpath(ep_path, ROOT); eid = ep["id"]
    work = os.path.join(ROOT, "work", eid); os.makedirs(work, exist_ok=True)
    if "--no-check" not in sys.argv:
        r = subprocess.run([sys.executable, os.path.join(ENG, "check_script.py"), ep_path])
        if r.returncode != 0: raise SystemExit("Rewrite the script (see above), then run again.")
    srv = serve(); import time; time.sleep(1.0)
    try:
        if "--stills" in sys.argv:
            ts = [2, 6, 11, 14.5, 18, 23.5, 28.5]
            asyncio.run(_grab(ep_rel, ts, work, stills=True)); print("stills in", work); return
        subs = tts(ep, work); json.dump(subs, open(f"{work}/subs.json", "w"))
        music_sfx(ep, work); audio = mix(work)
        frdir = f"{work}/fr"; os.makedirs(frdir, exist_ok=True)
        grab_parallel(ep_rel, frdir)
        silent = f"{work}/silent.mp4"; compose(frdir, subs, silent)
        os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
        final = os.path.join(ROOT, "out", f"{eid}.mp4"); tmp = final[:-4] + ".tmp.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", audio, "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", tmp], check=True)
        os.replace(tmp, final); shutil.rmtree(frdir, ignore_errors=True)
        print("OK", final, os.path.getsize(final))
    finally:
        srv.terminate()

if __name__ == "__main__":
    main()
