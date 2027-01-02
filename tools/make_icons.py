#!/usr/bin/env python3
"""Erzeugt tools/icon/favicon.ico und tools/icon/apple-touch-icon.png: vier Kästchen wie im Logo der Website. Benötigt Pillow.
Nur nötig, wenn sich das Zeichen ändert. Aufruf im Repo-Ordner: python3 tools/make_icons.py"""
import os
from PIL import Image, ImageDraw
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon")
def icon(n, rand, grund=None):
    """n Pixel Kantenlänge, rand = Anteil des Rands, grund = Hintergrund (None: durchsichtig)."""
    im = Image.new("RGBA", (n, n), grund or (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    r = round(n * rand); a = max(1, round(n * .06)); g = (n - 2 * r - a) // 2
    for i, f in enumerate(("#17795A", "#17795A", "#17795A", "#AEB7BD")):
        x, y = r + i % 2 * (g + a), r + i // 2 * (g + a); d.rectangle([x, y, x + g - 1, y + g - 1], fill=f)
    return im
icon(180, .2, "#FFFFFF").convert("RGB").save(os.path.join(D, "apple-touch-icon.png"))
bilder = [icon(n, .04) for n in (16, 32, 48)]
bilder[-1].save(os.path.join(D, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)], append_images=bilder[:-1])
print("Icons erzeugt in", D)
