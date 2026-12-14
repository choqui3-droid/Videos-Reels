import asyncio, json, os, certifi
certifi.where = lambda: os.environ.get("SSL_CERT_FILE", "/root/.ccr/ca-bundle.crt")
import edge_tts
TEXT = ("Si en 2011 hubieras gastado 100 dólares en Bitcoin en lugar de comprarte unos tenis, "
"esto es lo que habría pasado con tu cuenta. "
"En 2011, comprabas exactamente 100 Bitcoins a un dólar cada uno. "
"Para 2013, tu saldo ya marcaba 100 mil dólares. "
"Pero aquí viene lo difícil: en 2014 cayó un 80 por ciento, y casi todos entraron en pánico y vendieron. "
"Si hubieras aguantado, en 2017 tu cuenta saltaba a casi 2 millones. "
"Volvió a desplomarse en 2018... pero si nunca tocaste ese dinero, "
"hoy esos mismos 100 dólares valdrían más de 9 millones de dólares. "
"La pregunta no es cuánto costaba, sino si habrías tenido los nervios de acero para no vender. "
"Porque la próxima caída... ya viene.")
async def main():
    c = edge_tts.Communicate(TEXT, "es-MX-JorgeNeural", rate="+12%", boundary="WordBoundary", proxy=os.environ.get("HTTPS_PROXY"))
    words=[]
    with open("../build/voz_raw.mp3","wb") as f:
        async for ch in c.stream():
            if ch["type"]=="audio": f.write(ch["data"])
            elif ch["type"]=="WordBoundary":
                words.append({"w":ch["text"],"s":ch["offset"]/1e7,"e":(ch["offset"]+ch["duration"])/1e7})
    json.dump(words,open("../build/words_raw.json","w"),ensure_ascii=False,indent=0)
asyncio.run(main())
