"""Motion graphics 1080x1920 @30fps con pycairo -> ffmpeg (rawvideo pipe).

Uso:
  python3 render.py video            # renderiza video_mudo.mp4
  python3 render.py frames 3.2 10.5  # PNGs de prueba en qa/
"""
import math, random, subprocess, sys, os
import cairo
from timeline import (WORDS, FPS, DUR, PHASES, JUMPS, T10, T20, T45, T2H, T12, TQ,
                      BEATS, phase_at, bpm_at, wt, smooth, lerp)

W, H = 1080, 1920
BG = (0x07 / 255, 0x08 / 255, 0x0D / 255)
GOLD = (1.0, 0xD6 / 255, 0x0A / 255)
RED = (1.0, 0x3B / 255, 0x30 / 255)
WHITE = (1, 1, 1)
F_BLACK, F_MONO = "Inter Black", "JetBrains Mono"


def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


PCOL = {"intro": hexc("3DD9FF"), "p10": hexc("30FF8A"), "p20": hexc("C6FF2E"),
        "p45": hexc("FFD60A"), "p2h": RED, "p12": hexc("8A7CFF"), "outro": GOLD}


def mix(a, b, x):
    return tuple(lerp(a[i], b[i], x) for i in range(3))


def phase_color(t):
    """Color de fase con transición suave de 0.4 s."""
    i = phase_at(t)
    c = PCOL[PHASES[i][1]]
    if i > 0:
        x = smooth((t - PHASES[i][0]) / 0.4)
        c = mix(PCOL[PHASES[i - 1][1]], c, x)
    return c


# ---------------------------------------------------------------- easing
def ease_out_back(x, s=1.9):
    x = max(0.0, min(1.0, x)) - 1
    return x * x * ((s + 1) * x + s) + 1


def elastic(dt, amp=0.35, k=5.5, w=18):
    """Impulso elástico que decae (0 en reposo)."""
    if dt < 0:
        return 0.0
    return amp * math.exp(-k * dt) * math.cos(w * dt)


def keyframes(t, keys):
    """keys=[(t, v)], interpolación ease-out-back de 0.7 s tras cada clave."""
    v = keys[0][1]
    for i in range(1, len(keys)):
        tk, vk = keys[i]
        if t >= tk:
            prev = keys[i - 1][1] if i == 1 else v
            v = lerp(prev, vk, ease_out_back((t - tk) / 0.7, 1.4))
    return v


# ---------------------------------------------------------------- dibujo base
def text(ctx, s, x, y, size, color=WHITE, align="center", font=F_BLACK, alpha=1.0,
         outline=0.0, ocolor=(0, 0, 0)):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    ext = ctx.text_extents(s)
    if align == "center":
        x0 = x - ext.x_advance / 2
    elif align == "right":
        x0 = x - ext.x_advance
    else:
        x0 = x
    ctx.new_path()
    ctx.move_to(x0, y)
    ctx.text_path(s)
    if outline:
        ctx.set_source_rgba(*ocolor, alpha)
        ctx.set_line_width(outline)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
    ctx.set_source_rgba(*color, alpha)
    ctx.fill()
    return ext.x_advance


def text_w(ctx, s, size, font=F_BLACK):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    return ctx.text_extents(s).x_advance


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def glow_circle(ctx, x, y, r, color, alpha=1.0):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *color, alpha)
    g.add_color_stop_rgba(1, *color, 0)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()


def glow_stroke(ctx, color, width, alpha=1.0, layers=((5, .08), (2.6, .18), (1.4, .45))):
    for mult, a in layers:
        ctx.set_source_rgba(*color, a * alpha)
        ctx.set_line_width(width * mult)
        ctx.stroke_preserve()
    ctx.set_source_rgba(*mix(color, WHITE, 0.35), alpha)
    ctx.set_line_width(width)
    ctx.stroke()


# ---------------------------------------------------------------- iconos
def heart_path(ctx, cx, cy, s):
    ctx.new_path()
    ctx.move_to(cx, cy + 0.42 * s)
    ctx.curve_to(cx - 0.6 * s, cy - 0.02 * s, cx - 0.52 * s, cy - 0.55 * s, cx - 0.22 * s, cy - 0.5 * s)
    ctx.curve_to(cx - 0.08 * s, cy - 0.48 * s, cx, cy - 0.36 * s, cx, cy - 0.26 * s)
    ctx.curve_to(cx, cy - 0.36 * s, cx + 0.08 * s, cy - 0.48 * s, cx + 0.22 * s, cy - 0.5 * s)
    ctx.curve_to(cx + 0.52 * s, cy - 0.55 * s, cx + 0.6 * s, cy - 0.02 * s, cx, cy + 0.42 * s)
    ctx.close_path()


def icon_heart(ctx, cx, cy, s, color, t):
    pulse = beat_pulse(t)
    s = s * (1 + 0.14 * pulse)
    glow_circle(ctx, cx, cy, s * 0.95, color, 0.25 + 0.35 * pulse)
    heart_path(ctx, cx, cy + 0.04 * s, s)
    g = cairo.LinearGradient(cx, cy - s / 2, cx, cy + s / 2)
    g.add_color_stop_rgb(0, *mix(color, WHITE, 0.25))
    g.add_color_stop_rgb(1, *mix(color, (0, 0, 0), 0.35))
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.8)
    ctx.set_line_width(3)
    ctx.stroke()
    # brillo
    ctx.set_source_rgba(1, 1, 1, 0.45)
    ctx.arc(cx - 0.24 * s, cy - 0.22 * s, 0.07 * s, 0, 2 * math.pi)
    ctx.fill()


def icon_brain(ctx, cx, cy, s, color, t, glow=0.3, blocked=0.0, sparks=0.0):
    glow_circle(ctx, cx, cy, s * 1.0, color, glow)
    # silueta lateral con bordes ondulados
    ctx.new_path()
    pts = []
    for k in range(181):
        th = k / 180 * 2 * math.pi
        rx, ry = 0.50 * s, 0.38 * s
        bump = 1 + 0.055 * math.sin(th * 11) + 0.02 * math.sin(th * 23)
        y = math.sin(th) * ry * bump
        if y > 0:
            y *= 0.82
        pts.append((cx + math.cos(th) * rx * bump, cy - 0.04 * s + y))
    for k, (px, py) in enumerate(pts):
        (ctx.move_to if k == 0 else ctx.line_to)(px, py)
    ctx.close_path()
    outline = ctx.copy_path()
    ctx.set_source_rgba(*mix(color, (0, 0, 0), 0.78), 1)
    ctx.fill()
    # cerebelo + tronco
    ctx.save()
    ctx.translate(cx + 0.25 * s, cy + 0.28 * s)
    ctx.scale(1, 0.6)
    ctx.arc(0, 0, 0.16 * s, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(*mix(color, (0, 0, 0), 0.78), 1)
    ctx.fill_preserve()
    ctx.set_source_rgb(*color)
    ctx.set_line_width(5)
    ctx.stroke()
    ctx.move_to(cx + 0.06 * s, cy + 0.26 * s)
    ctx.line_to(cx + 0.10 * s, cy + 0.48 * s)
    ctx.move_to(cx + 0.17 * s, cy + 0.30 * s)
    ctx.line_to(cx + 0.18 * s, cy + 0.46 * s)
    ctx.stroke()
    ctx.new_path()
    ctx.append_path(outline)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    glow_stroke(ctx, color, 5, layers=((3, .15), (1.8, .35)))
    # circunvoluciones (curvas a mano, coordenadas normalizadas)
    curves = [
        [(-0.40, -0.05), (-0.32, -0.22), (-0.16, -0.12), (-0.18, -0.28)],
        [(-0.05, -0.36), (-0.02, -0.18), (0.14, -0.24), (0.12, -0.36)],
        [(0.22, -0.30), (0.20, -0.14), (0.38, -0.14), (0.42, -0.02)],
        [(-0.30, 0.14), (-0.12, 0.02), (0.02, 0.16), (0.20, 0.02)],
        [(-0.20, -0.02), (-0.04, -0.10), (0.06, 0.00), (0.24, -0.08)],
        [(-0.44, 0.10), (-0.38, 0.22), (-0.22, 0.24), (-0.10, 0.20)],
    ]
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for c in curves:
        ctx.move_to(cx + c[0][0] * s, cy + c[0][1] * s)
        ctx.curve_to(*[v * s + (cx if i % 2 == 0 else cy) for p in c[1:] for i, v in enumerate(p)])
        ctx.set_source_rgba(*mix(color, WHITE, 0.3), 0.95)
        ctx.set_line_width(5)
        ctx.stroke()
    # receptores bloqueados por cafeína (hexágonos)
    if blocked > 0:
        for i in range(5):
            ang = -math.pi / 2 + (i - 2) * 0.62
            dist = lerp(s * 0.85, s * 0.42, smooth(blocked * 1.3 - i * 0.08))
            hx, hy = cx + math.cos(ang) * dist, cy + math.sin(ang) * dist
            hexagon(ctx, hx, hy, s * 0.11, hexc("C6FF2E"))
        if blocked > 0.75:
            a = smooth((blocked - 0.75) / 0.25)
            ctx.set_source_rgba(*RED, a)
            ctx.set_line_width(9)
            ctx.arc(cx, cy, s * 0.62, 0, 2 * math.pi)
            ctx.stroke()
            ctx.move_to(cx - s * 0.44, cy + s * 0.44)
            ctx.line_to(cx + s * 0.44, cy - s * 0.44)
            ctx.stroke()
    if sparks > 0:
        rnd = random.Random(7)
        for i in range(14):
            ang = rnd.uniform(0, 2 * math.pi)
            ph = (t * rnd.uniform(0.8, 1.6) + rnd.random()) % 1.0
            r0 = s * (0.55 + ph * 0.75)
            x, y = cx + math.cos(ang) * r0, cy + math.sin(ang) * r0
            glow_circle(ctx, x, y, 16 * sparks, color, (1 - ph) * sparks)
            ctx.set_source_rgba(1, 1, 1, (1 - ph) * sparks)
            ctx.arc(x, y, 3.5, 0, 2 * math.pi)
            ctx.fill()


def hexagon(ctx, x, y, r, color):
    ctx.new_path()
    for k in range(6):
        a = math.pi / 6 + k * math.pi / 3
        ctx.line_to(x + r * math.cos(a), y + r * math.sin(a))
    ctx.close_path()
    ctx.set_source_rgba(*color, 0.25)
    ctx.fill_preserve()
    ctx.set_source_rgb(*color)
    ctx.set_line_width(3)
    ctx.stroke()


def bolt(ctx, cx, cy, s, color):
    pts = [(0.1, -0.5), (-0.28, 0.06), (-0.02, 0.06), (-0.12, 0.5), (0.28, -0.08), (0.02, -0.08)]
    ctx.new_path()
    for px, py in pts:
        ctx.line_to(cx + px * s, cy + py * s)
    ctx.close_path()
    ctx.set_source_rgb(*color)
    ctx.fill()


def icon_battery(ctx, cx, cy, s, level, color, t):
    w, h = s * 1.15, s * 0.6
    x, y = cx - w / 2, cy - h / 2
    lc = RED if level < 0.25 else (GOLD if level < 0.55 else hexc("30FF8A"))
    if level < 0.25 and int(t * 6) % 2 == 0:
        glow_circle(ctx, cx, cy, s, RED, 0.35)
    rrect(ctx, x, y, w, h, 16)
    ctx.set_source_rgba(1, 1, 1, 0.9)
    ctx.set_line_width(7)
    ctx.stroke()
    rrect(ctx, x + w, cy - h * 0.2, 16, h * 0.4, 5)
    ctx.fill()
    inner = (w - 24) * max(0.0, min(1.0, level))
    if inner > 2:
        rrect(ctx, x + 12, y + 12, inner, h - 24, 8)
        ctx.set_source_rgb(*lc)
        ctx.fill()
    if level < 0.25:
        text(ctx, "!", cx, cy + 28, 80, WHITE, outline=6)
    else:
        bolt(ctx, cx, cy, h * 0.8, (1, 1, 1))


def icon_can(ctx, cx, cy, s, color, t, tilt=0.0):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(tilt)
    w, h = s * 0.62, s * 1.08
    g = cairo.LinearGradient(-w / 2, 0, w / 2, 0)
    g.add_color_stop_rgb(0, 0.10, 0.12, 0.18)
    g.add_color_stop_rgb(0.35, 0.32, 0.36, 0.45)
    g.add_color_stop_rgb(1, 0.06, 0.07, 0.11)
    rrect(ctx, -w / 2, -h / 2, w, h, 18)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgba(*color, 0.9)
    ctx.set_line_width(4)
    ctx.stroke()
    ctx.set_source_rgba(0.7, 0.72, 0.78, 1)
    ctx.save()
    ctx.scale(1, 0.28)
    ctx.arc(0, -h / 2 / 0.28, w / 2 - 4, 0, 2 * math.pi)
    ctx.restore()
    ctx.fill()
    glow_circle(ctx, 0, 0, s * 0.45, color, 0.35)
    bolt(ctx, 0, 0, s * 0.55, color)
    ctx.restore()


def icon_hourglass(ctx, cx, cy, s, frac, color, t):
    rot = 0
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(rot)
    w, h = s * 0.7, s * 1.0
    ctx.set_source_rgba(1, 1, 1, 0.9)
    ctx.set_line_width(8)
    ctx.move_to(-w / 2 - 8, -h / 2)
    ctx.line_to(w / 2 + 8, -h / 2)
    ctx.move_to(-w / 2 - 8, h / 2)
    ctx.line_to(w / 2 + 8, h / 2)
    ctx.stroke()
    ctx.set_line_width(5)
    ctx.move_to(-w / 2, -h / 2)
    ctx.line_to(w / 2, -h / 2)
    ctx.line_to(6, 0)
    ctx.line_to(w / 2, h / 2)
    ctx.line_to(-w / 2, h / 2)
    ctx.line_to(-6, 0)
    ctx.close_path()
    ctx.set_source_rgba(*color, 0.12)
    ctx.fill_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.9)
    ctx.stroke()
    top = (1 - frac)
    ctx.set_source_rgb(*color)
    if top > 0.02:  # arena arriba
        yy = -h / 2 + 10 + (h / 2 - 16) * (1 - top)
        ww = (w / 2 - 6) * ((-yy) / (h / 2))
        ctx.move_to(-ww, yy)
        ctx.line_to(ww, yy)
        ctx.line_to(4, -6)
        ctx.line_to(-4, -6)
        ctx.close_path()
        ctx.fill()
    if frac > 0.02:  # arena abajo
        hh = (h / 2 - 14) * frac
        ctx.move_to(-w / 2 + 10, h / 2 - 8)
        ctx.line_to(w / 2 - 10, h / 2 - 8)
        ctx.line_to(0, h / 2 - 8 - hh)
        ctx.close_path()
        ctx.fill()
    if 0.02 < frac < 0.98:
        ctx.set_line_width(3)
        ctx.move_to(0, 0)
        ctx.line_to(0, h / 2 - 10)
        ctx.stroke()
    ctx.restore()


def blood_drop(ctx, cx, cy, s, color):
    ctx.new_path()
    ctx.move_to(cx, cy - s * 0.55)
    ctx.curve_to(cx + s * 0.1, cy - s * 0.3, cx + s * 0.42, cy, cx + s * 0.42, cy + s * 0.2)
    ctx.arc(cx, cy + s * 0.2, s * 0.42, 0, math.pi)
    ctx.curve_to(cx - s * 0.42, cy, cx - s * 0.1, cy - s * 0.3, cx, cy - s * 0.55)
    ctx.close_path()
    ctx.set_source_rgb(*color)
    ctx.fill()


def tri(ctx, cx, cy, s, up, color):
    ctx.new_path()
    d = -1 if up else 1
    ctx.move_to(cx, cy + d * s * 0.5)
    ctx.line_to(cx + s * 0.5, cy - d * s * 0.4)
    ctx.line_to(cx - s * 0.5, cy - d * s * 0.4)
    ctx.close_path()
    ctx.set_source_rgb(*color)
    ctx.fill()


# ---------------------------------------------------------------- ritmo / eventos
def beat_pulse(t):
    """1 justo en el latido, decae rápido."""
    best = 0.0
    for b in BEATS:
        if b > t:
            break
        best = b
    dt = t - best
    return math.exp(-dt * 9) if dt >= 0 else 0.0


def kw(frag, nth=0):
    return wt(frag, nth)


# Eventos de "punch" (regla de 2 segundos): cambios de fase + palabras clave
KEY_EVENTS = sorted(JUMPS + [kw("cuerpo"), kw("energética"), kw("sangre"), kw("ritmo"), kw("presión"),
                             kw("máximo"), kw("bloquea"), kw("engañándote"), kw("real"),
                             kw("dopamina"), kw("adrenalina"), kw("estimulante"), kw("golpe"),
                             kw("desploma"), kw("bajón"), kw("agotado"), kw("eliminar"),
                             kw("cafeína", 2), kw("días"), kw("corazón"), kw("parte")])


def fill_events(ev):
    out = sorted(ev)
    i = 0
    res = [0.0] + out
    final = []
    for a, b in zip(res, res[1:] + [DUR]):
        final.append(a)
        n = int((b - a) / 1.9)
        for k in range(1, n + 1):
            final.append(a + (b - a) * k / (n + 1))
    return sorted(set(round(x, 3) for x in final))


EVENTS = fill_events(KEY_EVENTS)


def last_event(t, evs):
    le = None
    for e in evs:
        if e <= t:
            le = e
    return le


# ---------------------------------------------------------------- escena
CLOCK_C = (540, 420)
CLOCK_R = 222
ECG_BOX = (50, 760, 980, 250)       # x, y, w, h
PANEL = (50, 1046, 980, 244)
SUB_Y = 1470


def draw_background(ctx, t, pc):
    ctx.set_source_rgb(*BG)
    ctx.paint()
    # resplandor de fase
    g = cairo.RadialGradient(540, 700, 50, 540, 700, 1100)
    g.add_color_stop_rgba(0, *pc, 0.10)
    g.add_color_stop_rgba(1, *pc, 0.0)
    ctx.set_source(g)
    ctx.paint()
    # cuadrícula animada
    step = 72
    off = (t * 22) % step
    ev = last_event(t, EVENTS)
    flash = math.exp(-(t - ev) * 6) if ev is not None else 0
    for i in range(-1, W // step + 2):
        x = i * step + (off * 0.4) % step
        major = (i % 4 == 0)
        ctx.set_source_rgba(0.35, 0.55, 0.9, (0.10 if major else 0.05) + 0.06 * flash)
        ctx.set_line_width(2 if major else 1)
        ctx.move_to(x, 0)
        ctx.line_to(x, H)
        ctx.stroke()
    for j in range(-1, H // step + 2):
        y = j * step + off
        major = (j % 4 == 0)
        ctx.set_source_rgba(0.35, 0.55, 0.9, (0.10 if major else 0.05) + 0.06 * flash)
        ctx.set_line_width(2 if major else 1)
        ctx.move_to(0, y)
        ctx.line_to(W, y)
        ctx.stroke()
    # partículas
    rnd = random.Random(3)
    for i in range(40):
        x0 = rnd.uniform(0, W)
        sp = rnd.uniform(20, 70)
        y = (rnd.uniform(0, H) - t * sp) % H
        r = rnd.uniform(1.2, 3.2)
        ctx.set_source_rgba(*pc, rnd.uniform(0.15, 0.5))
        ctx.arc(x0 + math.sin(t + i) * 10, y, r, 0, 2 * math.pi)
        ctx.fill()
    # viñeta
    v = cairo.RadialGradient(540, 960, 500, 540, 960, 1250)
    v.add_color_stop_rgba(0, 0, 0, 0, 0)
    v.add_color_stop_rgba(1, 0, 0, 0, 0.75)
    ctx.set_source(v)
    ctx.paint()


def draw_header(ctx, t, pc):
    a = smooth(t / 0.4)
    label = "TU CUERPO EN TIEMPO REAL"
    tw = text_w(ctx, label, 30)
    x0 = 540 - (tw + 80) / 2
    rrect(ctx, x0, 52, tw + 80, 60, 30)
    ctx.set_source_rgba(*pc, 0.12 * a)
    ctx.fill_preserve()
    ctx.set_source_rgba(*pc, 0.8 * a)
    ctx.set_line_width(2.5)
    ctx.stroke()
    # punto REC
    rec = 0.5 + 0.5 * math.sin(t * 8)
    glow_circle(ctx, x0 + 32, 82, 18, RED, 0.5 * rec * a)
    ctx.set_source_rgba(*RED, a)
    ctx.arc(x0 + 32, 82, 7, 0, 2 * math.pi)
    ctx.fill()
    text(ctx, label, x0 + 52, 93, 30, WHITE, align="left", alpha=a)


PROGRESS = [0.0, 0.14, 0.28, 0.45, 0.66, 0.92, 1.0]


def draw_clock(ctx, t, pc):
    cx, cy = CLOCK_C
    i = phase_at(t)
    t0 = PHASES[i][0]
    dt = t - t0
    bounce = 1 + (elastic(dt, 0.28) if i > 0 else 0)
    intro = ease_out_back(t / 0.6) if t < 0.6 else 1
    sc = max(0.02, bounce * intro)
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(sc, sc)
    R = CLOCK_R
    # cuerpo y corona del cronómetro
    rrect(ctx, -34, -R - 58, 68, 40, 10)
    ctx.set_source_rgba(*mix(pc, (0.5, 0.5, 0.5), 0.5), 1)
    ctx.fill()
    rrect(ctx, -20, -R - 26, 40, 22, 4)
    ctx.fill()
    ctx.save()
    ctx.rotate(math.radians(42))
    rrect(ctx, -18, -R - 34, 36, 30, 6)
    ctx.fill()
    ctx.restore()
    glow_circle(ctx, 0, 0, R * 1.35, pc, 0.16 + 0.12 * beat_pulse(t))
    ctx.arc(0, 0, R + 6, 0, 2 * math.pi)
    ctx.set_source_rgb(0.05, 0.06, 0.09)
    ctx.fill_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.15)
    ctx.set_line_width(3)
    ctx.stroke()
    # marcas
    for k in range(60):
        a = k / 60 * 2 * math.pi - math.pi / 2
        major = k % 5 == 0
        r0 = R - (30 if major else 18)
        ctx.move_to(math.cos(a) * r0, math.sin(a) * r0)
        ctx.line_to(math.cos(a) * (R - 8), math.sin(a) * (R - 8))
        ctx.set_source_rgba(1, 1, 1, 0.55 if major else 0.22)
        ctx.set_line_width(4 if major else 2)
        ctx.stroke()
    # arco de progreso (avanza con resorte)
    target = PROGRESS[i]
    prev = PROGRESS[i - 1] if i > 0 else 0
    prog = lerp(prev, target, ease_out_back(dt / 0.8, 1.2)) if i > 0 else 0.03 + 0.03 * smooth(t / 3)
    ctx.new_path()
    ctx.arc(0, 0, R + 26, -math.pi / 2, -math.pi / 2 + 2 * math.pi * max(0.005, prog))
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    glow_stroke(ctx, pc, 10)
    ctx.new_path()
    ctx.arc(0, 0, R + 26, 0, 2 * math.pi)
    ctx.set_source_rgba(1, 1, 1, 0.06)
    ctx.set_line_width(10)
    ctx.stroke()
    # cometa (segundero) – gira rápido al saltar de tiempo
    spin = 0.0
    for j in JUMPS:
        if t >= j:
            spin += 2.0 * smooth((t - j) / 0.7)
    ang = (t * 0.5 + spin) * 2 * math.pi - math.pi / 2
    for k in range(14):
        aa = ang - k * 0.05
        x, y = math.cos(aa) * (R - 46), math.sin(aa) * (R - 46)
        ctx.set_source_rgba(*pc, (1 - k / 14) * 0.9)
        ctx.arc(x, y, 9 * (1 - k / 16), 0, 2 * math.pi)
        ctx.fill()
    glow_circle(ctx, math.cos(ang) * (R - 46), math.sin(ang) * (R - 46), 30, pc, 0.7)
    # número central (contador rodante)
    big, unit = PHASES[i][2], PHASES[i][3]
    if PHASES[i][1] == "outro":
        big, unit = "24H", "CADA DÍA"
    if big.isdigit() and i > 0:
        n = int(big)
        prevn = int(PHASES[i - 1][2]) if (PHASES[i - 1][2].isdigit() and PHASES[i - 1][3] == unit) else 0
        cur = round(lerp(prevn, n, smooth(dt / 0.45)))
        big = str(cur)
    size = 190 if len(big) <= 2 else 150
    nsc = 1 + elastic(dt, 0.45, 6, 20) if i > 0 else 1
    ctx.save()
    ctx.scale(nsc, nsc)
    text(ctx, big, 0, 52, size, mix(pc, WHITE, 0.55), font=F_BLACK)
    ctx.restore()
    text(ctx, unit, 0, 128, 50, pc, font=F_BLACK)
    text(ctx, "TRAS EL PRIMER SORBO" if i < 6 else "TU RUTINA", 0, -92, 20,
         (0.7, 0.75, 0.85), font=F_MONO)
    ctx.restore()


def ecg_value(tau):
    """Señal ECG compuesta por plantillas PQRST en cada latido."""
    v = 0.0
    # latido más cercano
    lo, hi = 0, len(BEATS) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if BEATS[mid] < tau:
            lo = mid + 1
        else:
            hi = mid
    for b in BEATS[max(0, lo - 1): lo + 1]:
        d = tau - b
        bpm = bpm_at(b)
        k = min(1.0, 80 / bpm)
        g = lambda c, w, a: a * math.exp(-((d - c * k) / (w * k)) ** 2)
        v += (g(-0.16, 0.03, 0.12) + g(-0.035, 0.010, -0.16) + g(0, 0.012, 1.0) +
              g(0.035, 0.012, -0.38) + g(0.24, 0.05, 0.26))
    # amplitud / deriva por fase
    amp = 1.0
    drift = 0.0
    if T45 <= tau < T2H:
        amp = 1.15
        v += 0.04 * math.sin(tau * 61) * math.sin(tau * 7)
    if T2H <= tau < T12:
        x = smooth((tau - T2H) / 1.6)
        amp = lerp(1.1, 0.55, x)
        drift = -0.35 * x * (0.7 + 0.3 * math.sin(tau * 1.3))
    if tau >= T12:
        x = smooth((tau - T12) / 1.5)
        amp = lerp(0.55, 0.85, x)
        drift = lerp(-0.25, 0, x)
    return v * amp + drift


def draw_ecg(ctx, t, pc):
    x, y, w, h = ECG_BOX
    rrect(ctx, x, y, w, h, 26)
    ctx.set_source_rgba(0.03, 0.05, 0.07, 0.85)
    ctx.fill_preserve()
    ctx.set_source_rgba(*pc, 0.45)
    ctx.set_line_width(2.5)
    ctx.stroke()
    # papel milimetrado
    ctx.save()
    rrect(ctx, x, y, w, h, 26)
    ctx.clip()
    for gx in range(int(x), int(x + w), 25):
        ctx.move_to(gx, y)
        ctx.line_to(gx, y + h)
    for gy in range(int(y), int(y + h), 25):
        ctx.move_to(x, gy)
        ctx.line_to(x + w, gy)
    ctx.set_source_rgba(*pc, 0.07)
    ctx.set_line_width(1)
    ctx.stroke()
    # trazo
    tx0, tx1 = x + 24, x + 690
    base = y + h * 0.64
    scale_y = h * 0.35
    span = 2.4
    N = 260
    ctx.new_path()
    for k in range(N + 1):
        f = k / N
        tau = t - (1 - f) * span
        px = lerp(tx0, tx1, f)
        py = base - ecg_value(tau) * scale_y
        if k == 0:
            ctx.move_to(px, py)
        else:
            ctx.line_to(px, py)
    grad = cairo.LinearGradient(tx0, 0, tx1, 0)
    for k in range(13):
        f = k / 12
        grad.add_color_stop_rgba(f, *phase_color(t - (1 - f) * span), smooth(f * 3.5))
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    path = ctx.copy_path()
    for wmul, a in ((16, 0.07), (8, 0.18), (4.5, 0.55)):
        ctx.new_path()
        ctx.append_path(path)
        ctx.set_line_width(wmul)
        ctx.push_group()
        ctx.set_source(grad)
        ctx.stroke()
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(a)
    ctx.new_path()
    ctx.append_path(path)
    ctx.set_line_width(3)
    ctx.set_source(grad)
    ctx.stroke()
    hy = base - ecg_value(t) * scale_y
    glow_circle(ctx, tx1, hy, 40, pc, 0.8)
    ctx.set_source_rgb(1, 1, 1)
    ctx.arc(tx1, hy, 7, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()
    # separador + lectura BPM
    ctx.move_to(x + 720, y + 30)
    ctx.line_to(x + 720, y + h - 30)
    ctx.set_source_rgba(1, 1, 1, 0.12)
    ctx.set_line_width(2)
    ctx.stroke()
    rx = x + 850
    icon_heart(ctx, rx, y + 70, 70, pc, t)
    bpm = int(round(bpm_at(t)))
    text(ctx, str(bpm), rx, y + 178, 76, WHITE, font=F_MONO)
    text(ctx, "BPM", rx, y + 220, 26, pc, font=F_MONO)
    lbl = "RITMO CARDÍACO"
    text(ctx, lbl, x + 30, y + 42, 22, (0.75, 0.8, 0.9), align="left", font=F_MONO)
    if T2H + 0.3 <= t < T12:
        if int(t * 4) % 2 == 0:
            text(ctx, "BAJÓN", x + 690, y + 42, 26, RED, align="right", font=F_MONO)
    elif T45 <= t < T2H:
        if int(t * 5) % 2 == 0:
            text(ctx, "ALERTA", x + 690, y + 42, 26, GOLD, align="right", font=F_MONO)


# ---------------- barras por fase
def bar(ctx, x, y, w, label, val, color, t, tag=None, tag_col=None):
    val = max(0.0, min(1.05, val))
    text(ctx, label, x, y - 16, 30, WHITE, align="left")
    tg = tag if tag else f"{int(round(min(val, 1) * 100))}%"
    text(ctx, tg, x + w, y - 16, 30, tag_col or color, align="right", font=F_MONO)
    rrect(ctx, x, y, w, 30, 15)
    ctx.set_source_rgba(1, 1, 1, 0.08)
    ctx.fill()
    fw = max(30, w * min(val, 1.0))
    rrect(ctx, x, y, fw, 30, 15)
    g = cairo.LinearGradient(x, 0, x + fw, 0)
    g.add_color_stop_rgb(0, *mix(color, (0, 0, 0), 0.35))
    g.add_color_stop_rgb(1, *mix(color, WHITE, 0.2))
    ctx.set_source(g)
    ctx.fill()
    # brillo móvil
    sx = x + ((t * 420) % (fw + 120)) - 60
    if x < sx < x + fw:
        ctx.save()
        rrect(ctx, x, y, fw, 30, 15)
        ctx.clip()
        gg = cairo.LinearGradient(sx - 50, 0, sx + 50, 0)
        gg.add_color_stop_rgba(0, 1, 1, 1, 0)
        gg.add_color_stop_rgba(0.5, 1, 1, 1, 0.35)
        gg.add_color_stop_rgba(1, 1, 1, 1, 0)
        ctx.set_source(gg)
        ctx.paint()
        ctx.restore()
    glow_circle(ctx, x + fw - 8, y + 15, 26, color, 0.5)


def panel_content(t):
    """Devuelve (icono, barras) para el panel según la fase."""
    key = PHASES[phase_at(t)][1]
    G, Y, C, V = hexc("30FF8A"), GOLD, hexc("3DD9FF"), hexc("8A7CFF")
    if key == "intro":
        b = [("CAFEÍNA", keyframes(t, [(0, 0), (kw("cuerpo"), 0.3)]), C, None),
             ("AZÚCAR", keyframes(t, [(0, 0), (kw("energética"), 0.45)]), Y, None)]
        return "can", b
    if key == "p10":
        b = [("RITMO CARDÍACO", keyframes(t, [(0, 0.4), (kw("ritmo"), 0.72), (kw("dispararse"), 0.88)]), G, None),
             ("PRESIÓN ARTERIAL", keyframes(t, [(0, 0.35), (kw("presión"), 0.7), (kw("dispararse"), 0.9)]), RED, None)]
        return "heart", b
    if key == "p20":
        caf = keyframes(t, [(0, 0.55), (kw("alcanza"), 0.85), (kw("máximo"), 1.0)])
        tired = keyframes(t, [(0, 0.7), (kw("bloquea"), 0.06)])
        b = [("CAFEÍNA EN SANGRE", caf, hexc("C6FF2E"), "PICO" if t >= kw("máximo") else None),
             ("SEÑAL DE CANSANCIO", tired, V, "BLOQUEADA" if t >= kw("bloquea") else None)]
        return "brain_block", b
    if key == "p45":
        b = [("DOPAMINA", keyframes(t, [(0, 0.3), (kw("dopamina") - 0.1, 0.96)]), hexc("FF5FD2"), None),
             ("ADRENALINA", keyframes(t, [(0, 0.35), (kw("adrenalina") - 0.1, 0.98)]), Y, None)]
        return "brain_hot", b
    if key == "p2h":
        b = [("AZÚCAR EN SANGRE", keyframes(t, [(0, 0.9), (kw("desploma"), 0.12)]), RED, None),
             ("ENERGÍA", keyframes(t, [(0, 0.8), (kw("bajón"), 0.35), (kw("agotado"), 0.05)]), RED, None)]
        return "battery", b
    if key == "p12":
        x = smooth((t - T12) / (TQ - T12 - 0.3))
        b = [("CAFEÍNA EN TU CUERPO", lerp(1.0, 0.1, x), V, None),
             ("ELIMINACIÓN", x, hexc("3DD9FF"), f"{int(round(x * 12))}/12 H")]
        return "hourglass", b
    b = [("¿UNA AL DÍA?", keyframes(t, [(0, 0.2), (kw("días"), 1.0)]), RED, "ALERTA"),
         ("DAÑO A TU CORAZÓN", keyframes(t, [(0, 0.0), (kw("corazón"), 0.75)]), RED, "PARTE 2" if t >= kw("parte") else "???")]
    return "can_warn", b


def draw_panel(ctx, t, pc):
    x, y, w, h = PANEL
    i = phase_at(t)
    dt = t - PHASES[i][0]
    slide = (1 - ease_out_back(dt / 0.55, 1.6)) * 120 if i > 0 else (1 - ease_out_back(t / 0.6)) * 200
    ctx.save()
    ctx.translate(slide, 0)
    rrect(ctx, x, y, w, h, 28)
    ctx.set_source_rgba(0.06, 0.07, 0.11, 0.92)
    ctx.fill_preserve()
    ctx.set_source_rgba(*pc, 0.45)
    ctx.set_line_width(2.5)
    ctx.stroke()
    icon, bars = panel_content(t)
    icx, icy = x + 135, y + h / 2
    ev = last_event(t, KEY_EVENTS)
    pop = 1 + (elastic(t - ev, 0.18, 6, 22) if ev is not None else 0)
    ctx.save()
    ctx.translate(icx, icy)
    ctx.scale(pop, pop)
    if icon == "can":
        icon_can(ctx, 0, 0, 170, pc, t, tilt=0.12 * math.sin(t * 3))
    elif icon == "heart":
        icon_heart(ctx, 0, 6, 175, RED, t)
    elif icon == "brain_block":
        bl = smooth((t - kw("receptores")) / 1.3)
        icon_brain(ctx, 0, 0, 160, pc, t, glow=0.3, blocked=bl)
    elif icon == "brain_hot":
        icon_brain(ctx, 0, 0, 160, hexc("FF5FD2") if int(t * 6) % 2 else GOLD, t, glow=0.55, sparks=1.0)
    elif icon == "battery":
        lvl = keyframes(t, [(0, 0.85), (kw("golpe"), 0.5), (kw("bajón"), 0.25), (kw("agotado"), 0.03)])
        icon_battery(ctx, 0, 0, 175, lvl, pc, t)
    elif icon == "hourglass":
        icon_hourglass(ctx, 0, 0, 170, smooth((t - T12) / (TQ - T12)), pc, t)
    else:
        icon_can(ctx, 0, 0, 165, GOLD, t, tilt=0.18 * math.sin(t * 5))
        tag_a = smooth((t - kw("días")) / 0.3)
        if tag_a > 0:
            ctx.set_source_rgba(*RED, tag_a)
            ctx.set_line_width(12)
            ctx.arc(0, 0, 96, 0, 2 * math.pi)
            ctx.stroke()
            ctx.move_to(-68, 68)
            ctx.line_to(68, -68)
            ctx.stroke()
    ctx.restore()
    bx, bw = x + 290, w - 330
    for k, (lbl, val, col, tag) in enumerate(bars):
        bar(ctx, bx, y + 95 + k * 104, bw, lbl, val, col, t, tag, RED if tag in ("BLOQUEADA", "ALERTA") else None)
    ctx.restore()


# ---------------- chips laterales (pop-ups informativos)
CHIPS = [  # (tiempo, lado, línea1, línea2, color, icono)
    (kw("sangre") - 0.15, -1, "CAFEÍNA", "EN SANGRE", RED, "drop"),
    (kw("presión") - 0.1, 1, "PRESIÓN", "ARTERIAL", RED, "up"),
    (kw("receptores") - 0.1, -1, "RECEPTORES", "BLOQUEADOS", hexc("C6FF2E"), "x"),
    (kw("engañándote"), 1, "ENERGÍA", "FALSA", GOLD, "x"),
    (kw("dopamina") - 0.1, -1, "DOPAMINA", "OLEADA", hexc("FF5FD2"), "up"),
    (kw("estimulante") - 0.2, 1, "COMO UN", "ESTIMULANTE", GOLD, "warn"),
    (kw("desploma") - 0.1, -1, "AZÚCAR", "EN CAÍDA", RED, "down"),
    (kw("agotado") - 0.1, 1, "MÁS CANSADO", "QUE ANTES", RED, "down"),
    (kw("eliminar") - 0.1, -1, "HASTA", "12 HORAS", hexc("8A7CFF"), "warn"),
    (kw("corazón") - 0.1, 1, "TU", "CORAZÓN", RED, "warn"),
]


def draw_chips(ctx, t):
    for (t0, side, l1, l2, col, ic) in CHIPS:
        dt = t - t0
        if dt < 0 or dt > 2.6:
            continue
        a = smooth(dt / 0.15) * (1 - smooth((dt - 2.3) / 0.3))
        s = ease_out_back(dt / 0.35, 2.2)
        cx = 540 + side * 395
        cy = 270 if side < 0 else 560
        cy += -8 * math.sin(dt * 4)
        ctx.save()
        ctx.translate(cx, cy)
        ctx.scale(s, s)
        ctx.rotate(side * -0.05)
        wbox = 250
        rrect(ctx, -wbox / 2, -62, wbox, 124, 22)
        ctx.set_source_rgba(0.05, 0.06, 0.1, 0.92 * a)
        ctx.fill_preserve()
        ctx.set_source_rgba(*col, a)
        ctx.set_line_width(4)
        ctx.stroke()
        # icono
        iy = -92
        ctx.set_source_rgba(*col, a)
        ctx.arc(0, iy, 30, 0, 2 * math.pi)
        ctx.fill()
        if ic == "drop":
            blood_drop(ctx, 0, iy + 2, 36, WHITE)
        elif ic == "up":
            tri(ctx, 0, iy, 30, True, WHITE)
        elif ic == "down":
            tri(ctx, 0, iy, 30, False, WHITE)
        elif ic == "x":
            text(ctx, "X", 0, iy + 13, 38, WHITE)
        else:
            text(ctx, "!", 0, iy + 14, 40, WHITE)
        sz1 = min(34, 34 * 220 / max(1, text_w(ctx, l1, 34)))
        sz2 = min(34, 34 * 220 / max(1, text_w(ctx, l2, 34)))
        text(ctx, l1, 0, -10, sz1, WHITE, alpha=a)
        text(ctx, l2, 0, 40, sz2, col, alpha=a)
        ctx.restore()


# ---------------- subtítulos palabra por palabra
def build_chunks():
    toks = []
    for w in WORDS:
        parts = w["w"].split()
        d = (w["e"] - w["s"]) / len(parts)
        for k, p in enumerate(parts):
            toks.append({"w": p.upper(), "s": w["s"] + k * d, "e": w["s"] + (k + 1) * d})
    chunks, cur = [], []
    for i, tk in enumerate(toks):
        if cur:
            gap = tk["s"] - cur[-1]["e"]
            chars = sum(len(c["w"]) + 1 for c in cur) + len(tk["w"])
            if len(cur) >= 3 or chars > 17 or gap > 0.2:
                chunks.append(cur)
                cur = []
        cur.append(tk)
    if cur:
        chunks.append(cur)
    # cada bloque visible hasta que empieza el siguiente
    for i, c in enumerate(chunks):
        c_end = chunks[i + 1][0]["s"] if i + 1 < len(chunks) else DUR
        for tk in c:
            tk["chunk_end"] = c_end
    return chunks


CHUNKS = build_chunks()


def draw_subs(ctx, t):
    cur = None
    for c in CHUNKS:
        if c[0]["s"] - 0.05 <= t < c[0]["chunk_end"]:
            cur = c
    if cur is None:
        return
    size = 96
    def wscale(tk):
        if tk["s"] - 0.03 <= t < max(tk["e"], tk["s"] + 0.12):
            return 1 + 0.10 * ease_out_back(min(1, (t - tk["s"]) / 0.12), 3) - 0.04 * smooth((t - tk["s"]) / 0.3)
        return 1.0
    base = [text_w(ctx, tk["w"], size) for tk in cur]
    total0 = sum(w_ * 1.1 for w_ in base) + 0.42 * size * (len(cur) - 1)
    k = min(1.0, 940 / total0)
    size *= k
    space = 0.42 * size
    scales = [wscale(tk) for tk in cur]
    widths = [b * k * sc for b, sc in zip(base, scales)]
    total = sum(widths) + space * (len(cur) - 1)
    dt = t - cur[0]["s"]
    pop = 0.86 + 0.14 * ease_out_back(dt / 0.18, 2.5)
    ctx.save()
    ctx.translate(540, SUB_Y)
    ctx.scale(pop, pop)
    x = -total / 2
    for tk, wd, sc in zip(cur, widths, scales):
        active = sc != 1.0
        col = GOLD if active else WHITE
        ctx.save()
        ctx.translate(x + wd / 2, 0)
        ctx.scale(sc, sc)
        text(ctx, tk["w"], 4, 38, size, (0, 0, 0), alpha=0.6, outline=size * 0.2)
        text(ctx, tk["w"], 0, 34, size, col, outline=size * 0.17)
        ctx.restore()
        x += wd + space
    ctx.restore()


# ---------------- efectos globales
def global_fx(ctx, t, pc):
    # destello blanco en cada salto
    for j in JUMPS:
        d = t - j
        if 0 <= d < 0.25:
            ctx.set_source_rgba(1, 1, 1, 0.22 * (1 - d / 0.25))
            ctx.paint()
    # apagón en el bajón de 2 h: parpadeo + tinte rojo
    d = t - kw("golpe")
    if 0 <= d < 1.2:
        flick = 1 if int(d * 14) % 3 == 0 else 0
        ctx.set_source_rgba(0, 0, 0, 0.55 * flick * (1 - d / 1.2))
        ctx.paint()
        ctx.set_source_rgba(*RED, 0.18 * (1 - d / 1.2))
        ctx.paint()
    if T2H <= t < T12:
        ctx.set_source_rgba(0, 0, 0, 0.12)
        ctx.paint()


def scanlines(ctx):
    pass


def render_frame(t):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf)
    pc = phase_color(t)
    draw_background(ctx, t, pc)
    # zoom "punch" global en eventos + temblor en el golpe
    ev = last_event(t, EVENTS)
    z = 1 + (elastic(t - ev, 0.025, 7, 20) if ev is not None else 0)
    jx = jy = 0
    d = t - kw("golpe")
    if 0 <= d < 0.6:
        rnd = random.Random(int(t * 100))
        jx, jy = rnd.uniform(-14, 14) * (1 - d / 0.6), rnd.uniform(-14, 14) * (1 - d / 0.6)
    ctx.save()
    ctx.translate(540 + jx, 960 + jy)
    ctx.scale(z, z)
    ctx.translate(-540, -960)
    draw_header(ctx, t, pc)
    draw_clock(ctx, t, pc)
    draw_chips(ctx, t)
    draw_ecg(ctx, t, pc)
    draw_panel(ctx, t, pc)
    ctx.restore()
    draw_subs(ctx, t)
    global_fx(ctx, t, pc)
    # aberración / glitch en el golpe
    if 0 <= d < 0.5:
        rnd = random.Random(int(t * 60))
        src = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        c2 = cairo.Context(src)
        c2.set_source_surface(surf)
        c2.paint()
        for _ in range(7):
            yy = rnd.uniform(0, H)
            hh = rnd.uniform(10, 60)
            dx = rnd.uniform(-40, 40)
            ctx.save()
            ctx.rectangle(0, yy, W, hh)
            ctx.clip()
            ctx.set_source_surface(src, dx, 0)
            ctx.paint()
            ctx.restore()
    return surf


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "video"
    if mode == "frames":
        os.makedirs("qa", exist_ok=True)
        for s in sys.argv[2:]:
            render_frame(float(s)).write_to_png(f"qa/t_{float(s):05.2f}.png")
        return
    n = int(round(DUR * FPS))
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                          "-pix_fmt", "yuv420p", "video_mudo.mp4"], stdin=subprocess.PIPE)
    for f in range(n):
        surf = render_frame(f / FPS)
        p.stdin.write(bytes(surf.get_data()))
        if f % 150 == 0:
            print(f"frame {f}/{n}", flush=True)
    p.stdin.close()
    p.wait()


if __name__ == "__main__":
    main()
