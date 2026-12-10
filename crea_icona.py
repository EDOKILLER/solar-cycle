#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Icona di «Il ciclo del Sole»: dietro, le ali arancioni e rosse del diagramma a farfalla (tre cicli,
le macchie che scendono verso l'equatore); davanti, il Sole dorato con le macchie su due fasce, Nord e Sud;
in basso, la curva dorata dei cicli di undici anni. Fondo blu notte con stelline.
© 2026 Edoardo Battistel"""
import math
import random
from PIL import Image, ImageDraw, ImageFilter

LATO = 512
S = 4


def crea(png="ciclo_sole.png", ico="ciclo_sole.ico"):
    L = LATO * S
    fondo = Image.new("RGBA", (L, L))
    d = ImageDraw.Draw(fondo)
    for y in range(L):
        u = y / L
        d.line([(0, y), (L, y)], fill=(int(12 + 14 * u), int(14 + 6 * u), int(48 - 18 * u), 255))
    maschera = Image.new("L", (L, L), 0)
    ImageDraw.Draw(maschera).rounded_rectangle([0, 0, L - 1, L - 1], radius=int(0.18 * L), fill=255)
    img = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    img.paste(fondo, (0, 0), maschera)
    vuoto = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rnd = random.Random(1755)
    for _ in range(110):
        x, y = rnd.uniform(0.05, 0.95) * L, rnd.uniform(0.05, 0.95) * L
        r = rnd.choice([1, 1, 2, 2, 3]) * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=(225, 235, 255, rnd.randint(60, 180)))

    # diagramma a farfalla: tre cicli, ciascuno con due ali (Nord e Sud) fatte di trattini
    cy = 0.47 * L
    farf = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    df = ImageDraw.Draw(farf)
    for k in range(3):
        x0 = (0.03 + 0.31 * k) * L
        larg = 0.36 * L
        for _ in range(900):
            u = rnd.random() ** 0.8                # fase del ciclo (più macchie all'inizio-metà)
            centro = (0.27 - 0.21 * u) * L          # da ~30° verso l'equatore
            lat = centro + rnd.uniform(-1, 1) * (0.085 - 0.06 * u) * L
            segno = rnd.choice((1, -1))
            x = x0 + u * larg + rnd.gauss(0, 0.004 * L)
            y = cy - segno * max(0.01 * L, lat)
            forza = math.sin(math.pi * min(1, u * 1.2)) ** 1.3
            col = (int(255), int(200 - 150 * forza), int(60 - 40 * forza), int(90 + 150 * forza))
            df.rectangle([x - 1.2 * S, y - 2.2 * S, x + 1.2 * S, y + 2.2 * S], fill=col)
    farf = farf.filter(ImageFilter.GaussianBlur(S * 0.6))
    img = Image.alpha_composite(img, Image.composite(farf, vuoto, maschera))

    # alone e disco del Sole
    sx, sy, R = 0.5 * L, cy, 0.215 * L
    alone = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    da = ImageDraw.Draw(alone)
    for k in range(30, 0, -1):
        r = R * (1 + 0.9 * k / 30)
        da.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 170, 40, 7))
    alone = alone.filter(ImageFilter.GaussianBlur(S * 10))
    img = Image.alpha_composite(img, Image.composite(alone, vuoto, maschera))
    sole = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sole)
    for k in range(60, 0, -1):                     # oscuramento al bordo
        r = R * k / 60
        t = k / 60
        ds.ellipse([sx - r, sy - r, sx + r, sy + r],
                   fill=(255, int(236 - 70 * t ** 3), int(150 - 120 * t ** 2), 255))
    # granulazione leggera
    gran = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    dg = ImageDraw.Draw(gran)
    for _ in range(900):
        a = rnd.uniform(0, 2 * math.pi)
        rr = R * math.sqrt(rnd.random()) * 0.97
        x, y = sx + rr * math.cos(a), sy + rr * math.sin(a)
        dg.ellipse([x - 2 * S, y - 2 * S, x + 2 * S, y + 2 * S], fill=(180, 90, 10, 28))
    sole = Image.alpha_composite(sole, gran)
    # macchie su due fasce, Nord e Sud (coppie con penombra e ombra)
    macchie = [(-0.55, -0.40, 0.55), (-0.30, -0.33, 0.8), (0.05, -0.37, 0.45), (0.42, -0.30, 0.6),
               (-0.48, 0.28, 0.45), (-0.12, 0.34, 0.7), (0.25, 0.27, 0.5), (0.55, 0.33, 0.4)]
    ds2 = ImageDraw.Draw(sole)
    for (fx, fy, dim) in macchie:
        x, y = sx + fx * R, sy + fy * R
        for dx, scala in ((0, 1.0), (0.09 * R, 0.55)):
            rp = 0.06 * R * dim * scala
            ds2.ellipse([x + dx - rp * 1.7, y - rp * 1.2, x + dx + rp * 1.7, y + rp * 1.2], fill=(150, 75, 20, 230))
            ds2.ellipse([x + dx - rp * 0.8, y - rp * 0.6, x + dx + rp * 0.8, y + rp * 0.6], fill=(50, 22, 10, 255))
    disco = Image.new("L", (L, L), 0)
    ImageDraw.Draw(disco).ellipse([sx - R, sy - R, sx + R, sy + R], fill=255)
    img.paste(sole, (0, 0), disco)

    # curva dei cicli: tre gobbe dorate in basso
    d = ImageDraw.Draw(img)
    punti = []
    for i in range(500):
        u = i / 499
        x = (0.07 + 0.86 * u) * L
        fase = (u * 3) % 1
        alt = [0.8, 1.0, 0.65][min(2, int(u * 3))]
        h = alt * (math.sin(math.pi * fase ** 0.75)) ** 2       # sale in fretta, scende piano
        punti.append((x, 0.935 * L - h * 0.10 * L))
    lum = Image.new("RGBA", (L, L), (0, 0, 0, 0))
    ImageDraw.Draw(lum).line(punti, fill=(255, 200, 70, 200), width=int(7 * S), joint="curve")
    lum = lum.filter(ImageFilter.GaussianBlur(S * 4))
    img = Image.alpha_composite(img, Image.composite(lum, vuoto, maschera))
    ImageDraw.Draw(img).line(punti, fill=(255, 214, 102, 255), width=int(3.2 * S), joint="curve")

    img = img.resize((LATO, LATO), Image.LANCZOS)
    img.save(png)
    img.save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return png


if __name__ == "__main__":
    print(crea())
