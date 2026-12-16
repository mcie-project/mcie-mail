# -*- coding: utf-8 -*-
"""Thème « high-tech » de l'ISO MCIE Mail : fonds du menu de démarrage (BIOS isolinux 640x480,
UEFI GRUB 1024x768) et bandeau de l'installateur graphique Debian (800x75). Sortie : iso-kit/mcie/theme/."""
import math, os, random, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ICI = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, '..', '..', 'iso-kit', 'mcie', 'theme')
os.makedirs(OUT, exist_ok=True)
VERSION = '2.5.2'
INTER = '/usr/share/fonts/opentype/inter/Inter-%s.otf'
MONO = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'
CYAN, BLEU, ROUGE = (0, 212, 255), (36, 87, 255), (215, 10, 83)


def f(poids, t):
    return ImageFont.truetype(INTER % poids, int(t))


def fond(L, H, graine=7):
    """Dégradé nuit + grille + pistes de circuit imprimé lumineuses."""
    im = Image.new('RGB', (L, H))
    d = ImageDraw.Draw(im)
    cx, cy = L * 0.72, H * 0.18
    for y in range(H):
        for x in range(0, L, 4):
            r = math.hypot(x - cx, (y - cy) * 1.3) / max(L, H)
            k = max(0.0, 1 - r * 1.25)
            d.line([(x, y), (x + 3, y)], fill=(int(6 + 18 * k), int(12 + 34 * k), int(28 + 70 * k)))
    calque = Image.new('RGBA', (L, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(calque)
    pas = max(16, L // 40)
    for x in range(0, L, pas):
        g.line([(x, 0), (x, H)], fill=(60, 130, 255, 18))
    for y in range(0, H, pas):
        g.line([(0, y), (L, y)], fill=(60, 130, 255, 18))
    rnd = random.Random(graine)
    pistes = Image.new('RGBA', (L, H), (0, 0, 0, 0))
    p = ImageDraw.Draw(pistes)
    w = max(1, L // 400)
    for _ in range(22):
        x, y = rnd.randrange(0, L // pas) * pas, rnd.randrange(0, H // pas) * pas
        pts = [(x, y)]
        for _ in range(rnd.randint(2, 5)):
            dx, dy = rnd.choice([(1, 0), (0, 1), (1, 1), (-1, 0), (0, -1), (1, -1)])
            n = rnd.randint(2, 7) * pas
            x, y = x + dx * n, y + dy * n
            pts.append((x, y))
        col = CYAN if rnd.random() < 0.6 else (90, 120, 255)
        p.line(pts, fill=col + (150,), width=w, joint='curve')
        ex, ey = pts[-1]
        rr = w * 3
        p.ellipse([ex - rr, ey - rr, ex + rr, ey + rr], outline=col + (220,), width=w)
    halo = pistes.filter(ImageFilter.GaussianBlur(w * 4))
    im = Image.alpha_composite(im.convert('RGBA'), calque)
    im = Image.alpha_composite(im, halo)
    im = Image.alpha_composite(im, pistes)
    return im


def hexagone(d, cx, cy, r, couleur, largeur):
    pts = [(cx + r * math.cos(math.radians(60 * i + 30)), cy + r * math.sin(math.radians(60 * i + 30))) for i in range(6)]
    d.polygon(pts, outline=couleur, width=largeur)


def embleme(im, cx, cy, r):
    """Hexagone lumineux + enveloppe + bouclier : « messagerie protégée »."""
    c = Image.new('RGBA', im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    w = max(2, int(r / 14))
    hexagone(d, cx, cy, r, CYAN + (255,), w)
    hexagone(d, cx, cy, r * 0.8, (90, 120, 255, 160), max(1, w // 2))
    ew, eh = r * 0.95, r * 0.62
    x0, y0 = cx - ew / 2, cy - eh / 2 - r * 0.08
    d.rounded_rectangle([x0, y0, x0 + ew, y0 + eh], max(2, int(r / 12)), outline=(255, 255, 255, 255), width=w)
    d.line([(x0 + w, y0 + w), (cx, y0 + eh * 0.58), (x0 + ew - w, y0 + w)], fill=(255, 255, 255, 255), width=w, joint='curve')
    # petit bouclier rouge en bas à droite
    sx, sy, s = cx + r * 0.42, cy + r * 0.34, r * 0.36
    d.polygon([(sx - s / 2, sy - s / 2), (sx + s / 2, sy - s / 2), (sx + s / 2, sy), (sx, sy + s * 0.62), (sx - s / 2, sy)], fill=ROUGE + (255,), outline=(255, 255, 255, 255))
    d.line([(sx - s * 0.2, sy - s * 0.02), (sx - s * 0.03, sy + s * 0.16), (sx + s * 0.24, sy - s * 0.24)], fill=(255, 255, 255, 255), width=max(1, w - 1))
    halo = c.filter(ImageFilter.GaussianBlur(r / 6))
    im.alpha_composite(halo)
    im.alpha_composite(c)


def puce(d, x, y, texte, police, h):
    w = d.textlength(texte, font=police) + h
    d.rounded_rectangle([x, y, x + w, y + h], h // 2, fill=(10, 30, 60, 210), outline=CYAN + (170,), width=max(1, h // 18))
    d.text((x + w / 2, y + h / 2), texte, font=police, fill=(210, 240, 255, 255), anchor='mm')
    return x + w + h * 0.35


def ecran(L, H, nom, menu_haut, menu_bas):
    """Fond du menu de démarrage : en-tête (application + Debian), zone sombre pour le menu, pied explicatif."""
    k = L / 640
    im = fond(L, H)
    voile = Image.new('RGBA', im.size, (0, 0, 0, 0))
    vd = ImageDraw.Draw(voile)
    vd.rectangle([0, 0, L, 124 * k], fill=(4, 10, 24, 170))
    vd.rectangle([0, H - 72 * k, L, H], fill=(4, 10, 24, 170))
    im.alpha_composite(voile)
    embleme(im, int(52 * k), int(56 * k), int(36 * k))
    d = ImageDraw.Draw(im)
    d.text((100 * k, 28 * k), 'MCIE Mail', font=f('Bold', 30 * k), fill=(255, 255, 255))
    d.text((102 * k, 66 * k), 'ISO %s  ·  MCIE Mail Server + MCIE Webmail' % VERSION, font=f('Regular', 12.5 * k), fill=(150, 215, 255))
    # bloc Debian 13 à droite
    d.text((L - 22 * k, 26 * k), 'debian', font=f('Bold', 28 * k), fill=ROUGE, anchor='ra')
    d.text((L - 22 * k, 62 * k), '13 « trixie » · net install', font=f('Regular', 12 * k), fill=(255, 190, 210), anchor='ra')
    d.line([(22 * k, 100 * k), (L - 22 * k, 100 * k)], fill=CYAN, width=max(1, int(k)))
    d.text((22 * k, 108 * k), 'Postfix · Dovecot · Rspamd · ClamAV · fail2ban · nftables  —  administration web et webmail',
           font=f('Regular', 10.5 * k), fill=(170, 200, 230))
    # zone du menu : panneau sombre translucide (le chargeur affiche sa liste par-dessus)
    pan = Image.new('RGBA', im.size, (0, 0, 0, 0))
    pd = ImageDraw.Draw(pan)
    pd.rounded_rectangle([menu_haut[0], menu_haut[1], menu_bas[0], menu_bas[1]], int(10 * k), fill=(3, 8, 20, 185), outline=CYAN + (110,), width=max(1, int(k)))
    im.alpha_composite(pan)
    # pied : 3 étapes expliquées
    y = H - 62 * k
    pol = f('Bold', 10 * k)
    x = 22 * k
    for t in ['① Debian 13', '② Serveur ou bureau', '③ Domaine + admin', '④ https://IP:10999']:
        x = puce(d, x, y, t, pol, int(20 * k))
    d.text((22 * k, H - 30 * k), 'Entrée : installer   ·   ↑ ↓ : choisir   ·   aucun disque n\'est effacé sans votre accord',
           font=f('Regular', 10 * k), fill=(150, 170, 200))
    d.text((L - 22 * k, H - 30 * k), 'MARTINS CIE', font=f('Bold', 10 * k), fill=(110, 140, 190), anchor='ra')
    im.convert('RGB').save(os.path.join(OUT, nom), optimize=False)


def bandeau(L=800, H=75, sombre=False):
    im = fond(L, H, graine=3)
    voile = Image.new('RGBA', im.size, (0, 0, 0, 0))
    ImageDraw.Draw(voile).rectangle([0, 0, L, H], fill=(4, 10, 24, 150))
    im.alpha_composite(voile)
    embleme(im, 40, H // 2, 26)
    d = ImageDraw.Draw(im)
    d.text((80, 14), 'MCIE Mail %s' % VERSION, font=f('Bold', 24), fill='white')
    d.text((82, 46), 'Debian 13 · MCIE Mail Server (administration) + MCIE Webmail (messagerie web)', font=f('Regular', 11.5), fill=(150, 215, 255))
    d.text((L - 16, 14), 'debian', font=f('Bold', 24), fill=ROUGE, anchor='ra')
    d.text((L - 16, 46), '13 « trixie »', font=f('Regular', 11.5), fill=(255, 190, 210), anchor='ra')
    d.line([(0, H - 2), (L, H - 2)], fill=CYAN, width=2)
    im.convert('RGB').save(os.path.join(OUT, 'bandeau-installateur.png'), optimize=False)


if __name__ == '__main__':
    # isolinux (BIOS) : 640x480, liste du menu entre y≈150 et y≈405 (Debian : vshift 12, 16 px par ligne, largeur 80 colonnes)
    ecran(640, 480, 'fond-640x480.png', (20, 130), (620, 400))
    # GRUB (UEFI) : 1024x768 ; le menu GRUB est centré
    ecran(1024, 768, 'fond-1024x768.png', (176, 205), (848, 640))
    bandeau()
    print('thème ISO :', sorted(os.listdir(OUT)))


def fond_ecran(L=1920, H=1080, hote='mail.inframcie.fr', nom='mcie-mail-fond-1920x1080.png', sortie=None):
    """Fond d'écran du bureau Xfce, dans l'esprit du menu de démarrage de l'ISO (contenu dans la zone 4:3 centrale)."""
    k = H / 1080
    im = fond(L, H, graine=11)
    voile = Image.new('RGBA', im.size, (0, 0, 0, 0))
    vd = ImageDraw.Draw(voile)
    vd.rectangle([0, 0, L, H], fill=(4, 10, 24, 105))
    vd.rectangle([0, H - 120 * k, L, H], fill=(4, 10, 24, 150))
    im.alpha_composite(voile)
    x0 = (L - H * 4 / 3) / 2 + 150 * k
    pan0 = Image.new('RGBA', im.size, (0, 0, 0, 0))
    ImageDraw.Draw(pan0).rounded_rectangle([x0 - 40 * k, 170 * k, L - (L - H * 4 / 3) / 2 - 10 * k, 760 * k], int(28 * k), fill=(3, 8, 20, 150))
    im.alpha_composite(pan0.filter(ImageFilter.GaussianBlur(18 * k)))          # zone sûre 4:3, marge pour les icônes du bureau
    cx, cy = x0 + 150 * k, 330 * k
    embleme(im, int(cx), int(cy), int(118 * k))
    d = ImageDraw.Draw(im)
    tx = cx + 175 * k
    d.text((tx, cy - 112 * k), 'MCIE Mail', font=f('Bold', 112 * k), fill=(255, 255, 255))
    d.text((tx + 4 * k, cy + 22 * k), 'MCIE Mail Server  ·  MCIE Webmail  ·  Debian 13', font=f('Regular', 34 * k), fill=(150, 215, 255))
    d.text((tx + 4 * k, cy + 70 * k), hote, font=f('Bold', 30 * k), fill=CYAN)
    xr = L - (L - H * 4 / 3) / 2 - 40 * k
    d.text((xr, 70 * k), 'debian', font=f('Bold', 56 * k), fill=ROUGE, anchor='ra')
    d.text((xr, 138 * k), '13 « trixie »', font=f('Regular', 24 * k), fill=(255, 190, 210), anchor='ra')
    d.line([(x0, cy + 135 * k), (xr, cy + 135 * k)], fill=CYAN, width=max(1, int(2 * k)))
    # trois cartes : les liens du menu Applications › MCIE Mail
    cartes = [('Administration', 'MCIE Mail Server', 'https://%s:10999' % hote),
              ('Webmail', 'MCIE Webmail', 'https://%s:10445' % hote),
              ('Guides', 'MCIE Mail (PDF)', '/usr/share/doc/mcie-mail-server')]
    gap = 28 * k
    w = (xr - x0 - 2 * gap) / 3
    y = cy + 175 * k
    h = 150 * k
    pan = Image.new('RGBA', im.size, (0, 0, 0, 0))
    pd = ImageDraw.Draw(pan)
    for i in range(3):
        x = x0 + i * (w + gap)
        pd.rounded_rectangle([x, y, x + w, y + h], int(16 * k), fill=(3, 10, 26, 200), outline=CYAN + (140,), width=max(1, int(2 * k)))
    im.alpha_composite(pan)
    d = ImageDraw.Draw(im)
    for i, (t, s, u) in enumerate(cartes):
        x = x0 + i * (w + gap) + 26 * k
        d.text((x, y + 22 * k), t, font=f('Bold', 34 * k), fill=(255, 255, 255))
        d.text((x, y + 68 * k), s, font=f('Regular', 22 * k), fill=(170, 200, 230))
        d.text((x, y + 104 * k), u, font=ImageFont.truetype(MONO, int(19 * k)), fill=(150, 215, 255))
    d.text((x0, H - 72 * k), 'Applications  ›  MCIE Mail   ·   Administration, Webmail, Diagnostic, Guides',
           font=f('Regular', 24 * k), fill=(170, 200, 230))
    d.text((xr, H - 72 * k), 'MARTINS CIE', font=f('Bold', 24 * k), fill=(110, 140, 190), anchor='ra')
    im.convert('RGB').save(os.path.join(sortie or OUT, nom), optimize=False)


def icone_app(nom, taille=256, variante='admin', sortie=None):
    """Icône du menu (PNG) : emblème MCIE + pastille de la fonction."""
    im = Image.new('RGBA', (taille, taille), (0, 0, 0, 0))
    r0 = taille * 0.46
    ImageDraw.Draw(im).polygon([(taille / 2 + r0 * math.cos(math.radians(60 * i + 30)), taille / 2 + r0 * math.sin(math.radians(60 * i + 30))) for i in range(6)], fill=(7, 20, 43, 255))
    c = Image.new('RGBA', im.size, (0, 0, 0, 0))
    embleme(c, taille // 2, taille // 2, int(taille * 0.44))
    im.alpha_composite(c)
    d = ImageDraw.Draw(im)
    if variante != 'admin':
        r = taille * 0.2
        cx, cy = taille * 0.24, taille * 0.76
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(10, 30, 60, 255), outline=CYAN + (255,), width=max(2, taille // 64))
        lettre = {'reparer': '⚒', 'rapport': 'i', 'webmail': '@', 'diagnostic': '✓', 'guides': '?'}.get(variante, '•')
        pol = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', int(r * 1.15))
        d.text((cx, cy), lettre, font=pol, fill=(255, 255, 255), anchor='mm')
    im.save(os.path.join(sortie or OUT, nom))
