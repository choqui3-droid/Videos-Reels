"""Motion graphics renderer: Bitcoin $100 desde 2011 -> frames RGB por pipe a FFmpeg."""
import json, math, sys, subprocess, random
import numpy as np
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

W, H, FPS = 1080, 1920, 30
B = "../build/"
words = json.load(open(B + "words.json"))
VOICE_END = float(subprocess.check_output(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", B + "voz.wav"]).decode())
END_CARD = VOICE_END + 0.05
TOTAL = round(VOICE_END + 1.7, 2)
NFRAMES = int(round(TOTAL * FPS))

BG = (7, 9, 14)
GREEN = (0, 255, 136)
RED = (255, 59, 48)
GOLD = (255, 214, 10)
WHITE = (240, 244, 250)

F_BLACK = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
F_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
F_XB = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
F_MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-ExtraBold.ttf"
_fc = {}
def font(path, size):
    k = (path, int(size))
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, int(size))
    return _fc[k]

def W_(i):  # tiempo de inicio de la palabra i
    return words[i]["s"]

def find(word, after=0.0):
    for w in words:
        if w["w"].lower().strip(".,") == word.lower() and w["s"] >= after:
            return w["s"]
    raise KeyError(word)

# ---------------- línea de tiempo narrativa (sincronizada a la voz) ----------------
t2011 = find("2011", 5)
t2013 = find("2013")
t100k = find("dólares", t2013)
t2014 = find("2014")
t80 = find("80")
tpanico = find("pánico")
taguant = find("aguantado")
t2017 = find("2017")
t2m = find("millones")
tdespl = find("desplomarse")
t2018 = find("2018")
tpero = find("pero", t2018)
tdinero = find("dinero", t2018)
thoy = find("hoy")
t9m = find("millones", thoy)
tpregunta = find("pregunta")
tnervios = find("nervios")
tvender = find("vender", tnervios)
tporque = find("porque")
tcaida = find("caída")
tviene = find("viene", tporque)
tcuenta = find("cuenta")
ttenis = find("tenis")
t100btc = find("bitcoins")
tdolar = find("dólar", t100btc)
tdificil = find("difícil")
tcayo = find("cayó")
tsino = find("sino")
L = math.log10
# (t, x, log10(valor))
KEYS = [
    (0.0, 0.00, 2.0), (t2011, 0.06, 2.0), (t2013, 0.10, 2.0), (t100k, 0.24, 5.0),
    (t2014, 0.29, 5.0), (t80 + 0.2, 0.36, L(20000)), (t2017, 0.48, L(20000)),
    (t2m, 0.64, L(1.95e6)), (tdespl, 0.67, L(1.95e6)), (t2018 + 0.6, 0.76, L(3.2e5)),
    (thoy, 0.80, L(3.2e5)), (t9m, 0.97, L(9e6)), (t9m + 1.4, 1.0, L(9e6)),
]
RISES = [(t2013, t100k), (t2017, t2m), (thoy, t9m)]
CRASHES = [(t2014, t80 + 0.2), (tdespl, t2018 + 0.6)]
RED_ZONES = [(t2014, taguant - 0.3), (tdespl, tpero)]
YEARS = [(0, "2011"), (t2013, "2013"), (t2014, "2014"), (t2017, "2017"), (tdespl, "2018"), (thoy, "HOY")]
YEAR_X = {"2011": 0.06, "2013": 0.24, "2014": 0.36, "2017": 0.64, "2018": 0.76, "HOY": 0.97}

def ease_io(u):
    return 4 * u ** 3 if u < .5 else 1 - (-2 * u + 2) ** 3 / 2

def state(t):
    """x, logv, fase"""
    for (ta, xa, va), (tb, xb, vb) in zip(KEYS, KEYS[1:]):
        if ta <= t < tb:
            u = (t - ta) / (tb - ta)
            x = xa + (xb - xa) * u
            if vb > va:
                e = ease_io(u)
            elif vb < va:
                e = u ** 1.8  # caída en picada que acelera
            else:
                e = u
            return x, va + (vb - va) * e
    return KEYS[-1][1], KEYS[-1][2]

def in_any(t, zones):
    return any(a <= t < b for a, b in zones)

def phase(t):
    if in_any(t, CRASHES): return "crash"
    if in_any(t, RISES): return "rise"
    return "hold"

def noise(x):
    return (0.045 * math.sin(x * 97.0) + 0.03 * math.sin(x * 211.0 + 1.3)
            + 0.02 * math.sin(x * 463.0 + 0.7) + 0.012 * math.sin(x * 1103.0))

# path precalculado (un punto por frame)
PTS = []
for f in range(NFRAMES):
    t = f / FPS
    x, lv = state(t)
    red = in_any(t, RED_ZONES)
    PTS.append((x, lv + noise(x) * (0.6 if phase(t) == "crash" else 1.0), red))

def balance(t):
    return 10 ** state(t)[1]

# ---------------- chips (mensajes de evento) ----------------
CHIPS = [
    (W_(5), 2.95, "INVERSIÓN: $100", WHITE),
    (2.95, ttenis + 0.05, "¿TENIS O BITCOIN?", GOLD),
    (ttenis + 0.05, t2011 - 0.1, "TENIS  ✗     BITCOIN  ✓", GOLD),
    (t2011, t100btc, "2011 · 1 BTC = $1", GREEN),
    (t100btc, t2013, "100 BTC EN TU CUENTA", WHITE),
    (t2013, t100k, "2013 · PRIMER BOOM", GREEN),
    (t100k, t2014, "RÉCORD: $100,000", GREEN),
    (t2014, tpanico, "ALERTA: -80%", RED),
    (tpanico, taguant - 0.3, "PÁNICO: TODOS VENDEN", RED),
    (taguant - 0.3, t2017, "TÚ: HOLD", WHITE),
    (t2017, t2m, "2017 · FIEBRE CRIPTO", GREEN),
    (t2m, tdespl, "CASI $2 MILLONES", GOLD),
    (tdespl, tpero, "ALERTA: -84%", RED),
    (tpero, thoy, "...PERO NO VENDISTE", WHITE),
    (thoy, t9m, "HOY", GREEN),
    (t9m, tpregunta, "+9,000,000%", GOLD),
    (tpregunta, tnervios, "LA VERDADERA PREGUNTA", WHITE),
    (tnervios, tporque, "NERVIOS DE ACERO", GOLD),
    (tporque, END_CARD, "LA PRÓXIMA CAÍDA...", RED),
]

# ---------------- beats de cámara (regla de los 2 segundos) ----------------
ZOOMS = [(0.0, -0.06), (W_(5), 0.03), (tcuenta, 0.04), (t2011, 0.03), (tdolar, 0.025), (t100k, 0.08),
         (tdificil, 0.03), (taguant, 0.03), (t2m, 0.09), (tdinero, 0.035), (t9m, 0.10),
         (tpregunta, -0.04), (tsino, 0.03), (tnervios, 0.06), (tvender, 0.03), (tviene, 0.05), (END_CARD, 0.06)]
SHAKES = [(t2014, 14), (tcayo, 26), (t80, 16), (tpanico, 18), (tdespl, 22), (t2018, 26), (tcaida, 14)]
FLASH_G = [(t100k, 0.35, GREEN), (t2m, 0.45, GREEN), (t9m, 0.55, GOLD), (t9m + 0.25, 0.3, GREEN)]
FLASH_R = [(t2014, 0.30), (tcayo, 0.45), (tdespl, 0.35), (t2018, 0.45), (tcaida, 0.25)]
YEAR_CHANGES = [t for t, _ in YEARS[1:]] + [t2011]

def cam(t):
    s = 1.0 + 0.025 * (t / TOTAL)  # Ken Burns lento
    dx = dy = 0.0
    for t0, a in ZOOMS:
        u = t - t0
        if 0 <= u < 1.2:
            s += a * math.exp(-5.5 * u) * math.cos(2 * math.pi * 2.3 * u)
    for t0, a in SHAKES:
        u = t - t0
        if 0 <= u < 0.6:
            k = a * math.exp(-6 * u)
            dx += k * math.sin(u * 95)
            dy += k * math.cos(u * 73 + 1)
    return s, dx, dy

# ---------------- recursos estáticos ----------------
def make_static():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.45) / (H * 0.6)) ** 2)
    base = np.array(BG, np.float32)
    glow = np.array([10, 22, 30], np.float32) * np.clip(1 - r, 0, 1)[..., None]
    img = np.clip(base + glow - 8 * np.clip(r - 0.8, 0, 1)[..., None], 0, 255).astype(np.uint8)
    vig = (np.clip((r - 0.45) / 0.7, 0, 1) ** 1.5 * 255).astype(np.uint8)
    return Image.fromarray(img), Image.fromarray(vig)

STATIC_BG, VIG = make_static()

CX0, CX1, CY0, CY1 = 175, 935, 690, 1215  # área de la gráfica (pantalla)
LV0, LV1 = 1.55, 7.35
PAD = 40
CHW, CHH = W, CY1 - CY0 + 2 * PAD  # capa de gráfica (con margen para glow)

def gx(x): return CX0 + (CX1 - CX0) * x
def gy(lv): return CY1 - (CY1 - CY0) * (lv - LV0) / (LV1 - LV0)

def vgrad(color, h, a0=120):
    g = np.zeros((h, W, 4), np.uint8)
    g[..., :3] = color
    g[..., 3] = (np.linspace(a0, 0, h) ** 1.0)[:, None].astype(np.uint8)
    return Image.fromarray(g, "RGBA")

GRAD_G = vgrad(GREEN, CHH, 95)
GRAD_R = vgrad(RED, CHH, 95)

_tc = {}
def text_img(txt, path, size, fill, stroke=0, sfill=(0, 0, 0)):
    k = (txt, path, size, fill, stroke, sfill)
    if k in _tc: return _tc[k]
    f = font(path, size)
    bb = f.getbbox(txt, stroke_width=stroke)
    im = Image.new("RGBA", (bb[2] - bb[0] + 4, bb[3] - bb[1] + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((-bb[0] + 2, -bb[1] + 2), txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)
    if len(_tc) > 3000: _tc.clear()
    _tc[k] = im
    return im

def paste_c(dst, im, cx, cy, scale=1.0, alpha=1.0):
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
    if alpha < 1.0:
        a = im.getchannel("A").point(lambda p: int(p * alpha))
        im = im.copy(); im.putalpha(a)
    dst.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def glow_of(im, r, boost=1.0):
    g = im.filter(ImageFilter.GaussianBlur(r))
    if boost != 1.0:
        a = g.getchannel("A").point(lambda p: min(255, int(p * boost)))
        g.putalpha(a)
    return g

def elastic(u):  # 0->1 con rebote
    if u <= 0: return 0.0
    if u >= 1: return 1.0
    return 1 - math.exp(-7 * u) * math.cos(2 * math.pi * 1.6 * u)

def fmt_money(v):
    return f"${int(round(v)):,}"

def year_at(t):
    y = YEARS[0][1]; ty = 0
    for t0, yr in YEARS:
        if t >= t0: y, ty = yr, t0
    return y, ty

def prev_year(t):
    p = YEARS[0][1]
    for i, (t0, yr) in enumerate(YEARS):
        if t >= t0 and i > 0: p = YEARS[i - 1][1]
    return p

# ---------------- subtítulos ----------------
def build_groups():
    groups, cur = [], []
    for i, w in enumerate(words):
        if cur:
            gap = w["s"] - words[cur[-1]]["e"]
            chars = sum(len(words[j]["w"]) for j in cur) + len(w["w"])
            if len(cur) >= 3 or gap > 0.28 or chars > 18:
                groups.append(cur); cur = []
        cur.append(i)
    if cur: groups.append(cur)
    out = []
    for gi, g in enumerate(groups):
        s = words[g[0]]["s"] - 0.04
        e = words[groups[gi + 1][0]]["s"] - 0.04 if gi + 1 < len(groups) else words[g[-1]]["e"] + 0.5
        e = min(e, words[g[-1]]["e"] + 0.7)
        out.append((s, e, g))
    return out

GROUPS = build_groups()
SUB_SIZE, SUB_STROKE, SUB_CY, SUB_MAXW = 94, 10, 1430, 880

def draw_subs(img, t):
    for s, e, g in GROUPS:
        if s <= t < e: break
    else:
        return
    active = None
    for j in g:
        if words[j]["s"] - 0.03 <= t: active = j
    f = font(F_BLACK, SUB_SIZE)
    toks = [words[j]["w"].upper() for j in g]
    space = f.getlength(" ")
    widths = [f.getlength(tk) * (1.16 if g[k] == active else 1.0) for k, tk in enumerate(toks)]
    space = space * 1.15
    lines, cur, cw = [], [], 0
    for k, wd in enumerate(widths):
        if cur and cw + space + wd > SUB_MAXW:
            lines.append(cur); cur, cw = [], 0
        cw = cw + (space if cur else 0) + wd; cur.append(k)
    lines.append(cur)
    lh = SUB_SIZE * 1.18
    gin = min(1.0, (t - s) / 0.12)
    gscale = 0.85 + 0.15 * elastic(gin)
    y = SUB_CY - (len(lines) - 1) * lh / 2
    for ln in lines:
        tw = sum(widths[k] for k in ln) + space * (len(ln) - 1)
        x = W / 2 - tw / 2
        for k in ln:
            j = g[k]
            cx = x + widths[k] / 2
            if j == active:
                u = (t - words[j]["s"]) / 0.16
                sc = 1.0 + 0.14 * elastic(max(0, min(1, u)))
                im = text_img(toks[k], F_BLACK, SUB_SIZE, GOLD, SUB_STROKE)
                paste_c(img, im, cx, y, sc * gscale)
            else:
                im = text_img(toks[k], F_BLACK, SUB_SIZE, (255, 255, 255), SUB_STROKE)
                paste_c(img, im, cx, y, gscale)
            x += widths[k] + space
        y += lh

# ---------------- partículas (9M) ----------------
rng = random.Random(7)
PARTS = []
for i in range(140):
    ang = rng.uniform(math.pi * 0.55, math.pi * 2.45)
    sp = rng.uniform(250, 1300)
    PARTS.append((math.cos(ang) * sp, -abs(math.sin(ang)) * sp * rng.uniform(0.6, 1.3),
                  rng.choice([GOLD, GREEN, (255, 255, 255)]), rng.uniform(3, 9), rng.uniform(0.9, 1.8)))

# ---------------- frame ----------------
def render(f):
    t = f / FPS
    img = STATIC_BG.copy().convert("RGBA")
    d = ImageDraw.Draw(img)
    ph = phase(t)
    redz = in_any(t, RED_ZONES)

    # cuadrícula animada
    off = (t * 22) % 90
    gcol = (16, 24, 34) if not redz else (34, 16, 20)
    for gxp in np.arange(-90 + off * 0.5, W + 90, 90):
        d.line([(gxp, 0), (gxp, H)], fill=gcol, width=1)
    for gyp in np.arange(-90 + off, H + 90, 90):
        d.line([(0, gyp), (W, gyp)], fill=gcol, width=1)

    # ---- gráfica ----
    ch = Image.new("RGBA", (CHW, CHH), (0, 0, 0, 0))
    cd = ImageDraw.Draw(ch)
    oy = CY0 - PAD
    # rejilla log + etiquetas
    lab = {2: "$100", 3: "$1K", 4: "$10K", 5: "$100K", 6: "$1M", 7: "$10M"}
    for lv, s in lab.items():
        yv = gy(lv) - oy
        cd.line([(CX0, yv), (CX1, yv)], fill=(40, 52, 66, 150), width=2)
        ti = text_img(s, F_BOLD, 30, (110, 125, 145))
        ch.alpha_composite(ti, (CX0 - 22 - ti.width, int(yv - ti.height / 2)))
    hx, hlv, hred = PTS[f]
    # marcadores de año
    for yr, xv in YEAR_X.items():
        ty = dict((b, a) for a, b in YEARS)[yr]
        if t >= ty - 0.05 or yr == "2011":
            px = gx(xv)
            cur = year_at(t)[0] == yr
            for yy in range(int(CY0 - oy), int(CY1 - oy), 18):
                cd.line([(px, yy), (px, yy + 8)], fill=(70, 85, 105, 170 if cur else 90), width=2)
            ti = text_img(yr, F_XB, 32 if cur else 28, GOLD if cur else (120, 135, 155))
            ch.alpha_composite(ti, (int(px - ti.width / 2), int(CY1 - oy + 16)))
    # área bajo la curva
    pts = [(gx(p[0]), gy(p[1]) - oy) for p in PTS[:f + 1]]
    if len(pts) > 1:
        mask = Image.new("L", (CHW, CHH), 0)
        ImageDraw.Draw(mask).polygon(pts + [(pts[-1][0], CY1 - oy), (pts[0][0], CY1 - oy)], fill=255)
        grad = GRAD_R if hred else GRAD_G
        area = Image.new("RGBA", (CHW, CHH), (0, 0, 0, 0))
        area.paste(grad, (0, 0), mask)
        ch.alpha_composite(area)
        line = Image.new("RGBA", (CHW, CHH), (0, 0, 0, 0))
        ld = ImageDraw.Draw(line)
        i0 = 0
        for i in range(1, len(pts) + 1):
            if i == len(pts) or PTS[i][2] != PTS[i0][2]:
                seg = pts[i0:min(i + 1, len(pts))]
                if len(seg) > 1:
                    ld.line(seg, fill=RED if PTS[i0][2] else GREEN, width=8, joint="curve")
                i0 = i
        ch.alpha_composite(glow_of(line, 14, 1.6))
        ch.alpha_composite(line)
    # línea de precio + cabeza
    hxp, hyp = gx(hx), gy(hlv) - oy
    col = RED if hred else GREEN
    for xx in range(int(hxp) + 18, CX1 + 30, 22):
        cd.line([(xx, hyp), (xx + 10, hyp)], fill=col + (140,), width=2)
    pul = (t * 2.2) % 1.0
    rr = 14 + 34 * pul
    ring = Image.new("RGBA", (CHW, CHH), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([hxp - rr, hyp - rr, hxp + rr, hyp + rr], outline=col + (int(220 * (1 - pul)),), width=4)
    ch.alpha_composite(ring)
    dot = Image.new("RGBA", (CHW, CHH), (0, 0, 0, 0))
    ImageDraw.Draw(dot).ellipse([hxp - 13, hyp - 13, hxp + 13, hyp + 13], fill=col + (255,))
    ch.alpha_composite(glow_of(dot, 16, 2.5))
    ImageDraw.Draw(ch).ellipse([hxp - 8, hyp - 8, hxp + 8, hyp + 8], fill=(255, 255, 255, 255))
    img.alpha_composite(ch, (0, oy))

    # partículas 9M
    u = t - t9m
    if 0 <= u < 2.2:
        pd = ImageDraw.Draw(img)
        ox, oyy = gx(PTS[min(f, NFRAMES - 1)][0]), gy(PTS[min(f, NFRAMES - 1)][1])
        for vx, vy, c, sz, life in PARTS:
            if u < life:
                px = ox + vx * u * 0.8
                py = oyy + vy * u * 0.8 + 900 * u * u
                a = int(255 * (1 - u / life))
                s2 = sz * (1 - 0.5 * u / life)
                pd.ellipse([px - s2, py - s2, px + s2, py + s2], fill=c + (a,))

    # ---- cabecera ----
    yr, tyr = year_at(t)
    hdr = text_img("SI HUBIERAS INVERTIDO $100 EN BITCOIN", F_XB, 34, (150, 165, 185))
    img.alpha_composite(hdr, (int(70), 168))
    # badge de año (slide-in)
    uy = (t - tyr) / 0.35 if tyr > 0 else 1.0
    py_ = prev_year(t)
    bcol = RED if redz else GREEN
    def badge(txt, c):
        f_ = font(F_BLACK, 44)
        tw = f_.getlength(txt)
        bi = Image.new("RGBA", (int(tw + 48), 70), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bi)
        bd.rounded_rectangle([0, 0, bi.width - 1, 69], 18, fill=c + (40,), outline=c + (255,), width=3)
        bd.text((24, 34), txt, font=f_, fill=c, anchor="lm")
        return bi
    bx = W - 70
    if uy < 1:
        e = elastic(uy)
        bn = badge(yr, bcol)
        paste_c(img, bn, bx - bn.width / 2 + (1 - e) * 220, 185, 1 + 0.25 * (1 - e))
    else:
        bn = badge(yr, bcol)
        img.alpha_composite(bn, (int(bx - bn.width), 150))

    # ---- contador gigante ----
    v = balance(t)
    final = t >= t9m
    txt = fmt_money(v) + ("+" if final else "")
    if ph == "rise": ccol = GREEN
    elif ph == "crash" or (redz and t < taguant - 0.3 and t < t2017) or (redz and tdespl <= t < tpero): ccol = RED
    elif final: ccol = GOLD
    else: ccol = WHITE
    size = 150
    fm = font(F_MONO, size)
    while fm.getlength(txt) > 860:
        size -= 4; fm = font(F_MONO, size)
    ci = text_img(txt, F_MONO, size, ccol, 0)
    cs = 1.0
    for t0, a in [(t100k, .12), (t2m, .14), (t9m, .12), (tcayo, -.06), (t2018, -.06), (0.0, -0.3)]:
        uu = t - t0
        if 0 <= uu < 1: cs += a * math.exp(-5 * uu) * math.cos(2 * math.pi * 2 * uu)
    if ph in ("rise", "crash"):  # vibración rápida mientras gira
        cs += 0.015 * math.sin(t * 60)
    gl = glow_of(ci, 18, 1.4 if ccol != WHITE else 0.6)
    paste_c(img, gl, W / 2, 305, cs)
    paste_c(img, ci, W / 2, 305, cs)
    # ROI
    roi = (v / 100 - 1) * 100
    if t < t2013 and v <= 100.5:
        rt, rc = "100 BTC  ·  $1 CADA UNO", (150, 165, 185)
    else:
        rt = (f"+{roi:,.0f}%" if roi >= 0 else f"{roi:,.0f}%") + "  vs. tus $100"
        rc = RED if ccol == RED else (GOLD if final else GREEN)
    ri = text_img(rt, F_BOLD, 44, rc)
    img.alpha_composite(ri, (int(W / 2 - ri.width / 2), 420))

    # ---- chips ----
    for a, b, txt_, c in CHIPS:
        if a <= t < b:
            uc = (t - a) / 0.3
            f_ = font(F_BLACK, 50)
            tw = f_.getlength(txt_)
            ci2 = Image.new("RGBA", (int(tw + 120 if c == RED else tw + 64), 88), (0, 0, 0, 0))
            cd2 = ImageDraw.Draw(ci2)
            fillc = c + (235,) if c == RED else (12, 16, 24, 230)
            cd2.rounded_rectangle([0, 0, ci2.width - 1, 87], 22, fill=fillc, outline=c + (255,), width=4)
            tx = 32
            if c == RED:  # triángulo de alerta
                blink = (t * 4) % 1 < 0.6
                tri = [(30, 66), (58, 18), (86, 66)]
                cd2.polygon(tri, fill=(255, 255, 255) if blink else (255, 200, 200))
                cd2.text((58, 56), "!", font=font(F_BLACK, 34), fill=RED, anchor="mm")
                tx = 100
            cd2.text((tx, 44), txt_, font=f_, fill=(255, 255, 255) if c == RED else c, anchor="lm")
            outa = min(1.0, (b - t) / 0.12)
            paste_c(img, ci2, W / 2, 565, 0.6 + 0.4 * elastic(min(1, uc)), max(0.0, outa))

    # ---- flashes / alertas (antes de cámara) ----
    rgb = img.convert("RGB")
    for t0, a, c in FLASH_G:
        uu = t - t0
        if 0 <= uu < 0.5:
            rgb = Image.blend(rgb, Image.new("RGB", (W, H), c), a * (1 - uu / 0.5) ** 2)
    rk = 0.0
    if redz: rk = 0.35 + 0.25 * math.sin(t * 2 * math.pi * 1.6)
    for t0, a in FLASH_R:
        uu = t - t0
        if 0 <= uu < 0.6: rk += a * 2.2 * (1 - uu / 0.6)
    if t >= tporque and t < END_CARD:
        rk = max(rk, 0.25 + 0.2 * math.sin(t * 2 * math.pi * 1.2))
    if rk > 0:
        m = VIG.point(lambda p, k=min(rk, 1.0): int(p * k))
        rgb.paste(RED, (0, 0, W, H), m)

    # ---- cámara: zoom elástico + sacudidas ----
    s, dx, dy = cam(t)
    if abs(s - 1) > 1e-4 or dx or dy:
        cx, cy = W / 2, H * 0.42
        a_ = 1 / s
        rgb = rgb.transform((W, H), Image.AFFINE,
                            (a_, 0, cx - a_ * cx - dx / s, 0, a_, cy - a_ * cy - dy / s),
                            resample=Image.BILINEAR, fillcolor=BG)

    # ---- tarjeta final ----
    if t >= END_CARD:
        ue = (t - END_CARD)
        rgb = Image.blend(rgb, Image.new("RGB", (W, H), BG), min(0.72, ue / 0.25 * 0.72))
        out = rgb.convert("RGBA")
        e = elastic(min(1, ue / 0.45))
        t1 = text_img("¿TÚ HABRÍAS", F_BLACK, 120, (255, 255, 255), 10)
        t2 = text_img("AGUANTADO?", F_BLACK, 132, GOLD, 10)
        paste_c(out, glow_of(t2, 22, 1.2), W / 2, 900, 0.5 + 0.5 * e)
        paste_c(out, t1, W / 2, 760, 0.5 + 0.5 * e)
        paste_c(out, t2, W / 2, 900, 0.5 + 0.5 * e)
        e2 = elastic(max(0, min(1, (ue - 0.3) / 0.45)))
        if e2 > 0:
            t3 = text_img("HOLD  o  VENDER", F_BLACK, 76, (255, 255, 255), 8)
            t4 = text_img("TE LEO EN LOS COMENTARIOS", F_XB, 46, GREEN, 6)
            paste_c(out, t3, W / 2, 1110, e2)
            paste_c(out, t4, W / 2, 1215, e2)
        return np.asarray(out.convert("RGB")).tobytes()

    out = rgb.convert("RGBA")
    draw_subs(out, t)
    return np.asarray(out.convert("RGB")).tobytes()


def main():
    only = [int(x) for x in sys.argv[1:]]
    if only:  # modo captura
        for f in only:
            Image.frombytes("RGB", (W, H), render(f)).save(B + f"frame_{f:04d}.png")
        return
    json.dump({"total": TOTAL, "frames": NFRAMES,
               "events": {k: v for k, v in globals().items() if k.startswith("t") and isinstance(v, float)},
               "rises": RISES, "crashes": CRASHES, "years": [t for t in YEAR_CHANGES]},
              open(B + "timeline.json", "w"), indent=1)
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                           "-crf", "18", "-pix_fmt", "yuv420p", B + "video_noaudio.mp4"], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for i, fr in enumerate(pool.imap(render, range(NFRAMES), chunksize=6)):
            ff.stdin.write(fr)
            if i % 150 == 0: print(f"frame {i}/{NFRAMES}", flush=True)
    ff.stdin.close(); ff.wait()
    print("done", TOTAL, NFRAMES)

if __name__ == "__main__":
    main()
