import asyncio
import edge_tts

async def main():
    with open("bolum.txt", encoding="utf-8") as f:
        metin = f.read()
    konusma = edge_tts.Communicate(metin, "tr-TR-AhmetNeural")
    await konusma.save("ses.mp3")

asyncio.run(main())
