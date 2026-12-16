# -*- coding: utf-8 -*-
"""Illustrations du bureau Xfce de Debian 13 (variante « bureau graphique ») pour les guides :
g01 bureau + raccourci, g02 menu réseau du tableau de bord, g03 Connexions réseau (IPv4 manuel), g04 Firefox ouvert sur le portail."""
import os
from PIL import Image, ImageDraw, ImageFont

ICI = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ICI, '..', 'images', 'terminal')
INTER = '/usr/share/fonts/opentype/inter/Inter-%s.otf'
S = ImageFont.truetype(INTER % 'Regular', 15)
SB = ImageFont.truetype(INTER % 'Bold', 15)
S13 = ImageFont.truetype(INTER % 'Regular', 13)
T = ImageFont.truetype(INTER % 'Bold', 20)
MONO = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', 15)
SYM = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 22)
BLEU = (42, 99, 205)


def etiquette(d, L, H, texte='illustration'):
    d.text((L - 10, H - 8), texte, font=S13, fill=(150, 150, 150), anchor='rb')


BUREAU = os.path.join(ICI, '..', '..', 'mcie-mail-server', 'bureau')


def fond_bureau(L, H):
    """Fond d'écran MCIE Mail (posé par mcie-bureau) + tableau de bord Xfce."""
    f = os.path.join(BUREAU, 'mcie-mail-fond-1920x1080.png')
    if os.path.exists(f):
        src = Image.open(f).convert('RGB')
        k = max(L / src.width, H / src.height)
        src = src.resize((int(src.width * k) + 1, int(src.height * k) + 1), Image.LANCZOS)
        x, y = (src.width - L) // 2, (src.height - H) // 2
        im = src.crop((x, y, x + L, y + H))
    else:
        im = Image.new('RGB', (L, H), (12, 24, 52))
    d = ImageDraw.Draw(im)
    # tableau de bord Xfce en haut
    d.rectangle([0, 0, L, 30], fill=(40, 42, 46))
    d.text((12, 15), '◆ Applications', font=SB, fill=(235, 235, 235), anchor='lm')
    d.text((L - 14, 15), 'lun. 14 déc., 09:42', font=S, fill=(235, 235, 235), anchor='rm')
    return im, d


def icone_mcie(im, x, y, nom, taille=52):
    f = os.path.join(BUREAU, 'mcie-%s-128.png' % nom)
    if os.path.exists(f):
        ic = Image.open(f).convert('RGBA').resize((taille, taille), Image.LANCZOS)
        im.paste(ic, (int(x - taille / 2), int(y)), ic)


def icone_bureau(d, x, y, titre, couleur, selection=False):
    if selection:
        d.rounded_rectangle([x - 46, y - 6, x + 46, y + 108], 6, fill=(80, 120, 200), outline=(170, 200, 255))
    d.rounded_rectangle([x - 26, y, x + 26, y + 52], 10, fill=couleur)
    d.text((x, y + 26), '@' if 'Admin' in titre[0] else ('♻' if 'Corb' in titre[0] else '⌂'), font=SYM, fill='white', anchor='mm')
    for i, l in enumerate(titre):
        d.text((x, y + 66 + i * 17), l, font=S13, fill='white', anchor='mm')


def g01():
    L, H = 1180, 700
    im, d = fond_bureau(L, H)
    icone_bureau(d, 70, 50, ['Corbeille'], (110, 110, 120))
    for i, (nom, titre) in enumerate((('admin', ['MCIE Mail Server', 'Administration']), ('webmail', ['MCIE Webmail']))):
        y = 180 + i * 150
        if i == 0:
            d.rounded_rectangle([70 - 46, y - 6, 70 + 46, y + 108], 6, fill=(80, 120, 200), outline=(170, 200, 255))
        icone_mcie(im, 70, y, nom)
        for j, l in enumerate(titre):
            d.text((70, y + 66 + j * 17), l, font=S13, fill='white', anchor='mm')
    # bulle explicative
    d.rounded_rectangle([170, 190, 640, 270], 10, fill=(255, 255, 255), outline=(0, 170, 220), width=2)
    d.text((190, 208), 'Double-clic : le navigateur ouvre', font=SB, fill=(30, 30, 30))
    d.text((190, 234), 'https://mail.inframcie.fr:10999', font=MONO, fill=(30, 30, 30))
    d.line([(118, 230), (170, 230)], fill=(0, 170, 220), width=3)
    # menu Applications ouvert : sous-menu MCIE Mail
    d.rounded_rectangle([610, 36, 850, 330], 6, fill=(250, 250, 250), outline=(180, 180, 180))
    cats = ['Accessoires', 'Bureautique', 'Internet', 'MCIE Mail', 'Multimédia', 'Paramètres', 'Système']
    for i, c in enumerate(cats):
        y = 52 + i * 38
        if c == 'MCIE Mail':
            d.rectangle([614, y - 8, 846, y + 24], fill=BLEU)
            icone_mcie(im, 634, y - 6, 'admin', 26)
        d.text((656, y + 8), c, font=SB if c == 'MCIE Mail' else S, fill='white' if c == 'MCIE Mail' else (30, 30, 30), anchor='lm')
        if c == 'MCIE Mail':
            d.text((834, y + 8), '›', font=SB, fill='white', anchor='rm')
    d.rounded_rectangle([848, 154, 1172, 330], 6, fill=(250, 250, 250), outline=(180, 180, 180))
    items = [('admin', 'MCIE Mail Server Administration'), ('webmail', 'MCIE Webmail'), ('diagnostic', 'Diagnostic MCIE Mail Server'), ('guides', 'Guides MCIE Mail')]
    for i, (n, t) in enumerate(items):
        y = 164 + i * 40
        if i == 0:
            d.rectangle([852, y - 4, 1168, y + 32], fill=(225, 236, 252))
        icone_mcie(im, 872, y, n, 28)
        d.text((894, y + 14), t, font=S, fill=(30, 30, 30), anchor='lm')
    # barre des tâches en bas
    d.rectangle([0, H - 44, L, H], fill=(40, 42, 46))
    for i, t in enumerate(['Firefox ESR — MCIE Mail Server Administration', 'Terminal']):
        d.rounded_rectangle([12 + i * 420, H - 38, 400 + i * 420, H - 6], 4, fill=(70, 74, 82) if i == 0 else (55, 58, 64))
        d.text((24 + i * 420, H - 22), t, font=S, fill=(235, 235, 235), anchor='lm')
    etiquette(d, L, H - 46, 'bureau Xfce de Debian 13 avec MCIE Mail (illustration)')
    im.save(os.path.join(OUT, 'g01-bureau-xfce.png'))


def g02():
    L, H = 1180, 560
    im, d = fond_bureau(L, H)
    # icône réseau dans le tableau de bord
    d.rectangle([L - 230, 2, L - 196, 28], fill=(70, 120, 200))
    d.text((L - 213, 15), '⇅', font=SYM, fill='white', anchor='mm')
    d.rounded_rectangle([L - 560, 34, L - 150, 330], 6, fill=(250, 250, 250), outline=(170, 170, 170))
    items = [('Réseau filaire', True), ('Connexion filaire 1 — connecté', False), ('Déconnecter', False), None,
             ('Activer le réseau', False), ('Informations sur la connexion', False), ('Modifier les connexions…', False)]
    y = 50
    for it in items:
        if it is None:
            d.line([(L - 548, y + 4), (L - 162, y + 4)], fill=(210, 210, 210)); y += 14; continue
        t, titre = it
        if t.startswith('Modifier'):
            d.rectangle([L - 556, y - 6, L - 154, y + 26], fill=BLEU)
        d.text((L - 540, y + 10), t, font=SB if titre or t.startswith('Modifier') else S,
               fill='white' if t.startswith('Modifier') else (30, 30, 30), anchor='lm')
        y += 38
    d.line([(L - 213, 30), (L - 213, 34)], fill='white')
    d.rounded_rectangle([60, 120, 560, 230], 10, fill=(255, 255, 255), outline=(215, 10, 83), width=2)
    d.text((80, 140), '1. Cliquez sur l\'icône réseau en haut à droite.', font=SB, fill=(30, 30, 30))
    d.text((80, 168), '2. Choisissez « Modifier les connexions… ».', font=SB, fill=(30, 30, 30))
    d.text((80, 196), '   (ou, dans un terminal : nm-connection-editor)', font=S, fill=(70, 70, 70))
    etiquette(d, L, H, 'menu réseau de NetworkManager dans Xfce (illustration)')
    im.save(os.path.join(OUT, 'g02-menu-reseau.png'))


def champ(d, x, y, w, val, focus=False):
    d.rounded_rectangle([x, y, x + w, y + 30], 4, fill='white', outline=BLEU if focus else (170, 170, 170), width=2 if focus else 1)
    d.text((x + 8, y + 15), val, font=MONO, fill=(20, 20, 20), anchor='lm')


def g03():
    L, H = 1180, 760
    im = Image.new('RGB', (L, H), (60, 80, 120))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = 120, 30, L - 120, H - 30
    d.rounded_rectangle([x0, y0, x1, y1], 8, fill=(246, 246, 246), outline=(120, 120, 120))
    d.rectangle([x0, y0, x1, y0 + 40], fill=(225, 225, 225))
    d.text(((x0 + x1) / 2, y0 + 20), 'Modification de Connexion filaire 1', font=SB, fill=(30, 30, 30), anchor='mm')
    d.text((x0 + 24, y0 + 62), 'Nom de la connexion', font=S, fill=(30, 30, 30), anchor='lm')
    champ(d, x0 + 200, y0 + 47, 560, 'Connexion filaire 1')
    onglets = ['Général', 'Ethernet', 'Sécurité 802.1X', 'DCB', 'Proxy', 'Paramètres IPv4', 'Paramètres IPv6']
    x = x0 + 24
    for o in onglets:
        w = d.textlength(o, font=S) + 24
        on = o == 'Paramètres IPv4'
        d.rectangle([x, y0 + 92, x + w, y0 + 122], fill='white' if on else (232, 232, 232), outline=(180, 180, 180))
        d.text((x + w / 2, y0 + 107), o, font=SB if on else S, fill=(30, 30, 30), anchor='mm')
        x += w + 2
    d.rectangle([x0 + 24, y0 + 122, x1 - 24, y1 - 70], fill='white', outline=(180, 180, 180))
    y = y0 + 145
    d.text((x0 + 44, y + 15), 'Méthode', font=SB, fill=(30, 30, 30), anchor='lm')
    d.rounded_rectangle([x0 + 200, y, x0 + 460, y + 30], 4, fill=(240, 240, 240), outline=BLEU, width=2)
    d.text((x0 + 212, y + 15), 'Manuel', font=SB, fill=(20, 20, 20), anchor='lm')
    d.text((x0 + 444, y + 15), '▾', font=SYM, fill=(60, 60, 60), anchor='mm')
    y += 50
    d.text((x0 + 44, y), 'Adresses', font=SB, fill=(30, 30, 30))
    y += 28
    d.rectangle([x0 + 44, y, x1 - 160, y + 64], fill='white', outline=(180, 180, 180))
    for i, h in enumerate(['Adresse', 'Masque de réseau', 'Passerelle']):
        d.rectangle([x0 + 44 + i * 250, y, x0 + 44 + (i + 1) * 250, y + 28], fill=(236, 236, 236), outline=(200, 200, 200))
        d.text((x0 + 54 + i * 250, y + 14), h, font=SB, fill=(40, 40, 40), anchor='lm')
    for i, v in enumerate(['192.168.1.20', '24', '192.168.1.254']):
        d.text((x0 + 54 + i * 250, y + 46), v, font=MONO, fill=(20, 20, 20), anchor='lm')
    for i, b in enumerate(['Ajouter', 'Supprimer']):
        d.rounded_rectangle([x1 - 144, y + i * 36, x1 - 44, y + 30 + i * 36], 4, fill=(240, 240, 240), outline=(170, 170, 170))
        d.text((x1 - 94, y + 15 + i * 36), b, font=S, fill=(30, 30, 30), anchor='mm')
    y += 96
    for lib, val in [('Serveurs DNS', '192.168.1.254, 1.1.1.1'), ('Domaines de recherche', 'exemple.fr'), ('Identifiant du client DHCP', '')]:
        d.text((x0 + 44, y + 15), lib, font=SB if val else S, fill=(30, 30, 30) if val else (150, 150, 150), anchor='lm')
        if val:
            champ(d, x0 + 280, y, 540, val)
        else:
            d.rounded_rectangle([x0 + 280, y, x0 + 820, y + 30], 4, fill=(235, 235, 235), outline=(200, 200, 200))
        y += 46
    d.rectangle([x0 + 44, y + 6, x0 + 60, y + 22], outline=(120, 120, 120))
    d.text((x0 + 72, y + 14), 'Nécessite l\'adressage IPv4 pour que cette connexion se termine', font=S, fill=(30, 30, 30), anchor='lm')
    for i, (t, f) in enumerate([('Annuler', False), ('Enregistrer', True)]):
        bx = x1 - 300 + i * 150
        d.rounded_rectangle([bx, y1 - 54, bx + 130, y1 - 18], 5, fill=BLEU if f else (240, 240, 240), outline=(150, 150, 150))
        d.text((bx + 65, y1 - 36), t, font=SB, fill='white' if f else (30, 30, 30), anchor='mm')
    # repères numérotés
    for n, (cx, cy) in enumerate([(x0 + 560, y0 + 84), (x0 + 480, y0 + 160), (x1 - 140, y0 + 232), (x0 + 840, y0 + 330), (x1 - 160, y1 - 36)], 1):
        d.ellipse([cx - 15, cy - 15, cx + 15, cy + 15], fill=(215, 10, 83), outline='white', width=2)
        d.text((cx, cy), str(n), font=SB, fill='white', anchor='mm')
    etiquette(d, L, H, 'Connexions réseau (nm-connection-editor), illustration')
    im.save(os.path.join(OUT, 'g03-ipv4-manuel.png'))


def g04():
    L, H = 1180, 640
    im = Image.new('RGB', (L, H), (244, 246, 251))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, L, 82], fill=(230, 232, 238))
    d.rounded_rectangle([10, 6, 380, 36], 6, fill=(250, 250, 252))
    d.text((24, 21), 'MCIE Mail Server Administration', font=S, fill=(30, 30, 30), anchor='lm')
    d.rounded_rectangle([60, 44, L - 60, 74], 14, fill='white', outline=(200, 200, 210))
    d.rectangle([80, 56, 94, 68], fill=(40, 40, 40)); d.arc([82, 48, 92, 62], 180, 360, fill=(40, 40, 40), width=2)
    d.text((104, 59), 'https://localhost:10999', font=S, fill=(30, 30, 30), anchor='lm')
    d.rectangle([0, 82, L, 110], fill=(248, 248, 250))
    d.text((16, 96), '» MCIE Mail Server :   MCIE Mail Server Administration   ·   Diagnostic   ·   Guides (PDF)', font=S13, fill=(50, 50, 50), anchor='lm')
    d.rounded_rectangle([L / 2 - 200, 170, L / 2 + 200, 470], 12, fill='white', outline=(221, 227, 236))
    d.text((L / 2 - 170, 200), 'MCIE Mail Server 2.5.2', font=T, fill=(20, 32, 46), anchor='lm')
    for i, lib in enumerate(['Identifiant', 'Mot de passe']):
        yy = 236 + i * 76
        d.text((L / 2 - 170, yy), lib, font=SB, fill=(20, 32, 46))
        d.rounded_rectangle([L / 2 - 170, yy + 24, L / 2 + 170, yy + 58], 8, fill=(244, 246, 251), outline=(221, 227, 236))
        d.text((L / 2 - 158, yy + 41), 'admin' if i == 0 else '••••••••••••••', font=S, fill=(20, 32, 46), anchor='lm')
        if i == 1:
            d.text((L / 2 + 150, yy + 41), '◉', font=SYM, fill=(93, 107, 126), anchor='mm')
    d.rounded_rectangle([L / 2 - 170, 400, L / 2 - 50, 436], 8, fill=(36, 87, 255))
    d.text((L / 2 - 110, 418), 'Se connecter', font=SB, fill='white', anchor='mm')
    d.rounded_rectangle([L / 2 + 230, 40, L - 20, 150], 10, fill=(255, 255, 255), outline=(18, 122, 61), width=2)
    d.text((L / 2 + 248, 62), 'Cadenas fermé : pas d\'alerte', font=SB, fill=(18, 122, 61))
    d.text((L / 2 + 248, 88), 'Le certificat est signé par', font=S13, fill=(40, 40, 40))
    d.text((L / 2 + 248, 108), 'l\'autorité locale MCIE, déjà', font=S13, fill=(40, 40, 40))
    d.text((L / 2 + 248, 128), 'reconnue par Firefox.', font=S13, fill=(40, 40, 40))
    etiquette(d, L, H, 'Firefox ESR à l\'ouverture de session (illustration)')
    im.save(os.path.join(OUT, 'g04-firefox-portail.png'))


if __name__ == '__main__':
    g01(); g02(); g03(); g04()
    print('illustrations bureau : 4')
