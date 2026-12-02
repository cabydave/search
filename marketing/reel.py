"""Reels pro Svět dnes – 1080×1920, 30 fps, ~20 s.

S1 zeměkoule: 27 redakcí se rozsvítí, oblouky se sbíhají k jedné události,
   kolem ní pulzuje kruh značky; sjede notifikace.
S2 telefon s obrazovkou Dnes.
S3 telefon s detailem události.
S4 závěrečná karta: značka se nakreslí, logotyp.

python3 reel.py still <scene> <t>   → /home/claude/reel/out/still_<scene>_<t>.png
python3 reel.py render              → /home/claude/reel/out/svet-dnes-reel.mp4
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
OUT = "/home/claude/reel/out"
ASSETS = "/mnt/user-data/uploads/search"
FONT_BOLD = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"
FONT_SEMI = "/usr/share/fonts/opentype/inter/InterDisplay-SemiBold.otf"
FONT_MED = "/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf"

CORAL = (255, 114, 94)
NAVY_TOP = (19, 30, 54)
NAVY_BOTTOM = (5, 8, 17)

SCENES = [("globe", 5.6), ("today", 6.0), ("detail", 4.2), ("end", 4.4)]

TEXT = {
    "en": {
        "c1": "Every morning at 6:00",
        "c2": "27 newsrooms.\nOne story.",
        "n_title": "Svět dnes",
        "n_time": "now",
        "n_body": "Your morning briefing is ready.\nThe 10 stories the world is covering.",
        "c3": "The 10 stories the whole\nworld is writing about.",
        "c4": "Ranked by how many newsrooms,\non how many continents.",
        "tag": "The world's news, every morning.",
        "now": "Now on iPhone",
    },
    "cs": {
        "c1": "Každé ráno v 6:00",
        "c2": "27 redakcí.\nJedna událost.",
        "n_title": "Svět dnes",
        "n_time": "teď",
        "n_body": "Ranní přehled je připravený.\n10 událostí, o kterých píše svět.",
        "c3": "10 událostí, o kterých\ndnes píše celý svět.",
        "c4": "Pořadí určuje, kolik redakcí\nz kolika kontinentů o tom píše.",
        "tag": "Svět každé ráno. Za pět minut.",
        "now": "Nyní pro iPhone",
    },
}
LANG = os.environ.get("REEL_LANG", "en")
T = TEXT[LANG]

# 27 redakcí (sídla) – stejné zdroje jako pipeline.
NEWSROOMS = [
    (51.5, -0.1), (51.5, -0.1), (50.7, 7.1), (48.9, 2.3), (48.9, 2.3), (45.8, 4.8), (51.5, -0.1),
    (50.8, 4.4), (50.4, 30.5), (40.7, -74.0), (38.9, -77.0), (38.9, -77.0), (40.7, -74.0),
    (40.7, -74.0), (34.1, -118.2), (40.7, -74.0), (40.7, -74.0), (-51.7, -57.9), (22.3, 114.2),
    (1.35, 103.8), (35.7, 139.7), (13.1, 80.3), (19.1, 72.9), (25.3, 51.5), (31.8, 35.2),
    (45.7, 4.9), (-33.9, 151.2),
]
EVENT = (38.9, -77.0)


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def spring(x):
    """Pružina s jemným překmitem (0→1)."""
    x = min(1.0, max(0.0, x))
    return 1 - math.exp(-6 * x) * math.cos(9 * x)


def font(path, size):
    return ImageFont.truetype(path, size)


def vertical_gradient(top, bottom, w=W, h=H):
    t = np.linspace(0, 1, h)[:, None]
    arr = (np.array(top)[None, None, :] * (1 - t[..., None]) + np.array(bottom)[None, None, :] * t[..., None])
    arr = np.repeat(arr, w, axis=1)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


# ---------------------------------------------------------------- zeměkoule

def _land_points(step=1.5):
    from global_land_mask import globe
    lats = np.arange(-58, 84, step)
    pts = []
    for lat in lats:
        # Na vyšších šířkách řidší podélný krok, ať je hustota teček stejná.
        lon_step = step / max(0.25, math.cos(math.radians(lat)))
        lons = np.arange(-180, 180, lon_step)
        mask = globe.is_land(np.full_like(lons, lat), lons)
        for lon in lons[mask]:
            pts.append((lat, lon))
    return np.array(pts)


def to_vec(latlon):
    lat = np.radians(latlon[..., 0])
    lon = np.radians(latlon[..., 1])
    return np.stack([np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)], -1)


def rotation(lon0, lat0):
    a, b = math.radians(-lon0), math.radians(lat0)
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    return rx @ ry


LAND = None


def globe_frame(t, with_text=True):
    global LAND
    if LAND is None:
        LAND = to_vec(_land_points())
    img = vertical_gradient(NAVY_TOP, NAVY_BOTTOM)
    cx, cy = W / 2, 1060
    R = 600 + 90 * ease(t / 5.6)
    lon0 = -20 - 40 * ease(t / 5.6)
    lat0 = 28
    rot = rotation(lon0, lat0)

    # atmosféra
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([cx - R - 6, cy - R - 6, cx + R + 6, cy + R + 6], fill=90)
    glow = glow.filter(ImageFilter.GaussianBlur(38))
    img = Image.composite(Image.new("RGB", (W, H), (70, 120, 200)), img, glow)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(10, 18, 36, 255))

    p = LAND @ rot.T
    vis = p[:, 2] > 0.02
    for x, y, z in p[vis]:
        r = 2.0 + 1.6 * z
        a = int(60 + 150 * z)
        sx, sy = cx + R * x, cy - R * y
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(150, 175, 215, a))

    def project(latlon, lift=1.0):
        v = to_vec(np.array(latlon, dtype=float)) * lift
        v = v @ rot.T
        return cx + R * v[0], cy - R * v[1], v[2]

    # redakce se rozsvítí
    ev = to_vec(np.array(EVENT, dtype=float))
    ex, ey, ez = project(EVENT)
    for i, room in enumerate(NEWSROOMS):
        start = 0.7 + i * 0.05
        k = ease((t - start) / 0.35)
        if k <= 0:
            continue
        x, y, z = project(room)
        if z > 0:
            r = 7 * k
            d.ellipse([x - r * 2.4, y - r * 2.4, x + r * 2.4, y + r * 2.4], fill=(120, 190, 255, int(50 * k)))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(220, 236, 255, int(255 * k)))
        # oblouk k události (great-circle, zvednutý nad povrch)
        a0 = 2.0 + i * 0.03
        prog = ease((t - a0) / 0.9)
        if prog <= 0:
            continue
        v0 = to_vec(np.array(room, dtype=float))
        omega = math.acos(max(-1, min(1, float(v0 @ ev))))
        if omega < 1e-3:
            continue
        pts = []
        n = 40
        for j in range(int(n * prog) + 1):
            s = j / n
            v = (math.sin((1 - s) * omega) * v0 + math.sin(s * omega) * ev) / math.sin(omega)
            v = v * (1 + 0.07 * math.sin(math.pi * s) * min(1, omega))
            q = v @ rot.T
            if q[2] < -0.05 and np.hypot(q[0], q[1]) < 1:
                pts.append(None)
                continue
            pts.append((cx + R * q[0], cy - R * q[1]))
        seg = []
        for pt in pts + [None]:
            if pt is None:
                if len(seg) > 1:
                    arc_fade = 1 - ease((t - 4.4) / 0.8)
                    d.line(seg, fill=(150, 205, 255, int(150 * arc_fade)), width=3)
                seg = []
            else:
                seg.append(pt)

    # událost: korálová tečka + kruh značky, pulzuje
    if t > 2.7 and ez > 0:
        k = spring((t - 2.7) / 0.6)
        r = 14 * k
        d.ellipse([ex - r, ey - r, ex + r, ey + r], fill=CORAL + (255,))
        for phase in (0.0, 0.8):
            pk = ((t - 3.0 - phase) % 1.6) / 1.6
            if t - 3.0 - phase < 0:
                continue
            rr = 30 + 150 * ease_out(pk)
            d.ellipse([ex - rr, ey - rr, ex + rr, ey + rr], outline=(255, 255, 255, int(200 * (1 - pk))), width=4)
        ring = 46 * ease_out((t - 3.0) / 0.6)
        if ring > 1:
            ring_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            rd = ImageDraw.Draw(ring_layer)
            rd.ellipse([ex - ring, ey - ring, ex + ring, ey + ring], outline=(255, 255, 255, 255), width=7)
            blurred = ring_layer.filter(ImageFilter.GaussianBlur(10))
            img.paste(blurred, (0, 0), blurred)
            img.paste(ring_layer, (0, 0), ring_layer)
            d = ImageDraw.Draw(img, "RGBA")

    if with_text:
        if t < 2.5:
            caption(img, T["c1"], fade(t, 0.3, 2.2))
        elif t < 4.0:
            caption(img, T["c2"], fade(t, 2.55, 3.85))
        notification(img, t - 3.9)
    return img


def fade(t, a, b, d=0.35):
    return min(ease((t - a) / d), 1 - ease((t - b) / d))


def caption(img, text, alpha, y=220, size=64):
    if alpha <= 0:
        return
    f = font(FONT_BOLD, size)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    lines = text.split("\n")
    lh = int(size * 1.18)
    for i, line in enumerate(lines):
        w = ld.textlength(line, font=f)
        ld.text(((W - w) / 2, y + i * lh), line, font=f, fill=(255, 255, 255, int(255 * alpha)))
    shadow = layer.split()[3].filter(ImageFilter.GaussianBlur(14)).point(lambda v: v * 0.55)
    img.paste(Image.new("RGB", img.size, (0, 0, 0)), (0, 0), shadow)
    img.paste(layer, (0, int(10 * (1 - alpha))), layer)


ICON = None


def rounded_mask(size, radius):
    m = Image.new("L", (size[0] * 2, size[1] * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] * 2 - 1, size[1] * 2 - 1], radius * 2, fill=255)
    return m.resize(size, Image.LANCZOS)


def notification(img, t):
    """iOS banner, sjede shora (sklo: rozmazané pozadí + světlý závoj)."""
    global ICON
    if t <= 0:
        return
    k = spring(t / 0.7) if t < 1.6 else 1.0
    bw, bh = 1000, 210
    x0 = (W - bw) // 2
    y0 = int(-bh - 40 + (bh + 40 + 90) * k)
    if y0 + bh < 0:
        return
    box = (x0, max(0, y0), x0 + bw, y0 + bh)
    region = img.crop((x0, max(0, y0), x0 + bw, y0 + bh)).filter(ImageFilter.GaussianBlur(28))
    veil = Image.new("RGB", region.size, (62, 66, 78))
    region = Image.blend(region, veil, 0.55)
    mask = rounded_mask((bw, bh), 52).crop((0, max(0, y0) - y0, bw, bh))
    img.paste(region, box[:2], mask)
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], 52, outline=(255, 255, 255, 40), width=2)
    if ICON is None:
        ICON = Image.open(f"{ASSETS}/ios/SvetDnes/Resources/Assets.xcassets/AppIcon.appiconset/icon-dark.png").convert("RGB").resize((104, 104), Image.LANCZOS)
    img.paste(ICON, (x0 + 34, y0 + 52), rounded_mask((104, 104), 24))
    f_title, f_body, f_time = font(FONT_SEMI, 36), font(FONT_MED, 32), font(FONT_MED, 30)
    d.text((x0 + 166, y0 + 40), T["n_title"], font=f_title, fill=(255, 255, 255))
    tw = d.textlength(T["n_time"], font=f_time)
    d.text((x0 + bw - 40 - tw, y0 + 44), T["n_time"], font=f_time, fill=(200, 205, 215))
    for i, line in enumerate(T["n_body"].split("\n")):
        d.text((x0 + 166, y0 + 88 + i * 42), line, font=f_body, fill=(235, 238, 245))


# ---------------------------------------------------------------- telefon

SHOTS = {}


def phone_layer(screen_name, mix_from=None, mix=1.0, scale=1.0):
    """iPhone se zakulacenými rohy a tmavým rámečkem; vrací RGBA."""
    pw = int(590 * scale)
    shot = SHOTS.get(screen_name)
    if shot is None:
        shot = Image.open(f"{ASSETS}/.reel/app_{screen_name}.png").convert("RGB")
        SHOTS[screen_name] = shot
    ph = int(pw * shot.height / shot.width)
    screen = shot.resize((pw, ph), Image.LANCZOS)
    if mix_from is not None and mix < 1:
        other = SHOTS.get(mix_from) or Image.open(f"{ASSETS}/.reel/app_{mix_from}.png").convert("RGB")
        SHOTS[mix_from] = other
        screen = Image.blend(other.resize((pw, ph), Image.LANCZOS), screen, mix)
    bez = int(16 * scale)
    fw, fh = pw + 2 * bez, ph + 2 * bez
    layer = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    frame = Image.new("RGBA", (fw, fh), (18, 18, 20, 255))
    layer.paste(frame, (0, 0), rounded_mask((fw, fh), int(96 * scale)))
    layer.paste(screen, (bez, bez), rounded_mask((pw, ph), int(82 * scale)))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([1, 1, fw - 2, fh - 2], int(96 * scale), outline=(90, 92, 100, 255), width=3)
    return layer


BACKDROP = None


def backdrop():
    global BACKDROP
    if BACKDROP is None:
        b = globe_frame(5.0, with_text=False).filter(ImageFilter.GaussianBlur(26))
        BACKDROP = Image.blend(b, Image.new("RGB", (W, H), (0, 0, 0)), 0.35)
    return BACKDROP.copy()


def phone_frame(t, scene):
    img = backdrop()
    if scene == "today":
        k = ease_out(t / 0.8)
        scale = 0.94 + 0.06 * k + 0.03 * ease(t / 6.0)
        layer = phone_layer("today", scale=scale)
        y = int(450 + 420 * (1 - k))
        cap = T["c3"]
        ca = min(ease((t - 0.25) / 0.4), 1.0)
    else:
        mix = ease(t / 0.45)
        scale = 1.03 + 0.03 * ease(t / 4.2)
        layer = phone_layer("detail", mix_from="today", mix=mix, scale=scale)
        y = 450
        cap = T["c4"]
        ca = ease((t - 0.1) / 0.4)
    x = (W - layer.width) // 2
    shadow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", layer.size, (0, 0, 0, 170)), (0, 0), layer.split()[3])
    shadow = shadow.filter(ImageFilter.GaussianBlur(40))
    img.paste(shadow, (x, y + 30), shadow)
    img.paste(layer, (x, y), layer)
    caption(img, cap, ca, y=170, size=60)
    return img


# ---------------------------------------------------------------- konec

def mark_layer(size, progress, dot, ring_color=(255, 255, 255), dot_color=CORAL):
    """Značka ze stejné geometrie jako Views/Mark.swift (mřížka 1024, y dolů)."""
    s = 2
    canvas = Image.new("RGBA", (1024 * s, 1024 * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    cx, cy, R, th = 512 * s, 548 * s, 300 * s, 92 * s
    dot_r, gap = 88, 30
    half = math.degrees(2 * math.asin((dot_r + gap + 92 / 2) / (2 * 300)))
    a0 = -45 + half
    sweep = 360 - 2 * half
    a1 = a0 + sweep * progress
    if progress > 0.005:
        d.arc([cx - R - th / 2, cy - R - th / 2, cx + R + th / 2, cy + R + th / 2], a0, a1, fill=ring_color, width=int(th))
        for ang in (a0, a1):
            r = math.radians(ang)
            px, py = cx + R * math.cos(r), cy + R * math.sin(r)
            d.ellipse([px - th / 2, py - th / 2, px + th / 2, py + th / 2], fill=ring_color)
    if dot > 0:
        r = math.radians(-45)
        px, py = cx + R * math.cos(r), cy + R * math.sin(r)
        rr = dot_r * s * dot
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=dot_color)
    return canvas.resize((size, size), Image.LANCZOS)


def end_frame(t, from_img=None):
    img = vertical_gradient(NAVY_TOP, NAVY_BOTTOM)
    size = 560
    prog = ease(t / 0.8)
    dot = spring((t - 0.75) / 0.55) if t > 0.75 else 0
    mk = mark_layer(size, prog, max(0.0, dot))
    x, y = (W - size) // 2, 560
    glow = mk.split()[3].filter(ImageFilter.GaussianBlur(34)).point(lambda v: v * 0.6)
    img.paste((120, 170, 255), (x, y, x + size, y + size), glow)
    img.paste(mk, (x, y), mk)
    d = ImageDraw.Draw(img, "RGBA")
    a = ease((t - 1.1) / 0.5)
    f = font(FONT_BOLD, 96)
    word = "Svět dnes"
    w = d.textlength(word, font=f)
    d.text(((W - w) / 2, 1190 + 14 * (1 - a)), word, font=f, fill=(255, 255, 255, int(255 * a)))
    a2 = ease((t - 1.45) / 0.5)
    f2 = font(FONT_MED, 40)
    w2 = d.textlength(T["tag"], font=f2)
    d.text(((W - w2) / 2, 1320), T["tag"], font=f2, fill=(200, 208, 225, int(255 * a2)))
    a3 = ease((t - 1.8) / 0.5)
    f3 = font(FONT_MED, 32)
    w3 = d.textlength(T["now"], font=f3)
    d.text(((W - w3) / 2, 1395), T["now"], font=f3, fill=(140, 150, 170, int(255 * a3)))
    if from_img is not None and t < 0.4:
        img = Image.blend(from_img, img, ease(t / 0.4))
    return img


# ---------------------------------------------------------------- render

def frame(scene, t, last=None):
    if scene == "globe":
        return globe_frame(t)
    if scene in ("today", "detail"):
        return phone_frame(t, scene)
    return end_frame(t, last)


def render_scene(name, dur, last=None):
    tmp = f"{OUT}/{LANG}_{name}.tmp.mp4"
    final = f"{OUT}/{LANG}_{name}.mp4"
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-f", "mp4", tmp],
        stdin=subprocess.PIPE)
    n = int(round(dur * FPS))
    img = None
    for i in range(n):
        img = frame(name, i / FPS, last)
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait() == 0:
        os.replace(tmp, final)
    return final, img


def render():
    os.makedirs(OUT, exist_ok=True)
    files, last = [], None
    for name, dur in SCENES:
        f, last = render_scene(name, dur, last)
        files.append(f)
        print("scéna", name, "hotová", flush=True)
    lst = f"{OUT}/{LANG}_list.txt"
    with open(lst, "w") as fh:
        fh.writelines(f"file '{f}'\n" for f in files)
    silent = f"{OUT}/{LANG}_silent.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent], check=True)
    total = sum(d for _, d in SCENES)
    music = f"{OUT}/music.wav"
    make_music(music, total)
    out = f"{OUT}/svet-dnes-reel-{LANG}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", music, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
    print(out)


# ---------------------------------------------------------------- hudba

def make_music(path, dur, sr=44100):
    """Klidný pad + jemné arpeggio, swoosh pod notifikací, zvonek pod tečkou."""
    import wave
    n = int(dur * sr)
    t = np.arange(n) / sr
    out = np.zeros(n)
    chords = [[57, 60, 64, 69], [53, 57, 60, 65], [48, 52, 55, 60], [55, 59, 62, 67]]  # Am F C G
    seg = dur / len(chords)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)  # noqa: E731
    for ci, chord in enumerate(chords):
        a, b = int(ci * seg * sr), int(min(n, (ci + 1) * seg * sr + 0.6 * sr))
        tt = t[a:b] - t[a]
        env = np.minimum(1, tt / 0.8) * np.exp(-np.maximum(0, tt - seg) * 3)
        for m in chord:
            f = hz(m)
            out[a:b] += 0.05 * env * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2.003 * f * tt))
        # arpeggio osminy
        step = 60 / 100 / 2
        for k in range(int(seg / step)):
            s0 = a + int(k * step * sr)
            m = chord[k % 4] + 12
            ln = int(0.5 * sr)
            tt2 = np.arange(min(ln, n - s0)) / sr
            out[s0:s0 + len(tt2)] += 0.035 * np.exp(-tt2 * 7) * np.sin(2 * np.pi * hz(m) * tt2)
    rng = np.random.default_rng(1)
    s0, ln = int(3.85 * sr), int(0.6 * sr)
    noise = rng.standard_normal(ln)
    noise = np.convolve(noise, np.ones(30) / 30, "same")
    out[s0:s0 + ln] += 0.25 * noise * np.sin(np.linspace(0, np.pi, ln)) ** 2
    s0 = int((5.6 + 6.0 + 4.2 + 0.78) * sr)
    tt = np.arange(int(1.8 * sr)) / sr
    out[s0:s0 + len(tt)] += 0.18 * np.exp(-tt * 3) * (np.sin(2 * np.pi * 1318.5 * tt) + 0.4 * np.sin(2 * np.pi * 2637 * tt))
    out *= np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 1.2)
    out = np.tanh(out * 1.4) * 0.8
    stereo = np.stack([out, np.roll(out, 300)], 1)
    data = (stereo * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if sys.argv[1] == "still":
        scene, t = sys.argv[2], float(sys.argv[3])
        frame(scene, t).save(f"{OUT}/still_{LANG}_{scene}_{t}.png")
    else:
        render()
