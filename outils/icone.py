"""Dessine l'icône de Notilib (notilib/donnees/notilib.png et .ico).

Une fiche de notice blanche sur fond bleu nuit : un code-barres ISBN en haut,
des lignes de texte en bas, et un « N » bleu. Relancer : python outils/icone.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

ICI = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.join(ICI, '..', 'notilib', 'donnees')
BARRE, ACCENT = (24, 35, 61), (47, 111, 237)


def dessiner(t=1024):
    im = Image.new('RGBA', (t, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    u = t / 64
    d.rounded_rectangle([2 * u, 2 * u, 62 * u, 62 * u], radius=13 * u, fill=BARRE)
    # fiche
    d.rounded_rectangle([14 * u, 9 * u, 50 * u, 55 * u], radius=4 * u, fill=(255, 255, 255))
    # code-barres
    x = 18 * u
    for i, w in enumerate([1, 1, 2, 1, 3, 1, 1, 2, 1, 1, 3, 1, 2, 1, 1, 2, 1]):
        if i % 2 == 0:
            d.rectangle([x, 13 * u, x + w * u * 0.9, 27 * u], fill=BARRE)
        x += w * u * 0.9 + 0.35 * u
        if x > 46 * u:
            break
    # lignes de notice
    for y, fin in ((33, 46), (38.5, 41), (44, 44)):
        d.rounded_rectangle([18 * u, y * u, fin * u, (y + 2.6) * u], radius=1.3 * u, fill=(200, 208, 222))
    # pastille « N »
    d.ellipse([36 * u, 38 * u, 58 * u, 60 * u], fill=ACCENT, outline=BARRE, width=int(1.5 * u))
    try:
        f = ImageFont.truetype('DejaVuSans-Bold.ttf', int(15 * u))
    except OSError:
        f = ImageFont.load_default()
    d.text((47 * u, 49.3 * u), 'N', font=f, fill='white', anchor='mm')
    return im


if __name__ == '__main__':
    im = dessiner()
    im.resize((256, 256), Image.LANCZOS).save(os.path.join(DEST, 'notilib.png'))
    im.save(os.path.join(DEST, 'notilib.ico'),
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print('ok')
