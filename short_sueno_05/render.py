# Renderizador de motion graphics (PIL + numpy) -> frames RGB por stdout para FFmpeg
# Video vertical 1080x1920 @30fps. Uso: python3 render.py | ffmpeg ...
import json, math, sys, random
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

W, H, FPS = 1080, 1920, 30
TL = json.load(open("timeline.json"))
DUR = TL["duration"]
WORDS = TL["words"]
SEGS = TL["segments"]
FB = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
FXB = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
FMONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-ExtraBold.ttf"

BG = (6, 8, 14)
CYAN = (90, 200, 250)
GREEN = (48, 209, 88)
YELLOW = (255, 214, 10)
RED = (255, 59, 48)
WHITE = (245, 247, 250)
GOLD = (255, 214, 10)
PURPLE = (191, 90, 242)


@lru_cache(None)
def font(path, size):
    return ImageFont.truetype(path, size)


def word_t(seg, w, nth=0):
    """Tiempo global de la palabra w (prefijo, sin mayúsculas) dentro del segmento seg."""
    k = 0
    for x in WORDS:
        if x["seg"] == seg and x["w"].lower().startswith(w.lower()):
            if k == nth:
                return x["t"]
            k += 1
    raise KeyError((seg, w))


S = lambda i: SEGS[i]["start"]
E = lambda i: SEGS[i]["end"]

# ---------------- Línea de tiempo narrativa ----------------
T_DAY1 = S(1) - 0.55
T_DAY3 = S(2) - 0.55
T_HOOK2 = S(3) - 0.15
T_DAY5 = word_t(3, "5")
T_DAY7 = S(5) - 0.55
T_WKND = S(6) - 0.55
T_FINAL = S(8) - 0.45
T_OUTRO = E(9) + 0.25

DAYS = [  # (inicio, etiqueta, día del calendario, alerta)
    (0.0, "7 DÍAS", 0, False),
    (T_DAY1, "DÍA 1", 1, False),
    (T_DAY3, "DÍA 3", 3, False),
    (T_DAY5, "DÍA 5", 5, True),
    (T_DAY7, "DÍA 7", 7, True),
    (T_WKND, "FIN DE SEMANA", 7, True),
    (T_FINAL, "¿Y TÚ?", 7, False),
]

BATT = [  # keyframes de batería (t, %)
    (0, 100), (T_DAY1 + 0.3, 100), (E(1), 85), (T_DAY3 + 0.3, 85), (E(2), 50),
    (T_DAY5, 50), (E(4), 25), (T_DAY7 + 0.3, 25), (word_t(5, "alcohol"), 12),
    (word_t(7, "dormir"), 12), (word_t(7, "semana"), 34), (word_t(7, "no"), 34),
    (word_t(7, "recupera") + 0.4, 12), (DUR, 12),
]
AMYG = [(0, 8), (word_t(1, "60"), 8), (word_t(1, "60") + 0.8, 60), (T_DAY7, 60), (T_DAY7 + 2, 78), (DUR, 78)]
CORT = [(0, 14), (word_t(2, "cortisol"), 14), (word_t(2, "cortisol") + 1.2, 82), (T_DAY7, 82), (T_DAY7 + 2, 94), (DUR, 94)]
TOX = [(0, 6), (T_DAY3, 6), (E(2), 22), (word_t(4, "toxinas"), 22), (word_t(4, "toxinas") + 1.4, 88),
       (T_DAY7, 88), (T_DAY7 + 2, 96), (DUR, 96)]

CALLOUTS = [  # (t, texto, color, subtítulo pequeño)
    (word_t(0, "6"), "< 6 H × 7 NOCHES", CYAN, "EXPERIMENTO DE PRIVACIÓN DE SUEÑO"),
    (word_t(1, "amígdala"), "AMÍGDALA", RED, "CENTRO DEL MIEDO Y LA IRA"),
    (word_t(1, "60"), "+60 %", RED, "MÁS REACTIVA"),
    (word_t(1, "irrites"), "IRRITABILIDAD ↑", YELLOW, "POR CUALQUIER TONTERÍA"),
    (word_t(2, "cortisol"), "CORTISOL ↑↑", YELLOW, "HORMONA DEL ESTRÉS"),
    (word_t(2, "disparan"), "ESTRÉS AL MÁXIMO", RED, "TU CUERPO ENTRA EN MODO ALARMA"),
    (word_t(2, "grasa"), "+ GRASA ABDOMINAL", YELLOW, "AUNQUE COMAS LO MISMO"),
    (S(3), "LO QUE CASI NADIE SABE", RED, "⚠ DÍA 5"),
    (word_t(4, "linfático"), "SISTEMA DE LIMPIEZA", CYAN, "ELIMINA TOXINAS MIENTRAS DUERMES"),
    (word_t(4, "limpiar"), "LIMPIEZA: OFF", RED, "LAS TOXINAS SE ACUMULAN"),
    (word_t(4, "proteínas"), "PROTEÍNAS TÓXICAS", PURPLE, "ENVEJECIMIENTO PREMATURO"),
    (word_t(4, "cerebro"), "⚠ CEREBRO ENVEJECIDO", RED, "DAÑO SILENCIOSO"),
    (word_t(5, "reflejos"), "REFLEJOS ↓  MEMORIA ↓", RED, "RENDIMIENTO COGNITIVO"),
    (word_t(5, "exactamente"), "IGUAL QUE SI…", YELLOW, ""),
    (word_t(5, "alcohol"), "= ALCOHOL EN SANGRE", RED, "MISMO NIVEL DE DETERIORO"),
    (word_t(5, "engaña"), "TU CEREBRO TE ENGAÑA", YELLOW, "\"YA ME ACOSTUMBRÉ\" ES FALSO"),
    (word_t(6, "peligroso"), "⚠ LO MÁS PELIGROSO", RED, ""),
    (word_t(7, "12"), "12 H ≠ RECUPERAR", YELLOW, "DORMIR DE MÁS NO COMPENSA"),
    (word_t(7, "recupera"), "DAÑO ACUMULADO", RED, "LA DEUDA DE SUEÑO SIGUE AHÍ"),
    (S(8), "¿CUÁNTAS HORAS?", GOLD, "DORMISTE ANOCHE"),
    (word_t(9, "Porque"), "PORQUE…", RED, ""),
    (T_OUTRO, "COMENTA TUS HORAS ↓", GOLD, "Y SIGUE PARA LA PARTE 2"),
    (T_OUTRO + 2.2, "¿6 H O MENOS?", GOLD, "RESPONDE EN COMENTARIOS ↓"),
]

# Eventos de "golpe" de cámara (zoom elástico global)
KICKS = sorted([d[0] for d in DAYS[1:]] + [c[0] for c in CALLOUTS] + [T_HOOK2])
ALERTS = [T_DAY5, T_DAY7, T_HOOK2]


def interp(keys, t):
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            if t1 == t0:
                return v1
            p = (t - t0) / (t1 - t0)
            p = p * p * (3 - 2 * p)
            return v0 + (v1 - v0) * p
    return keys[-1][1]


def elastic(p):
    if p <= 0:
        return 0.0
    if p >= 1:
        return 1.0
    return 2 ** (-10 * p) * math.sin((p * 10 - 0.75) * (2 * math.pi / 3)) + 1


def last_before(lst, t, key=lambda x: x):
    r = None
    for x in lst:
        if key(x) <= t:
            r = x
    return r


def batt_color(v):
    if v > 60:
        return GREEN
    if v > 25:
        return YELLOW
    return RED


def lerp_c(a, b, p):
    return tuple(int(a[i] + (b[i] - a[i]) * p) for i in range(3))


# ---------------- Sprites cacheados ----------------
@lru_cache(None)
def text_sprite(txt, path, size, color, stroke=0, stroke_color=(0, 0, 0), glow=0):
    f = font(path, size)
    bb = f.getbbox(txt, stroke_width=stroke)
    pad = stroke + glow * 3 + 6
    w, h = bb[2] - bb[0] + pad * 2, bb[3] - bb[1] + pad * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pos = (pad - bb[0], pad - bb[1])
    if glow:
        g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(g).text(pos, txt, font=f, fill=color + (255,))
        g = g.filter(ImageFilter.GaussianBlur(glow))
        im = Image.alpha_composite(im, g)
        im = Image.alpha_composite(im, g)
        d = ImageDraw.Draw(im)
    d.text(pos, txt, font=f, fill=color + (255,), stroke_width=stroke, stroke_fill=stroke_color + (255,))
    return im


def fit_sprite(txt, path, size, color, maxw, **kw):
    s = size
    while True:
        sp = text_sprite(txt, path, s, color, **kw)
        if sp.width <= maxw or s < 30:
            return sp
        s -= 6


def paste_scaled(dst, sp, cx, cy, scale=1.0, alpha=1.0):
    if scale <= 0.01 or alpha <= 0.01:
        return
    if abs(scale - 1) > 0.005:
        sp = sp.resize((max(1, int(sp.width * scale)), max(1, int(sp.height * scale))), Image.BILINEAR)
    if alpha < 0.999:
        a = sp.getchannel("A").point(lambda v: int(v * alpha))
        sp = sp.copy()
        sp.putalpha(a)
    dst.alpha_composite(sp, (int(cx - sp.width / 2), int(cy - sp.height / 2)))


# ---------------- Fondo ----------------
def make_vignette(color, strength):
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.55)) ** 2)
    a = np.clip((r - 0.55) / 0.6, 0, 1) ** 1.6 * strength
    im = np.zeros((H, W, 4), np.uint8)
    im[..., :3] = color
    im[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(im, "RGBA")


VIG_DARK = make_vignette((0, 0, 0), 0.85)
VIG_RED = make_vignette((255, 20, 20), 0.9)

# Halo central del laboratorio
def make_halo():
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - 400) / 520) ** 2 + ((yy - 800) / 520) ** 2)
    a = np.clip(1 - r, 0, 1) ** 2 * 0.22
    im = np.zeros((H, W, 4), np.uint8)
    im[..., :3] = (40, 120, 200)
    im[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(im, "RGBA")


HALO = make_halo()

rng = random.Random(7)
PARTS = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(-8, 8), rng.uniform(-30, -8),
          rng.uniform(1.5, 4.5), rng.uniform(0, 6.28), rng.uniform(0.6, 2.0)) for _ in range(90)]


def draw_background(t, alert):
    im = Image.new("RGBA", (W, H), BG + (255,))
    im.alpha_composite(HALO)
    d = ImageDraw.Draw(im, "RGBA")
    gs = 64
    off = (t * 14) % gs
    gc = (28, 40, 60, 70) if alert < 0.5 else (70, 24, 30, 80)
    for x in range(-gs, W + gs, gs):
        d.line([(x + off * 0.3, 0), (x + off * 0.3, H)], fill=gc, width=1)
    for y in range(-gs, H + gs, gs):
        d.line([(0, y + off), (W, y + off)], fill=gc, width=1)
    # cruces de la cuadrícula
    for x in range(0, W, gs * 4):
        for y in range(0, H, gs * 4):
            yy = y + off
            d.line([(x - 6, yy), (x + 6, yy)], fill=(80, 120, 160, 90))
            d.line([(x, yy - 6), (x, yy + 6)], fill=(80, 120, 160, 90))
    # partículas
    pc = lerp_c(CYAN, RED, alert)
    for (x0, y0, vx, vy, r, ph, sp) in PARTS:
        x = (x0 + vx * t) % W
        y = (y0 + vy * t) % H
        a = int(60 + 110 * (0.5 + 0.5 * math.sin(ph + t * sp)))
        d.ellipse([x - r, y - r, x + r, y + r], fill=pc + (a,))
    return im


# ---------------- Cerebro vectorial ----------------
BR_C = (385, 800)  # centro del escáner
BR_R = 205


def brain_outline(cx, cy, s):
    pts = []
    for i in range(200):
        a = i / 200 * 2 * math.pi
        rx = 1.0 + 0.06 * math.sin(3 * a + 0.4) + 0.04 * math.sin(7 * a)
        ry = 0.74 + 0.05 * math.cos(5 * a)
        x = cx + s * rx * math.cos(a)
        y = cy - s * ry * math.sin(a) * (1.0 if math.sin(a) > 0 else 0.78)
        pts.append((x, y))
    return pts


def make_brain(color):
    S2 = 2  # supersampling
    size = 520 * S2
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy, s = size / 2, size / 2 - 20 * S2, 175 * S2
    outline = brain_outline(cx, cy, s)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).polygon(outline, fill=255)
    # relleno translúcido
    fill = Image.new("RGBA", (size, size), color + (38,))
    im.paste(fill, (0, 0), mask)
    # circunvoluciones
    g = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    r2 = random.Random(3)
    for k in range(16):
        y0 = cy - s * 0.65 + k * s * 0.085
        amp = r2.uniform(10, 22) * S2
        fr = r2.uniform(0.018, 0.03) / S2
        ph = r2.uniform(0, 6)
        pts = [(x, y0 + amp * math.sin(x * fr + ph) + 8 * S2 * math.sin(x * fr * 2.7))
               for x in range(int(cx - s * 1.1), int(cx + s * 1.1), 6)]
        gd.line(pts, fill=color + (150,), width=3 * S2)
    # surcos principales (cisura de Silvio / Rolando)
    gd.line([(cx - s * 0.55, cy + s * 0.15), (cx - s * 0.1, cy - s * 0.05), (cx + s * 0.45, cy - s * 0.12)],
            fill=color + (230,), width=5 * S2, joint="curve")
    gd.line([(cx + s * 0.05, cy - s * 0.72), (cx - s * 0.05, cy - s * 0.3), (cx + s * 0.12, cy + 0.05 * s)],
            fill=color + (230,), width=5 * S2, joint="curve")
    gm = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gm.paste(g, (0, 0), mask)
    im = Image.alpha_composite(im, gm)
    d = ImageDraw.Draw(im)
    # cerebelo y tronco
    d.ellipse([cx + s * 0.35, cy + s * 0.42, cx + s * 0.85, cy + s * 0.8], outline=color + (255,), width=5 * S2,
              fill=color + (40,))
    for k in range(4):
        yy = cy + s * (0.5 + k * 0.07)
        d.arc([cx + s * 0.4, yy - s * 0.05, cx + s * 0.8, yy + s * 0.12], 200, 340, fill=color + (170,), width=3 * S2)
    d.polygon([(cx + s * 0.12, cy + s * 0.45), (cx + s * 0.32, cy + s * 0.45),
               (cx + s * 0.3, cy + s * 1.0), (cx + s * 0.18, cy + s * 1.0)], fill=color + (50,),
              outline=color + (255,), width=4 * S2)
    d.line(outline + [outline[0]], fill=color + (255,), width=7 * S2)
    im = im.resize((520, 520), Image.LANCZOS)
    glow = im.filter(ImageFilter.GaussianBlur(14))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out = Image.alpha_composite(out, glow)
    out = Image.alpha_composite(out, glow)
    out = Image.alpha_composite(out, im)
    return out, mask.resize((520, 520))


BRAIN_CY, BRAIN_MASK = make_brain(CYAN)
BRAIN_RD, _ = make_brain((255, 80, 70))
BRAIN_MASK_NP = np.array(BRAIN_MASK) > 128
_yy, _xx = np.nonzero(BRAIN_MASK_NP)
r3 = random.Random(11)
TOX_PTS = [(int(_xx[i]), int(_yy[i]), r3.uniform(3, 7), r3.uniform(0, 6.28))
           for i in [r3.randrange(len(_xx)) for _ in range(140)]]


def make_amyg():
    n = 160
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.sqrt((xx - n / 2) ** 2 + (yy - n / 2) ** 2) / (n / 2)
    a = np.clip(1 - r, 0, 1) ** 1.8
    core = (r < 0.22) * 1.0
    im = np.zeros((n, n, 4), np.uint8)
    im[..., 0] = 255
    im[..., 1] = (60 + 160 * core).astype(np.uint8)
    im[..., 2] = (50 + 120 * core).astype(np.uint8)
    im[..., 3] = (np.clip(a * 0.9 + core, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(im, "RGBA")


AMYG_SPR = make_amyg()


def draw_scanner(im, t, stress, tox, amyg, alert):
    d = ImageDraw.Draw(im, "RGBA")
    cx, cy = BR_C
    col = lerp_c(CYAN, RED, alert)
    # anillo exterior con marcas que giran
    R = BR_R
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=col + (120,), width=3)
    d.ellipse([cx - R + 14, cy - R + 14, cx + R - 14, cy + R - 14], outline=col + (50,), width=1)
    rot = t * 25
    for k in range(72):
        a = math.radians(k * 5 + rot)
        l = 14 if k % 6 == 0 else 6
        x0, y0 = cx + (R - 2) * math.cos(a), cy + (R - 2) * math.sin(a)
        x1, y1 = cx + (R - 2 - l) * math.cos(a), cy + (R - 2 - l) * math.sin(a)
        d.line([(x0, y0), (x1, y1)], fill=col + (170,), width=2)
    # arcos de carga girando en sentido contrario
    d.arc([cx - R - 14, cy - R - 14, cx + R + 14, cy + R + 14], -t * 60, -t * 60 + 70, fill=col + (230,), width=5)
    d.arc([cx - R - 14, cy - R - 14, cx + R + 14, cy + R + 14], -t * 60 + 180, -t * 60 + 230, fill=col + (230,),
          width=5)
    # cerebro (mezcla cian -> rojo según estrés) con pulso
    br = Image.blend(BRAIN_CY, BRAIN_RD, min(1, stress)) if stress > 0.01 else BRAIN_CY
    puls = 1 + 0.015 * math.sin(t * 2 * math.pi * (1.1 + stress))
    sz = int(380 * puls)
    brs = br.resize((sz, sz), Image.BILINEAR)
    bx, by = cx - sz // 2, cy - sz // 2 + 10
    im.alpha_composite(brs, (bx, by))
    k = sz / 520
    # toxinas acumuladas
    n = int(len(TOX_PTS) * tox)
    for (px, py, r, ph) in TOX_PTS[:n]:
        x = bx + px * k + 3 * math.sin(t * 1.5 + ph)
        y = by + py * k + 3 * math.cos(t * 1.3 + ph)
        a = int(150 + 80 * math.sin(t * 3 + ph))
        d.ellipse([x - r, y - r, x + r, y + r], fill=PURPLE + (a,))
    # amígdala hiperactiva (punto rojo pulsante)
    if amyg > 0.1:
        ax, ay = cx - 20, cy + 40
        sc = (0.45 + 0.45 * amyg) * (1 + 0.12 * math.sin(t * 9))
        paste_scaled(im, AMYG_SPR, ax, ay, sc, min(1, amyg * 1.6))
    # línea de escaneo
    sy = cy + (R - 30) * math.sin(t * 1.6)
    half = math.sqrt(max(0, R * R - (sy - cy) ** 2)) - 10
    for j, a in ((0, 230), (3, 90), (7, 40)):
        d.line([(cx - half, sy + j), (cx + half, sy + j)], fill=col + (a,), width=2)
        d.line([(cx - half, sy - j), (cx + half, sy - j)], fill=col + (a // 2,), width=2)
    # retícula
    d.line([(cx - R - 30, cy), (cx - R + 20, cy)], fill=col + (180,), width=2)
    d.line([(cx + R - 20, cy), (cx + R + 30, cy)], fill=col + (180,), width=2)


# ---------------- Batería ----------------
BAT = (735, 615, 885, 935)


def draw_battery(im, t, v, pop):
    d = ImageDraw.Draw(im, "RGBA")
    x0, y0, x1, y1 = BAT
    c = batt_color(v)
    blink = 1.0
    if v <= 15:
        blink = 0.35 + 0.65 * (math.sin(t * 2 * math.pi * 2.2) > 0)
    # glow
    g = Image.new("RGBA", (x1 - x0 + 120, y1 - y0 + 120), (0, 0, 0, 0))
    ImageDraw.Draw(g).rounded_rectangle([60, 60, 60 + x1 - x0, 60 + y1 - y0], 22, fill=c + (int(90 * blink),))
    g = g.filter(ImageFilter.GaussianBlur(22))
    im.alpha_composite(g, (x0 - 60, y0 - 60))
    d.rounded_rectangle([x0 + 45, y0 - 22, x1 - 45, y0 + 4], 6, fill=(200, 210, 225, 255))
    d.rounded_rectangle([x0, y0, x1, y1], 22, outline=(220, 228, 240, 255), width=7, fill=(10, 14, 22, 255))
    ih = (y1 - y0 - 28)
    fh = ih * v / 100
    if fh > 2:
        d.rounded_rectangle([x0 + 14, y1 - 14 - fh, x1 - 14, y1 - 14], 10, fill=c + (int(255 * blink),))
        # brillo
        d.rectangle([x0 + 24, y1 - 14 - fh + 6, x0 + 38, y1 - 22], fill=(255, 255, 255, int(60 * blink)))
    for k in range(1, 5):
        yy = y1 - 14 - ih * k / 5
        d.line([(x0 + 14, yy), (x1 - 14, yy)], fill=(6, 8, 14, 255), width=4)
    # rayo
    if v <= 15:
        bxm, bym = (x0 + x1) / 2, (y0 + y1) / 2 - 40
        d.polygon([(bxm + 10, bym - 50), (bxm - 26, bym + 8), (bxm - 2, bym + 8), (bxm - 12, bym + 55),
                   (bxm + 26, bym - 6), (bxm + 2, bym - 6)], fill=(255, 255, 255, int(220 * blink)))
    sp = text_sprite(f"{int(round(v))} %", FB, 64, c, stroke=4, stroke_color=(0, 0, 0))
    paste_scaled(im, sp, (x0 + x1) / 2, y1 + 50, 1 + 0.45 * pop)


# ---------------- Barras ----------------
def draw_bars(im, t, vals, pops):
    d = ImageDraw.Draw(im, "RGBA")
    labels = [("AMÍGDALA", RED), ("CORTISOL", YELLOW), ("TOXINAS", PURPLE)]
    x0, x1 = 120, 940
    for i, ((lab, c), v, pop) in enumerate(zip(labels, vals, pops)):
        y = 1065 + i * 62
        sp = text_sprite(lab, FMONO, 30, (200, 210, 225))
        im.alpha_composite(sp, (x0 - 6, int(y - sp.height / 2)))
        bx0 = x0 + 210
        bx1 = x1 - 120
        d.rounded_rectangle([bx0, y - 15, bx1, y + 15], 15, fill=(24, 30, 44, 255), outline=(60, 72, 96, 255),
                            width=2)
        fw = (bx1 - bx0 - 6) * v / 100
        if fw > 8:
            d.rounded_rectangle([bx0 + 3, y - 12, bx0 + 3 + fw, y + 12], 12, fill=c + (255,))
            # rayas animadas
            for sx in range(int(bx0 - 40 + (t * 80) % 40), int(bx0 + fw), 40):
                if sx + 14 < bx0 + fw - 4 and sx > bx0:
                    d.polygon([(sx, y + 12), (sx + 14, y - 12), (sx + 26, y - 12), (sx + 12, y + 12)],
                              fill=(255, 255, 255, 45))
        vs = text_sprite(f"{int(round(v))}%", FB, 38, c, stroke=3)
        paste_scaled(im, vs, x1 - 50, y, 1 + 0.5 * pop)


# ---------------- Iconos ----------------
def draw_clock(im, cx, cy, r, t, scale, col):
    d = ImageDraw.Draw(im, "RGBA")
    r = r * scale
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col + (255,), width=5, fill=(10, 14, 22, 220))
    for k in range(12):
        a = k * math.pi / 6
        d.line([(cx + r * 0.78 * math.cos(a), cy + r * 0.78 * math.sin(a)),
                (cx + r * 0.9 * math.cos(a), cy + r * 0.9 * math.sin(a))], fill=col + (200,), width=3)
    a1 = t * 2 * math.pi * 0.9 - math.pi / 2
    a2 = t * 2 * math.pi * 0.075 - math.pi / 2
    d.line([(cx, cy), (cx + r * 0.7 * math.cos(a1), cy + r * 0.7 * math.sin(a1))], fill=col + (255,), width=4)
    d.line([(cx, cy), (cx + r * 0.45 * math.cos(a2), cy + r * 0.45 * math.sin(a2))], fill=col + (255,), width=6)
    d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=col + (255,))


def draw_moon(im, cx, cy, r, t, scale, col):
    d = ImageDraw.Draw(im, "RGBA")
    r = r * scale
    m = Image.new("L", (int(2 * r + 4), int(2 * r + 4)), 0)
    md = ImageDraw.Draw(m)
    md.ellipse([2, 2, 2 + 2 * r, 2 + 2 * r], fill=255)
    md.ellipse([2 + r * 0.55, 2 - r * 0.25, 2 + r * 2.4, 2 + r * 1.6], fill=0)
    layer = Image.new("RGBA", m.size, col + (255,))
    im.paste(layer, (int(cx - r - 2), int(cy - r - 2)), m)
    # zzz
    for k in range(3):
        ph = (t * 0.7 + k / 3) % 1
        sp = text_sprite("z", FB, 26 + 6 * k, col)
        paste_scaled(im, sp, cx + r * 0.9 + ph * 30 + k * 8, cy - r * 0.6 - ph * 60, 1, 1 - ph)


# ---------------- Subtítulos ----------------
def build_chunks():
    chunks = []
    cur = []
    f = font(FB, 82)
    for i, w in enumerate(WORDS):
        txt = w["w"].upper()
        trial = " ".join([x["w"].upper() for x in cur] + [txt])
        if cur and (w["seg"] != cur[-1]["seg"] or f.getlength(trial) > 840 or len(cur) >= 4
                    or w["t"] - cur[-1]["e"] > 0.35):
            chunks.append(cur)
            cur = []
        cur.append(w)
    chunks.append(cur)
    out = []
    for i, c in enumerate(chunks):
        st = c[0]["t"] - 0.05
        en = c[-1]["e"] + 0.35
        if i + 1 < len(chunks):
            en = min(en, chunks[i + 1][0]["t"] - 0.05)
        out.append((st, en, c))
    return out


CHUNKS = build_chunks()
SUB_Y = 1495


def draw_subs(im, t):
    ch = None
    for c in CHUNKS:
        if c[0] <= t < c[1]:
            ch = c
    if ch is None:
        return
    st, en, words = ch
    f = font(FB, 82)
    gap = 30
    toks = [w["w"].upper() for w in words]
    scales, cols = [], []
    for w in words:
        active = w["t"] - 0.03 <= t < max(w["e"], w["t"] + 0.12) + 0.04
        sc = 1.0
        if active:
            sc = 1.06 + 0.10 * max(0, 1 - (t - w["t"]) / 0.5)
        scales.append(sc)
        cols.append(GOLD if active else WHITE)
    sprites = [text_sprite(tok, FB, 82, c, stroke=9, stroke_color=(0, 0, 0)) for tok, c in zip(toks, cols)]
    pad = 9 + 6
    widths = [(sp.width - 2 * pad) * sc for sp, sc in zip(sprites, scales)]
    total = sum(widths) + gap * (len(toks) - 1)
    shrink = min(1.0, 900 / total)
    x = W / 2 - total * shrink / 2
    p_in = min(1, (t - st) / 0.12)
    for sp, sc, wd in zip(sprites, scales, widths):
        paste_scaled(im, sp, x + wd * shrink / 2, SUB_Y - 18 * (1 - p_in), sc * shrink, p_in)
        x += (wd + gap) * shrink


# ---------------- Composición ----------------
def frame(n):
    t = n / FPS
    day = last_before(DAYS, t, key=lambda x: x[0])
    alert_t = max([a for a in ALERTS if a <= t], default=-99)
    in_alert = 1.0 if (T_HOOK2 <= t < T_FINAL) else 0.0
    alert = in_alert * (0.55 + 0.25 * math.sin(t * 2 * math.pi * 1.0)) if t >= T_DAY5 or t < T_DAY5 and t >= T_HOOK2 else 0.0
    if t >= T_FINAL:
        alert = max(0, 0.6 - (t - T_FINAL) * 0.8)
    bat = interp(BATT, t)
    amyg = interp(AMYG, t)
    cort = interp(CORT, t)
    tox = interp(TOX, t)
    stress = max(0, min(1, (100 - bat) / 85))

    im = draw_background(t, alert)

    # ---- tag superior ----
    if alert > 0.05:
        blinkon = math.sin(t * 2 * math.pi * 1.5) > -0.3
        tag = text_sprite("⚠  ALERTA ROJA  ⚠", FB, 36, (255, 255, 255))
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([540 - tag.width / 2 - 26, 150, 540 + tag.width / 2 + 26, 206], 28,
                            fill=RED + (230 if blinkon else 120,))
        im.alpha_composite(tag, (int(540 - tag.width / 2), int(178 - tag.height / 2)))
    else:
        tag = text_sprite("EXPERIMENTO · MENOS DE 6 H DE SUEÑO", FMONO, 30, CYAN)
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([540 - tag.width / 2 - 24, 152, 540 + tag.width / 2 + 24, 204], 26,
                            outline=CYAN + (200,), width=2, fill=(10, 30, 50, 200))
        im.alpha_composite(tag, (int(540 - tag.width / 2), int(178 - tag.height / 2)))

    # ---- contador gigante de día ----
    dcol = RED if day[3] else (GOLD if day[1].startswith("¿") else WHITE)
    sp = fit_sprite(day[1], FB, 190, dcol, 860, stroke=0, glow=16)
    p = (t - day[0]) / 0.7
    sc = 0.4 + 0.6 * elastic(p) if day[0] > 0 else 0.4 + 0.6 * elastic((t - 0.1) / 0.8)
    paste_scaled(im, sp, 540, 322, sc)

    # ---- calendario ----
    d = ImageDraw.Draw(im, "RGBA")
    cw, gap = 96, 18
    x0 = 540 - (7 * cw + 6 * gap) / 2
    for k in range(1, 8):
        cx0 = x0 + (k - 1) * (cw + gap)
        filled = k <= day[2]
        current = k == day[2]
        c = RED if (filled and k >= 5) else (YELLOW if filled and k >= 3 else (GREEN if filled else (40, 50, 68)))
        if day[1] == "FIN DE SEMANA" and k >= 6:
            c = GOLD
        a = 255 if filled else 255
        yy = 448
        if current:
            yy -= 6 * abs(math.sin(t * 4))
        d.rounded_rectangle([cx0, yy, cx0 + cw, yy + 64], 14, fill=c + (a if filled else 120,),
                            outline=(255, 255, 255, 200 if current else 40), width=3 if current else 1)
        num = text_sprite(str(k), FB, 36, (6, 8, 14) if filled else (130, 145, 170))
        im.alpha_composite(num, (int(cx0 + cw / 2 - num.width / 2), int(yy + 32 - num.height / 2)))

    # ---- encabezados de panel ----
    hl = text_sprite("● ESCÁNER NEURONAL", FMONO, 26, lerp_c(CYAN, RED, alert))
    im.alpha_composite(hl, (150, 540))
    hr = text_sprite("ENERGÍA", FMONO, 26, (200, 210, 225))
    im.alpha_composite(hr, (int(810 - hr.width / 2), 540))

    draw_scanner(im, t, stress, tox / 100, amyg / 100 if amyg > 10 else 0, alert)

    # pops de porcentajes al cambiar
    def pop_at(times):
        best = 0
        for tt in times:
            if 0 <= t - tt < 0.8:
                best = max(best, 1 - elastic((t - tt) / 0.8) * 0 - (t - tt) / 0.8)
        return max(0, best) * (0.6 + 0.4 * math.cos((t - (max([x for x in times if x <= t], default=0))) * 14))

    bpop = pop_at([k[0] for k in BATT[1:-1]])
    draw_battery(im, t, bat, bpop)
    draw_bars(im, t, [amyg, cort, tox],
              [pop_at([word_t(1, "60")]), pop_at([word_t(2, "cortisol")]), pop_at([word_t(4, "toxinas")])])

    # ---- iconos (reloj / luna) junto al escáner ----
    ic_kick = max([1 - (t - k) / 0.5 for k in KICKS if 0 <= t - k < 0.5], default=0)
    draw_clock(im, 135, 990, 32, t, 1 + 0.25 * ic_kick, lerp_c(CYAN, RED, alert))
    draw_moon(im, 655, 640, 24, t, 1 + 0.25 * ic_kick, lerp_c((200, 200, 255), RED, alert))

    # ---- callout central con zoom elástico ----
    co = last_before(CALLOUTS, t, key=lambda x: x[0])
    if co is not None:
        ct, txt, col, sub = co
        p = (t - ct) / 0.6
        sc = elastic(p)
        sp = fit_sprite(txt, FB, 92, col, 900, stroke=6, glow=10)
        paste_scaled(im, sp, 540, 1290, sc)
        if sub:
            ss = text_sprite(sub, FMONO, 28, (210, 220, 235), stroke=3)
            paste_scaled(im, ss, 540, 1362, 1, min(1, max(0, (t - ct - 0.15) / 0.25)))

    # ---- viñetas y flashes ----
    im.alpha_composite(VIG_DARK)
    if alert > 0.02:
        v = VIG_RED.copy()
        v.putalpha(VIG_RED.getchannel("A").point(lambda q: int(q * alert)))
        im.alpha_composite(v)
    flash = max([1 - (t - a) / 0.35 for a in ALERTS if 0 <= t - a < 0.35], default=0)
    if flash > 0:
        im.alpha_composite(Image.new("RGBA", (W, H), (255, 40, 40, int(110 * flash))))
    wflash = max([1 - (t - dd[0]) / 0.2 for dd in DAYS[1:] if 0 <= t - dd[0] < 0.2], default=0)
    if wflash > 0:
        im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(60 * wflash))))

    # ---- cámara: zoom elástico + shake ----
    kick = max([(1 - (t - k) / 0.6) for k in KICKS if 0 <= t - k < 0.6], default=0)
    zoom = 1 + 0.035 * kick * math.cos((1 - kick) * 9) ** 2 + 0.01 * math.sin(t * 0.5)
    shake = 0
    if 0 <= t - alert_t < 0.5:
        shake = 14 * (1 - (t - alert_t) / 0.5)
    sx = shake * math.sin(t * 93)
    sy = shake * math.cos(t * 71)
    if zoom > 1.001 or shake > 0:
        cw2, ch2 = W / zoom, H / zoom
        box = ((W - cw2) / 2 - sx, (H - ch2) / 2 - sy, (W + cw2) / 2 - sx, (H + ch2) / 2 - sy)
        im = im.transform((W, H), Image.EXTENT, box, Image.BILINEAR, fillcolor=BG + (255,))

    # ---- subtítulos (fuera de la cámara, siempre estables) ----
    draw_subs(im, t)

    # ---- fundido final ----
    if t > DUR - 0.5:
        a = int(255 * (t - (DUR - 0.5)) / 0.5)
        im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, max(0, min(255, a)))))
    return im.convert("RGB").tobytes()


if __name__ == "__main__":
    import multiprocessing as mp
    nframes = int(round(DUR * FPS))
    if len(sys.argv) > 1 and sys.argv[1] == "still":
        for tt in map(float, sys.argv[2:]):
            Image.frombytes("RGB", (W, H), frame(int(tt * FPS))).save(f"still_{tt:05.1f}.png")
        sys.exit()
    with mp.Pool(4) as pool:
        for i, b in enumerate(pool.imap(frame, range(nframes), chunksize=6)):
            sys.stdout.buffer.write(b)
            if i % 150 == 0:
                print(f"frame {i}/{nframes}", file=sys.stderr)
