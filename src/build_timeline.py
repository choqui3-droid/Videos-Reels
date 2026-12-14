"""Construye timeline.json: palabras con puntuación, bloques de subtítulos, días, elementos visuales y SFX."""
import json, re, sys, unicodedata
sys.path.insert(0, "src")

DURATION = 28.0
words = json.load(open(sys.argv[1]))
SCRIPT = open("src/guion.txt", encoding="utf-8").read().split()

def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))

# Alinea cada palabra del TTS con los tokens del guion (para recuperar puntuación)
i = 0
for w in words:
    target, acc, toks = norm(w["text"]), "", []
    while norm(acc) != target:
        toks.append(SCRIPT[i]); acc += SCRIPT[i]; i += 1
    w["display"] = " ".join(toks).upper()
    w["punct"] = bool(re.search(r"[.,?!…]$", toks[-1]))

KEY = {"24 HORAS", "7", "15", "30", "DOPAMINA", "NATURAL", "ENERGÍA", "IMPARABLE", "COMBUSTIBLE",
       "PIEL", "QUEMAR", "GRASA", "CEREBRO", "SEMANA", "INSULINA", "AZÚCAR"}
for w in words:
    w["key"] = re.sub(r"[^\wÁÉÍÓÚÑ ]", "", w["display"]) in KEY

# Bloques de subtítulos: máx. 3 palabras, corte en puntuación
chunks, cur = [], []
def chars(ws): return len(" ".join(x["display"] for x in ws))
for w in words:
    is_num = w["display"].strip(",.")[0].isdigit()
    if cur and not is_num and (len(cur) >= 3 or chars(cur + [w]) > 17):
        chunks.append(cur); cur = []
    cur.append(w)
    if w["punct"]:
        chunks.append(cur); cur = []
if cur: chunks.append(cur)
subs = []
for k, c in enumerate(chunks):
    start = c[0]["start"]
    end = chunks[k + 1][0]["start"] if k + 1 < len(chunks) else c[-1]["end"] + 0.6
    subs.append({"start": start, "end": min(end, c[-1]["end"] + 0.6), "words": c})

def at(text, n=1):
    hits = [w for w in words if norm(w["text"]) == norm(text)]
    return hits[n - 1]["start"]

days = [
    {"t": 0.0, "day": 0},
    {"t": at("En", 2), "day": 1},
    {"t": at("7"), "day": 7},
    {"t": at("15"), "day": 15},
    {"t": at("30"), "day": 30},
]
# Elemento visual: id, inicio, momento del "pop" secundario (porcentaje / sello)
E = [
    ("sugar",     0.0,               at("pasa")),
    ("challenge", at("el", 1),       None),
    ("clock24",   at("En", 2),          at("24 horas")),
    ("insulin",   at("insulina"),    at("picada")),
    ("nosleep",   at("esos"),        at("de", 3)),
    ("face",      at("7"),           at("inflamación")),
    ("brain",     at("tu", 4),       at("dopamina")),
    ("liver",     at("15"),          at("hígado")),
    ("fuel",      at("grasa"),       at("combustible")),
    ("battery",   at("30"),          at("imparable")),
    ("skin",      at("piel"),        at("otra")),
    ("question",  at("Aguantarías"), at("semana")),
    ("outro",     at("Por"),         at("eso") + 0.75),
    ("cta",       26.2,              None),
]
elements = []
for k, (eid, t, pop) in enumerate(E):
    end = E[k + 1][1] if k + 1 < len(E) else DURATION
    elements.append({"id": eid, "start": round(t, 3), "end": round(end, 3), "pop": None if pop is None else round(pop, 3)})

# Verifica la regla de los 2 segundos
marks = sorted({e["start"] for e in elements} | {e["pop"] for e in elements if e["pop"] is not None} | {d["t"] for d in days})
gaps = [b - a for a, b in zip(marks, marks[1:])] + [DURATION - marks[-1]]
print("mayor hueco entre cambios visuales: %.2fs" % max(gaps))
assert max(gaps) <= 2.05, gaps

sfx = [{"type": "whoosh", "t": max(0, d["t"] - 0.18)} for d in days[1:]]
sfx += [{"type": "pop", "t": e["pop"]} for e in elements if e["pop"] is not None]
sfx += [{"type": "pop_soft", "t": e["start"] + 0.05} for e in elements if e["start"] not in [d["t"] for d in days]]
sfx += [{"type": "impact", "t": d["t"]} for d in days[1:]]

json.dump({"duration": DURATION, "fps": 30, "words": words, "subs": subs, "days": days,
           "elements": elements, "sfx": sorted(sfx, key=lambda s: s["t"])},
          open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
for e in elements: print(e)
for s in subs: print("%.2f-%.2f  %s" % (s["start"], s["end"], " ".join(w["display"] for w in s["words"])))
