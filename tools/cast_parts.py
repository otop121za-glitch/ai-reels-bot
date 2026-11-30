"""ตัวละครแบบแยกชิ้น (หัว/ตัว/แขน) ไว้ขยับท่าทางแบบคนตอนประกอบคลิป"""
import asyncio, sys
from playwright.async_api import async_playwright
OUT = sys.argv[1] if len(sys.argv) > 1 else "."
PALETTES={
 "white":{"body":"#e9eef6","shade":"#9fb0c8","accent":"#ffd400","eye":"#3fd3ff"},
 "gold":{"body":"#f3e6cf","shade":"#b89a6a","accent":"#e8b04a","eye":"#ffc94d"},
 "cream":{"body":"#fff6ea","shade":"#d9b99a","accent":"#e2531b","eye":"#ff9a3d"},
 "blue":{"body":"#dbe8ff","shade":"#7f9ccc","accent":"#3f7bff","eye":"#7ff0ff"},
 "pink":{"body":"#ffe3ee","shade":"#cc8ca8","accent":"#ff5c8a","eye":"#ff9ec0"},
 "green":{"body":"#e2f5e2","shade":"#88b088","accent":"#2fb764","eye":"#9bffb0"},
 "dark":{"body":"#a9b1c2","shade":"#4c5568","accent":"#ff4040","eye":"#ff6060"},
}
ACCS={
 "explorer":'<path d="M120 150 Q256 20 392 150 Z" fill="#c9a46a"/><ellipse cx="256" cy="152" rx="178" ry="26" fill="#a8823f"/><rect x="140" y="128" width="232" height="16" fill="#6b4a1f"/>',
 "chef":'<g fill="#ffffff" stroke="#e6d6c4" stroke-width="4"><circle cx="200" cy="98" r="44"/><circle cx="256" cy="80" r="52"/><circle cx="312" cy="98" r="44"/><rect x="182" y="104" width="148" height="58" rx="10"/></g>',
 "crown":'<path d="M168 150 L178 80 L216 118 L256 66 L296 118 L334 80 L344 150 Z" fill="#ffcf2e" stroke="#c48a00" stroke-width="6" stroke-linejoin="round"/><circle cx="256" cy="120" r="12" fill="#e2263b"/><circle cx="206" cy="132" r="9" fill="#2f7bff"/><circle cx="306" cy="132" r="9" fill="#2fb764"/>',
 "helmet":'<path d="M128 170 C128 70 384 70 384 170 Z" fill="#6f7a52"/><rect x="118" y="160" width="276" height="22" rx="11" fill="#57603f"/><path d="M256 80 L256 165" stroke="#57603f" stroke-width="8"/>',
 "cap":'<path d="M150 160 C150 90 362 90 362 160 Z" fill="#e2263b"/><path d="M340 152 Q420 150 430 172 L340 172 Z" fill="#b51c2e"/><circle cx="256" cy="98" r="9" fill="#b51c2e"/>',
 "bow":'<g transform="translate(330 140) rotate(18)"><path d="M0 0 L-58 -36 L-58 36 Z" fill="#ff5c8a"/><path d="M0 0 L58 -36 L58 36 Z" fill="#ff5c8a"/><circle r="16" fill="#e23d6c"/></g>',
 "glasses":'<g fill="none" stroke="#ffcf2e" stroke-width="11"><circle cx="206" cy="236" r="42"/><circle cx="306" cy="236" r="42"/><path d="M248 230 Q256 222 264 230"/><path d="M164 230 L140 222"/><path d="M348 230 L372 222"/></g>',
 "tophat":'<rect x="186" y="40" width="140" height="110" rx="8" fill="#1d1d26"/><rect x="186" y="116" width="140" height="18" fill="#e2263b"/><ellipse cx="256" cy="150" rx="122" ry="18" fill="#1d1d26"/>',
}
THEMES={
 "sara":{"body":"#e9eef6","shade":"#9fb0c8","accent":"#ffd400","eye":"#3fd3ff","acc":""},
 "adeet":{"body":"#f3e6cf","shade":"#b89a6a","accent":"#e8b04a","eye":"#ffc94d",
   "acc":'<path d="M120 150 Q256 20 392 150 Z" fill="#c9a46a"/><ellipse cx="256" cy="152" rx="178" ry="26" fill="#a8823f"/><rect x="140" y="128" width="232" height="16" fill="#6b4a1f"/>'},
 "kin":{"body":"#fff6ea","shade":"#d9b99a","accent":"#e2531b","eye":"#ff9a3d",
   "acc":'<g fill="#ffffff" stroke="#e6d6c4" stroke-width="4"><circle cx="200" cy="98" r="44"/><circle cx="256" cy="80" r="52"/><circle cx="312" cy="98" r="44"/><rect x="182" y="104" width="148" height="58" rx="10"/></g>'},
}
DEFS='''<defs>
 <radialGradient id="hb" cx="38%" cy="30%" r="80%"><stop offset="0" stop-color="#ffffff"/><stop offset=".45" stop-color="{body}"/><stop offset="1" stop-color="{shade}"/></radialGradient>
 <linearGradient id="vz" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1b2740"/><stop offset="1" stop-color="#05080f"/></linearGradient>
 <linearGradient id="arm" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{shade}"/><stop offset=".45" stop-color="#ffffff"/><stop offset="1" stop-color="{shade}"/></linearGradient>
 <radialGradient id="hand" cx="38%" cy="30%" r="80%"><stop offset="0" stop-color="#ffffff"/><stop offset=".5" stop-color="{body}"/><stop offset="1" stop-color="{shade}"/></radialGradient>
 <filter id="ds" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="8" stdDeviation="9" flood-color="#000" flood-opacity=".4"/></filter>
</defs>'''
def wrap(th, inner, w=512, h=512):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{DEFS.format(**th)}<g filter="url(#ds)">{inner}</g></svg>'
def head(th, eyes, mouth):
    e=th['eye']
    mouths={0:f'<rect x="226" y="300" width="60" height="10" rx="5" fill="{e}"/>',
            1:f'<ellipse cx="256" cy="304" rx="30" ry="14" fill="#0a1020"/><ellipse cx="256" cy="308" rx="18" ry="6" fill="{e}" opacity=".8"/>',
            2:f'<ellipse cx="256" cy="308" rx="36" ry="26" fill="#0a1020"/><ellipse cx="256" cy="318" rx="22" ry="10" fill="{e}" opacity=".8"/>'}
    ey=(f'<g fill="{e}"><rect x="178" y="232" width="56" height="10" rx="5"/><rect x="278" y="232" width="56" height="10" rx="5"/></g>' if not eyes else
        f'<circle cx="206" cy="236" r="30" fill="{e}" opacity=".35"/><circle cx="306" cy="236" r="30" fill="{e}" opacity=".35"/>'
        f'<circle cx="206" cy="236" r="20" fill="{e}"/><circle cx="306" cy="236" r="20" fill="{e}"/>'
        f'<circle cx="213" cy="228" r="6" fill="#fff"/><circle cx="313" cy="228" r="6" fill="#fff"/>')
    return wrap(th, f'''<line x1="256" y1="140" x2="256" y2="100" stroke="{th['shade']}" stroke-width="12" stroke-linecap="round"/>
 <circle cx="256" cy="92" r="18" fill="{th['accent']}"/>
 <rect x="104" y="214" width="34" height="86" rx="15" fill="{th['accent']}"/><rect x="374" y="214" width="34" height="86" rx="15" fill="{th['accent']}"/>
 <rect x="128" y="140" width="256" height="226" rx="80" fill="url(#hb)"/>
 <rect x="156" y="186" width="200" height="146" rx="60" fill="url(#vz)"/>
 <path d="M176 196 Q256 180 336 196" stroke="#fff" stroke-opacity=".18" stroke-width="10" fill="none" stroke-linecap="round"/>
 {ey}{mouths[mouth]}{th['acc']}''')
def body(th):
    # ลำตัว: ไหล่โค้งกลม ปิดจุดหมุนของแขน (ไหล่อยู่ที่ y=420 x=196/316 ในกรอบ 512)
    return wrap(th, f'''<rect x="232" y="352" width="48" height="50" rx="12" fill="{th['shade']}"/>
 <path d="M150 512 L150 450 C150 410 190 392 256 392 C322 392 362 410 362 450 L362 512Z" fill="url(#hb)"/>
 <circle cx="256" cy="462" r="22" fill="{th['accent']}"/><circle cx="256" cy="462" r="10" fill="#fff" opacity=".7"/>
 <circle cx="166" cy="428" r="24" fill="{th['shade']}"/><circle cx="346" cy="428" r="24" fill="{th['shade']}"/>''')
def arm(th):
    # แขน+มือ ห้อยลงจากจุดหมุนที่กึ่งกลางภาพ (256,256) ยาว ~150
    return wrap(th, f'''<rect x="235" y="246" width="42" height="132" rx="21" fill="url(#arm)"/>
 <rect x="233" y="300" width="46" height="14" rx="7" fill="{th['accent']}"/>
 <circle cx="256" cy="396" r="34" fill="url(#hand)"/>
 <ellipse cx="230" cy="386" rx="13" ry="19" fill="url(#hand)" transform="rotate(-28 230 386)"/>
 <path d="M242 412 Q256 421 270 412" stroke="{th['shade']}" stroke-width="5" fill="none" stroke-linecap="round"/>''')
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg=await b.new_page(viewport={"width":512,"height":512})
        async def shot(svg, name):
            await pg.set_content(f'<html><body style="margin:0;background:transparent">{svg}</body></html>')
            await pg.screenshot(path=f"{OUT}/{name}.png",omit_background=True,clip={"x":0,"y":0,"width":512,"height":512})
        for t,pal in PALETTES.items():
            th={**pal,"acc":""}
            for eyes in (1,0):
                for m in (0,1,2):
                    await shot(head(th,eyes,m), f"{t}_head_{'o' if eyes else 'c'}{m}")
            await shot(body(th), f"{t}_body")
            await shot(arm(th), f"{t}_arm")
        for a,svg in ACCS.items():
            await shot(wrap(PALETTES["white"], svg), f"acc_{a}")
        await b.close()
asyncio.run(main())
