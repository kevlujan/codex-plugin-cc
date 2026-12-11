"""Animated "Follow -> Following" button with flair, for the end of @pbkev_ Reels.

Modelled on Instagram's own follow button flip (blue "Follow" turns into a dark
"Following v" the moment it is tapped), redrawn from scratch and animated:
  0.00-0.40 s  pops in (overshoot) and fades in, with the handle above it
  0.40-0.95 s  holds while a soft shine sweeps across it
  0.75-1.05 s  a fingertip comes in and presses it (button squishes)
  1.05 s       flips to "Following v", with a sparkle burst and a ripple ring
  1.05-DUR     holds with a gentle bob; sparkles fade out by about 1.9 s

Writes a transparent ProRes 4444 .mov (1080 wide) to lay over any video.
Usage: python3 -I make_follow_button.py OUT.mov [--handle @pbkev_] [--dur 2.6] [--fps 30]
"""
import argparse
import math
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_DIR = "/usr/share/fonts/opentype/inter"
BOLD = f"{FONT_DIR}/Inter-Bold.otf"
XBOLD = f"{FONT_DIR}/Inter-ExtraBold.otf"
BLUE = (60, 81, 253)       # sampled from Instagram's Follow button
GRAY = (37, 40, 48)        # sampled from its Following state
GOLD = (232, 194, 122)     # house accent colour (captions)
WHITE = (255, 255, 255)

W, H = 1080, 620           # asset canvas; place it with overlay (see README)
SS = 2                     # supersampling for smooth edges
BW, BH, RAD = 600, 112, 30 # button size at 1x
CX, CY = 540, 360          # button centre on the canvas
T_TAP, T_FLIP = 0.90, 1.05


def ease_out_back(x, k=1.9):
    x = min(max(x, 0.0), 1.0) - 1
    return 1 + (k + 1) * x ** 3 + k * x ** 2


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def clamp01(x):
    return min(max(x, 0.0), 1.0)


def chevron(d, cx, cy, s, fill):
    w = 4 * s
    d.line([(cx - 9 * s, cy - 4 * s), (cx, cy + 5 * s), (cx + 9 * s, cy - 4 * s)], fill=fill, width=int(w), joint="curve")


def button_layer(t, following, scale):
    """Draw the button (with shine) at 1x size * scale, returned as RGBA at SS."""
    bw, bh, r = BW * scale * SS, BH * scale * SS, RAD * scale * SS
    im = Image.new("RGBA", (int(bw) + 4, int(bh) + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = GRAY if following else BLUE
    d.rounded_rectangle([2, 2, 2 + bw, 2 + bh], radius=r, fill=col + (255,))
    if not following and 0.40 <= t <= 0.95:          # shine sweep
        p = (t - 0.40) / 0.55
        shine = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(shine)
        x = -bw * 0.3 + p * bw * 1.6
        sd.polygon([(x, 0), (x + bw * 0.12, 0), (x - bw * 0.05, im.size[1]), (x - bw * 0.17, im.size[1])], fill=(255, 255, 255, 70))
        shine = shine.filter(ImageFilter.GaussianBlur(6 * SS))
        mask = Image.new("L", im.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([2, 2, 2 + bw, 2 + bh], radius=r, fill=255)
        im.paste(Image.alpha_composite(im, shine), (0, 0), mask)
    f = ImageFont.truetype(BOLD, int(44 * scale * SS))
    label = "Following" if following else "Follow"
    tw = d.textlength(label, font=f)
    extra = 34 * scale * SS if following else 0
    tx = (im.size[0] - tw - extra) / 2
    d.text((tx, im.size[1] / 2), label, font=f, fill=WHITE + (255,), anchor="lm")
    if following:
        chevron(d, tx + tw + 22 * scale * SS, im.size[1] / 2 + 2 * scale * SS, scale * SS, WHITE + (255,))
    return im


def make_particles(seed=7, n=22):
    rnd = random.Random(seed)
    parts = []
    for i in range(n):
        ang = (i / n) * 2 * math.pi + rnd.uniform(-0.15, 0.15)
        parts.append(dict(
            ang=ang, dist=rnd.uniform(150, 260), size=rnd.uniform(7, 15),
            col=rnd.choice([GOLD, GOLD, WHITE, (120, 140, 255)]), star=rnd.random() < 0.45,
            life=rnd.uniform(0.6, 0.85)))
    return parts


def star(d, x, y, s, col, a):
    pts = []
    for k in range(8):
        rr = s if k % 2 == 0 else s * 0.38
        th = k * math.pi / 4
        pts.append((x + rr * math.cos(th), y + rr * math.sin(th)))
    d.polygon(pts, fill=col + (a,))


def frame(t, handle, parts, dur):
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    appear = clamp01(t / 0.40)
    fade_out = clamp01((dur - t) / 0.25)
    alpha_all = min(appear * 1.6, 1.0) * fade_out
    # scale: pop-in overshoot, press squish, release bounce, gentle bob
    s = 0.6 + 0.4 * ease_out_back(t / 0.40)
    if T_TAP <= t < T_FLIP:
        s *= 1 - 0.07 * math.sin(math.pi * (t - T_TAP) / (T_FLIP - T_TAP) / 2)
    elif t >= T_FLIP:
        rel = t - T_FLIP
        s *= 0.93 + 0.07 * ease_out_back(rel / 0.30, 2.6)
        s *= 1 + 0.012 * math.sin(2 * math.pi * 0.9 * rel)
    following = t >= T_FLIP

    # handle above the button
    if handle:
        f = ImageFont.truetype(XBOLD, 60 * SS)
        ty = (CY - 120 + 18 * (1 - ease_out(t / 0.45))) * SS
        a = int(255 * clamp01((t - 0.08) / 0.35) * fade_out)
        tw = d.textlength(handle, font=f)
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((W * SS / 2 - tw / 2, ty), handle, font=f, fill=(0, 0, 0, int(a * 0.6)), anchor="lm")
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(8 * SS)))
        d = ImageDraw.Draw(im)
        d.text((W * SS / 2 - tw / 2, ty), handle, font=f, fill=WHITE + (a,), anchor="lm")

    # soft glow + drop shadow behind the button
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gcol = (BLUE if not following else GOLD)
    gpow = 0.35 if not following else 0.55 * (1 - clamp01((t - T_FLIP) / 0.8)) + 0.12
    bw, bh = BW * s * SS, BH * s * SS
    gd.rounded_rectangle([CX * SS - bw / 2 - 10 * SS, CY * SS - bh / 2 - 6 * SS, CX * SS + bw / 2 + 10 * SS, CY * SS + bh / 2 + 14 * SS],
                         radius=RAD * SS, fill=gcol + (int(255 * gpow * alpha_all),))
    im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(22 * SS)))

    # ripple ring at the flip
    if following and t - T_FLIP < 0.6:
        p = (t - T_FLIP) / 0.6
        ring = Image.new("RGBA", im.size, (0, 0, 0, 0))
        rd = ImageDraw.Draw(ring)
        grow = 1 + 0.45 * ease_out(p)
        rw, rh = BW * grow * SS / 2, BH * (1 + 1.2 * ease_out(p)) * SS / 2
        rd.rounded_rectangle([CX * SS - rw, CY * SS - rh, CX * SS + rw, CY * SS + rh], radius=int(RAD * 1.6 * SS),
                             outline=WHITE + (int(200 * (1 - p) * alpha_all),), width=int(5 * SS * (1 - p) + 1))
        im = Image.alpha_composite(im, ring)

    # the button itself
    b = button_layer(t, following, s)
    if alpha_all < 1:
        b.putalpha(b.getchannel("A").point(lambda v: int(v * alpha_all)))
    im.alpha_composite(b, (int(CX * SS - b.size[0] / 2), int(CY * SS - b.size[1] / 2)))
    d = ImageDraw.Draw(im)

    # fingertip tap (comes in from lower right, presses, lifts away)
    if 0.70 <= t <= 1.35:
        fx = CX + 150 + 40 * (1 - ease_out((t - 0.70) / 0.20))
        fy = CY + 20 + 60 * (1 - ease_out((t - 0.70) / 0.20))
        pressed = T_TAP <= t < T_FLIP + 0.05
        rad = 34 if not pressed else 28
        a = clamp01((t - 0.70) / 0.12) * clamp01((1.35 - t) / 0.25)
        tip = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(tip).ellipse([(fx - rad) * SS, (fy - rad) * SS, (fx + rad) * SS, (fy + rad) * SS],
                                    fill=(255, 255, 255, int(150 * a)), outline=(255, 255, 255, int(230 * a)), width=3 * SS)
        im = Image.alpha_composite(im, tip)

    # sparkle burst
    if following:
        rel = t - T_FLIP
        sp = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sp)
        for p in parts:
            q = rel / p["life"]
            if q >= 1:
                continue
            e = ease_out(q)
            ex = BW / 2 * abs(math.cos(p["ang"])) * 0.9
            x = CX + math.cos(p["ang"]) * (ex + p["dist"] * e)
            y = CY + math.sin(p["ang"]) * (BH / 2 + p["dist"] * 0.55 * e) - 30 * e
            a = int(255 * (1 - q) ** 1.3 * alpha_all)
            size = p["size"] * (1 - 0.5 * q) * SS
            if p["star"]:
                star(sd, x * SS, y * SS, size * 1.5, p["col"], a)
            else:
                sd.ellipse([x * SS - size / 2, y * SS - size / 2, x * SS + size / 2, y * SS + size / 2], fill=p["col"] + (a,))
        im = Image.alpha_composite(im, sp)

    return im.resize((W, H), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--handle", default="@pbkev_")
    ap.add_argument("--dur", type=float, default=2.6)
    ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args()
    parts = make_particles()
    tmp = Path(tempfile.mkdtemp())
    try:
        n = int(round(a.dur * a.fps))
        for i in range(n):
            frame(i / a.fps, a.handle, parts, a.dur).save(tmp / f"f_{i:04d}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(a.fps), "-i", str(tmp / "f_%04d.png"),
                        "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", a.out], check=True)
    finally:
        shutil.rmtree(tmp)
    print(f"wrote {a.out} ({n} frames, {W}x{H}, alpha)")


if __name__ == "__main__":
    main()
