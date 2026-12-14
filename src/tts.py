import asyncio, json, sys, ssl, os
import edge_tts, edge_tts.communicate as _ec
if os.path.exists("/root/.ccr/ca-bundle.crt"):
    _ec.SSL_CTX = ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt")
TEXT = ("Esto es lo que pasa en tu cuerpo si dejas el azúcar hoy mismo. "
"En las primeras 24 horas, tu insulina cae en picada y dejas de tener esos bajones de sueño después de comer. "
"Al día 7, la inflamación de tu cara baja y tu cerebro empieza a producir más dopamina natural. "
"Al día 15, tu hígado empieza a quemar grasa acumulada como combustible real. "
"Y al día 30, tu energía es imparable y tu piel parece otra. "
"¿Aguantarías una semana sin probarlo? Por eso...")
async def main(out_mp3, out_json):
    c = edge_tts.Communicate(TEXT, "es-MX-JorgeNeural", rate="+14%", boundary="WordBoundary")
    words = []
    with open(out_mp3, "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio": f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append({"text": ch["text"], "start": ch["offset"]/1e7, "end": (ch["offset"]+ch["duration"])/1e7})
    json.dump(words, open(out_json, "w"), ensure_ascii=False, indent=1)
asyncio.run(main(sys.argv[1], sys.argv[2]))
