# -*- coding: utf-8 -*-
"""Captures « terminal » (commandes + sorties) et illustrations de l'installateur Debian pour les guides."""
import os
import re
from PIL import Image, ImageDraw, ImageFont

ICI = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ICI, '..', 'images', 'terminal')
os.makedirs(OUT, exist_ok=True)
THEME = os.path.join(ICI, '..', '..', 'iso-kit', 'mcie', 'theme')
MONO = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf', 17)
MONOB = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf', 17)
SANS = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Regular.otf', 16)
SANSB = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Bold.otf', 16)
SANSB20 = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Bold.otf', 22)
FOND, TXT, VERT, BLEU, JAUNE, GRIS, ROUGE = (30, 38, 51), (225, 231, 239), (126, 211, 133), (120, 170, 255), (240, 200, 90), (140, 150, 165), (255, 120, 110)


def terminal(nom, titre, lignes, largeur=1100, invite='serge@mail:~$ ', windows=False):
    """lignes : liste de chaînes ; une ligne qui commence par « $ » est une commande (affichée après l'invite)."""
    h_ligne = 24
    maxc = int((largeur - 36) / 10.25)
    coupe = []
    for l in lignes:
        pref = '$ ' if l.startswith('$ ') else ''
        while len(l) > maxc + (len(invite) if pref else 0) - (0 if pref else 0) and len(l) > maxc:
            k = l.rfind(' ', 0, maxc)
            k = k if k > 20 else maxc
            coupe.append(l[:k])
            l = ('  ' if not pref else '  ') + l[k:].lstrip()
            pref = ''
        coupe.append(l)
    lignes = coupe
    hauteur = 46 + 18 + len(lignes) * h_ligne + 18
    im = Image.new('RGB', (largeur, hauteur), (12, 36, 86) if windows else FOND)
    d = ImageDraw.Draw(im)
    # barre de titre
    d.rectangle([0, 0, largeur, 38], fill=(240, 240, 240) if windows else (52, 60, 74))
    if windows:
        d.text((16, 19), titre, font=SANS, fill=(30, 30, 30), anchor='lm')
        for i, c in enumerate(['—', '☐', '✕']):
            d.text((largeur - 110 + i * 38, 19), c, font=SANS, fill=(40, 40, 40), anchor='mm')
    else:
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            d.ellipse([16 + i * 24, 12, 30 + i * 24, 26], fill=c)
        d.text((largeur / 2, 19), titre, font=SANSB, fill=(220, 225, 232), anchor='mm')
    y = 56
    for l in lignes:
        x = 18
        if l.startswith('$ '):
            pr = 'PS C:\\Users\\serge> ' if windows else invite
            couleur_inv = (230, 230, 230) if windows else VERT
            d.text((x, y), pr, font=MONOB, fill=couleur_inv)
            x += d.textlength(pr, font=MONOB)
            d.text((x, y), l[2:], font=MONOB, fill=(255, 255, 255))
        elif l.startswith('# '):
            d.text((x, y), l, font=MONO, fill=GRIS)
        else:
            c = TXT
            if re.match(r'^(OK|==|   méthode \d réussie|TERMINÉ|ISO prête|.*: OK$|gpgv: Bonne)', l):
                c = VERT
            elif re.match(r'^(ATT|Attention|.*impossible)', l):
                c = JAUNE
            elif re.match(r'^(ERREUR|KO)', l):
                c = ROUGE
            d.text((x, y), l, font=MONO, fill=c)
        y += h_ligne
    im.save(os.path.join(OUT, nom + '.png'))


def installateur(nom, titre_etape, question, aide, valeur, mot_de_passe=False, deux_champs=False):
    """Illustration d'un écran de l'installateur graphique Debian (questions MCIE)."""
    L, H = 1024, 640
    im = Image.new('RGB', (L, H), (246, 246, 246))
    d = ImageDraw.Draw(im)
    im.paste(Image.open(os.path.join(THEME, 'bandeau-installateur.png')).convert('RGB').resize((L, 96), Image.LANCZOS), (0, 0))
    d.rectangle([0, 96, L, 140], fill=(232, 232, 232))
    d.text((40, 118), titre_etape, font=SANSB, fill=(40, 40, 40), anchor='lm')
    y = 170
    for para in aide:
        d.text((40, y), para, font=SANS, fill=(50, 50, 50))
        y += 26
    y += 14
    d.text((40, y), question, font=SANSB, fill=(30, 30, 30))
    y += 34
    champs = 2 if deux_champs else 1
    for k in range(champs):
        d.rectangle([40, y, L - 40, y + 40], fill='white', outline=(150, 150, 150), width=1)
        txt = ('•' * len(valeur)) if mot_de_passe else valeur
        d.text((54, y + 20), txt, font=MONO, fill=(20, 20, 20), anchor='lm')
        y += 56
        if deux_champs and k == 0:
            d.text((40, y), 'Confirmation du mot de passe « admin » :', font=SANSB, fill=(30, 30, 30))
            y += 34
    if mot_de_passe:
        d.rectangle([40, y, 56, y + 16], outline=(120, 120, 120))
        d.text((66, y + 8), 'Afficher le mot de passe en clair', font=SANS, fill=(50, 50, 50), anchor='lm')
    # boutons
    d.rectangle([0, H - 70, L, H], fill=(232, 232, 232))
    for x0, t, f in [(40, 'Capture d\'écran', False), (L - 420, 'Revenir en arrière', False), (L - 200, 'Continuer', True)]:
        d.rounded_rectangle([x0, H - 52, x0 + 170, H - 16], 5, fill=(215, 10, 83) if f else 'white', outline=(170, 170, 170))
        d.text((x0 + 85, H - 34), t, font=SANSB if f else SANS, fill='white' if f else (40, 40, 40), anchor='mm')
    d.text((L - 20, 110), 'illustration', font=SANS, fill=(150, 150, 150), anchor='rm')
    im.save(os.path.join(OUT, nom + '.png'))


def choix_installateur(nom, titre_etape, question, aide, choix, choisi=0):
    """Illustration d'un écran « liste de choix » de l'installateur graphique Debian."""
    L, H = 1024, 640
    im = Image.new('RGB', (L, H), (246, 246, 246))
    d = ImageDraw.Draw(im)
    im.paste(Image.open(os.path.join(THEME, 'bandeau-installateur.png')).convert('RGB').resize((L, 96), Image.LANCZOS), (0, 0))
    d.rectangle([0, 96, L, 140], fill=(232, 232, 232))
    d.text((40, 118), titre_etape, font=SANSB, fill=(40, 40, 40), anchor='lm')
    y = 166
    for para in aide:
        d.text((40, y), para, font=SANS, fill=(50, 50, 50))
        y += 25
    y += 14
    d.text((40, y), question, font=SANSB, fill=(30, 30, 30))
    y += 34
    d.rectangle([40, y, L - 40, y + 44 * len(choix) + 8], fill='white', outline=(150, 150, 150))
    y += 4
    for i, c in enumerate(choix):
        if i == choisi:
            d.rectangle([42, y, L - 42, y + 42], fill=(42, 99, 205))
        d.text((60, y + 21), c, font=SANSB if i == choisi else SANS, fill='white' if i == choisi else (30, 30, 30), anchor='lm')
        y += 44
    d.rectangle([0, H - 70, L, H], fill=(232, 232, 232))
    for x0, t, f in [(40, 'Capture d\'écran', False), (L - 420, 'Revenir en arrière', False), (L - 200, 'Continuer', True)]:
        d.rounded_rectangle([x0, H - 52, x0 + 170, H - 16], 5, fill=(215, 10, 83) if f else 'white', outline=(170, 170, 170))
        d.text((x0 + 85, H - 34), t, font=SANSB if f else SANS, fill='white' if f else (40, 40, 40), anchor='mm')
    d.text((L - 20, 110), 'illustration', font=SANS, fill=(150, 150, 150), anchor='rm')
    im.save(os.path.join(OUT, nom + '.png'))


def ecran_texte(nom, lignes, titre=None, largeur=1100, fond=(0, 0, 0), couleur=(200, 200, 200)):
    """Console texte plein écran (tty) : liste de (texte, couleur) ou de chaînes."""
    h = 24
    H = 40 + len(lignes) * h + 30
    im = Image.new('RGB', (largeur, H), fond)
    d = ImageDraw.Draw(im)
    y = 24
    for l in lignes:
        t, c = (l, couleur) if isinstance(l, str) else l
        d.text((20, y), t, font=MONO, fill=c)
        y += h
    d.text((largeur - 12, H - 10), titre or 'console', font=SANS, fill=(110, 110, 110), anchor='rb')
    im.save(os.path.join(OUT, nom + '.png'))


def ecran_nmtui(nom):
    """Illustration de nmtui (« Modifier une connexion »), interface texte de NetworkManager."""
    L, H = 1100, 700
    cw, ch = 10.25, 24
    im = Image.new('RGB', (L, H), (0, 0, 170))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = 120, 30, L - 120, H - 40
    d.rectangle([x0 + 10, y0 + 10, x1 + 10, y1 + 10], fill=(0, 0, 0))
    d.rectangle([x0, y0, x1, y1], fill=(198, 198, 198))
    d.text(((x0 + x1) / 2, y0 + 16), '┤ Modifier la connexion ├', font=MONOB, fill=(0, 0, 0), anchor='mm')
    lignes = [
        ('Nom du profil', 'Connexion filaire 1', True),
        ('Périphérique', 'ens33 (00:0C:29:4F:8A:21)', True),
        None,
        ('═ ETHERNET', '<Afficher>', False),
        None,
        ('═ CONFIGURATION IPv4', '<Manuel>', False),
        ('│      Adresses', '192.168.1.20/24', True),
        ('│', '<Ajouter...>', False),
        ('│    Passerelle', '192.168.1.254', True),
        ('│ Serveurs DNS', '192.168.1.254', True),
        ('│', '1.1.1.1', True),
        ('│', '<Ajouter...>', False),
        ('│ Domaines de recherche', 'exemple.fr', True),
        ('└', '', False),
        ('═ CONFIGURATION IPv6', '<Automatique>', False),
        None,
        ('[X] Se connecter automatiquement', '', False),
        ('[X] Disponible pour tous les utilisateurs', '', False),
    ]
    y = y0 + 46
    for l in lignes:
        if l:
            a, b, champ = l
            d.text((x0 + 30, y), a, font=MONO, fill=(0, 0, 0))
            if b:
                bx = x0 + 330
                if champ:
                    d.rectangle([bx - 4, y - 2, bx + 420, y + 20], fill=(0, 0, 170) if b == '192.168.1.20/24' else (230, 230, 230))
                d.text((bx, y), b, font=MONOB if champ else MONO, fill=(255, 255, 255) if b == '192.168.1.20/24' else (0, 0, 0))
        y += ch
    d.text((x1 - 260, y1 - 34), '<Annuler>', font=MONO, fill=(0, 0, 0))
    d.rectangle([x1 - 140, y1 - 36, x1 - 40, y1 - 12], fill=(170, 0, 0))
    d.text((x1 - 130, y1 - 34), '<Valider>', font=MONOB, fill=(255, 255, 255))
    d.text((L - 10, H - 8), 'illustration', font=SANS, fill=(150, 150, 220), anchor='rb')
    im.save(os.path.join(OUT, nom + '.png'))


def menu_theme(nom, fond, entrees, uefi=False):
    """Menu de démarrage de l'ISO tel qu'il s'affiche avec le thème MCIE (fond réel du kit + liste du chargeur)."""
    im = Image.open(os.path.join(THEME, fond)).convert('RGB')
    if not uefi:
        im = im.resize((1024, 768), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    k = 1.6
    if uefi:
        y, x0, x1 = 236, 200, 824
    else:
        y, x0, x1 = 236, 52, 972
        d.text((512, 222), 'MCIE Mail 2.5.2 - Debian 13', font=SANSB20, fill='white', anchor='mm')
        y = 262
    for i, e in enumerate(entrees):
        if i == 0:
            d.rectangle([x0, y - 6, x1, y + 26], fill=(118, 161, 208) if not uefi else (200, 200, 200))
        d.text((x0 + 16, y), e, font=MONOB if i == 0 else MONO, fill=(0, 0, 0) if (uefi and i == 0) else (255, 255, 255))
        y += 36
    d.text((1012, 756), 'illustration (fond réel du kit)', font=SANS, fill=(150, 160, 180), anchor='rb')
    im.save(os.path.join(OUT, nom + '.png'))


def ecran_whiptail(nom, titre, texte, options=None, choisi=0, champ=None, boutons=('<Choisir>', '<Retour>')):
    """Illustration d'une fenêtre whiptail (assistant mcie-config) : menu ou champ de saisie."""
    L = 1100
    lignes = texte.split('\n')
    h_corps = len(lignes) * 24 + (len(options) * 26 + 20 if options else 0) + (60 if champ is not None else 0)
    H = 140 + h_corps + 70
    im = Image.new('RGB', (L, H), (0, 0, 170))
    d = ImageDraw.Draw(im)
    d.text((14, 10), 'MCIE Mail Server 2.5.2 — configuration du serveur', font=MONO, fill=(255, 255, 255))
    x0, y0, x1, y1 = 90, 50, L - 90, H - 30
    d.rectangle([x0 + 10, y0 + 10, x1 + 10, y1 + 10], fill=(0, 0, 0))
    d.rectangle([x0, y0, x1, y1], fill=(198, 198, 198))
    d.text(((x0 + x1) / 2, y0 + 14), '┤ %s ├' % titre, font=MONOB, fill=(0, 0, 0), anchor='mm')
    y = y0 + 40
    for l in lignes:
        d.text((x0 + 26, y), l, font=MONO, fill=(0, 0, 0))
        y += 24
    if options:
        y += 8
        for i, (k, v) in enumerate(options):
            if i == choisi:
                d.rectangle([x0 + 40, y - 2, x1 - 40, y + 22], fill=(170, 0, 0))
            c = (255, 255, 255) if i == choisi else (0, 0, 0)
            d.text((x0 + 60, y), k, font=MONOB, fill=(170, 0, 0) if i != choisi else c)
            d.text((x0 + 110, y), v, font=MONO, fill=c)
            y += 26
    if champ is not None:
        y += 10
        d.rectangle([x0 + 26, y, x1 - 26, y + 26], fill=(0, 0, 170))
        d.text((x0 + 32, y + 2), champ, font=MONOB, fill=(255, 255, 255))
        y += 40
    bx = (x0 + x1) / 2
    for i, b in enumerate(boutons):
        xx = bx - 160 + i * 220
        if i == 0:
            d.rectangle([xx - 6, y1 - 44, xx + 120, y1 - 20], fill=(170, 0, 0))
        d.text((xx, y1 - 42), b, font=MONOB if i == 0 else MONO, fill=(255, 255, 255) if i == 0 else (0, 0, 0))
    d.text((L - 10, H - 8), 'illustration', font=SANS, fill=(150, 150, 220), anchor='rb')
    im.save(os.path.join(OUT, nom + '.png'))


def menu_demarrage(nom, titre, entrees, uefi=False):
    L, H = 1024, 576
    im = Image.new('RGB', (L, H), (0, 0, 0) if uefi else (22, 30, 60))
    d = ImageDraw.Draw(im)
    if uefi:
        d.text((L / 2, 50), 'GNU GRUB', font=MONOB, fill=(200, 200, 200), anchor='mm')
        d.rectangle([60, 80, L - 60, 80 + 30 * len(entrees) + 20], outline=(200, 200, 200))
        y = 95
        for i, e in enumerate(entrees):
            if i == 0:
                d.rectangle([62, y - 4, L - 62, y + 22], fill=(200, 200, 200))
            d.text((80, y), e, font=MONO, fill=(0, 0, 0) if i == 0 else (200, 200, 200))
            y += 30
        d.text((L / 2, H - 60), 'Utilisez ↑ et ↓ pour choisir, Entrée pour démarrer.', font=MONO, fill=(200, 200, 200), anchor='mm')
    else:
        d.text((L / 2, 60), titre, font=SANSB20, fill='white', anchor='mm')
        y = 120
        for i, e in enumerate(entrees):
            if i == 0:
                d.rounded_rectangle([150, y - 6, L - 150, y + 28], 4, fill=(215, 10, 83))
            d.text((L / 2, y + 11), e, font=SANSB if i == 0 else SANS, fill='white', anchor='mm')
            y += 40
        d.text((L / 2, H - 40), 'Appuyez sur Entrée pour démarrer, Tab pour modifier les options.', font=SANS, fill=(190, 200, 220), anchor='mm')
    d.text((L - 14, H - 14), 'illustration', font=SANS, fill=(120, 120, 120), anchor='rb')
    im.save(os.path.join(OUT, nom + '.png'))


def main():
    terminal('t01-carte-reseau', 'serge@mail: ~ — identifier la carte réseau', [
        '$ ip -br link',
        'lo               UNKNOWN        00:00:00:00:00:00 <LOOPBACK,UP,LOWER_UP>',
        'ens33            UP             00:0c:29:4f:8a:21 <BROADCAST,MULTICAST,UP,LOWER_UP>',
        '$ ip -br addr',
        'lo               UNKNOWN        127.0.0.1/8 ::1/128',
        'ens33            UP             192.168.1.123/24 fe80::20c:29ff:fe4f:8a21/64',
        '$ ip route',
        'default via 192.168.1.254 dev ens33',
        '192.168.1.0/24 dev ens33 proto kernel scope link src 192.168.1.123',
        '$ systemctl is-active NetworkManager',
        'inactive',
        '# → inactive : la carte est gérée par ifupdown (/etc/network/interfaces), guide 2 § 5'])
    terminal('t02-interfaces', 'serge@mail: ~ — adresse fixe avec ifupdown', [
        '$ sudo cp /etc/network/interfaces /etc/network/interfaces.avant-ip-fixe',
        '$ cat /etc/network/interfaces',
        'source /etc/network/interfaces.d/*',
        '',
        'auto lo',
        'iface lo inet loopback',
        '',
        '# Carte principale : adresse fixe',
        'auto ens33',
        'iface ens33 inet static',
        '    address 192.168.1.20/24',
        '    gateway 192.168.1.254',
        '$ cat /etc/resolv.conf',
        'search exemple.fr',
        'nameserver 192.168.1.254',
        'nameserver 1.1.1.1',
        '$ sudo systemctl restart networking',
        '$ ip -br addr show ens33',
        'ens33            UP             192.168.1.20/24 fe80::20c:29ff:fe4f:8a21/64'])
    terminal('t03-nmcli', 'serge@mail: ~ — adresse fixe avec NetworkManager (version bureau)', [
        '$ nmcli -t -f NAME,DEVICE connection show',
        'Connexion filaire 1:ens33',
        'lo:lo',
        '$ C="Connexion filaire 1"',
        '$ sudo nmcli connection modify "$C" ipv4.method manual ipv4.addresses 192.168.1.20/24 \\',
        '       ipv4.gateway 192.168.1.254 ipv4.dns "192.168.1.254 1.1.1.1" ipv4.dns-search exemple.fr',
        '$ sudo nmcli connection up "$C"',
        'Connexion activée (chemin D-Bus actif : /org/freedesktop/NetworkManager/ActiveConnection/3)',
        '$ nmcli device show ens33 | grep -E "IP4.(ADDRESS|GATEWAY|DNS)"',
        'IP4.ADDRESS[1]:                         192.168.1.20/24',
        'IP4.GATEWAY:                            192.168.1.254',
        'IP4.DNS[1]:                             192.168.1.254',
        'IP4.DNS[2]:                             1.1.1.1'])
    terminal('t04-nom', 'serge@mail: ~ — nom complet du serveur', [
        '$ sudo hostnamectl set-hostname mail',
        '$ cat /etc/hosts',
        '127.0.0.1       localhost',
        '192.168.1.20    mail.exemple.fr mail',
        '',
        '::1     localhost ip6-localhost ip6-loopback',
        'ff02::1 ip6-allnodes',
        'ff02::2 ip6-allrouters',
        '$ hostname',
        'mail',
        '$ hostname -f',
        'mail.exemple.fr',
        '# → indispensable : Postfix se présente aux autres serveurs avec ce nom'])
    terminal('t05-verifications', 'serge@mail: ~ — vérifications', [
        '$ ping -c 2 192.168.1.254',
        '64 bytes from 192.168.1.254: icmp_seq=1 ttl=64 time=0.61 ms',
        '2 packets transmitted, 2 received, 0% packet loss, time 1002ms',
        '$ ping -c 2 deb.debian.org',
        'PING debian.map.fastlydns.net (151.101.122.132) 56(84) bytes of data.',
        '2 packets transmitted, 2 received, 0% packet loss, time 1001ms',
        '$ timedatectl',
        '               Local time: sam. 2026-12-12 18:30:12 CET',
        '                Time zone: Europe/Paris (CET, +0100)',
        'System clock synchronized: yes',
        '              NTP service: active',
        '$ sudo apt-get update',
        'Atteint :1 http://deb.debian.org/debian trixie InRelease',
        'Atteint :2 http://security.debian.org/debian-security trixie-security InRelease',
        'Lecture des listes de paquets... Fait'])
    terminal('t06-ssh-windows', 'Windows PowerShell — connexion SSH au serveur (exemple)', [
        '$ ssh-keygen -t ed25519',
        'Generating public/private ed25519 key pair.',
        'Your identification has been saved in C:\\Users\\serge/.ssh/id_ed25519',
        '$ type $env:USERPROFILE\\.ssh\\id_ed25519.pub | ssh serge@192.168.1.20 "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"',
        'serge@192.168.1.20\'s password:',
        '$ ssh serge@192.168.1.20',
        'Linux mail 6.12.57+deb13-amd64 #1 SMP PREEMPT_DYNAMIC Debian x86_64',
        'serge@mail:~$'], windows=True)
    terminal('t07-fabriquer', 'mail-user@MAIL: ~/Téléchargements — fabriquer l\'ISO en une commande', [
        '$ bash fabriquer-iso-sur-mail.sh',
        '== MCIE Mail — fabrication de l\'ISO sur MAIL',
        '== 1/5 Outils (xorriso, cpio, wget, unzip)',
        '   xorriso 1.5.6 : RockRidge filesystem manipulator, libburnia project.',
        '== 2/5 Kit inclus dans ce script (dossier de travail : /home/mail-user/mcie-iso-20261212-183012)',
        '   révision 8 : OK',
        '== 3/5 ISO officielle Debian 13 (vérifiée par SHA256)',
        '   debian-13.8.0-amd64-netinst.iso : empreinte SHA256 correcte',
        '== 4/5 Construction',
        '== MCIE Mail — kit ISO 2.5.2 (révision 8 : ISO « MCIE Mail », choix serveur / bureau, portail, mcie-config, webmail)',
        '   bandeau MCIE ajouté à l\'installateur graphique',
        '   webmail MCIE Webmail 1.0.2',
        '   fond du menu BIOS (isolinux/splash.png)',
        '   fond du menu UEFI (boot/grub/mcie-fond.png)',
        '   méthode 1 réussie : xorriso -as mkisofs, options relues dans l\'ISO d\'origine',
        '   images d\'amorçage : 2 (attendu : 2, BIOS + UEFI)',
        'ISO prête : …/mcie-mail-2.5.2-debian-13-amd64-netinst.iso (812M)',
        '== 5/5 Copie de l\'ISO dans /home/mail-user/Téléchargements',
        'TERMINÉ : /home/mail-user/Téléchargements/mcie-mail-2.5.2-debian-13-amd64-netinst.iso'],
        largeur=1240, invite='mail-user@MAIL:~/Téléchargements$ ')
    terminal('t08-signature', 'serge@poste: ~ — vérifier l\'ISO officielle (exemple)', [
        '$ sudo apt-get install -y debian-keyring',
        '$ gpgv --keyring /usr/share/keyrings/debian-role-keys.pgp SHA256SUMS.sign SHA256SUMS',
        'gpgv: Signature faite le sam. 21 nov. 2026 11:42:37 CET',
        'gpgv:                avec la clef RSA DF9B9C49EAA9298432589D76DA87E80D6294BE9B',
        'gpgv: Bonne signature de « Debian CD signing key <debian-cd@lists.debian.org> »',
        '$ grep " debian-13.8.0-amd64-netinst.iso$" SHA256SUMS | sha256sum -c -',
        'debian-13.8.0-amd64-netinst.iso: OK'], invite='serge@poste:~$ ')
    diag = open('/tmp/diagnostic-demo.txt', encoding='utf-8').read().splitlines() if os.path.exists('/tmp/diagnostic-demo.txt') else []
    terminal('t09-diagnostic', 'serge@mail: ~ — diagnostic (serveur de démonstration sans accès Internet)', ['$ sudo mc-email-admin --diagnostic'] + diag, largeur=1400)
    terminal('t10-premier-demarrage', 'serge@mail: ~ — suivi du premier démarrage', [
        '$ sudo tail -n 12 /var/log/mcie-installation.log',
        '===== 2026-12-12 18:42:05 : installation de MCIE Mail Server',
        '== Installation de MCIE Mail Server 2.5.2',
        '== Paquets nécessaires à l\'application',
        'Code 2.5.2 copié dans /opt/mc-email-admin.',
        '== Adresses de contact',
        'contact@exemple.fr : créée — mot de passe : ••••••••••••••••',
        '== Paquets de messagerie',
        '== Application de la configuration',
        'Configuration appliquée.',
        ' MCIE Mail Server : version installée 2.5.2 — service : actif',
        '== Webmail',
        '== MCIE Webmail 1.0.2',
        'Configuration reprise de MCIE Mail Server.',
        'MCIE Webmail 1.0.2 : service actif',
        '===== Installation terminée.'])
    installateur('i01-domaine', 'Configurer MCIE Mail Server', 'Domaine de messagerie (MCIE Mail Server) :',
                 ['Domaine des adresses e-mail que ce serveur va gérer, par exemple inframcie.fr.',
                  'Laissez vide pour le renseigner plus tard dans l\'interface web (assistant de démarrage).'], 'exemple.fr')
    installateur('i02-nom', 'Configurer MCIE Mail Server', 'Nom complet du serveur de messagerie :',
                 ['Nom public du serveur, par exemple mail.inframcie.fr. Il doit figurer dans le DNS',
                  '(enregistrement A) et dans l\'enregistrement MX du domaine. Les clients (Outlook,',
                  'Thunderbird, smartphones) utiliseront ce nom, jamais l\'adresse IP.'], 'mail.exemple.fr')
    installateur('i03-admin', 'Configurer MCIE Mail Server', 'Mot de passe de l\'administrateur « admin » de MCIE Mail Server :',
                 ['Ce mot de passe protège l\'interface web d\'administration (https://IP-DU-SERVEUR:10999).',
                  '12 caractères minimum. Il est différent du mot de passe root.'], 'Un-mot-de-passe-long', mot_de_passe=True, deux_champs=True)
    menu_theme('i04-menu-bios', 'fond-640x480.png', ['Installer (assistant graphique) - MCIE Mail 2.5.2 - Debian 13',
        'Installer (assistant texte) - MCIE Mail 2.5.2 - Debian 13', 'Advanced options', 'Accessible dark contrast installer menu', 'Help'])
    menu_theme('i05-menu-uefi', 'fond-1024x768.png', ['Installer (assistant graphique) - MCIE Mail 2.5.2 - Debian 13',
        'Installer (assistant texte) - MCIE Mail 2.5.2 - Debian 13', 'Advanced options ...', 'Accessible dark contrast installer menu ...',
        'Install with speech synthesis', 'UEFI Firmware Settings'], uefi=True)
    if False:
      menu_demarrage('i04-menu-bios', 'MCIE Mail 2.5.2 - Debian 13',
                   ['Installer (assistant graphique) - MCIE Mail 2.5.2 - Debian 13', 'Installer (assistant texte) - MCIE Mail 2.5.2 - Debian 13',
                    'Advanced options', 'Accessible dark contrast installer menu', 'Help', 'Install with speech synthesis'])
      menu_demarrage('i05-menu-uefi', '', ["Installer (assistant graphique) - MCIE Mail 2.5.2 - Debian 13", "Installer (assistant texte) - MCIE Mail 2.5.2 - Debian 13",
                                         'Advanced options ...', 'Accessible dark contrast installer menu ...', 'Install with speech synthesis', 'UEFI Firmware Settings'], uefi=True)
    choix_installateur('i06-type', 'Configurer MCIE Mail Server', 'Type d\'installation de Debian 13 :',
                       ['Serveur en ligne de commande : le plus léger et le plus sûr ; l\'administration de MCIE Mail Server',
                        's\'ouvre depuis un autre ordinateur (https://IP-DU-SERVEUR:10999). L\'adresse du portail est affichée',
                        'à l\'écran de connexion et à chaque ouverture de session (commande : mcie-portail).',
                        '',
                        'Bureau graphique Xfce : environ 1,5 Go de plus ; Firefox s\'ouvre directement sur l\'administration,',
                        'avec un raccourci « MCIE Mail Server Administration » sur le bureau et dans le menu.'],
                       ['Serveur en ligne de commande (sans interface graphique)',
                        'Bureau graphique Xfce (Firefox ouvert sur l\'administration)'])
    VERT2, BLANC = (126, 211, 133), (235, 235, 235)
    ecran_texte('t11-ecran-connexion', [
        'Debian GNU/Linux 13 mail tty1', '',
        'MCIE Mail Server est installé.',
        ('  Portail d\'administration : https://192.168.1.20:10999   (identifiant : admin ; mot de passe initial : admin)', VERT2),
        '  Le mot de passe initial « admin » doit être changé à la première connexion au portail.',
        '  Depuis le navigateur d\'un autre ordinateur du réseau ; rappel après connexion : mcie-portail',
        ('  Webmail des utilisateurs : https://192.168.1.20:10445   (adresse e-mail + mot de passe de la boîte)', VERT2),
        '  Configurer le serveur (IP fixe, DNS, nom, annuaire LDAP/AD) : sudo mcie-config',
        '  Vérifier et réparer : sudo mc-email-admin --reparer',
        '  Guides : /usr/share/doc/mcie-mail-server', '',
        ('mail login: _', BLANC)], titre='console du serveur (écran de connexion, illustration)', largeur=1180)
    terminal('t12-mcie-portail', 'serge@mail: ~ — ouverture de session SSH (exemple)', [
        '$ ssh serge@192.168.1.20',
        'Linux mail 6.12.57+deb13-amd64 #1 SMP PREEMPT_DYNAMIC Debian 6.12.57-1 x86_64',
        '┌────────────────────────────────────────────────────────────────────┐',
        '│  MCIE Mail Server — portail d\'administration                       │',
        '└────────────────────────────────────────────────────────────────────┘',
        '   → https://192.168.1.20:10999',
        '   → https://mail.exemple.fr:10999  (si ce nom est connu de votre DNS)',
        '   Identifiant : admin      Service : en service',
        '   Mot de passe initial : admin   (le portail vous fera choisir le vôtre à la première connexion)',
        '   Webmail des utilisateurs : https://192.168.1.20:10445  (service : active)',
        '   Configurer le serveur (IP fixe, DNS, nom, LDAP/AD, admin, webmail) : sudo mcie-config',
        '   Ouvrez cette adresse dans le navigateur d\'un autre ordinateur du réseau.',
        '   Guides PDF : /usr/share/doc/mcie-mail-server   Diagnostic : sudo mc-email-admin --diagnostic',
        '$ mcie-portail --court',
        'https://192.168.1.20:10999'], largeur=1180, invite='serge@poste:~$ ')
    ecran_nmtui('t13-nmtui')
    terminal('t14-ip-sans-bureau', 'serge@mail: ~ — qui gère la carte réseau ?', [
        '# Sur un serveur installé en ligne de commande :',
        '$ systemctl is-active NetworkManager networking',
        'inactive',
        'active',
        '# → ifupdown gère la carte : fichier /etc/network/interfaces (§ 5)',
        '# Sur une installation avec bureau graphique :',
        '$ nmcli device status',
        'DEVICE  TYPE      STATE                  CONNECTION',
        'ens33   ethernet  connecté               Connexion filaire 1',
        'lo      loopback  connecté (en externe)  lo',
        '# → bureau graphique : NetworkManager (nmcli, nmtui ou la fenêtre « Connexions réseau »)'], largeur=1180)
    ecran_whiptail('t15-mcie-config-menu', 'Assistant de configuration',
        'Réseau : ens33 192.168.1.137/24 (passerelle 192.168.1.254)\nServeur : mail.exemple.fr · domaines : exemple.fr\n'
        'Annuaire : comptes locaux · administrateurs : admin\n\nFaites les étapes dans l\'ordre (1 à 6). Flèches + Entrée ; Échap pour quitter.',
        [('1', 'Réseau : adresse IP fixe, passerelle, DNS'), ('2', 'Nom du serveur (hostname, /etc/hosts)'),
         ('3', 'Messagerie : domaine, nom public, contact'), ('4', 'Annuaire : local, LDAP ou Active Directory'),
         ('5', 'Administration MCIE : mot de passe, accès'), ('6', 'Appliquer la configuration et vérifier'),
         ('7', 'Webmail : adresse, service, port'), ('8', 'Adresse du portail d\'administration'), ('Q', 'Quitter')])
    ecran_whiptail('t16-mcie-config-ip', 'Réseau', 'Adresse IP fixe avec le masque (ex. 192.168.1.20/24) :', champ='192.168.1.20/24', boutons=('<Ok>', '<Annuler>'))
    ecran_whiptail('t17-mcie-config-annuaire', 'Annuaire', 'D\'où viennent les comptes de messagerie ?',
        [('local', 'Comptes locaux (créés dans le portail MCIE)'), ('ldap', 'Annuaire LDAP (Synology Directory Server, OpenLDAP)'),
         ('ad', 'Active Directory (Windows Server, Samba AD)')], choisi=1)
    ecran_whiptail('t18-mcie-config-confirmer', 'Réseau : confirmer',
        'Carte : ens33\nAdresse : 192.168.1.20/24\nPasserelle : 192.168.1.254\nDNS : 192.168.1.254 1.1.1.1\n'
        'Domaine de recherche : exemple.fr\nOutil : ifupdown, /etc/network/interfaces (serveur)\n\nAppliquer maintenant ?', boutons=('<Oui>', '<Non>'))
    terminal('t19-premiere-session', 'serge@mail: ~ — première ouverture de session sur la console', [
        'mail login: serge', 'Mot de passe :',
        'Linux mail 6.12.57+deb13-amd64 #1 SMP PREEMPT_DYNAMIC Debian 6.12.57-1 x86_64',
        '┌────────────────────────────────────────────────────────────────────┐',
        '│  MCIE Mail Server — portail d\'administration                       │',
        '└────────────────────────────────────────────────────────────────────┘',
        '   → https://192.168.1.137:10999',
        '   Identifiant : admin      Service : en service',
        '   Webmail des utilisateurs : https://192.168.1.137:10445  (service : active)',
        '   Configurer le serveur (IP fixe, DNS, nom, LDAP/AD, admin, webmail) : sudo mcie-config',
        '',
        '  MCIE Mail Server : le serveur n\'est pas encore configuré avec l\'assistant.',
        '  Réseau (IP fixe, DNS), nom, messagerie, annuaire LDAP/AD, administrateur :  sudo mcie-config',
        '  Lancer l\'assistant maintenant ? [O/n] o',
        '[sudo] Mot de passe de serge :'], largeur=1180)
    print('captures terminal et installateur :', len(os.listdir(OUT)))


if __name__ == '__main__':
    main()
