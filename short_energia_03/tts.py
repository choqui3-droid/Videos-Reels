import asyncio, json, os, ssl, edge_tts, edge_tts.communicate as ec
if os.path.exists('/root/.ccr/ca-bundle.crt'):
    ec.SSL_CTX = ssl.create_default_context(cafile='/root/.ccr/ca-bundle.crt')
PROXY = os.environ.get('HTTPS_PROXY')
TEXT = ("Esto es lo que pasa en tu cuerpo cada minuto después de tomarte una bebida energética. "
"A los 10 minutos, la cafeína entra en tu sangre y tu ritmo cardíaco y presión arterial empiezan a dispararse. "
"A los 20 minutos, la cafeína alcanza su punto máximo y bloquea los receptores del cansancio en tu cerebro, engañándote para que creas que tienes energía real. "
"A los 45 minutos, tu cerebro libera una oleada de dopamina y adrenalina, igual que un estimulante fuerte. "
"Pero a las 2 horas llega el golpe: el azúcar se desploma y sufres el famoso bajón energético, dejándote más agotado que antes. "
"Y tu cuerpo tarda hasta 12 horas en eliminar toda esa cafeína. "
"¿Sigues tomando una todos los días? Porque lo que le hace a tu corazón a largo plazo... te lo cuento en la parte 2.")
async def main():
    c = edge_tts.Communicate(TEXT, "es-MX-JorgeNeural", rate="+12%", boundary="WordBoundary", proxy=PROXY)
    words=[]
    with open("voz_raw.mp3","wb") as f:
        async for ch in c.stream():
            if ch["type"]=="audio": f.write(ch["data"])
            elif ch["type"]=="WordBoundary":
                words.append({"w":ch["text"],"s":ch["offset"]/1e7,"e":(ch["offset"]+ch["duration"])/1e7})
    json.dump(words,open("words_raw.json","w"),ensure_ascii=False,indent=0)
    print(len(words), words[-1])
asyncio.run(main())
