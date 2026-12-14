import ssl, certifi
import edge_tts.communicate as _ec
_ec.SSL_CTX=ssl.create_default_context(cafile="/root/.ccr/ca-bundle.crt")
import asyncio, json, edge_tts, subprocess, sys
VOICE="es-MX-JorgeNeural"; RATE="+8%"
SEGS0=[
"Esto es lo que pasa en tu cuerpo si duermes menos de 6 horas durante una sola semana.",
"En el día 1, tu amígdala cerebral se vuelve un 60 % más reactiva, haciendo que te irrites por cualquier tontería.",
"Para el día 3, tus niveles de cortisol, la hormona del estrés, se disparan y tu cuerpo empieza a acumular grasa abdominal aunque comas lo mismo.",
"Pero aquí viene lo que casi nadie sabe en el día 5: tu sistema linfático cerebral deja de limpiar las toxinas acumuladas durante el día, dejando proteínas ligadas al envejecimiento prematuro del cerebro.",
"Al llegar al día 7, tus reflejos y tu memoria funcionan exactamente igual que si tuvieras alcohol en la sangre, pero tu cerebro te engaña haciéndote creer que ya te acostumbraste.",
"Lo más peligroso es que dormir 12 horas el fin de semana no recupera el daño de la semana.",
"¿Cuántas horas dormiste anoche? Porque...",
]
SEGS=[
SEGS0[0], SEGS0[1], SEGS0[2],
"Pero aquí viene lo que casi nadie sabe en el día 5:",
"tu sistema linfático cerebral deja de limpiar las toxinas acumuladas durante el día, dejando proteínas ligadas al envejecimiento prematuro del cerebro.",
SEGS0[4],
"Lo más peligroso es que",
"dormir 12 horas el fin de semana no recupera el daño de la semana.",
"¿Cuántas horas dormiste anoche?",
"Porque...",
]
async def one(i,t):
    c=edge_tts.Communicate(t,VOICE,rate=RATE,boundary="WordBoundary")
    words=[]
    with open(f"seg{i}.mp3","wb") as f:
        async for ch in c.stream():
            if ch["type"]=="audio": f.write(ch["data"])
            elif ch["type"]=="WordBoundary":
                words.append({"t":ch["offset"]/1e7,"d":ch["duration"]/1e7,"w":ch["text"]})
    return words
async def main():
    out=[]
    for i,t in enumerate(SEGS):
        w=await one(i,t)
        d=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",f"seg{i}.mp3"]))
        out.append({"text":t,"words":w,"dur":d}); print(i,d,len(w))
    json.dump(out,open("segs.json","w"),ensure_ascii=False,indent=1)
asyncio.run(main())
