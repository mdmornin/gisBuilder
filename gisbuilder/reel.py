"""Renders the vertical video (1080 x 1920, 30 frames a second) of overdose deaths from 1999 to 2024, split by friendship across class.

    python gisbuilder/reel.py            writes media/overdose_friendship_reel.mp4 and its cover image
    python gisbuilder/reel.py --stills   writes a contact sheet only
"""
import json
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from common import RAW, ROOT, decode
from split import fifths, load, split

W, H, FPS = 1080, 1920, 30
BG, INK, MUTE, GRID, NONE = (17, 17, 20), (246, 245, 242), (166, 165, 160), (48, 48, 54), (38, 38, 43)
LOW, HIGH = (235, 104, 52), (57, 135, 229)  # few cross-class friendships, many
F = lambda s, b=False: ImageFont.truetype("C:/Windows/Fonts/" + ("segoeuib.ttf" if b else "segoeui.ttf"), s)
ease = lambda t: (lambda c: c * c * (3 - 2 * c))(min(1, max(0, t)))
mix = lambda a, b, t: tuple(int(round(p + (q - p) * t)) for p, q in zip(a, b))
STOPS = np.array([[34, 27, 33], [104, 36, 66], [213, 81, 129], [255, 224, 234]], float)  # overdose rate, dark to bright


def ramp(v):
    t = np.clip(np.asarray(v, float) / 50, 0, 1) ** .7 * 3; i = np.minimum(t.astype(int), 2); f = (t - i)[..., None]; return STOPS[i] * (1 - f) + STOPS[i + 1] * f


def rasters(ids, mw):
    """County number at every point, drawn at three times the size for smooth edges."""
    t = json.loads((RAW / "geo/counties-albers-10m.json").read_text(encoding="utf-8")); C, S = decode(t, "counties"), decode(t, "states"); k = mw * 3 / 975; h = int(610 * k); im = Image.new("I", (mw * 3, h), 0); d = ImageDraw.Draw(im)
    for n, f in enumerate(ids, 1):
        for poly in C.get(f, []):
            d.polygon([(x * k, y * k) for x, y in poly[0]], fill=n)
    ln = Image.new("L", (mw * 3, h), 0); d = ImageDraw.Draw(ln)
    for g in S.values():
        for poly in g:
            d.line([(x * k, y * k) for x, y in poly[0]], fill=255, width=3)
    return np.array(im)[: h // 3 * 3], np.array(ln.resize((mw, h // 3), Image.BOX), float) / 255


def main(stills):
    L, od = load(); lo, hi = split(L, od, "ec"); years = np.arange(1999, 2025); full = od.reindex(columns=years).astype(float).interpolate(axis=1, limit_area="inside"); V = full.to_numpy(); q = fifths(L, "ec").to_numpy(float); P = L["pop"].fillna(0).to_numpy(float)
    line = [np.interp(years, s.index.astype(float), s.to_numpy(float)) for s in (lo, hi)]; w = np.where(np.isnan(V), 0, P[:, None]); nat = np.nansum(V * P[:, None], 0) / w.sum(0)
    mw = 1040; idm, edge = rasters(L.index, mw); mh = edge.shape[0]
    group = np.tile(np.array(NONE, float), (len(L) + 1, 1)); group[0] = BG; group[1:][q == 0] = LOW; group[1:][q == 4] = HIGH

    def map_img(col):
        a = col.astype(np.float32)[idm]; a = a.reshape(mh, 3, mw, 3, 3).mean((1, 3)); e = edge[..., None] * .55; return Image.fromarray((a * (1 - e) + np.array(BG) * e).clip(0, 255).astype(np.uint8))

    def rate_cols(t):  # t in years since 1999
        i = min(int(t), 24); f = t - i; v = V[:, i] * (1 - f) + V[:, i + 1] * f; c = ramp(np.nan_to_num(v)); c[np.isnan(v)] = NONE; return np.vstack([np.array(BG, float), c])

    big, h1, h2, body, small, num = F(150, True), F(66, True), F(46, True), F(38), F(29), F(84, True)
    def center(d, y, s, f, c, x=W / 2): d.text((x, y), s, font=f, fill=c, anchor="ma")
    X0, X1, Y0, Y1 = 96, 850, 1450, 1190; px = lambda y: X0 + (y - 1999) / 25 * (X1 - X0); py = lambda v: Y0 - v / 40 * (Y0 - Y1)
    T1, T2, T3, END = 3.4, 17.4, 21.4, 26.0  # hook, years, result, sources

    def chart(d, t, a=1.0):
        for v in (0, 20, 40):
            d.line([(X0, py(v)), (X1, py(v))], fill=mix(BG, GRID, a), width=2); d.text((X0 - 14, py(v)), str(v), font=small, fill=mix(BG, MUTE, a), anchor="rm")
        for y in (1999, 2010, 2024): d.text((px(y), Y0 + 12), str(y), font=small, fill=mix(BG, MUTE, a), anchor="ma")
        for x, c, n in ((X0, LOW, "Rich and poor seldom friends"), (X0 + 440, HIGH, "Often friends")):
            d.ellipse([x, Y0 + 66, x + 22, Y0 + 88], fill=mix(BG, c, a)); d.text((x + 34, Y0 + 77), n, font=small, fill=mix(BG, INK, a), anchor="lm")
        ends = []
        for s, c in zip(line, (LOW, HIGH)):
            i = int(t); pts = [(px(1999 + k), py(s[k])) for k in range(i + 1)]; v = s[i] if i >= 25 else s[i] + (s[i + 1] - s[i]) * (t - i); pts.append((px(1999 + t), py(v)))
            d.line(pts, fill=mix(BG, c, a), width=8, joint="curve") if t > 0 else None; x, y = pts[-1]; d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=mix(BG, c, a)); ends.append([x, y, v, c])
        gap = 46 - abs(ends[0][1] - ends[1][1]); shift = max(0, gap / 2)
        for (x, y, v, c), s in zip(ends, (-shift, shift)): d.text((x + 26, y + s), f"{v:.0f}", font=h2, fill=mix(BG, INK, a), anchor="lm")

    def frame(sec):
        im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im); my = 520
        if sec < T1:  # hook: the two groups
            t = max(0, (sec - (T1 - .7)) / .7); im.paste(map_img(group * (1 - ease(t)) + rate_cols(0) * ease(t)), (20, my)); a = 1 - ease(t); g = ease((sec - .1) / .5) if sec > .1 else .0
            center(d, 236, "In 1999, these counties", h1, mix(BG, INK, a)); center(d, 318, "had similar overdose rates.", h1, mix(BG, INK, a)); center(d, 420, "By 2022, they did not.", h2, mix(BG, INK, a * max(g, ease((sec - .9) / .5))))
            for y, c, s in ((1226, LOW, "Rich and poor are seldom friends"), (1296, HIGH, "Rich and poor are often friends")): d.rounded_rectangle([150, y + 6, 190, y + 46], 8, fill=mix(BG, c, a)); d.text((212, y), s, font=body, fill=mix(BG, INK, a))
        elif sec < T2:  # the years
            u = 26 * min(1, (sec - T1) / (T2 - T1 - .7)); k = min(25, int(u)); t = max(0, k - 1 + ease((u - k) / .5)) if k < 25 or u - k < .5 else 25.0; im.paste(map_img(rate_cols(t)), (20, my)); a = ease((sec - T1) / .5); y = 1999 + k; center(d, 214, str(y), big, mix(BG, INK, a)); center(d, 400, f"{np.interp(t, range(26), nat):.0f} overdose deaths per 100,000 people", body, mix(BG, MUTE, a))
            for i in range(300): d.line([(390 + i, 484), (390 + i, 500)], fill=mix(BG, tuple(ramp(i / 6).astype(int)), a))
            d.text((376, 492), "0", font=small, fill=mix(BG, MUTE, a), anchor="rm"); d.text((704, 492), "50+", font=small, fill=mix(BG, MUTE, a), anchor="lm"); chart(d, t, a)
        elif sec < T3:  # the result
            t = ease((sec - T2) / .7); im.paste(map_img(rate_cols(25) * (1 - t) + group * t), (20, my)); center(d, 222, "Overdose deaths per 100,000, 2024", body, mix(BG, MUTE, t))
            for x, c, v, s in ((300, LOW, line[0][-1], "seldom friends"), (780, HIGH, line[1][-1], "often friends")): center(d, 276, f"{v * t:.0f}", F(130, True), mix(BG, c, t), x); center(d, 436, s, body, mix(BG, INK, t), x)
            chart(d, 25)
        else:  # what it means
            t = ease((sec - T3) / .6); im.paste(map_img(group * (1 - .72 * t) + np.array(BG) * .72 * t), (20, my)); center(d, 236, "Friendship across class", h1, mix(BG, INK, t)); center(d, 318, "marks the gap.", h1, mix(BG, INK, t))
            for i, s in enumerate(("The link stays when income, education,", "age and race are held constant.", "It does not prove friendship saves lives.")): center(d, 700 + i * 62 + (26 if i == 2 else 0), s, F(44, True) if i == 2 else F(44), mix(BG, INK, t))
            for i, s in enumerate(("Top and bottom fifth of US counties, by Social Capital Atlas", "friendship data (Facebook, 2022). Deaths: CDC, all drugs.", "2017–18 filled in. Data before 2017 are smoothed.", "Explore the map: mdmornin.github.io/gisBuilder")): center(d, 1170 + i * 44 + (24 if i == 3 else 0), s, small if i < 3 else F(38, True), mix(BG, MUTE if i < 3 else INK, t))
        return im

    out = ROOT / "media"; out.mkdir(exist_ok=True); tmp = Path(sys.argv[2]) if stills else None
    if stills:
        S = [frame(s) for s in (0, 1.8, 3.2, 5, 11, 16.8, 18.6, 25)]; sheet = Image.new("RGB", (4 * 440, 2 * 782)); [sheet.paste(f.resize((432, 768)), ((i % 4) * 440, (i // 4) * 782)) for i, f in enumerate(S)]; sheet.save(tmp); print({"nat": nat.round(1).tolist(), "low": line[0].round(1).tolist(), "high": line[1].round(1).tolist()}); return
    import imageio_ffmpeg
    p = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", str(out / "overdose_friendship_reel.mp4")], stdin=subprocess.PIPE)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex:
        n = int(END * FPS)
        for s in range(0, n, 60):
            for b in ex.map(lambda i: frame(i / FPS).tobytes(), range(s, min(n, s + 60))): p.stdin.write(b)
    p.stdin.close(); print("exit", p.wait()); frame(1.8).save(out / "overdose_friendship_cover.png")


if __name__ == "__main__":
    main("--stills" in sys.argv)
