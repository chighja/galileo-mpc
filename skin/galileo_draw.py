"""Drawing helpers for Galileo's skin: the BIG1990 frame (wood cheeks, name badge, logo) and option buttons."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(HERE, "assets")
W, H = 1280, 628
CH = 44                                   # wood cheek width
BLUE, BLUE_HI, BLUE_LO = (30, 100, 204), (96, 164, 248), (14, 52, 124)
EXO = os.path.join(A, "exo-2-800-normal.ttf")


def paste(bg, im, x, y):
    bg.alpha_composite(im, (int(x), int(y)))


def text_img(txt, fontfile, height, color, tracking=0.08, S=4):
    f = ImageFont.truetype(fontfile, int(height * S / 0.72))
    adv = [f.getlength(c) + tracking * height * S for c in txt]
    w, h = int(sum(adv)) + 60, int(height * S * 2.2)
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    x = 30
    for c, a in zip(txt, adv):
        d.text((x, int(height * S * 0.5)), c, font=f, fill=255)
        x += a
    m = m.crop(m.getbbox())
    m = m.resize((max(1, m.width // S), max(1, m.height // S)), Image.LANCZOS)
    im = Image.new("RGBA", m.size, tuple(color) + (0,))
    im.putalpha(m)
    return im


def logo(color, height):
    lg = Image.open(os.path.join(A, "big1990_logo.png")).convert("RGBA")
    a = np.array(lg)
    a[:, :, 0], a[:, :, 1], a[:, :, 2] = color
    lg = Image.fromarray(a)
    return lg.resize((int(height * lg.width / lg.height), height), Image.LANCZOS)


def wood(w, h, seed, dark, light, flip=False, contrast=1.0):
    rng = np.random.default_rng(seed)
    cols = rng.normal(size=(w * 3,))
    k = np.hanning(5)
    k /= k.sum()
    base = np.convolve(cols, k, mode="same")[:w]
    fine = np.convolve(rng.normal(size=w), np.hanning(3) / 1.5, mode="same")
    yy = np.linspace(0, 1, h)[:, None]
    wob = np.sin(yy * 6.0 + rng.uniform(0, 6)) * 0.6 + np.sin(yy * 17 + rng.uniform(0, 6)) * 0.25
    xs = np.arange(w)[None, :]
    rings = np.sin((xs + wob * 3.0 + base[None, :] * 1.5) * 0.9) * 0.5 + 0.5
    v = 0.55 * rings + 0.25 * (base[None, :] * 0.5 + 0.5) + 0.2 * (fine[None, :] * 0.5 + 0.5)
    v = np.clip((v - 0.5) * contrast + 0.5, 0, 1)
    dk, lt = np.array(dark), np.array(light)
    im = dk[None, None, :] * (1 - v[:, :, None]) + lt[None, None, :] * v[:, :, None]
    streak = rng.random((h, w)) < 0.004
    im = im * (1 - 0.25 * streak[:, :, None])
    e = np.linspace(0, 1, w)[None, :]
    if flip:
        e = e[:, ::-1]
    im = im * (0.74 + 0.26 * e[:, :, None])
    return Image.fromarray(np.clip(im, 0, 255).astype("uint8"), "RGB").convert("RGBA")


def side_badge(bg, label):
    wm = text_img(label, EXO, 13, (236, 230, 214), 0.22).rotate(90, expand=True)
    pw, rim, S = 36, 2, 4
    ph = wm.height + 40
    pl = Image.new("RGBA", (pw * S, ph * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(pl)
    d.rounded_rectangle((0, 0, pw * S - 1, ph * S - 1), radius=9 * S, fill=BLUE_HI + (255,))
    d.rounded_rectangle((rim * S, rim * S, pw * S - 1 - rim * S, ph * S - 1 - rim * S), radius=(9 - rim) * S, fill=(10, 11, 14, 255))
    pl = pl.resize((pw, ph), Image.LANCZOS)
    px, py = (CH - pw) // 2, (H - ph) // 2
    sh = Image.new("RGBA", (pw + 8, ph + 8), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((2, 2, pw + 3, ph + 3), 9, fill=(0, 0, 0, 150))
    paste(bg, sh.filter(ImageFilter.GaussianBlur(2)), px - 2, py)
    paste(bg, pl, px, py)
    tx, ty = px + (pw - wm.width) // 2, py + (ph - wm.height) // 2
    g = Image.new("RGBA", (wm.width + 24, wm.height + 24), BLUE + (0,))
    m = Image.new("L", g.size, 0)
    m.paste(wm.split()[3], (12, 12))
    g.putalpha(m.filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(min(255, v * 1.1))))
    paste(bg, g, tx - 12, ty - 12)
    paste(bg, wm, tx, ty)


def decorate(im):
    """BIG1990 frame around a tab picture: wood cheeks, pinstripes, the Galileo badge and the BIG1990 logo."""
    bg = im.convert("RGBA")
    L = wood(CH, H, 5, (48, 28, 14), (128, 82, 44), contrast=1.1)
    R = wood(CH, H, 13, (48, 28, 14), (128, 82, 44), flip=True, contrast=1.1)
    paste(bg, L, 0, 0)
    paste(bg, R, W - CH, 0)
    d = ImageDraw.Draw(bg)
    for xx in (CH, W - CH - 2):
        d.rectangle((xx, 0, xx + 1, H), fill=(8, 8, 10, 255))
    side_badge(bg, "GALILEO")
    lg = logo((150, 176, 220), 14)
    paste(bg, lg, W - CH - lg.width - 16, H - lg.height - 4)
    return bg.convert("RGB")


def seg_img(label, w, h, on, fs=None):
    S = 3
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fill, edge = (BLUE, BLUE_HI) if on else ((38, 38, 42), (92, 92, 100))
    d.rounded_rectangle((S, S, w * S - S - 1, h * S - S - 1), radius=7 * S, fill=fill + (255,), outline=edge + (255,), width=int(1.6 * S))
    d.line((9 * S, 4 * S, (w - 9) * S, 4 * S), fill=(255, 255, 255, 70 if on else 26), width=S)
    f = ImageFont.truetype(EXO, int((fs or h * 0.36) * S))
    d.text((w * S / 2, h * S / 2), label, font=f, fill=((255, 255, 255) if on else (190, 190, 198)) + (255,), anchor="mm")
    return im.resize((w, h), Image.LANCZOS)


