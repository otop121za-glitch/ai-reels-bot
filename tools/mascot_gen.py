import asyncio, sys
from playwright.async_api import async_playwright
# robot presenter, 3D-ish shading with gradients. accessory per page
THEMES={
 "sara":{"body":"#e9eef6","shade":"#9fb0c8","accent":"#ffd400","eye":"#3fd3ff","acc":""},
 "adeet":{"body":"#f3e6cf","shade":"#b89a6a","accent":"#e8b04a","eye":"#ffc94d",
   "acc":'<path d="M120 150 Q256 20 392 150 Z" fill="#c9a46a"/><ellipse cx="256" cy="152" rx="178" ry="26" fill="#a8823f"/><rect x="140" y="128" width="232" height="16" fill="#6b4a1f"/>'},
 "kin":{"body":"#fff6ea","shade":"#d9b99a","accent":"#e2531b","eye":"#ff9a3d",
   "acc":'<g fill="#ffffff" stroke="#e6d6c4" stroke-width="4"><circle cx="200" cy="98" r="44"/><circle cx="256" cy="80" r="52"/><circle cx="312" cy="98" r="44"/><rect x="182" y="104" width="148" height="58" rx="10"/></g>'},
}
def svg(t, eyes, mouth):
    th=THEMES[t]
    mouths={0:'<rect x="226" y="300" width="60" height="10" rx="5" fill="{e}"/>',
            1:'<ellipse cx="256" cy="304" rx="30" ry="14" fill="#0a1020"/><ellipse cx="256" cy="308" rx="18" ry="6" fill="{e}" opacity=".8"/>',
            2:'<ellipse cx="256" cy="308" rx="36" ry="26" fill="#0a1020"/><ellipse cx="256" cy="318" rx="22" ry="10" fill="{e}" opacity=".8"/>'}
    eye = ('<g fill="{e}"><rect x="178" y="232" width="56" height="10" rx="5"/><rect x="278" y="232" width="56" height="10" rx="5"/></g>' if not eyes else
           '<g><circle cx="206" cy="236" r="30" fill="{e}" opacity=".35"/><circle cx="306" cy="236" r="30" fill="{e}" opacity=".35"/>'
           '<circle cx="206" cy="236" r="20" fill="{e}"/><circle cx="306" cy="236" r="20" fill="{e}"/>'
           '<circle cx="213" cy="228" r="6" fill="#fff"/><circle cx="313" cy="228" r="6" fill="#fff"/></g>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
<defs>
 <radialGradient id="hb" cx="38%" cy="30%" r="80%"><stop offset="0" stop-color="#ffffff"/><stop offset=".45" stop-color="{th['body']}"/><stop offset="1" stop-color="{th['shade']}"/></radialGradient>
 <linearGradient id="vz" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1b2740"/><stop offset="1" stop-color="#05080f"/></linearGradient>
 <radialGradient id="bd" cx="40%" cy="25%" r="90%"><stop offset="0" stop-color="#ffffff"/><stop offset=".5" stop-color="{th['body']}"/><stop offset="1" stop-color="{th['shade']}"/></radialGradient>
 <filter id="ds" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="10" stdDeviation="12" flood-color="#000" flood-opacity=".45"/></filter>
</defs>
<g filter="url(#ds)">
 <!-- body -->
 <path d="M150 512 C150 420 190 390 256 390 C322 390 362 420 362 512Z" fill="url(#bd)"/>
 <circle cx="256" cy="450" r="22" fill="{th['accent']}"/><circle cx="256" cy="450" r="10" fill="#fff" opacity=".7"/>
 <rect x="232" y="352" width="48" height="46" rx="12" fill="{th['shade']}"/>
 <!-- antenna -->
 <line x1="256" y1="140" x2="256" y2="100" stroke="{th['shade']}" stroke-width="12" stroke-linecap="round"/>
 <circle cx="256" cy="92" r="18" fill="{th['accent']}"/>
 <!-- ears -->
 <rect x="104" y="214" width="34" height="86" rx="15" fill="{th['accent']}"/><rect x="374" y="214" width="34" height="86" rx="15" fill="{th['accent']}"/>
 <!-- head -->
 <rect x="128" y="140" width="256" height="226" rx="80" fill="url(#hb)"/>
 <rect x="156" y="186" width="200" height="146" rx="60" fill="url(#vz)"/>
 <path d="M176 196 Q256 180 336 196" stroke="#fff" stroke-opacity=".18" stroke-width="10" fill="none" stroke-linecap="round"/>
 {eye.format(e=th['eye'])}
 {mouths[mouth].format(e=th['eye'])}
 {th['acc']}
</g></svg>'''
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path="/usr/bin/google-chrome")
        pg=await b.new_page(viewport={"width":512,"height":512})
        for t in THEMES:
            for eyes in (1,0):
                for m in (0,1,2):
                    await pg.set_content(f'<html><body style="margin:0;background:transparent">{svg(t,eyes,m)}</body></html>')
                    await pg.screenshot(path=f"{t}_{'o' if eyes else 'c'}{m}.png",omit_background=True,clip={"x":0,"y":0,"width":512,"height":512})
        await b.close()
asyncio.run(main())
