#!/usr/bin/env python3
"""Ersatz, falls die Original-Icons fehlen: erzeugt tools/icon/favicon.ico und tools/icon/apple-touch-icon.png
(weißer Haken auf Petrol #2F5D62). Benötigt Pillow. Die Originale liegen bereits in tools/icon/ – nur bei Bedarf ausführen.
Aufruf im Repo-Ordner: python3 tools/make_icons.py"""
import os
from PIL import Image, ImageDraw
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon")
os.makedirs(D, exist_ok=True)
def icon(n):
    s = n * 4; im = Image.new("RGBA", (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=12 * s / 64, fill="#2F5D62")
    k = s / 64
    d.line([(17 * k, 33.5 * k), (27.5 * k, 44 * k), (47 * k, 22 * k)], fill="white", width=round(8 * k), joint="curve")
    return im.resize((n, n), Image.LANCZOS)
icon(180).convert("RGB").save(os.path.join(D, "apple-touch-icon.png"))
icon(64).save(os.path.join(D, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
print("Icons erzeugt in", D)
