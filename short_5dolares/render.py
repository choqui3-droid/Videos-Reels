# Motion graphics de 6 actos (PIL + numpy) -> frames RGB por stdout para FFmpeg (1080x1920 @30fps)
#   python3 render.py | ffmpeg -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 30 -i - ...
#   python3 render.py still 3.5 12 ...   (capturas de prueba)
import json, math, sys, random
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
TL = json.load(open("timeline.json"))
DUR = TL["duration"]
WORDS, SEGS = TL["words"], TL["segments"]
FB = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
FMONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-ExtraBold.ttf"

RED, YELLOW, NEON = (255, 59, 48), (255, 214, 10), (0, 255, 136)
WHITE, GOLD, GRAY = (245, 247, 250), (255, 196, 40), (150, 156, 168)
ORANGE = (255, 140, 30)


@lru_cache(None)
def font(path, size):
    return ImageFont.truetype(path, size)


def word_t(seg, w, nth=0):
    k = 0
    for x in WORDS:
        if x["seg"] == seg and x["w"].lower().startswith(w.lower()):
            if k == nth:
                return x["t"]
            k += 1
    raise KeyError((seg, w))


S = lambda i: SEGS[i]["start"]
E = lambda i: SEGS[i]["end"]

# Inicio de cada acto: corte justo antes de su primera palabra
ACT = {1: 0.0}
for s in SEGS:
    if s["act"] not in ACT:
        ACT[s["act"]] = s["start"] - 0.22
ACT[7] = DUR + 1
ACT_NAMES = {1: "ACTO 1 · EL GANCHO", 2: "ACTO 2 · EL GOLPE", 3: "ACTO 3 · LA TRAMPA DEL BANCO",
             4: "ACTO 4 · EL GIRO", 5: "ACTO 5 · LA EXPLOSIÓN"}
ACT_COL = {1: RED, 2: RED, 3: GRAY, 4: NEON, 5: GOLD, 6: WHITE}


def act_of(t):
    a = 1
    for k in range(1, 7):
        if t >= ACT[k]:
            a = k
    return a


# ---------------- utilidades ----------------
def elastic(p):
    if p <= 0:
        return 0.0
    if p >= 1:
        return 1.0
    return 2 ** (-10 * p) * math.sin((p * 10 - 0.75) * (2 * math.pi / 3)) + 1


def ease(p):
    p = min(1, max(0, p))
    return 1 - (1 - p) ** 3


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp_c(a, b, p):
    return tuple(int(a[i] + (b[i] - a[i]) * p) for i in range(3))


@lru_cache(None)
def text_sprite(txt, path, size, color, stroke=0, stroke_color=(0, 0, 0), glow=0):
    f = font(path, size)
    bb = f.getbbox(txt, stroke_width=stroke)
    pad = stroke + glow * 3 + 6
    w, h = bb[2] - bb[0] + pad * 2, bb[3] - bb[1] + pad * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pos = (pad - bb[0], pad - bb[1])
    if glow:
        g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text(pos, txt, font=f, fill=color + (255,))
        g = g.filter(ImageFilter.GaussianBlur(glow))
        im = Image.alpha_composite(im, g)
        im = Image.alpha_composite(im, g)
    ImageDraw.Draw(im).text(pos, txt, font=f, fill=color + (255,), stroke_width=stroke,
                            stroke_fill=stroke_color + (255,))
    return im


def fit_sprite(txt, path, size, color, maxw, **kw):
    s = size
    while True:
        sp = text_sprite(txt, path, s, color, **kw)
        if sp.width <= maxw or s < 30:
            return sp
        s -= 6


def paste(dst, sp, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    if scale <= 0.01 or alpha <= 0.01:
        return
    if abs(scale - 1) > 0.005:
        sp = sp.resize((max(1, int(sp.width * scale)), max(1, int(sp.height * scale))), Image.BILINEAR)
    if abs(rot) > 0.1:
        sp = sp.rotate(rot, Image.BILINEAR, expand=True)
    if alpha < 0.999:
        sp = sp.copy()
        sp.putalpha(sp.getchannel("A").point(lambda v: int(v * alpha)))
    dst.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))


def pop(t, t0, dur=0.6):
    """escala elástica de aparición"""
    return elastic((t - t0) / dur) if t >= t0 else 0.0


def radial(color, cx, cy, rx, ry, strength, power=2.0):
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    a = np.clip(1 - r, 0, 1) ** power * strength
    im = np.zeros((H, W, 4), np.uint8)
    im[..., :3] = color
    im[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(im, "RGBA")


def vignette(strength):
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.55)) ** 2)
    a = np.clip((r - 0.55) / 0.6, 0, 1) ** 1.6 * strength
    im = np.zeros((H, W, 4), np.uint8)
    im[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(im, "RGBA")


VIG = vignette(0.9)
GLOW = {
    1: radial((120, 20, 30), 540, 820, 700, 700, 0.35),
    2: radial((200, 30, 20), 540, 1000, 800, 800, 0.45),
    3: radial((90, 95, 110), 540, 780, 650, 650, 0.35),
    4: radial((0, 200, 110), 540, 850, 750, 750, 0.30),
    5: radial((0, 160, 90), 760, 500, 800, 800, 0.35),
    6: radial((60, 60, 70), 540, 760, 700, 700, 0.30),
}
BGC = {1: (8, 7, 12), 2: (16, 5, 6), 3: (12, 13, 16), 4: (3, 12, 9), 5: (3, 8, 8), 6: (5, 5, 7)}


# ---------------- iconos vectoriales (sprites) ----------------
def icon_coffee(s=220):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = s / 220
    d.polygon([(45 * k, 80 * k), (165 * k, 80 * k), (150 * k, 200 * k), (60 * k, 200 * k)], fill=(235, 230, 220, 255))
    d.rectangle([40 * k, 66 * k, 170 * k, 84 * k], fill=(120, 72, 40, 255))
    d.rectangle([52 * k, 120 * k, 158 * k, 150 * k], fill=(150, 90, 50, 255))
    d.arc([140 * k, 95 * k, 200 * k, 160 * k], -90, 90, fill=(235, 230, 220, 255), width=int(14 * k))
    for i, x in enumerate((80, 105, 130)):
        pts = [(x * k + 8 * k * math.sin(j / 3 + i), (58 - j * 4) * k) for j in range(10)]
        d.line(pts, fill=(220, 220, 220, 200), width=int(6 * k))
    return im


def icon_coin(s=200):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([8, 8, s - 8, s - 8], fill=(200, 140, 10, 255))
    d.ellipse([18, 14, s - 18, s - 20], fill=(255, 200, 40, 255))
    d.ellipse([36, 32, s - 36, s - 38], outline=(210, 150, 20, 255), width=6)
    f = font(FB, int(s * 0.5))
    d.text((s / 2, s / 2 - 4), "$", font=f, fill=(190, 125, 0, 255), anchor="mm")
    return im


def icon_app(s=200):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([10, 10, s - 10, s - 10], int(s * 0.22), fill=(230, 40, 60, 255))
    d.polygon([(s * 0.40, s * 0.30), (s * 0.40, s * 0.70), (s * 0.72, s * 0.50)], fill=(255, 255, 255, 255))
    d.ellipse([s * 0.72, 0, s, s * 0.28], fill=(255, 214, 10, 255))
    return im


def icon_snack(s=200):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top = [(30 + i * 14, 30 if i % 2 == 0 else 18) for i in range(11)]
    bot = [(170 - i * 14, 182 if i % 2 == 0 else 194) for i in range(11)]
    d.polygon(top + [(178, 60), (172, 150)] + bot + [(28, 150), (22, 60)], fill=(255, 150, 20, 255))
    d.ellipse([55, 70, 145, 140], fill=(255, 230, 90, 255))
    d.text((100, 105), "SNACK", font=font(FB, 22), fill=(180, 60, 0, 255), anchor="mm")
    return im


def icon_bill(w=300, h=140, col=(60, 170, 90)):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 12, fill=col + (255,))
    d.rounded_rectangle([10, 10, w - 11, h - 11], 8, outline=(220, 255, 220, 200), width=4)
    d.ellipse([w / 2 - 42, h / 2 - 42, w / 2 + 42, h / 2 + 42], fill=(40, 120, 60, 255))
    d.text((w / 2, h / 2), "$", font=font(FB, 70), fill=(210, 255, 210, 255), anchor="mm")
    d.text((26, 22), "5", font=font(FB, 34), fill=(220, 255, 220, 255), anchor="mm")
    d.text((w - 26, h - 24), "5", font=font(FB, 34), fill=(220, 255, 220, 255), anchor="mm")
    return im


ICONS = [icon_coffee(), icon_coin(), icon_app(), icon_snack()]
COIN = icon_coin(120)
BILL = icon_bill()


# ---------------- fondo común ----------------
def background(t, a):
    im = Image.new("RGBA", (W, H), BGC[a] + (255,))
    im.alpha_composite(GLOW[a])
    d = ImageDraw.Draw(im, "RGBA")
    if a in (1, 2, 3, 6):
        gs = 72
        off = (t * 20) % gs
        gc = {1: (60, 30, 40, 40), 2: (90, 30, 30, 45), 3: (60, 62, 70, 45), 6: (40, 40, 48, 40)}[a]
        for x in range(0, W + gs, gs):
            d.line([(x, 0), (x, H)], fill=gc)
        for y in range(-gs, H + gs, gs):
            d.line([(0, y + off), (W, y + off)], fill=gc)
    return im


def act_tag(im, t, a):
    if a not in ACT_NAMES:
        return
    col = ACT_COL[a]
    sp = text_sprite(ACT_NAMES[a], FMONO, 30, (10, 10, 12) if a != 3 else (255, 255, 255))
    at = t - ACT[a]
    if at > 2.9:
        return
    p = ease(at / 0.35) * (1 - ease((at - 2.5) / 0.4))
    w = sp.width + 44
    x0 = 540 - w / 2
    y = 150 - 60 * (1 - p)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y, x0 + w, y + 54], 27, fill=col + (235,))
    im.alpha_composite(sp, (int(540 - sp.width / 2), int(y + 27 - sp.height / 2)))


# =============== ACTO 1: lluvia de gastos + contador -$5 ===============
rng = random.Random(4)
RAIN = [(rng.uniform(40, W - 40), rng.uniform(-300, H), rng.uniform(140, 320), rng.uniform(-60, 60),
         rng.randrange(4), rng.uniform(0.35, 0.8)) for _ in range(34)]
A1_SPOT = [  # (t, sprite index, etiqueta, color)
    (0.0, 1, "$5 AL DÍA", YELLOW),
    (word_t(1, "café"), 0, "UN CAFÉ", WHITE),
    (word_t(1, "snack"), 3, "UN SNACK", ORANGE),
    (word_t(1, "app"), 2, "UNA APP QUE NI USAS", RED),
    (word_t(1, "parecen"), None, "\"INOFENSIVO\"", GRAY),
    (word_t(1, "trampa"), None, "TRAMPA SILENCIOSA", RED),
]


def act1(im, t):
    # lluvia de iconos
    for (x, y0, v, rs, k, sc) in RAIN:
        y = (y0 + v * t) % (H + 400) - 200
        band = 0.25 if (1330 < y < 1680 or 1060 < y < 1210 or 300 < y < 470) else 1.0
        paste(im, ICONS[k], x, y, sc * 0.7, (0.30 + 0.25 * sc) * band, rot=rs * t)
    # contador rojo: resta $5 cada segundo con rebote
    n = int(t) + 1
    ph = t - int(t)
    bounce = 1 + 0.28 * (1 - elastic(ph / 0.55))
    lab = text_sprite("TU DINERO SE VA:", FMONO, 34, (230, 200, 200))
    paste(im, lab, 540, 272)
    sp = text_sprite(f"-${5 * n}", FB, 170, RED, stroke=8, glow=14)
    paste(im, sp, 540, 395, bounce)
    # -$5 flotando
    f5 = text_sprite("-$5", FB, 64, (255, 120, 110), stroke=4)
    paste(im, f5, 915, 440 - 120 * ph, 1, 1 - ph)
    # icono protagonista que cambia con la narración
    cur = None
    for s in A1_SPOT:
        if t >= s[0]:
            cur = s
    t0, idx, txt, col = cur
    p = pop(t, t0, 0.55)
    if idx is not None:
        spr = ICONS[idx] if idx != 1 else icon_coin_big()
        paste(im, spr, 540, 820 + 14 * math.sin(t * 3), 1.6 * p, 1, rot=6 * math.sin(t * 2))
    elif txt.startswith("TRAMPA"):
        draw_trap(im, t, t0)
    else:
        # inofensivo: icono pequeño de "check" que se vuelve sospechoso
        d = ImageDraw.Draw(im, "RGBA")
        r = 150 * p
        d.ellipse([540 - r, 820 - r, 540 + r, 820 + r], outline=GRAY + (255,), width=12)
        d.line([(540 - r * 0.45, 820), (540 - r * 0.1, 820 + r * 0.35), (540 + r * 0.5, 820 - r * 0.35)],
               fill=GRAY + (255,), width=18)
    ls = fit_sprite(txt, FB, 76, col, 900, stroke=6)
    paste(im, ls, 540, 1135, p)


@lru_cache(None)
def icon_coin_big():
    return icon_coin(240)


def draw_trap(im, t, t0):
    d = ImageDraw.Draw(im, "RGBA")
    p = ease((t - t0) / 0.25)
    cx, cy = 540, 840
    # cepo: dos mandíbulas que se cierran
    ang = 70 * (1 - p)
    for sgn in (-1, 1):
        pts = []
        for k in range(13):
            a = math.radians(180 * k / 12)
            r = 190 if k % 2 == 0 else 150
            x = cx + r * math.cos(a) * sgn * -1
            y = cy - sgn * (r * math.sin(a) * math.cos(math.radians(ang)) * 0.55)
            pts.append((x, y))
        d.polygon(pts, fill=(70, 70, 78, 255), outline=(200, 200, 210, 255))
    d.ellipse([cx - 40, cy - 40, cx + 40, cy + 40], fill=RED + (255,))
    d.ellipse([cx - 200, cy + 120, cx + 200, cy + 160], fill=(0, 0, 0, 120))


# =============== ACTO 2: trituradora + fuego, contador a -$1,800 ===============
FIRE = [(rng.uniform(170, 910), rng.uniform(0, 1), rng.uniform(0.6, 1.4), rng.uniform(10, 26)) for _ in range(90)]
STRIPS = [(rng.uniform(260, 820), rng.uniform(0, 1), rng.uniform(0.8, 1.3)) for _ in range(40)]


def act2(im, t):
    a0 = ACT[2]
    d = ImageDraw.Draw(im, "RGBA")
    tw_mult = word_t(2, "multipl")
    t150 = word_t(2, "150")
    t_anio = word_t(3, "año")
    t1800 = word_t(3, "1,800")
    t_quemar = word_t(3, "quemar")
    t_nunca = word_t(3, "nunca")
    # ---- contador ----
    if t < t150:
        sp = text_sprite("× 30 DÍAS", FB, 150, YELLOW, stroke=8, glow=12)
        paste(im, sp, 540, 380, pop(t, tw_mult, 0.6))
    else:
        if t < t_anio:
            val, suf = 150, "/ MES"
            tp = t150
        else:
            p = ease((t - t_anio) / max(0.3, t1800 - t_anio + 0.4))
            val, suf = int(150 + (1800 - 150) * p), "/ AÑO"
            tp = t_anio if t < t1800 + 0.4 else t1800 + 0.4
        sc = 1 + 0.3 * (1 - elastic((t - tp) / 0.6))
        sp = text_sprite(f"-${val:,}", FB, 170, RED, stroke=8, glow=16)
        paste(im, sp, 540, 360, sc)
        ss = text_sprite(suf, FB, 64, WHITE, stroke=5)
        paste(im, ss, 540, 480, 1)
    # ---- billetes entrando a la trituradora ----
    sx0, sx1, sy0, sy1 = 220, 860, 930, 1100
    rate = 1.1 if t < t_quemar else 2.0
    for k in range(3):
        ph = ((t - a0) * rate + k / 3) % 1
        y = 660 + ph * 330
        paste(im, BILL, 540 + 30 * math.sin(k * 2 + t), y, 1.15, 1, rot=4 * math.sin(t * 3 + k))
    # tiras cayendo
    for (x, ph0, v) in STRIPS:
        ph = ((t - a0) * v * rate + ph0) % 1
        y = sy1 + ph * 300
        a = int(255 * (1 - ph))
        d.rectangle([x, y, x + 12, y + 70], fill=(70 + int(60 * ph), 160 - int(80 * ph), 80, a))
    # fuego digital (aumenta al "quemar")
    inten = 0.45 + 0.55 * clamp((t - t_quemar) / 0.6)
    fl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fl)
    for (x, ph0, v, r) in FIRE:
        ph = ((t - a0) * v * 1.3 + ph0) % 1
        y = 1330 - ph * 300 * inten
        rr = r * (1 - ph) * (0.7 + inten)
        c = lerp_c(YELLOW, RED, ph)
        fd.ellipse([x - rr, y - rr, x + rr, y + rr], fill=c + (int(220 * (1 - ph)),))
    fl = fl.filter(ImageFilter.GaussianBlur(6))
    im.alpha_composite(fl)
    im.alpha_composite(fl)
    # cuerpo de la trituradora
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([sx0, sy0, sx1, sy1], 26, fill=(42, 44, 52, 255), outline=(150, 155, 170, 255), width=5)
    d.rectangle([sx0 + 40, sy0 - 8, sx1 - 40, sy0 + 14], fill=(10, 10, 12, 255))
    for k in range(12):
        x = sx0 + 60 + k * 45
        d.line([(x, sy1 - 30), (x + 20, sy1 - 30)], fill=(120, 120, 130, 255), width=6)
    led = RED if int(t * 6) % 2 else (90, 20, 20)
    d.ellipse([sx1 - 80, sy0 + 50, sx1 - 44, sy0 + 86], fill=led + (255,))
    lab = text_sprite("TRITURADORA DE DINERO", FMONO, 32, (220, 220, 230))
    paste(im, lab, 520, sy0 + 100)
    # sello "PERDIDO PARA SIEMPRE"
    if t >= t_nunca:
        p = pop(t, t_nunca, 0.5)
        st = stamp_sprite("PERDIDO PARA SIEMPRE", RED)
        paste(im, st, 540, 1240, 1.6 - 0.6 * p if p < 1 else 1, min(1, (t - t_nunca) / 0.12), rot=-8)


@lru_cache(None)
def stamp_sprite(txt, col):
    sp = text_sprite(txt, FB, 74, col)
    w, h = sp.width + 60, sp.height + 40
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, w - 5, h - 5], 18, outline=col + (255,), width=9, fill=(0, 0, 0, 170))
    im.alpha_composite(sp, (30, 20))
    return im


# =============== ACTO 3: alcancía gris agrietándose + barra INFLACIÓN ===============
def make_cracks():
    r = random.Random(9)
    cracks = []
    starts = [(470, 660), (640, 700), (560, 820), (400, 800), (700, 860)]
    for (x, y) in starts:
        pts = [(x, y)]
        ang = r.uniform(0, 6.28)
        for k in range(14):
            ang += r.uniform(-0.8, 0.8)
            x += 22 * math.cos(ang)
            y += 22 * math.sin(ang)
            pts.append((x, y))
        cracks.append(pts)
    return cracks


CRACKS = make_cracks()


def piggy_mask():
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse([300, 590, 800, 950], fill=255)
    return m


PIG_MASK = piggy_mask()


def act3(im, t):
    a0 = ACT[3]
    t_err = S(5)
    t_inf = word_t(6, "inflación")
    t_4 = word_t(6, "4")
    t_duer = word_t(6, "duermes")
    t_menos = word_t(6, "menos")
    d = ImageDraw.Draw(im, "RGBA")
    shrink = 1.0
    if t > t_4:
        shrink = 1 - 0.34 * ease((t - t_4) / (E(6) - t_4))
    cx, cy = 550, 770
    # ---- alcancía (vector) ----
    body = (128, 132, 142)
    dark = (92, 96, 106)
    d.ellipse([cx - 250, cy - 180, cx + 250, cy + 180], fill=body + (255,), outline=(190, 194, 204, 255), width=6)
    d.ellipse([cx + 200, cy - 60, cx + 300, cy + 60], fill=dark + (255,), outline=(190, 194, 204, 255), width=5)
    d.ellipse([cx + 228, cy - 22, cx + 246, cy + 2], fill=(40, 40, 46, 255))
    d.ellipse([cx + 256, cy - 22, cx + 274, cy + 2], fill=(40, 40, 46, 255))
    d.polygon([(cx + 80, cy - 160), (cx + 150, cy - 250), (cx + 170, cy - 130)], fill=dark + (255,))
    d.ellipse([cx + 120, cy - 70, cx + 150, cy - 40], fill=(20, 20, 24, 255))
    for lx in (cx - 160, cx - 60, cx + 60, cx + 150):
        d.rounded_rectangle([lx - 28, cy + 140, lx + 28, cy + 230], 10, fill=dark + (255,))
    d.rounded_rectangle([cx - 80, cy - 182, cx + 40, cy - 164], 8, fill=(30, 30, 34, 255))
    d.arc([cx - 330, cy - 60, cx - 230, cy + 20], 90, 300, fill=dark + (255,), width=10)
    # monedas que caen en la ranura (antes del error)
    if t < t_err + 0.3:
        for k in range(2):
            ph = ((t - a0) * 1.4 + k / 2) % 1
            paste(im, COIN, cx - 20, 330 + ph * 260, 0.6, 1 - max(0, ph - 0.8) * 5)
    # billetes visibles dentro que se encogen (poder de compra)
    if t > t_inf:
        paste(im, BILL, cx - 20, cy + 10, 0.9 * shrink, 0.9)
    # grietas
    cp = clamp((t - t_err) / 0.25) * 0.35 + 0.65 * clamp((t - t_inf) / (E(6) - t_inf))
    if t >= t_err:
        for pts in CRACKS:
            n = max(2, int(len(pts) * cp))
            seg = pts[:n]
            d.line(seg, fill=(255, 70, 60, 120), width=11)
            d.line(seg, fill=(15, 15, 18, 255), width=5)
    lab = text_sprite("AHORRO EN EL BANCO", FMONO, 36, (220, 222, 230))
    paste(im, lab, 540, 300)
    # ---- ERROR ----
    if t_err <= t < t_inf + 0.2:
        p = pop(t, t_err, 0.45)
        st = stamp_sprite("✕ ERROR", RED) if False else stamp_sprite("ERROR", RED)
        paste(im, st, 540, 760, 2.2 - 1.0 * p, min(1, (t - t_err) / 0.1), rot=-10)
    # ---- barras: INFLACIÓN y PODER DE COMPRA ----
    if t >= t_inf:
        p = ease((t - t_inf) / 0.4)
        y1 = 1090
        x0, x1 = 120, 960
        lab = text_sprite("INFLACIÓN", FB, 44, RED)
        im.alpha_composite(lab, (x0 - 6, y1 - 64))
        tag = text_sprite("-4 % / AÑO", FB, 44, RED)
        im.alpha_composite(tag, (x1 - tag.width + 6, y1 - 64))
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([x0, y1, x1, y1 + 34], 17, fill=(50, 20, 22, 255))
        fw = (x1 - x0) * p * (0.5 + 0.5 * (0.5 + 0.5 * math.sin(t * 8)))
        d.rounded_rectangle([x0, y1, x0 + max(34, fw), y1 + 34], 17, fill=RED + (255,))
        y2 = 1210
        lab2 = text_sprite("PODER DE COMPRA", FB, 44, WHITE)
        im.alpha_composite(lab2, (x0 - 6, y2 - 64))
        years = int(clamp((t - t_4) / (E(6) - t_4)) * 10) if t > t_4 else 0
        val = 1800 * 0.96 ** years
        v2 = text_sprite(f"${val:,.0f}", FB, 44, YELLOW if years < 6 else RED)
        im.alpha_composite(v2, (x1 - v2.width + 6, y2 - 64))
        d.rounded_rectangle([x0, y2, x1, y2 + 34], 17, fill=(40, 42, 50, 255))
        d.rounded_rectangle([x0, y2, x0 + (x1 - x0) * shrink * p, y2 + 34], 17, fill=lerp_c(GRAY, RED, 1 - shrink) + (255,))
        yr = text_sprite(f"AÑO {max(1, years)}", FMONO, 34, (200, 200, 210))
        paste(im, yr, 540, 1290, 1 + 0.15 * (1 - elastic(((t - t_4) % ((E(6) - t_4) / 10)) / 0.3)) if t > t_4 else 1,
              p)
    if t >= t_duer:
        # luna "mientras duermes"
        d = ImageDraw.Draw(im, "RGBA")
        p = pop(t, t_duer, 0.5)
        r = 46 * p
        mx, my = 860, 460
        d.ellipse([mx - r, my - r, mx + r, my + r], fill=(220, 220, 255, 255))
        d.ellipse([mx - r * 0.4, my - r * 1.2, mx + r * 1.4, my + r * 0.6], fill=BGC[3] + (255,))
        z = text_sprite("Zzz", FB, 40, (220, 220, 255))
        paste(im, z, mx + 70, my - 60 - 10 * math.sin(t * 3), p)


# =============== ACTO 4: verde neón, barras apiladas Tu dinero vs Intereses ===============
def fv(years):  # aporte $150/mes al 10 % anual compuesto mensual, escalado al guion ($31k a 10 años)
    i = 0.10 / 12
    n = years * 12
    return 150 * ((1 + i) ** n - 1) / i * (31000 / 30727.4)


def act4(im, t):
    a0 = ACT[4]
    t_int = word_t(7, "interés")
    t_10 = word_t(7, "10")
    t_y10 = word_t(8, "10")
    t31 = word_t(8, "31")
    t18 = word_t(8, "18")
    d = ImageDraw.Draw(im, "RGBA")
    # cuadrícula verde
    gs = 72
    for x in range(0, W + gs, gs):
        d.line([(x, 0), (x, H)], fill=(0, 255, 136, 18))
    for y in range(0, H + gs, gs):
        d.line([(0, y), (W, y)], fill=(0, 255, 136, 18))
    tit = text_sprite("INTERÉS COMPUESTO", FB, 78, NEON, stroke=0, glow=12)
    paste(im, tit, 540, 290, pop(t, a0 + 0.05, 0.6))
    # gran +10 % antes de las barras
    tb0 = t_y10 - 0.3
    if t < tb0 + 0.3:
        p = pop(t, a0 + 0.15, 0.6) * (1 + 0.15 * (1 - elastic((t - t_10) / 0.5)) * (t >= t_10))
        out = clamp((t - tb0) / 0.3)
        sp = text_sprite("+10 %", FB, 260, NEON, stroke=10, glow=22)
        paste(im, sp, 540, 760, p * (1 + out), 1 - out)
        sp2 = text_sprite("ANUAL", FB, 80, WHITE)
        paste(im, sp2, 540, 1010, p, 1 - out)
        # anillos
        for k in range(3):
            r = ((t - a0) * 260 + k * 150) % 450
            d.ellipse([540 - r, 760 - r, 540 + r, 760 + r], outline=(0, 255, 136, int(120 * (1 - r / 450))), width=4)
    else:
        # ---- gráfico de barras apiladas ----
        bx0, base, top = 140, 1180, 560
        bw, gap = 62, 20
        maxv = 33000
        grow_end = t31
        d.line([(bx0 - 20, base), (bx0 + 10 * (bw + gap), base)], fill=(180, 255, 220, 200), width=3)
        for y in range(1, 11):
            ty = tb0 + (grow_end - tb0) * (y - 1) / 10
            p = ease((t - ty) / 0.35)
            if p <= 0:
                continue
            tot = fv(y) * p
            contr = 1800 * y * p
            x = bx0 + (y - 1) * (bw + gap)
            hc = (base - top) * contr / maxv
            ht = (base - top) * tot / maxv
            hl = 1 + (0.5 + 0.5 * math.sin(t * 10)) * 0.0
            gcol = (110, 116, 128) if t < t18 else lerp_c((110, 116, 128), (190, 196, 210), 0.5 + 0.5 * math.sin(t * 9))
            d.rectangle([x, base - hc, x + bw, base], fill=gcol + (255,))
            d.rectangle([x, base - ht, x + bw, base - hc], fill=NEON + (255,))
            yl = text_sprite(str(y), FMONO, 26, (160, 220, 190))
            paste(im, yl, x + bw / 2, base + 26)
        # total
        if t >= t31 - 0.1:
            p = pop(t, t31 - 0.1, 0.6)
            sp = text_sprite("$31,000", FB, 120, NEON, stroke=6, glow=16)
            paste(im, sp, 540, 455, p)
        else:
            cur = max(0.0, min(1, (t - tb0) / (grow_end - tb0)))
            sp = text_sprite(f"${fv(cur * 10):,.0f}", FB, 120, (200, 255, 225), stroke=6)
            paste(im, sp, 540, 455)
        lab = text_sprite("AÑOS", FMONO, 26, (160, 220, 190))
        paste(im, lab, 540, base + 62)
        # leyenda
        ly = 1300
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([110, ly - 22, 154, ly + 22], 8, fill=(140, 146, 158, 255))
        l1 = text_sprite("TU DINERO $18K", FB, 40, (210, 214, 224))
        im.alpha_composite(l1, (166, int(ly - l1.height / 2)))
        d.rounded_rectangle([560, ly - 22, 604, ly + 22], 8, fill=NEON + (255,))
        l2 = text_sprite("INTERESES $13K", FB, 40, NEON)
        im.alpha_composite(l2, (616, int(ly - l2.height / 2)))
        if t >= t18:
            p = pop(t, t18, 0.5)
            sp = text_sprite("SOLO PUSISTE $18K", FB, 52, WHITE, stroke=5)
            paste(im, sp, 470, 760, p, rot=0)


# =============== ACTO 5: curva exponencial neón 3D, techos de cristal ===============
KEYV = [(0, 0), (10, 31000), (20, 114000), (25, 215000)]


def value_at(y):
    for (y0, v0), (y1, v1) in zip(KEYV, KEYV[1:]):
        if y <= y1:
            p = (y - y0) / (y1 - y0)
            if v0 == 0:
                return v1 * p ** 1.6
            return v0 * (v1 / v0) ** p
    return KEYV[-1][1]


GX0, GX1, GBASE, GTOP, VMAX = 130, 930, 1240, 420, 230000


def g2s(y, v):
    return GX0 + (GX1 - GX0) * y / 25, GBASE - (GBASE - GTOP) * v / VMAX


rng5 = random.Random(21)
SHARDS = [(rng5.uniform(-1, 1), rng5.uniform(-1.4, 0.4), rng5.uniform(8, 26), rng5.uniform(0, 360)) for _ in range(40)]
GOLDP = [(rng5.uniform(0, 6.283), rng5.uniform(200, 900), rng5.uniform(4, 12)) for _ in range(160)]


def act5_times():
    a0 = ACT[5]
    t114 = word_t(9, "114")
    t25 = word_t(10, "25")
    t215 = word_t(10, "215")
    t75 = word_t(10, "75")
    return a0, t114, t25, t215, t75


def year_at(t):
    a0, t114, t25, t215, t75 = act5_times()
    if t < t114:
        return 10 + 10 * ease((t - a0) / (t114 - a0))
    if t < t25:
        return 20
    return 20 + 5 * ease((t - t25) / (t215 - t25))


def act5(layer, t):
    a0, t114, t25, t215, t75 = act5_times()
    d = ImageDraw.Draw(layer, "RGBA")
    # suelo en perspectiva (3D)
    hz = 1290
    for k in range(-12, 13):
        d.line([(540 + k * 30, hz), (540 + k * 260, H)], fill=(0, 255, 136, 45), width=2)
    off = (t * 0.8) % 1
    for k in range(10):
        z = (k + off) / 10
        y = hz + (H - hz) * z ** 2
        d.line([(0, y), (W, y)], fill=(0, 255, 136, int(20 + 50 * z)), width=2)
    # ejes y referencias
    for v in (50000, 100000, 150000, 200000):
        _, y = g2s(0, v)
        d.line([(GX0, y), (GX1, y)], fill=(255, 255, 255, 22), width=1)
        sp = text_sprite(f"${v // 1000}K", FMONO, 24, (120, 170, 150))
        layer.alpha_composite(sp, (GX0 - 4, int(y - 34)))
    d.line([(GX0, GBASE), (GX1, GBASE)], fill=(160, 255, 210, 160), width=3)
    yr = year_at(t)
    # techos de cristal
    for (v, tb) in ((114000, t114), (215000, t215)):
        _, gy = g2s(0, v)
        if t < tb:
            d.rectangle([GX0 + 200, gy - 8, GX1 + 30, gy + 8], fill=(180, 230, 255, 70), outline=(220, 245, 255, 200))
            for k in range(6):
                x = GX0 + 230 + k * 110
                d.line([(x, gy - 8), (x + 30, gy + 8)], fill=(255, 255, 255, 110), width=2)
        elif t < tb + 1.2:
            q = (t - tb) / 1.2
            tx, _ = g2s(year_at(tb), v)
            for (dx, dy, s, r0) in SHARDS:
                x = tx + dx * 420 * q
                y = gy + dy * 380 * q + 500 * q * q
                pts = [(x + s * math.cos(math.radians(r0 + a + q * 400)), y + s * math.sin(math.radians(r0 + a + q * 400)))
                       for a in (0, 120, 240)]
                d.polygon(pts, fill=(200, 240, 255, int(220 * (1 - q))))
    # curva neón con extrusión 3D
    pts = []
    n = max(2, int(yr * 8))
    for k in range(n + 1):
        y = yr * k / n
        pts.append(g2s(y, value_at(y)))
    for depth in range(10, 0, -2):
        dp = [(x + depth * 2.2, y + depth * 2.8) for (x, y) in pts]
        d.line(dp, fill=(0, 120 - depth * 6, 70, 255), width=10)
    area = pts + [(pts[-1][0], GBASE), (pts[0][0], GBASE)]
    d.polygon(area, fill=(0, 255, 136, 40))
    glow = Image.new("RGBA", (W // 2, H // 2), (0, 0, 0, 0))
    ImageDraw.Draw(glow).line([(x / 2, y / 2) for x, y in pts], fill=NEON + (255,), width=12)
    glow = glow.filter(ImageFilter.GaussianBlur(10)).resize((W, H), Image.BILINEAR)
    layer.alpha_composite(glow)
    layer.alpha_composite(glow)
    d = ImageDraw.Draw(layer, "RGBA")
    d.line(pts, fill=(200, 255, 230, 255), width=8)
    tx, ty = pts[-1]
    r = 16 + 4 * math.sin(t * 12)
    d.ellipse([tx - r, ty - r, tx + r, ty + r], fill=(255, 255, 255, 255))
    yl = text_sprite(f"AÑO {int(round(yr))}", FB, 40, WHITE, stroke=4)
    paste(layer, yl, min(tx, 880), ty + 56)
    return tx, ty


TIP = [(540, 600)]
_tm = np.clip((np.arange(H) - 430) / 60, 0, 1)
TOPMASK = Image.fromarray((np.repeat(_tm[:, None], W, 1) * 255).astype(np.uint8), "L")


def ImageChopsMul(a, b):
    from PIL import ImageChops
    return ImageChops.multiply(a, b)


def act5_overlay(im, t):
    """elementos fuera de la cámara: contador, explosión dorada y dona 75 %"""
    a0, t114, t25, t215, t75 = act5_times()
    yr = year_at(t)
    v = value_at(yr)
    big = t >= t215
    if not big:
        sc = 1 + 0.3 * (1 - elastic((t - t114) / 0.6)) if t >= t114 else 1
        sp = text_sprite(f"${v:,.0f}", FB, 140, NEON, stroke=7, glow=14)
        paste(im, sp, 540, 330, sc)
    else:
        p = pop(t, t215, 0.7)
        sp = text_sprite("$215,000+", FB, 150, GOLD, stroke=8, glow=22)
        paste(im, sp, 540, 330, p * (1 + 0.03 * math.sin(t * 8)))
    # explosión de partículas doradas
    if t215 <= t < t215 + 2.4:
        q = (t - t215) / 2.4
        d = ImageDraw.Draw(im, "RGBA")
        cx, cy = TIP[0]
        for (a, sp_, s) in GOLDP:
            dist = sp_ * ease(q)
            x = cx + dist * math.cos(a)
            y = cy + dist * math.sin(a) + 400 * q * q
            rr = s * (1 - q * 0.7)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=lerp_c(GOLD, (255, 255, 200), (a % 1)) + (int(255 * (1 - q)),))
    # dona 75 % intereses
    if t >= t75:
        p = pop(t, t75, 0.6)
        d = ImageDraw.Draw(im, "RGBA")
        cx, cy, R = 540, 820, 250 * p
        d.rounded_rectangle([110, 500, 970, 1300], 40, fill=(2, 10, 8, int(225 * min(1, p))))
        if R > 10:
            ang = 270 * clamp((t - t75) / 0.9)
            d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(110, 116, 128, 255))
            d.pieslice([cx - R, cy - R, cx + R, cy + R], -90, -90 + ang, fill=NEON + (255,))
            d.ellipse([cx - R * 0.58, cy - R * 0.58, cx + R * 0.58, cy + R * 0.58], fill=(2, 10, 8, 255))
            sp = text_sprite("75 %", FB, 110, NEON, glow=10)
            paste(im, sp, cx, cy - 10, p)
        l1 = text_sprite("DINERO GRATIS (INTERESES)", FB, 46, NEON)
        paste(im, l1, 540, 1155, p)
        l2 = text_sprite("TU APORTE: SOLO $45K", FB, 40, (200, 204, 214))
        paste(im, l2, 540, 1225, p)


# =============== ACTO 6: pantalla limpia, frase gigante latiendo ===============
def act6(im, t):
    a0 = ACT[6]
    t_sobran = word_t(11, "sobran")
    t_porque = S(12)
    t_com = t_porque + 1.6
    beat = (t * 1.25) % 1  # ~75 bpm
    pulse = 1 + 0.07 * math.exp(-beat * 9) + 0.04 * math.exp(-max(0, beat - 0.22) * 12) * (beat > 0.22)
    big = t >= t_porque
    y_q = 760 if not big else 840
    sc0 = pop(t, a0 + 0.05, 0.7)
    scale = (0.78 if not big else 1.0 + 0.12 * (1 - elastic((t - t_porque) / 0.6)))
    lines = [("¿CUÁL ES", WHITE), ("TU FUGA", YELLOW), ("DE $5?", RED)]
    for k, (txt, col) in enumerate(lines):
        sp = text_sprite(txt, FB, 190, col, stroke=8, glow=18 if col != WHITE else 0)
        paste(im, sp, 540, y_q + (k - 1) * 215 * scale, sc0 * scale * pulse)
    if not big:
        # frases secundarias que aparecen y desaparecen
        if t < t_sobran:
            p = pop(t, word_t(11, "No"), 0.5)
            sp = text_sprite("NO TE FALTA SUERTE", FB, 64, (210, 210, 220))
            paste(im, sp, 540, 300, p)
            if t > word_t(11, "suerte"):
                q = ease((t - word_t(11, "suerte")) / 0.3)
                d = ImageDraw.Draw(im, "RGBA")
                x0 = 540 - sp.width / 2 + 8
                d.line([(x0, 300), (x0 + (sp.width - 16) * q, 296)], fill=RED + (255,), width=10)
        else:
            p = pop(t, t_sobran, 0.5)
            sp = text_sprite("TE SOBRAN FUGAS INVISIBLES", FB, 60, RED, stroke=4)
            paste(im, sp, 540, 300, p)
            # gotas que caen ("fugas")
            d = ImageDraw.Draw(im, "RGBA")
            for k in range(7):
                ph = ((t - t_sobran) * 0.9 + k / 7) % 1
                x = 200 + k * 113
                y = 340 + ph * 160
                d.ellipse([x - 9, y - 9, x + 9, y + 12], fill=RED + (int(255 * (1 - ph)),))
    if t >= t_com:
        p = pop(t, t_com, 0.6)
        sp = text_sprite("COMENTA ABAJO ↓", FB, 58, (10, 10, 12))
        w = sp.width + 60
        pill = Image.new("RGBA", (w, sp.height + 36), (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle([0, 0, w - 1, sp.height + 35], 40, fill=YELLOW + (255,))
        pill.alpha_composite(sp, (30, 18))
        paste(im, pill, 540, 300 + 10 * math.sin(t * 6), p)


# ---------------- subtítulos ----------------
SEG_COL = {0: YELLOW, 1: YELLOW, 2: RED, 3: RED, 4: YELLOW, 5: RED, 6: RED, 7: NEON, 8: NEON, 9: NEON,
           10: NEON, 11: YELLOW, 12: RED}
WORD_COL = {"trampa": RED, "silenciosa": RED, "quemar": RED, "inflación": RED, "error": RED,
            "gratis": NEON, "intereses": NEON, "suerte": YELLOW, "fugas": RED, "invisibles": RED,
            "imparable": YELLOW, "miserables": RED}


def build_chunks():
    chunks, cur = [], []
    f = font(FB, 92)
    for w in WORDS:
        trial = " ".join([x["w"].upper() for x in cur] + [w["w"].upper()])
        if cur and (w["seg"] != cur[-1]["seg"] or f.getlength(trial) > 820 or len(cur) >= 3
                    or w["t"] - cur[-1]["e"] > 0.3):
            chunks.append(cur)
            cur = []
        cur.append(w)
    chunks.append(cur)
    out = []
    for i, c in enumerate(chunks):
        st, en = c[0]["t"] - 0.04, c[-1]["e"] + 0.3
        if i + 1 < len(chunks):
            en = min(en, chunks[i + 1][0]["t"] - 0.04)
        out.append((st, en, c))
    return out


CHUNKS = build_chunks()
SUB_Y = 1500


def clean(w):
    return w.lower().strip("¿?¡!.,:;")


def draw_subs(im, t):
    ch = next((c for c in CHUNKS if c[0] <= t < c[1]), None)
    if ch is None:
        return
    st, en, words = ch
    gap, size = 30, 92
    sprites, scales = [], []
    for w in words:
        active = w["t"] - 0.03 <= t < max(w["e"], w["t"] + 0.12) + 0.04
        col = WORD_COL.get(clean(w["w"]), SEG_COL[w["seg"]]) if active else WHITE
        sprites.append(text_sprite(w["w"].upper(), FB, size, col, stroke=12, stroke_color=(0, 0, 0)))
        scales.append(1.08 + 0.12 * max(0, 1 - (t - w["t"]) / 0.45) if active else 1.0)
    pad = 12 + 6
    widths = [(sp.width - 2 * pad) * sc for sp, sc in zip(sprites, scales)]
    total = sum(widths) + gap * (len(words) - 1)
    shrink = min(1.0, 920 / total)
    x = W / 2 - total * shrink / 2
    p_in = min(1, (t - st) / 0.1)
    for sp, sc, wd in zip(sprites, scales, widths):
        paste(im, sp, x + wd * shrink / 2, SUB_Y + 20 * (1 - p_in), sc * shrink * (0.85 + 0.15 * p_in))
        x += (wd + gap) * shrink


# ---------------- cámara y eventos ----------------
def kicks():
    k = [ACT[a] for a in range(2, 7)]
    k += [s[0] for s in A1_SPOT[1:]]
    k += [word_t(2, "multipl"), word_t(2, "150"), word_t(3, "año"), word_t(3, "quemar"), word_t(3, "nunca")]
    k += [S(5), word_t(6, "inflación"), word_t(6, "4"), word_t(6, "duermes")]
    k += [word_t(7, "10"), word_t(8, "10"), word_t(8, "31"), word_t(8, "18")]
    a0, t114, t25, t215, t75 = act5_times()
    k += [t114, t25, t215, t75, word_t(9, "bola")]
    k += [word_t(11, "suerte"), word_t(11, "sobran"), S(12), S(12) + 1.6]
    return sorted(k)


KICKS = kicks()
SHAKES = [(ACT[a], 16) for a in range(2, 7)] + [(S(5), 26), (word_t(3, "quemar"), 12),
                                                 (act5_times()[1], 18), (act5_times()[3], 34),
                                                 (word_t(1, "trampa"), 18)]


def frame(n):
    t = n / FPS
    a = act_of(t)
    im = background(t, a)
    at = t - ACT[a]

    if a == 5:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        tx, ty = act5(layer, t)
        # zoom dramático: arranca cerca de la punta y se abre hacia el final
        a0, t114, t25, t215, t75 = act5_times()
        z0 = 1.9 - 0.7 * ease((t - a0) / (t114 - a0 + 0.5))
        z = z0 if t < t25 else z0 - (z0 - 1.0) * ease((t - t25) / (t215 - t25 + 0.3))
        z = max(1.0, z) * (1 + 0.25 * (1 - ease(at / 0.6)))
        fx = min(max(tx, 300), 780)
        box = (fx - fx / z, GBASE - GBASE / z, fx + (W - fx) / z, GBASE + (H - GBASE) / z)
        TIP[0] = (fx + (tx - fx) * z, GBASE - (GBASE - ty) * z)
        layer = layer.transform((W, H), Image.EXTENT, box, Image.BILINEAR)
        layer.putalpha(ImageChopsMul(layer.getchannel("A"), TOPMASK))
        im.alpha_composite(layer)
        act5_overlay(im, t)
    else:
        {1: act1, 2: act2, 3: act3, 4: act4, 6: act6}[a](im, t)
    act_tag(im, t, a)
    im.alpha_composite(VIG)

    # flash de corte en el cambio de acto
    if 0 <= at < 0.18 and a > 1:
        fc = {2: (255, 40, 30), 3: (255, 255, 255), 4: NEON, 5: (255, 255, 255), 6: (255, 255, 255)}[a]
        im.alpha_composite(Image.new("RGBA", (W, H), fc + (int(200 * (1 - at / 0.18)),)))
    # flashes de impacto
    for tt, col in ((S(5), RED), (act5_times()[3], GOLD), (act5_times()[1], (220, 240, 255))):
        if 0 <= t - tt < 0.22:
            im.alpha_composite(Image.new("RGBA", (W, H), col + (int(150 * (1 - (t - tt) / 0.22)),)))

    # cámara: punch-in en cada cambio + sacudidas
    kick = max([(1 - (t - k) / 0.45) for k in KICKS if 0 <= t - k < 0.45], default=0)
    zoom = 1 + 0.045 * kick ** 2 + 0.012 * math.sin(t * 0.9)
    if 0 <= at < 0.35 and a > 1:
        zoom += 0.12 * (1 - elastic(at / 0.35))
    sh = 0
    for (ts, amp) in SHAKES:
        if 0 <= t - ts < 0.45:
            sh = max(sh, amp * (1 - (t - ts) / 0.45))
    sx, sy = sh * math.sin(t * 97), sh * math.cos(t * 83)
    if zoom > 1.001 or sh > 0:
        cw, chh = W / zoom, H / zoom
        box = ((W - cw) / 2 - sx, (H - chh) / 2 - sy, (W + cw) / 2 - sx, (H + chh) / 2 - sy)
        im = im.transform((W, H), Image.EXTENT, box, Image.BILINEAR, fillcolor=(0, 0, 0, 255))

    # glitch RGB en los cortes de acto
    out = im.convert("RGB")
    if 0 <= at < 0.12 and a > 1:
        arr = np.array(out)
        s = int(24 * (1 - at / 0.12))
        arr[..., 0] = np.roll(arr[..., 0], s, axis=1)
        arr[..., 2] = np.roll(arr[..., 2], -s, axis=1)
        out = Image.fromarray(arr)
    out = out.convert("RGBA")
    draw_subs(out, t)
    if t > DUR - 0.35:
        out.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * clamp((t - (DUR - 0.35)) / 0.35)))))
    return out.convert("RGB").tobytes()


if __name__ == "__main__":
    import multiprocessing as mp
    nframes = int(round(DUR * FPS))
    if len(sys.argv) > 1 and sys.argv[1] == "still":
        for tt in map(float, sys.argv[2:]):
            Image.frombytes("RGB", (W, H), frame(int(round(tt * FPS)))).save(f"still_{tt:05.1f}.png")
        sys.exit()
    with mp.Pool(4) as pool:
        for i, b in enumerate(pool.imap(frame, range(nframes), chunksize=6)):
            sys.stdout.buffer.write(b)
            if i % 150 == 0:
                print(f"frame {i}/{nframes}", file=sys.stderr)
