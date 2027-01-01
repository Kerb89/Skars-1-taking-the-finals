#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Disegna gli sfondi a tema Harry Potter (illustrazioni originali, SVG -> WebP 1600x900).
Uso: python scripts/sfondi_harry_potter.py   ->  assets/backgrounds/harry_potter/*.webp"""
import io, math, random
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "assets" / "backgrounds" / "harry_potter"
W, H = 1600, 900


def cielo(a, b, c):
    return f'<linearGradient id="c" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{a}"/><stop offset=".6" stop-color="{b}"/><stop offset="1" stop-color="{c}"/></linearGradient>'


def nubi(col, seed, freq=".004 .011", op=.6, idf="n"):
    return (f'<filter id="{idf}" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="{freq}" numOctaves="5" seed="{seed}"/>'
            f'<feColorMatrix values="0 0 0 0 {col[0]}  0 0 0 0 {col[1]}  0 0 0 0 {col[2]}  2.6 0 0 0 -1.05"/></filter>',
            f'<rect width="{W}" height="{H}" filter="url(#{idf})" opacity="{op}"/>')


SFOCA = '<filter id="s8" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="8"/></filter><filter id="s30" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="30"/></filter>'


def stelle(r, n, ymax):
    return "".join(f'<circle cx="{r.uniform(0,W):.0f}" cy="{r.uniform(0,ymax):.0f}" r="{r.choice([.8,1,1.3,2])}" fill="#dfe8ff" opacity="{r.uniform(.3,.95):.2f}"/>' for _ in range(n))


def luna(x, y, r, col="#e9efff"):
    return f'<circle cx="{x}" cy="{y}" r="{r*2.1}" fill="{col}" opacity=".35" filter="url(#s30)"/><circle cx="{x}" cy="{y}" r="{r}" fill="{col}"/><circle cx="{x-r*.3}" cy="{y-r*.2}" r="{r*.2}" fill="#c3cdea" opacity=".6"/><circle cx="{x+r*.35}" cy="{y+r*.3}" r="{r*.28}" fill="#c3cdea" opacity=".5"/>'


def colline(r, y, amp, col, passi=9):
    p = [(i * W / passi, y + r.uniform(-amp, amp)) for i in range(passi + 1)]
    d = f"M0 {H} L0 {p[0][1]:.0f}"
    for (x0, y0), (x1, y1) in zip(p, p[1:]):
        m = (x0 + x1) / 2
        d += f" C{m:.0f} {y0:.0f} {m:.0f} {y1:.0f} {x1:.0f} {y1:.0f}"
    return f'<path d="{d} L{W} {H} Z" fill="{col}"/>'


def torre(r, x, base, w, h, col, guglia=1.6, luci=True):
    t = base - h
    s = f'<rect x="{x-w/2:.0f}" y="{t:.0f}" width="{w}" height="{h+5}" fill="{col}"/><rect x="{x-w/2-4:.0f}" y="{t-6:.0f}" width="{w+8}" height="12" fill="{col}"/>'
    s += f'<path d="M{x-w/2-7:.0f} {t-5:.0f} L{x:.0f} {t-w*guglia:.0f} L{x+w/2+7:.0f} {t-5:.0f} Z" fill="{col}"/><path d="M{x:.0f} {t-w*guglia:.0f} v-16" stroke="{col}" stroke-width="2"/>'
    if luci:
        for k in range(int(h // 34)):
            if r.random() < .62:
                wx = x + r.choice([-w * .2, 0, w * .2])
                s += f'<path d="M{wx-3:.0f} {t+34+k*32:.0f} v-9 q3 -6 6 0 v9 Z" fill="#ffcf70" opacity="{r.uniform(.65,1):.2f}"/>'
    return s


def castello():
    r = random.Random(7)
    d, n = nubi((.45, .55, .85), 3, op=.55)
    g = "".join(torre(r, *a, "#101c3c") for a in [(560, 560, 44, 150), (1085, 565, 46, 170), (760, 540, 40, 230), (930, 545, 44, 215)])
    g += f'<rect x="490" y="480" width="670" height="150" fill="#0b1530"/>' + "".join(
        f'<path d="M{540+k*38} 540 v-22 q7 -14 14 0 v22 Z" fill="#ffcf70" opacity="{r.uniform(.5,.95):.2f}"/>' for k in range(15))
    g += "".join(torre(r, *a, "#0b1530", *b) for a, b in [((500, 620, 62, 190), (1.7,)), ((640, 600, 56, 250), (2,)), ((845, 600, 84, 330), (1.9,)),
         ((1000, 600, 58, 235), (2,)), ((1150, 620, 66, 205), (1.7,)), ((715, 600, 34, 190), (2.2,)), ((1220, 640, 40, 130), (1.8,)), ((440, 640, 38, 120), (1.9,))])
    rupe = '<path d="M300 760 C370 700 380 640 440 615 L1240 615 C1290 650 1300 700 1390 760 Z" fill="#0a1229"/>'
    lago = '<rect y="745" width="1600" height="155" fill="#13244f"/>' + "".join(
        f'<rect x="{r.uniform(380,1240):.0f}" y="{r.uniform(760,890):.0f}" width="{r.uniform(20,90):.0f}" height="2" fill="#ffcf70" opacity="{r.uniform(.1,.35):.2f}"/>' for _ in range(50)) + "".join(
        f'<rect x="{1260+r.uniform(-70,40):.0f}" y="{752+k*6}" width="{r.uniform(30,110):.0f}" height="2" fill="#dfe8ff" opacity=".4"/>' for k in range(22))
    neb = '<ellipse cx="800" cy="745" rx="760" ry="26" fill="#8fa6dc" opacity=".33" filter="url(#s30)"/>'
    return cielo("#0a1536", "#24407f", "#4c68a8") + d, stelle(r, 170, 420) + luna(1290, 170, 62) + n + colline(r, 690, 60, "#1a2f62") + rupe + g + lago + neb


def marchio():
    r = random.Random(11)
    d, n = nubi((.25, .62, .45), 21, op=.8)
    d2, n2 = nubi((.03, .07, .12), 5, ".003 .009", .8, "m")
    teschio = ('<g transform="translate(800 250)"><path d="M-120 -40 C-125 -160 125 -160 120 -40 C120 10 98 32 80 46 L74 96 C40 116 -40 116 -74 96 L-80 46 C-98 32 -120 10 -120 -40 Z" fill="#7dffb0"/>'
               '<path d="M-78 -36 q32 -32 58 2 q-6 42 -40 34 q-20 -8 -18 -36 Z M78 -36 q-32 -32 -58 2 q6 42 40 34 q20 -8 18 -36 Z M0 14 l-14 30 h28 Z" fill="#0c2a2a"/>'
               '<path d="M-52 62 v36 M-26 66 v40 M26 66 v40 M52 62 v36" stroke="#0c2a2a" stroke-width="5"/></g>')
    serpe = '<path d="M800 330 C800 420 900 400 900 460 C900 530 700 490 700 560 C700 620 860 590 850 640" fill="none" stroke="#7dffb0" stroke-width="24" stroke-linecap="round"/><path d="M832 628 l34 2 l10 34 l-22 20 l-26 -18 Z" fill="#7dffb0"/>'
    m = teschio + serpe
    tende = "".join(f'<path d="M{x} 860 l{w/2:.0f} {-h} l{w/2:.0f} {h} Z" fill="{c}"/>' for x, w, h, c in
                    sorted([(r.uniform(-40, 1560), r.uniform(90, 190), r.uniform(60, 125), r.choice(["#07101f", "#0a1629", "#091322"])) for _ in range(26)], key=lambda t: -t[2]))
    return cielo("#06102a", "#123a4c", "#1d5a55") + d + d2, stelle(r, 60, 300) + n + f'<g filter="url(#s30)" opacity=".8">{m}</g><g filter="url(#s8)" opacity=".62">{m}</g>' + n2 + f'<g filter="url(#s8)" opacity=".38">{m}</g>' + colline(r, 790, 22, "#081226") + tende + '<rect y="855" width="1600" height="45" fill="#060d1a"/>'


def quidditch():
    r = random.Random(5)
    d, n = nubi((.75, .7, .85), 8, op=.5)
    def anello(x, y, R, base, k):
        return f'<path d="M{x} {y+R} V{base}" stroke="#b08a3c" stroke-width="{9*k}"/><circle cx="{x}" cy="{y}" r="{R}" fill="none" stroke="#e0b65a" stroke-width="{9*k}"/>'
    def torrione(x, base, w, h, c):
        s = f'<path d="M{x-w*.3:.0f} {base} L{x-w*.4:.0f} {base-h} H{x+w*.4:.0f} L{x+w*.3:.0f} {base} Z" fill="#101c3c"/>'
        s += f'<path d="M{x-w/2:.0f} {base-h} h{w} l-8 {-h*.3:.0f} h{-(w-16)} Z" fill="{c}"/><path d="M{x-w/2:.0f} {base-h*1.3:.0f} L{x} {base-h*1.62:.0f} L{x+w/2:.0f} {base-h*1.3:.0f} Z" fill="{c}"/>'
        return s + f'<path d="M{x} {base-h*1.62:.0f} v-34 l26 10 l-26 10" fill="{c}" stroke="{c}" stroke-width="3"/>'
    col = ["#5a2030", "#64561f", "#22406f", "#1f5240"]
    st = "".join(torrione(60 + k * 148, 700 - 22 * math.sin(k / 10 * math.pi), 104, 130 + (k % 3) * 24, col[k % 4]) for k in range(11))
    def scopa(x, y, s, v):
        return f'<g transform="translate({x} {y}) scale({s*v} {s}) rotate(-10)" fill="#0a1229"><path d="M-60 6 L70 0" stroke="#0a1229" stroke-width="5"/><path d="M-60 6 l-46 -12 l6 12 l-8 14 Z"/><path d="M-10 2 C-14 -26 6 -44 26 -40 L34 -28 L20 -20 L16 2 Z"/><circle cx="36" cy="-44" r="11"/><path d="M4 -34 C-26 -40 -50 -22 -78 -26 C-50 -6 -24 -6 -6 -6 Z"/></g>'
    boc = '<circle cx="1010" cy="250" r="26" fill="#ffd76a" opacity=".7" filter="url(#s8)"/><circle cx="1010" cy="250" r="10" fill="#ffe08a"/><path d="M1002 246 q-30 -26 -56 -14 q24 6 54 22 Z M1018 246 q30 -26 56 -14 q-24 6 -54 22 Z" fill="#fff1c0" opacity=".85"/>'
    return cielo("#132457", "#4a4f8a", "#b07a72") + d, n + colline(r, 600, 50, "#2a3466") + st + '<path d="M0 690 Q800 640 1600 690 V900 H0 Z" fill="#1c3b3c"/><path d="M200 900 Q800 690 1400 900" fill="none" stroke="#d9e2ef" stroke-opacity=".25" stroke-width="5"/>' + anello(300, 360, 62, 850, 1.1) + anello(440, 250, 66, 870, 1.2) + anello(590, 390, 60, 850, 1.1) + scopa(1180, 330, 1.15, 1) + scopa(820, 180, .6, -1) + scopa(1420, 210, .5, 1) + boc


def sala():
    r = random.Random(9)
    d, n = nubi((.4, .45, .8), 14, op=.5)
    arco = lambda x, y, w, h, c, o=1: f'<path d="M{x-w/2} {y} V{y-h*.6:.0f} Q{x-w/2} {y-h*.9:.0f} {x} {y-h} Q{x+w/2} {y-h*.9:.0f} {x+w/2} {y-h*.6:.0f} V{y} Z" fill="{c}" opacity="{o}"/>'
    muri = '<path d="M0 0 L0 900 L520 640 L520 330 Z" fill="#0e1938"/><path d="M1600 0 L1600 900 L1080 640 L1080 330 Z" fill="#0e1938"/><path d="M520 330 L800 180 L1080 330 V640 H520 Z" fill="#13214a"/>'
    fin = arco(800, 600, 150, 330, "#4f6fb8", .85) + arco(660, 600, 74, 230, "#3f5ca0", .8) + arco(940, 600, 74, 230, "#3f5ca0", .8)
    fin += '<path d="M800 275 V600 M762 330 V600 M838 330 V600 M725 450 H875 M725 525 H875" stroke="#13214a" stroke-width="6"/>'
    for k, x in enumerate([90, 235, 350, 440]):
        f = 1 - k * .2
        for xx in (x, W - x):
            fin += arco(xx, 560 + 90 * f, 78 * f, 400 * f, "#3a5494", .6)
    tavoli = "".join(f'<path d="M{a} 645 h{14} L{c+46} 900 H{c-46} Z" fill="#241d30"/>' for a, c in [(610, 130), (725, 560), (865, 1040), (980, 1470)])
    cand = ""
    for _ in range(95):
        z = r.uniform(.3, 1.25); x = r.uniform(30, 1570); y = r.uniform(60, 480)
        cand += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{20*z:.0f}" fill="#ffb84d" opacity=".34" filter="url(#s8)"/><rect x="{x-3*z:.1f}" y="{y+6*z:.1f}" width="{6*z:.1f}" height="{34*z:.1f}" fill="#e9dcc0"/><ellipse cx="{x:.0f}" cy="{y:.0f}" rx="{3*z:.1f}" ry="{7*z:.1f}" fill="#ffe3a0"/>'
    return cielo("#0a1434", "#1a2d66", "#26417c") + d, stelle(r, 200, 330) + n + '<path d="M520 640 H1080 L1600 900 H0 Z" fill="#151f40"/>' + muri + fin + tavoli + cand


def viadotto():
    r = random.Random(3)
    d, n = nubi((.7, .76, .9), 30, op=.55)
    archi = "".join(f'<path d="M{20+k*118} 900 V560 a42 42 0 0 1 84 0 V900 Z" fill="#1c3566"/>' for k in range(-1, 15))
    ponte = '<rect y="470" width="1600" height="430" fill="#0f1b3a"/>' + archi + '<rect y="462" width="1600" height="14" fill="#16264f"/>'
    car = "".join(f'<rect x="{300+k*190}" y="404" width="178" height="52" rx="5" fill="#5c1f2b"/>' + "".join(f'<rect x="{316+k*190+j*40}" y="416" width="25" height="18" fill="#ffd17a"/>' for j in range(4)) + f'<circle cx="{335+k*190}" cy="458" r="7" fill="#0a1020"/><circle cx="{440+k*190}" cy="458" r="7" fill="#0a1020"/>' for k in range(4))
    loc = '<rect x="1064" y="392" width="62" height="64" fill="#6b2030"/><rect x="1120" y="410" width="150" height="40" rx="18" fill="#6b2030"/><rect x="1232" y="384" width="17" height="30" fill="#0a1020"/><rect x="1170" y="398" width="20" height="14" fill="#c79a3c"/>' + "".join(f'<circle cx="{x}" cy="454" r="{q}" fill="#0a1020"/>' for x, q in [(1092, 9), (1140, 14), (1178, 14), (1216, 14), (1254, 8)])
    fumo = "".join(f'<circle cx="{1240-k*34+r.uniform(-8,8):.0f}" cy="{366-k*9+r.uniform(-12,12):.0f}" r="{18+k*3.4:.0f}" fill="#dfe6f5" opacity="{max(.08,.5-k*.022):.2f}" filter="url(#s8)"/>' for k in range(20))
    return cielo("#14264f", "#48639c", "#93a3c4") + d, n + colline(r, 380, 90, "#2b457e") + colline(r, 450, 60, "#213868") + ponte + fumo + car + loc + colline(r, 850, 25, "#0a142c")


def foresta():
    r = random.Random(13)
    s = luna(800, 250, 80, "#dce8ff")
    for liv, (col, n, wmin, wmax) in enumerate([("#35548f", 30, 10, 22), ("#213a6c", 22, 18, 36), ("#101e40", 15, 32, 64), ("#070e22", 9, 60, 110)]):
        for k in range(n):
            x = (k + r.uniform(.1, .9)) * W / n; w = r.uniform(wmin, wmax)
            if liv == 3 and 420 < x < 1180: continue
            s += f'<path d="M{x-w*.8:.0f} 900 C{x-w*.4:.0f} 700 {x-w*.5:.0f} 300 {x-w*.35+r.uniform(-15,15):.0f} 0 h{w*.7:.0f} C{x+w*.5:.0f} 300 {x+w*.3:.0f} 700 {x+w*.9:.0f} 900 Z" fill="{col}"/>'
            for _ in range(4):
                y = r.uniform(30, 420); v = r.choice([-1, 1]); L = r.uniform(60, 190)
                s += f'<path d="M{x:.0f} {y:.0f} q{v*L*.5:.0f} {-L*.1:.0f} {v*L:.0f} {-L*.55:.0f} M{x+v*L*.5:.0f} {y-L*.16:.0f} q{v*L*.25:.0f} {L*.05:.0f} {v*L*.5:.0f} {-L*.02:.0f}" fill="none" stroke="{col}" stroke-width="{max(2,w*.13):.1f}" stroke-linecap="round"/>'
        s += f'<ellipse cx="800" cy="{760-liv*10}" rx="1000" ry="70" fill="#a9c2f2" opacity="{.28-liv*.05:.2f}" filter="url(#s30)"/>'
    s += "".join(f'<circle cx="{r.uniform(380,1220):.0f}" cy="{r.uniform(330,760):.0f}" r="{r.uniform(2,5):.1f}" fill="#d6f0ff" opacity="{r.uniform(.5,1):.2f}"/>' for _ in range(46))
    return cielo("#16285a", "#3c5c9c", "#7f9ccd"), s + '<path d="M0 850 Q800 800 1600 850 V900 H0 Z" fill="#060c1d"/>'


SCENE = {"castello": castello, "marchio": marchio, "quidditch": quidditch, "sala_grande": sala, "viadotto": viadotto, "foresta": foresta}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": W, "height": H})
        for nome, f in SCENE.items():
            defs, corpo = f()
            pg.set_content(f'<body style="margin:0;background:#0a1430"><svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><defs>{defs}{SFOCA}</defs><rect width="{W}" height="{H}" fill="url(#c)"/>{corpo}</svg>')
            im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
            im.save(OUT / f"{nome}.webp", quality=80, method=6)
            print(nome, (OUT / f"{nome}.webp").stat().st_size // 1024, "KB")
        b.close()
