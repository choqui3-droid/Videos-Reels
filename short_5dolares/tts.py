# Voz en off: edge-tts es-MX-JorgeNeural, rate +10%, pitch +2Hz en frases de impacto
import ssl, json, asyncio, subprocess
import edge_tts, edge_tts.communicate as _ec
_ec.SSL_CTX = ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt")  # CA del proxy del entorno
VOICE, RATE = "es-MX-JorgeNeural", "+10%"
SEGS = [  # (acto, texto, pitch)
 (1, "¿Ves esos 5 dólares que gastas todos los días sin pensarlo?", "+0Hz"),
 (1, "Un café, un snack o una app que ni usas... parecen inofensivos, pero son una trampa silenciosa.", "+0Hz"),
 (2, "Multiplícalo: son 150 dólares al mes.", "+2Hz"),
 (2, "En un año, acabas de quemar 1,800 dólares que nunca vas a volver a ver.", "+2Hz"),
 (3, "Muchos dicen: ok, mejor los guardo en el banco.", "+0Hz"),
 (3, "Error.", "+2Hz"),
 (3, "La inflación se come el 4 % de tu dinero cada año mientras duermes, haciéndolo valer cada vez menos.", "+0Hz"),
 (4, "Pero mira qué pasa si activas el interés compuesto al 10 % anual.", "+2Hz"),
 (4, "En 10 años ya tienes 31 mil dólares, aunque tú solo pusiste 18 mil.", "+0Hz"),
 (5, "En 20 años, la bola de nieve se vuelve imparable y tu cuenta salta a 114 mil dólares.", "+2Hz"),
 (5, "Y al año 25, esos miserables 5 dólares diarios se transforman en más de 215 mil dólares, donde el 75 % es dinero gratis generado por los intereses.", "+2Hz"),
 (6, "No te falta suerte para tener dinero, te sobran fugas invisibles.", "+0Hz"),
 (6, "Porque...", "+0Hz"),
]
async def one(i, t, p):
    c = edge_tts.Communicate(t, VOICE, rate=RATE, pitch=p, boundary="WordBoundary")
    words = []
    with open(f"seg{i}.mp3", "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio": f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append({"t": ch["offset"] / 1e7, "d": ch["duration"] / 1e7, "w": ch["text"]})
    return words
async def main():
    out = []
    for i, (a, t, p) in enumerate(SEGS):
        w = await one(i, t, p)
        d = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"seg{i}.mp3"]))
        out.append({"act": a, "text": t, "pitch": p, "words": w, "dur": d})
        print(i, a, round(d, 2), round(w[-1]["t"] + w[-1]["d"] - w[0]["t"], 2), [x["w"] for x in w if any(c.isdigit() for c in x["w"])])
    json.dump(out, open("segs.json", "w"), ensure_ascii=False, indent=1)
asyncio.run(main())
