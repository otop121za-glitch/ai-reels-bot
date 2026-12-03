"""ตัวละครสัตว์/มาสคอต 30 ตัว แบบแยกชิ้น (หัว 6 ท่า / ตัว / แขน) ขนาด 512 เรขาคณิตเดียวกับหุ่นยนต์ใน mascot_parts.py
ใช้ใน editor._mascot_src ด้วยคีย์ "a:<ชื่อ>" -> assets/animals/<ชื่อ>_*.png
รัน: python tools/animal_parts.py [โฟลเดอร์ปลายทาง]  (ต้องมี playwright + chromium)
"""
import asyncio
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "assets/animals"

# c=สีหลัก l=สีอ่อน(ปาก/พุง) d=สีเข้ม(หู/ลาย) ear=ทรงหู nose=จมูก/ปาก x=ของประกอบ
A = {
    "cat":      dict(c="#f6a54a", l="#fff1dc", d="#d9782a", ear="cat", nose="cat", x=["whisk", "tabby"]),
    "blackcat": dict(c="#3a3346", l="#6b6178", d="#231f2b", ear="cat", nose="cat", x=["whisk"], eye="#ffd23f"),
    "siamese":  dict(c="#f4e8d6", l="#fffaf2", d="#6a4b3a", ear="cat", nose="cat", x=["whisk", "mask"], eye="#3ba7ff"),
    "shiba":    dict(c="#e8954a", l="#fff4e6", d="#b9672a", ear="shiba", nose="dog"),
    "pug":      dict(c="#e7cfa6", l="#f6e7cc", d="#4b3a33", ear="floppy", nose="dog", x=["mask"]),
    "dalmatian": dict(c="#ffffff", l="#ffffff", d="#2c2c34", ear="floppy", nose="dog", x=["spots"]),
    "rabbit":   dict(c="#f4f1f6", l="#ffffff", d="#ffb3c7", ear="rabbit", nose="cat"),
    "bear":     dict(c="#a8714a", l="#e8c9a6", d="#7a4c2e", ear="round", nose="bear"),
    "panda":    dict(c="#ffffff", l="#ffffff", d="#25232b", ear="round", nose="bear", x=["panda"]),
    "polar":    dict(c="#eef4fb", l="#ffffff", d="#c9d6e6", ear="round", nose="bear"),
    "fox":      dict(c="#f07b2c", l="#fff3e6", d="#3b2a26", ear="fox", nose="dog", x=["foxface"]),
    "tiger":    dict(c="#f39a2e", l="#fff6ea", d="#2d2420", ear="round", nose="cat", x=["whisk", "stripes"]),
    "lion":     dict(c="#f2c25b", l="#fff3d4", d="#b8641f", ear="round", nose="cat", x=["mane"]),
    "pig":      dict(c="#ffb6c6", l="#ffd3dd", d="#f08aa3", ear="pig", nose="pig"),
    "frog":     dict(c="#71c95c", l="#d7f3c7", d="#3e8f35", ear="frog", nose="none"),
    "chick":    dict(c="#ffd84a", l="#fff2a8", d="#f2a91c", ear="tuft", nose="beak"),
    "penguin":  dict(c="#2f3a4f", l="#ffffff", d="#1d2433", ear="none", nose="beak", x=["penguin"]),
    "owl":      dict(c="#9b7653", l="#f3e2c4", d="#6b4e33", ear="owl", nose="beak", x=["owl"]),
    "duck":     dict(c="#ffffff", l="#ffffff", d="#dfe6ef", ear="tuft", nose="bill"),
    "monkey":   dict(c="#8a5a3c", l="#f2d4b0", d="#5e3c27", ear="monkey", nose="none", x=["monkeyface"]),
    "mouse":    dict(c="#b9bcc8", l="#eef0f5", d="#ffb3c7", ear="mouse", nose="cat", x=["whisk"]),
    "hamster":  dict(c="#f3c07a", l="#fff5e6", d="#e0975a", ear="smallround", nose="cat", x=["cheeks"]),
    "koala":    dict(c="#9aa3b1", l="#d9dee6", d="#5c6372", ear="koala", nose="koala"),
    "cow":      dict(c="#ffffff", l="#ffc9d4", d="#2c2c34", ear="cow", nose="cow", x=["spots", "horns"]),
    "elephant": dict(c="#a9b7c9", l="#c9d4e2", d="#8798ad", ear="elephant", nose="trunk"),
    "dino":     dict(c="#5fc08a", l="#d4f2dd", d="#2f8c5a", ear="none", nose="none", x=["spikes", "freckle"]),
    "unicorn":  dict(c="#ffffff", l="#fff6fb", d="#f6b3d6", ear="horse", nose="none", x=["unimane", "horn"]),
    "ghost":    dict(c="#f4f6ff", l="#ffffff", d="#c9cff0", ear="none", nose="none", x=["ghost"]),
    "alien":    dict(c="#9be36a", l="#d9f7c4", d="#5aa83a", ear="none", nose="none", x=["antenna"], eye="#111"),
    "sheep":    dict(c="#fff8ee", l="#fffdf8", d="#3a3340", ear="sheep", nose="none", x=["wool", "sheepface"]),
}

DEFS = '''<defs>
 <radialGradient id="hb" cx="38%" cy="30%" r="80%"><stop offset="0" stop-color="#ffffff" stop-opacity=".55"/><stop offset=".5" stop-color="{c}" stop-opacity="0"/></radialGradient>
 <filter id="ds" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="8" stdDeviation="9" flood-color="#000" flood-opacity=".35"/></filter>
</defs>'''
OL = 'stroke="#2a2230" stroke-opacity=".18" stroke-width="5"'


def wrap(a, inner):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
            f'{DEFS.format(**a)}<g filter="url(#ds)">{inner}</g></svg>')


def ears(a):
    c, d, l, e = a["c"], a["d"], a["l"], a["ear"]
    if e == "cat":
        return (f'<path d="M140 190 L150 70 L232 140Z" fill="{c}" {OL}/><path d="M372 190 L362 70 L280 140Z" fill="{c}" {OL}/>'
                f'<path d="M160 160 L164 102 L208 140Z" fill="#ffb3c7"/><path d="M352 160 L348 102 L304 140Z" fill="#ffb3c7"/>')
    if e == "fox":
        return (f'<path d="M132 200 L136 50 L236 140Z" fill="{c}" {OL}/><path d="M380 200 L376 50 L276 140Z" fill="{c}" {OL}/>'
                f'<path d="M154 160 L156 86 L208 136Z" fill="{a["d"]}"/><path d="M358 160 L356 86 L304 136Z" fill="{a["d"]}"/>')
    if e == "shiba":
        return (f'<path d="M140 196 Q140 80 168 78 Q200 90 236 140Z" fill="{c}" {OL}/><path d="M372 196 Q372 80 344 78 Q312 90 276 140Z" fill="{c}" {OL}/>'
                f'<path d="M160 160 Q162 108 176 104 Q196 116 214 140Z" fill="#fff1e2"/><path d="M352 160 Q350 108 336 104 Q316 116 298 140Z" fill="#fff1e2"/>')
    if e == "floppy":
        return (f'<ellipse cx="128" cy="236" rx="40" ry="84" fill="{d}" transform="rotate(18 128 236)" {OL}/>'
                f'<ellipse cx="384" cy="236" rx="40" ry="84" fill="{d}" transform="rotate(-18 384 236)" {OL}/>')
    if e == "rabbit":
        return (f'<ellipse cx="200" cy="80" rx="34" ry="92" fill="{c}" transform="rotate(-10 200 80)" {OL}/>'
                f'<ellipse cx="312" cy="80" rx="34" ry="92" fill="{c}" transform="rotate(10 312 80)" {OL}/>'
                f'<ellipse cx="200" cy="84" rx="16" ry="68" fill="{d}" transform="rotate(-10 200 84)"/>'
                f'<ellipse cx="312" cy="84" rx="16" ry="68" fill="{d}" transform="rotate(10 312 84)"/>')
    if e in ("round", "smallround", "koala", "mouse", "monkey"):
        r, inner, yy, xx = {"round": (44, l, 140, 158), "smallround": (32, a["d"], 146, 170), "koala": (62, "#eef0f4", 160, 138),
                            "mouse": (70, a["d"], 128, 150), "monkey": (40, l, 250, 112)}[e]
        col = a["d"] if "panda" in a.get("x", []) else c
        return (f'<circle cx="{xx}" cy="{yy}" r="{r}" fill="{col}" {OL}/><circle cx="{512 - xx}" cy="{yy}" r="{r}" fill="{col}" {OL}/>'
                f'<circle cx="{xx}" cy="{yy}" r="{int(r * .55)}" fill="{inner if "panda" not in a.get("x", []) else "#4a4652"}"/>'
                f'<circle cx="{512 - xx}" cy="{yy}" r="{int(r * .55)}" fill="{inner if "panda" not in a.get("x", []) else "#4a4652"}"/>')
    if e == "pig":
        return (f'<path d="M150 170 L156 96 L224 140Z" fill="{d}" {OL}/><path d="M362 170 L356 96 L288 140Z" fill="{d}" {OL}/>')
    if e == "cow":
        return (f'<ellipse cx="114" cy="200" rx="52" ry="24" fill="{c}" transform="rotate(-20 114 200)" {OL}/>'
                f'<ellipse cx="398" cy="200" rx="52" ry="24" fill="{c}" transform="rotate(20 398 200)" {OL}/>'
                f'<ellipse cx="116" cy="200" rx="30" ry="12" fill="#ffc9d4" transform="rotate(-20 116 200)"/>'
                f'<ellipse cx="396" cy="200" rx="30" ry="12" fill="#ffc9d4" transform="rotate(20 396 200)"/>')
    if e == "elephant":
        return (f'<ellipse cx="112" cy="246" rx="88" ry="104" fill="{c}" {OL}/><ellipse cx="400" cy="246" rx="88" ry="104" fill="{c}" {OL}/>'
                f'<ellipse cx="118" cy="248" rx="58" ry="74" fill="#f2c9d3"/><ellipse cx="394" cy="248" rx="58" ry="74" fill="#f2c9d3"/>')
    if e == "horse":
        return (f'<path d="M160 170 L170 92 L220 140Z" fill="{c}" {OL}/><path d="M352 170 L342 92 L292 140Z" fill="{c}" {OL}/>')
    if e == "sheep":
        return (f'<ellipse cx="116" cy="236" rx="48" ry="22" fill="{d}" transform="rotate(-24 116 236)"/>'
                f'<ellipse cx="396" cy="236" rx="48" ry="22" fill="{d}" transform="rotate(24 396 236)"/>')
    if e == "owl":
        return (f'<path d="M150 170 L140 92 L214 140Z" fill="{d}" {OL}/><path d="M362 170 L372 92 L298 140Z" fill="{d}" {OL}/>')
    if e == "tuft":
        return (f'<path d="M246 124 Q236 84 256 70 Q262 96 266 124Z" fill="{a["d"]}"/>'
                f'<path d="M258 124 Q268 90 290 86 Q278 104 274 126Z" fill="{a["d"]}"/>')
    if e == "frog":
        return (f'<circle cx="190" cy="150" r="54" fill="{c}" {OL}/><circle cx="322" cy="150" r="54" fill="{c}" {OL}/>'
                f'<circle cx="190" cy="150" r="38" fill="#ffffff"/><circle cx="322" cy="150" r="38" fill="#ffffff"/>')
    return ""


def head_shape(a):
    c, l, d, x = a["c"], a["l"], a["d"], a.get("x", [])
    out = ""
    if "mane" in x:
        out += "".join(f'<circle cx="{256 + 150 * __import__("math").cos(t / 12 * 6.283):.0f}" cy="{250 + 140 * __import__("math").sin(t / 12 * 6.283):.0f}" r="52" fill="{d}"/>' for t in range(12))
    if "unimane" in x:
        out += (f'<path d="M150 170 Q120 260 160 340 Q120 300 112 230 Q120 170 170 140Z" fill="#b59cff"/>'
                f'<path d="M190 128 Q130 150 140 220 Q170 160 230 140Z" fill="#7fd6ff"/><path d="M230 120 Q170 120 176 170 Q210 140 262 134Z" fill="#ffb3d9"/>')
    if "wool" in x:
        out += "".join(f'<circle cx="{px}" cy="{py}" r="46" fill="{c}" {OL}/>' for px, py in
                       [(172, 160), (226, 130), (286, 130), (340, 160), (150, 220), (362, 220), (160, 290), (352, 290), (210, 338), (302, 338)])
    if "ghost" in x:
        return out + f'<path d="M136 300 Q136 120 256 120 Q376 120 376 300 L376 390 L136 390Z" fill="{c}" {OL}/><path d="M136 300 Q136 120 256 120 Q376 120 376 300 L376 390 L136 390Z" fill="url(#hb)"/>'
    if "spikes" in x:
        out += "".join(f'<path d="M{px - 26} {py + 20} L{px} {py - 30} L{px + 26} {py + 20}Z" fill="{d}"/>' for px, py in [(196, 134), (256, 116), (316, 134)])
    if "penguin" in x:
        return out + (f'<ellipse cx="256" cy="252" rx="140" ry="128" fill="{c}" {OL}/><ellipse cx="256" cy="252" rx="140" ry="128" fill="url(#hb)"/>'
                      f'<path d="M256 220 Q196 160 160 230 Q150 330 256 362 Q362 330 352 230 Q316 160 256 220Z" fill="{l}"/>')
    out += (f'<ellipse cx="256" cy="252" rx="140" ry="128" fill="{c}" {OL}/>'
            f'<ellipse cx="256" cy="252" rx="140" ry="128" fill="url(#hb)"/>')
    if "tabby" in x:
        out += f'<g fill="{d}" opacity=".75"><path d="M236 128 Q256 170 276 128Z"/><path d="M206 136 Q222 168 236 132Z"/><path d="M306 136 Q290 168 276 132Z"/></g>'
    if "stripes" in x:
        out += (f'<g fill="{d}"><path d="M236 126 Q256 176 276 126Z"/><path d="M200 136 Q220 170 230 130Z"/><path d="M312 136 Q292 170 282 130Z"/>'
                f'<path d="M118 230 Q160 240 166 256 Q146 256 118 254Z"/><path d="M394 230 Q352 240 346 256 Q366 256 394 254Z"/>'
                f'<path d="M120 276 Q156 278 164 290 Q146 294 124 296Z"/><path d="M392 276 Q356 278 348 290 Q366 294 388 296Z"/></g>')
    if "spots" in x:
        out += f'<g fill="{d}"><ellipse cx="182" cy="176" rx="34" ry="26"/><ellipse cx="360" cy="214" rx="20" ry="16"/><ellipse cx="320" cy="160" rx="16" ry="12"/></g>'
    if "mask" in x:
        out += f'<ellipse cx="256" cy="300" rx="78" ry="58" fill="{d}" opacity=".9"/>'
    if "panda" in x:
        out += f'<g fill="{d}"><ellipse cx="200" cy="244" rx="40" ry="48" transform="rotate(-24 200 244)"/><ellipse cx="312" cy="244" rx="40" ry="48" transform="rotate(24 312 244)"/></g>'
    if "foxface" in x:
        out += f'<path d="M256 236 Q196 236 150 290 Q190 362 256 366 Q322 362 362 290 Q316 236 256 236Z" fill="{l}"/>'
    if "monkeyface" in x:
        out += f'<path d="M256 214 Q226 170 186 200 Q150 240 170 300 Q196 368 256 368 Q316 368 342 300 Q362 240 326 200 Q286 170 256 214Z" fill="{l}"/>'
    if "sheepface" in x:
        out += f'<ellipse cx="256" cy="268" rx="104" ry="98" fill="#f6e1cf"/>'
    if "owl" in x:
        out += f'<circle cx="206" cy="240" r="50" fill="{l}"/><circle cx="306" cy="240" r="50" fill="{l}"/>'
    if "horns" in x:
        out += f'<path d="M180 140 Q170 96 196 82 Q196 112 206 132Z" fill="#f1e3c6" {OL}/><path d="M332 140 Q342 96 316 82 Q316 112 306 132Z" fill="#f1e3c6" {OL}/>'
    if "horn" in x:
        out += f'<path d="M232 130 L256 34 L280 130Z" fill="#ffd36e" {OL}/><path d="M244 104 L268 92 M240 120 L272 106 M250 80 L264 72" stroke="#e0a83a" stroke-width="5"/>'
    if "antenna" in x:
        out += (f'<path d="M206 134 Q190 90 170 72" stroke="{d}" stroke-width="10" fill="none" stroke-linecap="round"/><circle cx="168" cy="68" r="16" fill="#ffd23f"/>'
                f'<path d="M306 134 Q322 90 342 72" stroke="{d}" stroke-width="10" fill="none" stroke-linecap="round"/><circle cx="344" cy="68" r="16" fill="#ffd23f"/>')
    return out


def face(a, eyes, m):
    x, nose, e = a.get("x", []), a["nose"], a.get("eye", "#221a26")
    big = a["ear"] == "frog" or "alien" in a.get("x", []) or "antenna" in x
    ey, ex = (150, 66) if a["ear"] == "frog" else (238, 50)
    out = ""
    if "cheeks" in x:
        out += f'<ellipse cx="170" cy="300" rx="44" ry="36" fill="#fff5e6"/><ellipse cx="342" cy="300" rx="44" ry="36" fill="#fff5e6"/>'
    if not nose in ("none", "trunk", "beak", "bill") and "foxface" not in x and "monkeyface" not in x and "sheepface" not in x:
        out += f'<ellipse cx="256" cy="300" rx="62" ry="44" fill="{a["l"]}"/>' if "mask" not in x and "panda" not in x else ""
    # ตา
    if eyes:
        if "antenna" in x:  # เอเลี่ยน ตาโตเฉียง
            out += (f'<ellipse cx="200" cy="246" rx="38" ry="28" transform="rotate(20 200 246)" fill="{e}"/>'
                    f'<ellipse cx="312" cy="246" rx="38" ry="28" transform="rotate(-20 312 246)" fill="{e}"/>'
                    f'<circle cx="190" cy="236" r="9" fill="#fff"/><circle cx="302" cy="236" r="9" fill="#fff"/>')
        else:
            r = 22 if big else 17
            col = e if a.get("eye") else "#221a26"
            out += "".join(f'<circle cx="{256 + s * ex}" cy="{ey}" r="{r}" fill="{col}"/>'
                           f'<circle cx="{256 + s * ex + 6}" cy="{ey - 7}" r="{r * .36:.0f}" fill="#fff"/>' for s in (-1, 1))
            if a.get("eye"):
                out += "".join(f'<ellipse cx="{256 + s * ex}" cy="{ey}" rx="5" ry="{r - 4}" fill="#1b1520"/><circle cx="{256 + s * ex + 6}" cy="{ey - 7}" r="5" fill="#fff"/>' for s in (-1, 1))
    else:
        out += "".join(f'<path d="M{256 + s * ex - 20} {ey} Q{256 + s * ex} {ey + 14} {256 + s * ex + 20} {ey}" stroke="#221a26" stroke-width="7" fill="none" stroke-linecap="round"/>' for s in (-1, 1))
    # แก้มชมพู
    out += f'<ellipse cx="170" cy="300" rx="22" ry="12" fill="#ff7aa2" opacity=".35"/><ellipse cx="342" cy="300" rx="22" ry="12" fill="#ff7aa2" opacity=".35"/>'
    if "freckle" in x:
        out += '<g fill="#2f8c5a" opacity=".5"><circle cx="160" cy="280" r="4"/><circle cx="172" cy="292" r="4"/><circle cx="352" cy="280" r="4"/><circle cx="340" cy="292" r="4"/></g>'
    # จมูก
    my = 318
    if nose == "cat":
        out += '<path d="M244 282 L268 282 L256 296Z" fill="#ff7aa2"/>'
    elif nose == "dog":
        out += '<ellipse cx="256" cy="286" rx="18" ry="12" fill="#221a26"/>'
    elif nose == "bear":
        out += '<ellipse cx="256" cy="284" rx="22" ry="14" fill="#221a26"/>'
    elif nose == "koala":
        out += '<ellipse cx="256" cy="282" rx="28" ry="36" fill="#2e2a36"/>'
        my = 334
    elif nose == "pig" or nose == "cow":
        col = a["d"] if nose == "pig" else "#ffc9d4"
        out += f'<ellipse cx="256" cy="298" rx="46" ry="32" fill="{col}" {OL}/><ellipse cx="240" cy="298" rx="7" ry="11" fill="#7a3446"/><ellipse cx="272" cy="298" rx="7" ry="11" fill="#7a3446"/>'
        my = 344
    elif nose == "trunk":
        out += f'<path d="M232 270 Q228 360 270 392 Q296 404 300 384 Q270 370 276 270Z" fill="{a["c"]}" {OL}/>'
        my = 300
    # ปาก (0 ปิด, 1 อ้าเล็ก, 2 อ้ากว้าง)
    if nose in ("beak", "bill"):
        col = "#ff9a1f" if nose == "beak" else "#ffb02e"
        w = 30 if nose == "beak" else 52
        gap = (0, 12, 26)[m]
        out += (f'<path d="M{256 - w} 282 Q256 262 {256 + w} 282 Q256 {300 if nose == "bill" else 296} {256 - w} 282Z" fill="{col}" {OL}/>'
                + (f'<path d="M{256 - w + 6} {286 + gap * .3:.0f} Q256 {300 + gap} {256 + w - 6} {286 + gap * .3:.0f}Z" fill="#7a2a2a"/>' if m else "")
                + f'<path d="M{256 - w + 4} {290 + gap} Q256 {306 + gap} {256 + w - 4} {290 + gap} Q256 {296 + gap} {256 - w + 4} {290 + gap}Z" fill="{col}" {OL}/>')
        return out
    if nose == "trunk":
        mx, my = 300, 330
    else:
        mx = 256
    if m == 0:
        if nose in ("cat", "dog", "bear", "koala"):
            out += f'<path d="M{mx - 22} {my - 8} Q{mx - 11} {my + 6} {mx} {my - 6} Q{mx + 11} {my + 6} {mx + 22} {my - 8}" stroke="#221a26" stroke-width="6" fill="none" stroke-linecap="round"/>'
        else:
            out += f'<path d="M{mx - 26} {my - 4} Q{mx} {my + 14} {mx + 26} {my - 4}" stroke="#221a26" stroke-width="6" fill="none" stroke-linecap="round"/>'
    else:
        rx, ry = (18, 12) if m == 1 else (26, 22)
        out += (f'<ellipse cx="{mx}" cy="{my + ry / 2:.0f}" rx="{rx}" ry="{ry}" fill="#4a1d2a"/>'
                f'<ellipse cx="{mx}" cy="{my + ry:.0f}" rx="{rx * .6:.0f}" ry="{ry * .45:.0f}" fill="#ff7a8f"/>')
    if "whisk" in x:
        out += ''.join(f'<path d="M{256 + s * 70} {300 + k * 12} L{256 + s * 128} {290 + k * 20}" stroke="#221a26" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/>' for s in (-1, 1) for k in (-1, 0, 1))
    return out


def head(a, eyes, m):
    return wrap(a, ears(a) + head_shape(a) + face(a, eyes, m))


def body(a):
    c, l, x = a["c"], a["l"], a.get("x", [])
    if "ghost" in x:
        return wrap(a, f'<path d="M150 512 L150 420 Q150 392 256 392 Q362 392 362 420 L362 512Z" fill="{c}" {OL}/>'
                       f'<circle cx="166" cy="428" r="24" fill="{c}"/><circle cx="346" cy="428" r="24" fill="{c}"/>')
    belly = l if l != c else a["d"]
    return wrap(a, f'<rect x="230" y="352" width="52" height="50" rx="14" fill="{c}"/>'
                   f'<path d="M150 512 L150 450 C150 410 190 392 256 392 C322 392 362 410 362 450 L362 512Z" fill="{c}" {OL}/>'
                   f'<path d="M150 512 L150 450 C150 410 190 392 256 392 C322 392 362 410 362 450 L362 512Z" fill="url(#hb)"/>'
                   f'<ellipse cx="256" cy="476" rx="58" ry="50" fill="{belly}" opacity=".9"/>'
                   f'<circle cx="166" cy="428" r="26" fill="{c}"/><circle cx="346" cy="428" r="26" fill="{c}"/>')


def arm(a):
    c, x = a["c"], a.get("x", [])
    paw = a["d"] if "panda" in x else ("#ff9a1f" if a["nose"] in ("beak", "bill") else c)
    return wrap(a, f'<rect x="234" y="246" width="44" height="132" rx="22" fill="{paw if "panda" in x else c}" {OL}/>'
                   f'<circle cx="256" cy="392" r="32" fill="{paw}" {OL}/>'
                   f'<g fill="#ffffff" opacity=".55"><circle cx="244" cy="404" r="6"/><circle cx="258" cy="408" r="6"/><circle cx="270" cy="402" r="6"/></g>')


async def main():
    import os
    from playwright.async_api import async_playwright
    os.makedirs(OUT, exist_ok=True)
    only = sys.argv[2:] or list(A)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 512, "height": 512})

        async def shot(svg, name):
            await pg.set_content(f'<html><body style="margin:0;background:transparent">{svg}</body></html>')
            await pg.screenshot(path=f"{OUT}/{name}.png", omit_background=True, clip={"x": 0, "y": 0, "width": 512, "height": 512})
        for k in only:
            a = A[k]
            for eyes in (1, 0):
                for m in (0, 1, 2):
                    await shot(head(a, eyes, m), f"{k}_head_{'o' if eyes else 'c'}{m}")
            await shot(body(a), f"{k}_body")
            await shot(arm(a), f"{k}_arm")
        await b.close()


if __name__ == "__main__":
    asyncio.run(main())
