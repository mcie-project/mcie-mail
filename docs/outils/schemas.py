# -*- coding: utf-8 -*-
"""Génère tous les schémas des guides dans docs/images/."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from svg import Svg, C  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), '..', 'images')
os.makedirs(OUT, exist_ok=True)
S = {}


def reg(nom):
    def f(fn):
        S[nom] = fn
        return fn
    return f


# ------------------------------------------------------------------ 01 architecture
@reg('01-architecture')
def _():
    s = Svg(960, 560, 'Architecture de MCIE Mail Server (Debian 13)')
    s.nuage(20, 70, 180, 100, 'Internet', 'Gmail, Outlook…')
    s.box(250, 85, 160, 70, 'Box / routeur', 'NAT + pare-feu', 'orange', 'box')
    s.fleche(200, 120, 250, 120, 'gris', double=True)
    s.rect(450, 60, 490, 480, C['grisc'], C['navy'], 14, 2)
    s.text(470, 88, 'Serveur Debian 13 « trixie »  —  mail.exemple.fr', 14, C['navy'], 'start', 700)
    s.box(470, 105, 210, 62, 'nftables + fail2ban', 'filtrage et bannissement', 'rouge', 'feu', taille=13)
    s.box(710, 105, 210, 62, 'Postfix 3.10', 'SMTP 10025 / 10465 / 10587', 'bleu', 'mail', taille=13)
    s.box(710, 195, 210, 62, 'Rspamd + Redis', 'antispam, DKIM, DMARC', 'violet', 'bouclier', taille=13)
    s.box(470, 195, 210, 62, 'ClamAV', 'antivirus (facultatif)', 'violet', 'bouclier', taille=13)
    s.box(710, 285, 210, 62, 'Dovecot 2.4', 'IMAPS 10993, Sieve 4190', 'teal', 'disque', taille=13)
    s.box(470, 285, 210, 62, 'Boîtes Maildir', '/var/mail/vhosts/dom/compte', 'teal', 'disque', taille=13)
    s.box(470, 380, 450, 70, 'MCIE Mail Server (interface web)',
          'admin 10999 • HTTPS public 10443 • HTTP 10080', 'navy', 'serveur', taille=14)
    s.box(470, 465, 210, 58, 'Certificats TLS', 'Let\'s Encrypt ou vos fichiers', 'jaune', 'cert', taille=13)
    s.box(710, 465, 210, 58, 'Annuaire (option)', 'local, LDAP Synology, AD', 'vert', 'annuaire', taille=13)
    s.fleche(410, 120, 470, 130, 'gris')
    s.fleche(680, 136, 710, 136, 'gris')
    s.fleche(815, 167, 815, 195, 'violet')
    s.fleche(710, 226, 680, 226, 'violet')
    s.fleche(815, 257, 815, 285, 'teal', 'LMTP', label_dx=24, label_dy=4)
    s.fleche(710, 316, 680, 316, 'teal')
    s.fleche(695, 380, 695, 350, 'navy', dash='5,4', label='configure', label_dx=-40, label_dy=6)
    s.box(230, 300, 180, 70, 'PC et mobiles', 'Outlook, Thunderbird', 'gris', 'pc', taille=13)
    s.fleche(410, 335, 470, 316, 'teal')
    s.text(330, 290, 'IMAPS / SMTP', 11.5, C['teal'], 'middle', 600)
    s.box(250, 430, 160, 70, 'Navigateur', 'administrateur', 'gris', 'pc', taille=13)
    s.fleche(410, 455, 470, 430, 'navy', ':10999', label_dy=-4)
    return s


# ------------------------------------------------------------------ 02 flux entrant
@reg('02-flux-entrant')
def _():
    s = Svg(960, 420, 'Réception d\'un e-mail : du serveur de l\'expéditeur jusqu\'à la boîte')
    y = 95
    xs = [20, 205, 390, 575, 760]
    titres = [('Expéditeur', 'gmail.com', 'gris', 'mail'), ('DNS public', 'MX exemple.fr ?', 'bleu', 'dns'),
              ('Box / routeur', 'NAT 25 → 10025', 'orange', 'box'), ('Postfix', 'port 10025', 'bleu', 'mail'),
              ('Rspamd', 'score, virus', 'violet', 'bouclier')]
    for x, (t, st, c, i) in zip(xs, titres):
        s.box(x, y, 175, 70, t, st, c, i, taille=13)
    for i in range(4):
        s.fleche(xs[i] + 175, y + 35, xs[i + 1], y + 35, 'gris')
    for i, x in enumerate(xs):
        s.num(x + 14, y - 2, i + 1)
    s.box(760, 250, 175, 70, 'Dovecot', 'LMTP → Maildir', 'teal', 'disque', taille=13)
    s.num(774, 248, 6)
    s.fleche(847, 165, 847, 250, 'violet', 'accepté', label_dx=34, label_dy=6)
    s.box(250, 250, 200, 70, 'Indésirables / rejet', 'score élevé, virus', 'rouge', 'feu', taille=13)
    s.chemin([(785, 165), (785, 210), (350, 210), (350, 250)], 'rouge')
    s.text(560, 203, 'spam', 11.5, C['rouge'], 'middle', 600)
    s.box(520, 250, 175, 70, 'Utilisateur', 'IMAPS 10993', 'vert', 'pc', taille=13)
    s.fleche(760, 285, 695, 285, 'teal')
    s.note(20, 345, 915, 56, '① Gmail veut écrire à jean@exemple.fr  ② il demande au DNS le MX de exemple.fr → mail.exemple.fr → votre IP publique\n'
           '③ il se connecte sur le port 25 (toujours 25) : la box le traduit vers 10025  ④ Postfix vérifie (SPF, liste noire, destinataire)  ⑤ Rspamd note  ⑥ livraison.')
    return s


# ------------------------------------------------------------------ 03 flux sortant
@reg('03-flux-sortant')
def _():
    s = Svg(960, 470, 'Envoi d\'un e-mail : deux chemins possibles vers Internet')
    s.box(20, 175, 170, 70, 'Outlook', 'jean@exemple.fr', 'gris', 'pc', taille=13)
    s.box(250, 175, 190, 70, 'Postfix', 'submission 10465 / 10587', 'bleu', 'mail', taille=13)
    s.fleche(190, 210, 250, 210, 'teal', 'authentifié', label_dy=-10)
    s.box(250, 300, 190, 62, 'Rspamd', 'signature DKIM', 'violet', 'cle', taille=13)
    s.fleche(345, 245, 345, 300, 'violet', double=True)
    s.box(520, 80, 200, 70, 'Envoi direct', 'port 25 sortant', 'vert', 'box', taille=13)
    s.box(520, 290, 200, 70, 'Relais authentifié', 'smtp.free.fr:465…', 'orange', 'box', taille=13)
    s.fleche(440, 195, 520, 125, 'vert', 'A', label_dy=-4)
    s.fleche(440, 225, 520, 320, 'orange', 'B', label_dy=-4)
    s.box(780, 175, 160, 70, 'Destinataire', 'gmail.com, …', 'gris', 'mail', taille=13)
    s.fleche(720, 115, 780, 200, 'vert')
    s.fleche(720, 325, 780, 225, 'orange')
    s.note(20, 390, 450, 66, 'A — Direct : il faut le port 25 sortant OUVERT chez le FAI,\nune IP fixe et un DNS inverse (PTR) = mail.exemple.fr.\nIdéal : Free (déblocable), offres Pro, serveur dédié.', 'vert')
    s.note(490, 390, 450, 66, 'B — Relais : le FAI bloque le port 25 (Orange, SFR…). Postfix\nremet le message au serveur du FAI (compte + mot de passe).\nAjoutez le relais au SPF (include: ou a:).', 'orange')
    return s


# ------------------------------------------------------------------ 04 ports
@reg('04-ports')
def _():
    s = Svg(960, 470, 'Ports : ce que voit Internet → ce qu\'écoute le serveur')
    lignes = [('SMTP réception', '25', '10025', 'Obligatoire', 'toujours 25 côté Internet'),
              ('SMTP SSL/TLS (envoi)', '10465', '10465', 'Clients nomades', 'ou 465 → 10465'),
              ('SMTP STARTTLS (envoi)', '10587', '10587', 'Clients nomades', 'ou 587 → 10587'),
              ('IMAPS', '10993', '10993', 'Clients nomades', 'ou 993 → 10993'),
              ('ManageSieve', '4190', '4190', 'Facultatif', 'filtres côté serveur'),
              ('HTTP public', '80', '10080', 'Let\'s Encrypt', 'validation HTTP-01 toujours sur 80'),
              ('HTTPS public', '443', '10443', 'Facultatif', 'autoconfiguration, MTA-STS'),
              ('Administration', '—', '10999', 'Réseau local', 'NE PAS ouvrir sur Internet')]
    s.tableau(20, 60, ['Service', 'Port public (box)', 'Port du serveur', 'Ouvrir ?', 'Remarque'], lignes,
              [210, 150, 140, 140, 280], hl=34, size=13, mono_cols=(1, 2))
    s.note(20, 380, 920, 72, 'Règle d\'or : UNE seule traduction de port, sur le dernier appareil avant le serveur.\n'
           'Box seule : 25 → IP-DU-SERVEUR:10025.   Box + routeur : box 25 → routeur:25, puis routeur 25 → IP-DU-SERVEUR:10025.\n'
           'Protocole : TCP uniquement (aucun port UDP n\'est nécessaire).', 'jaune', 12.5)
    return s


# ------------------------------------------------------------------ 05 freebox seule
@reg('05-freebox-seule')
def _():
    s = Svg(960, 400, 'Cas 1 : Freebox (ou autre box) en mode routeur, serveur branché dessus')
    s.nuage(20, 90, 170, 100, 'Internet', 'IP publique 82.x.x.x')
    s.box(250, 100, 220, 80, 'Freebox (mode routeur)', 'LAN 192.168.1.254', 'orange', 'box', taille=13)
    s.fleche(190, 140, 250, 140, 'gris', double=True)
    s.box(560, 100, 380, 80, 'Serveur mail.exemple.fr', 'IP fixe 192.168.1.20 (bail DHCP statique)', 'navy', 'serveur', taille=13)
    s.fleche(470, 140, 560, 140, 'teal', 'redirections', label_dy=-10)
    s.tableau(250, 215, ['Port externe', 'IP de destination', 'Port de destination', 'Protocole'],
              [('25', '192.168.1.20', '10025', 'TCP'), ('80', '192.168.1.20', '10080', 'TCP'), ('443', '192.168.1.20', '10443', 'TCP'),
               ('10465 / 10587 / 10993', '192.168.1.20', 'même port', 'TCP')], [190, 170, 170, 160], hl=30, size=12.5, mono_cols=(0, 1, 2))
    s.text(20, 240, 'Freebox OS ›\nParamètres ›\nGestion des ports', 12.5, C['orange'], 'start', 700)
    return s


# ------------------------------------------------------------------ 06 freebox + routeur
@reg('06-box-routeur')
def _():
    s = Svg(960, 475, 'Cas 2 : box + routeur (ex. Freebox + TP-Link) — double NAT')
    s.nuage(10, 80, 150, 90, 'Internet')
    s.box(200, 85, 190, 80, 'Freebox', 'LAN 192.168.1.254', 'orange', 'box', taille=13)
    s.box(450, 85, 200, 80, 'Routeur TP-Link', 'WAN 192.168.1.2\nLAN 192.168.0.1', 'bleu', 'routeur', taille=13)
    s.box(710, 85, 240, 80, 'Serveur', '192.168.0.20', 'navy', 'serveur', taille=13)
    s.fleche(160, 125, 200, 125, 'gris', double=True)
    s.fleche(390, 125, 450, 125, 'orange')
    s.fleche(650, 125, 710, 125, 'bleu')
    s.text(420, 190, '25 → 25', 12, C['orange'], 'middle', 700)
    s.text(680, 190, '25 → 10025', 12, C['bleu'], 'middle', 700)
    s.num(420, 66, 1)
    s.num(680, 66, 2)
    s.tableau(20, 210, ['Appareil', 'Port externe', 'Destination', 'Port interne'],
              [('① Freebox', '25, 80, 443, 10465…', 'WAN du routeur 192.168.1.2', 'MÊME port'),
               ('② Routeur', '25', '192.168.0.20', '10025'), ('② Routeur', '80 / 443', '192.168.0.20', '10080 / 10443'),
               ('② Routeur', '10465 / 10587 / 10993', '192.168.0.20', 'même port')], [170, 230, 280, 230], hl=30, size=12.5, mono_cols=(1, 2, 3))
    s.note(20, 368, 920, 90, 'Variante plus simple : sur la Freebox, mettez l\'IP WAN du routeur en DMZ (Paramètres › Mode avancé › DMZ) :\n'
           'tous les ports arrivent sur le routeur, qui seul fait les traductions.   Encore mieux : Freebox en mode bridge\n'
           '(le routeur reçoit directement l\'IP publique) — attention, le Freebox Player perd alors certaines fonctions.\n'
           'Erreur classique : traduire 25 → 10025 sur LES DEUX appareils (le routeur reçoit alors 10025 et ne sait rien en faire).', 'jaune', 12.2)
    return s


# ------------------------------------------------------------------ 07 pfsense dmz
@reg('07-parefeu-dmz')
def _():
    s = Svg(960, 500, 'Cas 3 : pare-feu (pfSense / OPNsense) avec DMZ — architecture de référence')
    s.nuage(10, 90, 150, 90, 'Internet')
    s.box(190, 95, 170, 80, 'Box en bridge', 'ou DMZ → pfSense', 'orange', 'box', taille=13)
    s.rect(410, 70, 200, 330, C['rougec'], C['rouge'], 10, 2)
    s.icone('feu', 425, 82, C['rouge'])
    s.text(525, 102, 'pfSense / OPNsense', 14, C['texte'], 'middle', 700)
    s.text(510, 150, 'WAN : IP publique', 12, C['texte'], 'middle')
    s.text(510, 230, 'DMZ : 172.16.10.1/24', 12, C['texte'], 'middle')
    s.text(510, 330, 'LAN : 192.168.10.1/24', 12, C['texte'], 'middle')
    s.fleche(160, 135, 190, 135, 'gris', double=True)
    s.fleche(360, 135, 410, 135, 'gris', double=True)
    s.box(690, 185, 250, 80, 'Serveur de messagerie', 'DMZ 172.16.10.20', 'navy', 'serveur', taille=13)
    s.box(690, 300, 250, 80, 'Postes, NAS, AD', 'LAN 192.168.10.0/24', 'vert', 'pc', taille=13)
    s.fleche(610, 225, 690, 225, 'navy')
    s.text(650, 180, 'NAT', 12, C['navy'], 'middle', 700)
    s.text(650, 196, '25→10025…', 11, C['navy'], 'middle', 600)
    s.fleche(610, 340, 690, 340, 'vert')
    s.fleche(815, 300, 815, 265, 'teal', double=True)
    s.text(802, 288, 'IMAPS, SMTP, :10999', 11.5, C['teal'], 'end', 600)
    s.note(10, 420, 940, 66, 'Règles : WAN → DMZ uniquement les ports de messagerie.  LAN → DMZ : messagerie + administration 10999.\n'
           'DMZ → LAN : seulement LDAP/LDAPS vers le NAS ou l\'AD (389/636), rien d\'autre.  DMZ → Internet : 25, 53, 80, 443, 123.\n'
           'Firewall › NAT › Port Forward (pfSense) / Pare-feu › NAT › Redirection de port (OPNsense) + règle de filtrage associée.', 'jaune', 12)
    return s


# ------------------------------------------------------------------ 08 DNS public
@reg('08-zone-dns')
def _():
    s = Svg(960, 560, 'Zone DNS publique de exemple.fr — enregistrements de référence')
    lignes = [('A', 'mail', '82.64.12.34', 'nom du serveur → IP publique'),
              ('MX', '@', '10 mail.exemple.fr.', 'où livrer le courrier du domaine'),
              ('TXT', '@', 'v=spf1 mx a:mail.exemple.fr ~all', 'SPF : qui peut envoyer'),
              ('TXT', 'mail._domainkey', 'v=DKIM1; k=rsa; p=MIIBIjAN…', 'DKIM : clé publique'),
              ('TXT', '_dmarc', 'v=DMARC1; p=none; rua=mailto:…', 'DMARC : politique'),
              ('CNAME', 'autoconfig', 'mail.exemple.fr.', 'Thunderbird (facultatif)'),
              ('CNAME', 'mta-sts', 'mail.exemple.fr.', 'MTA-STS (facultatif)'),
              ('TXT', '_mta-sts', 'v=STSv1; id=20261212', 'MTA-STS (facultatif)'),
              ('SRV', '_imaps._tcp', '0 1 10993 mail.exemple.fr.', 'découverte IMAPS (RFC 6186)'),
              ('SRV', '_submissions._tcp', '0 1 10465 mail.exemple.fr.', 'découverte SMTP'),
              ('PTR', '34.12.64.82.in-addr.arpa', 'mail.exemple.fr.', 'chez le FAI, PAS chez l\'hébergeur')]
    s.tableau(20, 55, ['Type', 'Nom', 'Valeur', 'Rôle'], lignes, [80, 230, 330, 280], hl=34, size=12.5, mono_cols=(1, 2))
    s.note(20, 508, 920, 38, 'Le domaine n\'a pas besoin d\'être chez le même hébergeur que le site web : seule la zone DNS compte. TTL conseillé : 3600 (300 pendant les essais).', 'bleu', 12)
    return s


# ------------------------------------------------------------------ 09 split DNS
@reg('09-split-dns')
def _():
    s = Svg(960, 470, 'DNS local (« split DNS ») : même nom, deux réponses')
    s.box(20, 80, 200, 70, 'PC sur Internet', '(4G, hôtel…)', 'gris', 'tel', taille=13)
    s.box(330, 80, 260, 70, 'DNS public', 'mail.exemple.fr → 82.64.12.34', 'bleu', 'dns', taille=13)
    s.box(700, 80, 240, 70, 'Box (IP publique)', 'NAT → serveur', 'orange', 'box', taille=13)
    s.fleche(220, 115, 330, 115, 'bleu', '1. résolution', label_dy=-10)
    s.chemin([(120, 150), (120, 190), (820, 190), (820, 150)], 'bleu')
    s.text(470, 208, '2. connexion à 82.64.12.34:10993', 12, C['bleu'], 'middle', 600)
    s.box(20, 270, 200, 70, 'PC du réseau local', '192.168.1.50', 'vert', 'pc', taille=13)
    s.box(330, 270, 260, 70, 'DNS local (AD, NAS, Pi-hole…)', 'mail.exemple.fr → 192.168.1.20', 'vert', 'dns', taille=12)
    s.box(700, 270, 240, 70, 'Serveur', '192.168.1.20', 'navy', 'serveur', taille=13)
    s.fleche(220, 305, 330, 305, 'vert', '1. résolution', label_dy=-10)
    s.chemin([(120, 340), (120, 380), (820, 380), (820, 340)], 'vert')
    s.text(470, 398, '2. connexion DIRECTE à 192.168.1.20:10993 (sans passer par la box)', 12, C['vert'], 'middle', 600)
    s.note(20, 415, 920, 42, 'Pourquoi ? Beaucoup de box ne savent pas « revenir » vers le réseau local (pas de hairpin NAT / NAT loopback).\n'
           'Créez une zone « mail.exemple.fr » (et non « exemple.fr » entier) dans le DNS local, ou une ligne dans le fichier hosts.', 'jaune', 12)
    return s


# ------------------------------------------------------------------ 10 spf dkim dmarc
@reg('10-spf-dkim-dmarc')
def _():
    s = Svg(960, 470, 'Comment Gmail ou Outlook.com décide : SPF + DKIM + DMARC + PTR')
    s.box(20, 190, 180, 80, 'Message reçu', 'De : jean@exemple.fr\nIP : 82.64.12.34', 'gris', 'mail', taille=13)
    chk = [('PTR', '82.64.12.34 → mail.exemple.fr ?', 70), ('SPF', 'IP autorisée par exemple.fr ?', 160),
           ('DKIM', 'signature valide (clé mail._domainkey) ?', 250), ('DMARC', 'SPF ou DKIM alignés sur exemple.fr ?', 340)]
    for t, d, y in chk:
        s.box(280, y, 360, 66, t, d, 'violet', 'cle' if t == 'DKIM' else 'dns', taille=14)
        s.fleche(200, 230, 280, y + 33, 'gris', sw=1.6)
        s.fleche(640, y + 33, 720, 230, 'violet', sw=1.6)
    s.box(720, 150, 220, 70, 'Boîte de réception', 'tout est conforme', 'vert', 'bouclier', taille=13)
    s.box(720, 245, 220, 70, 'Indésirables / rejet', 'un point manque', 'rouge', 'feu', taille=13)
    s.note(20, 420, 920, 38, 'MCIE Mail Server › Délivrabilité vérifie chaque point et donne la valeur exacte à publier. Testez avec mail-tester.com (objectif 10/10).', 'bleu', 12)
    return s


# ------------------------------------------------------------------ 11 ISO
@reg('11-iso-deroulement')
def _():
    s = Svg(960, 400, 'Installation par l\'ISO : déroulement complet')
    et = [('Démarrage', 'clé USB / VM\nBIOS ou UEFI', 'gris'), ('Langue, réseau', 'automatiques\n(FR, DHCP)', 'bleu'),
          ('Vos réponses', 'nom, domaine,\nroot, disque', 'orange'), ('Questions MCIE', 'domaine mail,\nserveur, admin', 'orange'),
          ('Debian', 'téléchargé\ndepuis Internet', 'bleu'), ('1er démarrage', 'install.sh\nautomatique', 'teal'), ('Navigateur', 'https://IP:10999', 'vert')]
    w, g = 122, 12
    for i, (t, d, c) in enumerate(et):
        x = 20 + i * (w + g)
        s.box(x, 90, w, 100, t, d, c, taille=12.5)
        s.num(x + w / 2, 80, i + 1, 'navy')
        if i < len(et) - 1:
            s.fleche(x + w, 140, x + w + g, 140, 'gris', sw=1.8)
    s.rect(20, 220, 920, 155, C['grisc'], C['grism'], 10, 1)
    s.text(40, 248, 'Durée indicative (fibre, SSD) :', 13, C['navy'], 'start', 700)
    s.text(40, 274, '• Installation de Debian : 10 à 20 min   • Premier démarrage (Postfix, Dovecot, Rspamd, ClamAV) : 5 à 15 min', 12.5)
    s.text(40, 298, '• Suivi pendant le premier démarrage : sudo tail -f /var/log/mcie-installation.log', 12.5, mono=False)
    s.text(40, 322, '• À la fin, l\'écran de connexion affiche l\'adresse de l\'interface : https://ADRESSE-IP:10999 (identifiant admin)', 12.5)
    s.text(40, 346, '• Sans Internet au premier démarrage : nouvel essai automatique au démarrage suivant (3 essais).', 12.5)
    return s


# ------------------------------------------------------------------ 12 choix installation
@reg('12-choix-installation')
def _():
    s = Svg(960, 430, 'Quelle méthode d\'installation choisir ?')
    s.box(355, 55, 250, 62, 'Vous partez de…', None, 'navy', taille=15)
    s.box(40, 175, 260, 76, 'Une machine vide', 'PC, serveur, VM neuve', 'bleu', 'serveur', taille=13)
    s.box(350, 175, 260, 76, 'Un Debian 13 déjà installé', 'serveur, VPS, Proxmox LXC/VM', 'teal', 'serveur', taille=13)
    s.box(660, 175, 260, 76, 'Une version précédente', 'MCIE 1.x ou 2.x', 'violet', 'disque', taille=13)
    for x in (170, 480, 790):
        s.fleche(480, 117, x, 175, 'gris', sw=1.8)
    s.box(40, 300, 260, 100, 'ISO MCIE net install', 'clé USB (Rufus mode DD,\nbalenaEtcher, Ventoy) ou VM', 'orange', taille=13)
    s.box(350, 300, 260, 100, 'install.sh', 'unzip mcie-mail-server-2.5.2-debian13.zip\ncd mcie-mail-server-2.5.2\nsudo sh install.sh', 'orange', mono_sous=True, taille=13)
    s.box(660, 300, 260, 100, 'install.sh (mise à jour)', 'sauvegarde automatique,\nconfiguration migrée\net réappliquée', 'orange', taille=13)
    for x in (170, 480, 790):
        s.fleche(x, 251, x, 300, 'orange', sw=1.8)
    return s


# ------------------------------------------------------------------ 13 letsencrypt
@reg('13-letsencrypt')
def _():
    s = Svg(960, 330, 'Certificat Let\'s Encrypt : validation HTTP-01 par le port 80')
    s.box(20, 90, 200, 70, 'Let\'s Encrypt', 'autorité de certification', 'jaune', 'cert', taille=13)
    s.box(300, 90, 190, 70, 'Box', 'NAT 80 → 10080', 'orange', 'box', taille=13)
    s.box(570, 90, 370, 70, 'MCIE (HTTP public 10080)', '/.well-known/acme-challenge/…', 'navy', 'serveur', mono_sous=True, taille=13)
    s.fleche(220, 125, 300, 125, 'jaune', 'GET :80', label_dy=-10)
    s.fleche(490, 125, 570, 125, 'orange', ':10080', label_dy=-10)
    s.note(20, 195, 920, 115, 'Conditions : 1) « mail.exemple.fr » a un enregistrement A vers votre IP publique (vérifiez : nslookup mail.exemple.fr 1.1.1.1)\n'
           '2) le port 80 de la box est redirigé vers 10080 du serveur ; 3) rien d\'autre n\'utilise déjà le port 80 de la box (NAS, caméra…).\n'
           'Le certificat est valable 90 jours et renouvelé automatiquement. Il sert à Postfix, Dovecot et, si vous le cochez, à l\'administration.\n'
           'Alternative : vos propres fichiers (certificat + clé + chaîne, PEM ou DER) dans « Réglages et TLS » › Parcourir….\n'
           'Port 80 impossible à ouvrir ? Utilisez un certificat obtenu ailleurs (DNS-01 chez l\'hébergeur, certificat du NAS Synology…).', 'jaune', 12)
    return s


# ------------------------------------------------------------------ 14 annuaire
@reg('14-annuaire')
def _():
    s = Svg(960, 400, 'Comptes de messagerie : locaux ou depuis un annuaire LDAP / Active Directory')
    s.box(20, 70, 260, 80, 'Comptes locaux', 'créés dans « Comptes »', 'teal', 'annuaire', taille=13)
    s.box(20, 175, 260, 80, 'Synology LDAP Server', 'ldaps://nas:636 — uid', 'vert', 'nas', taille=13)
    s.box(20, 280, 260, 80, 'Active Directory', 'ldap://dc01:389 StartTLS', 'bleu', 'annuaire', taille=13)
    s.box(380, 150, 230, 110, 'MCIE Mail Server', 'Annuaire LDAP / AD\n1. liaison  2. test\n3. adresses', 'navy', 'serveur', taille=13)
    for y in (110, 215, 320):
        s.fleche(280, y, 380, 205, 'gris', sw=1.8)
    s.box(700, 110, 240, 70, 'Dovecot', 'authentifie (mot de passe\nde l\'annuaire)', 'teal', 'disque', taille=13)
    s.box(700, 230, 240, 70, 'Postfix', 'accepte les adresses\n(attribut mail)', 'bleu', 'mail', taille=13)
    s.fleche(610, 190, 700, 145, 'navy')
    s.fleche(610, 220, 700, 265, 'navy')
    s.note(380, 320, 560, 60, 'Un utilisateur de l\'annuaire doit avoir l\'attribut « mail ».\nLe mot de passe reste dans l\'annuaire : rien n\'est copié.', 'vert', 12)
    return s


# ------------------------------------------------------------------ 15 clients
@reg('15-clients')
def _():
    s = Svg(960, 380, 'Paramètres des clients de messagerie (Outlook, Thunderbird, iPhone, Android)')
    s.tableau(20, 60, ['', 'Serveur', 'Port', 'Sécurité', 'Identifiant'],
              [('Réception IMAP', 'mail.exemple.fr', '10993', 'SSL/TLS', 'adresse e-mail complète'),
               ('Envoi SMTP', 'mail.exemple.fr', '10465', 'SSL/TLS', 'adresse e-mail complète'),
               ('Envoi SMTP (variante)', 'mail.exemple.fr', '10587', 'STARTTLS', 'adresse e-mail complète'),
               ('Filtres Sieve', 'mail.exemple.fr', '4190', 'STARTTLS', 'adresse e-mail complète')],
              [190, 200, 100, 140, 290], hl=36, size=13, mono_cols=(1, 2))
    s.note(20, 260, 920, 100, 'Toujours le NOM du serveur, jamais l\'adresse IP : le certificat porte le nom. Avec l\'IP, Outlook coupe sans message (0x800CCC0E).\n'
           'Authentification : « mot de passe normal ». Le serveur sortant requiert une authentification (mêmes paramètres que l\'entrant).\n'
           'Si vous avez redirigé 993 → 10993 et 465 → 10465 sur la box, les ports standard fonctionnent aussi depuis Internet.\n'
           'Outlook « nouveau » (Windows 11) : Ajouter un compte › Options avancées › IMAP — saisissez les ports à la main.', 'jaune', 12)
    return s


# ------------------------------------------------------------------ 16 dépannage
@reg('16-depannage')
def _():
    s = Svg(960, 600, 'Dépannage : arbre de décision')
    s.box(330, 50, 300, 56, 'Ça ne marche pas', 'sudo mc-email-admin --reparer', 'rouge', mono_sous=True, taille=14)
    q = [(40, 'Je ne reçois rien', ['MX et A publiés ?', 'port 25 redirigé →\n10025 ?', 'test : telnet IP 25\ndepuis la 4G']),
         (360, 'Outlook ne se\nconnecte pas', ['nom (pas l\'IP) ?', 'DNS local / hosts\nsur le réseau local', 'port 10993 / 10465\nouvert ?']),
         (680, 'Mes messages arrivent\nen indésirables', ['SPF / DKIM / DMARC\npubliés ?', 'PTR = mail.exemple.fr ?', 'liste noire ?\n(Délivrabilité)'])]
    for x, t, items in q:
        s.box(x, 150, 240, 70, t, None, 'orange', taille=13)
        s.fleche(480, 106, x + 120, 150, 'gris', sw=1.6)
        for j, it in enumerate(items):
            y = 260 + j * 95
            s.box(x + 20, y, 200, 66, it, None, 'bleu', taille=12)
            s.fleche(x + 120, y - (29 if j else 40), x + 120, y, 'gris', sw=1.6)
    s.note(40, 548, 880, 36, 'Commandes utiles : mc-email-admin --diagnostic  •  journalctl -u postfix -u dovecot -f  •  mailq  •  ss -ltnp', 'gris', 12)
    return s


# ------------------------------------------------------------------ 17 hairpin
@reg('17-hairpin')
def _():
    s = Svg(960, 330, 'NAT loopback (hairpin) : pourquoi le nom ne marche pas toujours depuis chez vous')
    s.box(20, 110, 200, 70, 'PC local', '192.168.1.50', 'vert', 'pc', taille=13)
    s.box(380, 110, 200, 70, 'Box', 'IP publique 82.64.12.34', 'orange', 'box', taille=13)
    s.box(740, 110, 200, 70, 'Serveur', '192.168.1.20', 'navy', 'serveur', taille=13)
    s.fleche(220, 135, 380, 135, 'vert', 'vers 82.64.12.34:10993', label_dy=-12)
    s.fleche(580, 135, 740, 135, 'gris', 'si la box sait « revenir »', label_dy=-12, dash='6,4')
    s.text(480, 215, '✗ Beaucoup de box (et certains routeurs) n\'appliquent PAS leurs redirections au trafic interne.', 13, C['rouge'], 'middle', 600)
    s.note(20, 240, 920, 70, 'Solutions (au choix) : 1) DNS local : mail.exemple.fr → 192.168.1.20 (recommandé)   2) fichier hosts sur chaque PC\n'
           '3) activer « NAT loopback / NAT reflection » (pfSense : System › Advanced › Firewall & NAT › NAT Reflection = Pure NAT ;\n'
           'OPNsense : Pare-feu › Paramètres › Avancé › Réflexion NAT ; MikroTik : règle srcnat masquerade LAN → serveur).', 'jaune', 12)
    return s


# ------------------------------------------------------------------ 18 VM
@reg('18-vm-reseau')
def _():
    s = Svg(960, 400, 'Machine virtuelle : choisir le bon mode réseau')
    s.rect(20, 70, 450, 140, C['vertc'], C['vert'], 10, 2)
    s.text(40, 98, 'Pont (Bridged) — RECOMMANDÉ', 14, C['vert'], 'start', 700)
    s.text(40, 130, 'La VM obtient sa propre IP sur le réseau de la box\n(ex. 192.168.1.20) : les redirections de la box\npointent directement vers elle.', 12.5)
    s.rect(490, 70, 450, 140, C['rougec'], C['rouge'], 10, 2)
    s.text(510, 98, 'NAT de l\'hyperviseur — à éviter', 14, C['rouge'], 'start', 700)
    s.text(510, 130, 'La VM est cachée derrière l\'hôte : il faut une\nredirection de plus (hyperviseur) et une sur la box.\nLe serveur ne voit pas les vraies IP des clients.', 12.5)
    s.tableau(20, 235, ['Hyperviseur', 'Où régler', 'Valeur'],
              [('VMware Workstation', 'VM › Settings › Network Adapter', 'Bridged (Replicate physical state)'),
               ('VirtualBox', 'Configuration › Réseau › Carte 1', 'Accès par pont'),
               ('Proxmox VE', 'VM › Hardware › Network Device', 'vmbr0 (pont vers la carte physique)'),
               ('Hyper-V', 'Gestionnaire de commutateur virtuel', 'Commutateur externe')], [200, 360, 360], hl=30, size=12.5)
    return s


# ------------------------------------------------------------------ 19 sécurité
@reg('19-securite')
def _():
    s = Svg(960, 400, 'Défense en profondeur : les couches de protection')
    couches = [('Box / pare-feu périmétrique', 'seuls les ports utiles sont redirigés', 'orange'),
               ('nftables (serveur)', 'ports ouverts selon la configuration', 'rouge'),
               ('fail2ban', 'bannit après échecs répétés (jamais le réseau local)', 'rouge'),
               ('TLS partout', 'IMAPS, SMTPS, STARTTLS, HTTPS ; MTA-STS', 'jaune'),
               ('Rspamd + ClamAV', 'spam, hameçonnage, virus', 'violet'),
               ('Administration', 'réseau local, liste d\'IP, 2FA (TOTP), journal d\'audit', 'navy')]
    for i, (t, d, c) in enumerate(couches):
        m = i * 32
        s.rect(20 + m, 55 + i * 52, 920 - 2 * m, 330 - i * 52, C[c + 'c'] if c + 'c' in C else C['bleuc'], C[c], 12, 2)
        s.text(40 + m, 80 + i * 52, t, 14, C[c], 'start', 700)
        s.text(330, 80 + i * 52, d, 12.5, C['texte'])
    return s


# ------------------------------------------------------------------ 20 sauvegarde
@reg('20-sauvegarde')
def _():
    s = Svg(960, 330, 'Sauvegarde et restauration : quoi sauvegarder ?')
    items = [('/etc/mc-email-admin', 'configuration, comptes,\nmots de passe (root seul)', 'navy'),
             ('/var/mail/vhosts', 'boîtes aux lettres\n(Maildir)', 'teal'), ('/var/lib/rspamd/dkim', 'clés DKIM\n(sinon re-publier le DNS)', 'violet'),
             ('/etc/ssl/mc-email', 'certificats\ninstallés', 'jaune')]
    for i, (t, d, c) in enumerate(items):
        x = 20 + i * 232
        s.box(x, 70, 215, 90, t, d, c, 'disque', mono_sous=False, taille=12.5)
        s.fleche(x + 107, 160, 480, 210, 'gris', sw=1.6)
    s.box(280, 210, 400, 70, 'NAS / disque externe', 'Sauvegardes (MCIE), rsync, Hyper Backup', 'vert', 'nas', taille=13)
    s.text(480, 310, 'Règle 3-2-1 : 3 copies, 2 supports différents, 1 copie hors site. Testez une restauration au moins une fois.', 12.5, C['gris'], 'middle')
    return s


# ------------------------------------------------------------------ 21 modèle formulaire box
@reg('21-modele-redirection')
def _():
    s = Svg(960, 420, 'Modèle de référence : formulaire de redirection de port (toutes box)')
    s.rect(120, 55, 720, 340, C['blanc'], C['grism'], 12, 2)
    s.rect(120, 55, 720, 44, C['navy'], C['navy'], 12, 0)
    s.rect(120, 85, 720, 14, C['navy'], C['navy'], 0, 0)
    s.text(140, 84, 'Ajouter une redirection  (NAT / PAT / Serveur virtuel / Port forwarding)', 14, C['blanc'], 'start', 700)
    champs = [('Nom / commentaire', 'MCIE-SMTP'), ('Protocole', 'TCP'), ('Port externe (public, WAN)', '25'),
              ('Adresse IP de destination (LAN)', '192.168.1.20'), ('Port interne (de destination)', '10025'),
              ('IP source autorisée', 'Toutes (0.0.0.0/0)'), ('Activer', '☑ Oui')]
    for i, (l, v) in enumerate(champs):
        y = 130 + i * 36
        s.text(150, y, l, 13, C['texte'], 'start', 600)
        s.rect(470, y - 18, 330, 26, C['grisc'], C['grism'], 5, 1)
        s.text(482, y, v, 13, C['navy'], 'start', 600, mono=True)
    s.text(480, 410, 'Répétez pour 80 → 10080, 443 → 10443, 10465, 10587, 10993 (même port), 4190 si besoin.', 12.5, C['gris'], 'middle')
    return s


# ------------------------------------------------------------------ 22 port 25 FAI
@reg('22-fai-port25')
def _():
    s = Svg(960, 450, 'FAI grand public : port 25 sortant et DNS inverse (situation habituelle)')
    lignes = [('Free', 'Bloqué, DÉBLOCABLE', 'Oui (IPv4 full-stack)', 'Direct possible'),
              ('Orange / Sosh', 'Bloqué', 'Non (offres Pro)', 'Relais smtp.orange.fr'),
              ('SFR / RED', 'Bloqué (selon box)', 'Non (offres Pro)', 'Relais smtp.sfr.fr'),
              ('Bouygues Telecom', 'Bloqué, parfois déblocable', 'Non (offres Pro)', 'Relais smtp.bbox.fr'),
              ('Proximus / VOO / Telenet', 'Bloqué', 'Non', 'Relais du FAI'),
              ('Swisscom', 'Bloqué', 'Non', 'Relais du FAI'),
              ('Offres Pro, OVHcloud', 'Ouvert', 'Oui', 'Direct')]
    s.tableau(20, 60, ['Fournisseur', 'Port 25 sortant', 'PTR personnalisable', 'Envoi conseillé'], lignes,
              [230, 240, 220, 230], hl=36, size=13)
    s.note(20, 370, 920, 62, 'Ces règles évoluent : vérifiez toujours avec « sudo mc-email-admin --reparer » (test réel du port 25 sortant).\n'
           'La RÉCEPTION (port 25 entrant) fonctionne chez la plupart des FAI ; c\'est l\'ENVOI direct qui pose problème.\n'
           'Sans PTR personnalisable, Outlook.com/Hotmail refuse souvent les envois directs : utilisez un relais.', 'jaune', 12)
    return s


# ------------------------------------------------------------------ 23 chaîne de construction
@reg('23-kit-chaine')
def _():
    s = Svg(960, 520, 'construire-iso.sh : de l\'ISO officielle à l\'ISO MCIE Mail')
    s.box(20, 70, 200, 80, 'ISO officielle', 'debian-13.x-amd64-\nnetinst.iso', 'gris', 'disque', taille=13)
    s.box(20, 400, 200, 80, 'Kit MCIE', 'preseed.cfg, mcie/,\nguides/', 'orange', 'cle', taille=13)
    et = [('1. Extraction', 'xorriso -osirrox', 'bleu'), ('2. initrd + preseed', 'cpio | gzip >> initrd.gz', 'violet'),
          ('3. Dossier /mcie', 'application, scripts, PDF', 'orange'), ('4. Menus', 'isolinux + GRUB', 'teal'),
          ('5. md5sum.txt', 'sommes de contrôle', 'teal'), ('6. Reconstruction', 'xorriso -boot_image\nany replay', 'navy')]
    for i, (t, d, c) in enumerate(et):
        y = 60 + i * 72
        s.box(300, y, 300, 60, t, d, c, taille=13)
        if i < len(et) - 1:
            s.fleche(450, y + 60, 450, y + 72, 'gris', sw=1.6)
    s.fleche(220, 110, 300, 90, 'gris')
    s.fleche(220, 440, 300, 170, 'orange', sw=1.6)
    s.fleche(220, 440, 300, 245, 'orange', sw=1.6)
    s.box(680, 300, 260, 100, 'ISO MCIE Mail', 'mcie-mail-2.5.2-\ndebian-13-amd64-netinst.iso\n+ .sha256', 'vert', 'disque', taille=13)
    s.fleche(600, 450, 680, 360, 'navy')
    s.note(680, 70, 260, 165, 'Conservé à l\'identique :\n• secteur d\'amorçage BIOS\n  (isolinux, MBR hybride)\n• image EFI (efi.img, GRUB\n  signé, Secure Boot)\n• tous les paquets du CD\n\nDurée : 30 à 90 secondes\nTaille : ISO + 1 à 2 Mo', 'bleu', 12)
    return s


# ------------------------------------------------------------------ 24 contenu de l'ISO
@reg('24-iso-contenu')
def _():
    s = Svg(960, 470, 'Ce que le kit ajoute ou modifie dans l\'ISO')
    lignes = [('/install.amd/initrd.gz', 'modifié', '+ preseed.cfg (installateur texte)'),
              ('/install.amd/gtk/initrd.gz', 'modifié', '+ preseed.cfg (installateur graphique)'),
              ('/isolinux/*.cfg', 'modifié', 'titres du menu BIOS'),
              ('/boot/grub/grub.cfg', 'modifié', 'titres du menu UEFI'),
              ('/md5sum.txt', 'recalculé', 'contrôle d\'intégrité du support'),
              ('/mcie/mcie-mail-server-2.5.2/', 'ajouté', 'l\'application (mcemail, install.sh…)'),
              ('/mcie/questions.sh + mcie.templates', 'ajouté', 'questions MCIE (debconf)'),
              ('/mcie/late.sh', 'ajouté', 'copie vers le disque en fin d\'installation'),
              ('/mcie/premier-demarrage.sh + .service', 'ajouté', 'install.sh au premier démarrage'),
              ('/mcie/guides/*.pdf', 'ajouté', 'guides, copiés dans /usr/share/doc'),
              ('/mcie/preseed.cfg, LISEZ-MOI.txt', 'ajouté', 'copie lisible de la préconfiguration')]
    s.tableau(20, 55, ['Chemin dans l\'ISO', 'Action', 'Rôle'], lignes, [380, 130, 410], hl=34, size=12.5, mono_cols=(0,))
    return s


# ------------------------------------------------------------------ 25 chronologie des scripts
@reg('25-chronologie-scripts')
def _():
    s = Svg(960, 430, 'Quand chaque fichier du kit intervient')
    s.rect(20, 60, 920, 34, C['navy'], C['navy'], 6, 0)
    for x, t in [(130, 'Démarrage du support'), (390, 'Installateur Debian (d-i)'), (650, 'Fin d\'installation'), (850, '1er démarrage')]:
        s.text(x, 82, t, 13, C['blanc'], 'middle', 700)
    items = [(30, 'initrd.gz', 'preseed.cfg lu\ndès le démarrage', 'violet'), (270, 'partman/early_command', 'questions.sh :\ndomaine, serveur, admin', 'orange'),
             (530, 'preseed/late_command', 'late.sh : copie dans\n/target (le disque)', 'orange'), (760, 'systemd', 'premier-demarrage.sh\n→ install.sh', 'teal')]
    for x, t, d, c in items:
        s.box(x, 120, 180 if x != 760 else 175, 90, t, d, c, taille=12)
    for x1, x2 in [(210, 270), (450, 530), (710, 760)]:
        s.fleche(x1, 165, x2, 165, 'gris')
    s.tableau(20, 240, ['Étape', 'Exécuté par', 'Environnement', 'Journal'],
              [('preseed.cfg', 'debian-installer', 'mémoire (initrd)', '/var/log/installer/syslog'),
               ('questions.sh', 'partman (debconf)', 'busybox, /cdrom monté', '/var/log/installer/syslog'),
               ('late.sh', 'finish-install', 'busybox, disque dans /target', '/var/log/installer/syslog'),
               ('premier-demarrage.sh', 'systemd (une fois)', 'Debian installé, réseau', '/var/log/mcie-installation.log')],
              [210, 200, 260, 250], hl=32, size=12, mono_cols=(0, 3))
    return s


# ------------------------------------------------------------------ 26 étapes de la configuration de base
@reg('26-config-base-etapes')
def _():
    s = Svg(960, 430, 'Configuration de base du serveur : les étapes dans l\'ordre')
    et = [('1. Plan', 'adresse, passerelle,\nDNS, nom', 'gris', 'dns'), ('2. Connexion', 'utilisateur + sudo', 'bleu', 'pc'),
          ('3. Clavier, heure', 'fr, Europe/Paris,\nNTP', 'bleu', 'pc'), ('4. Carte réseau', 'ip -br link\nifupdown ou NM ?', 'teal', 'routeur'),
          ('5. IP fixe + DNS', 'interfaces /\nnmcli, resolv.conf', 'orange', 'routeur'), ('6. Nom complet', 'hostnamectl\n/etc/hosts', 'orange', 'serveur'),
          ('7. Mises à jour', 'apt full-upgrade\nunattended-upgrades', 'violet', 'disque'), ('8. SSH', 'clé ed25519\ndepuis le PC', 'violet', 'cle')]
    for i, (t, d, c, ic) in enumerate(et):
        col, lig = i % 4, i // 4
        x, y = 20 + col * 235, 60 + lig * 135
        s.box(x, y, 215, 95, t, d, c, ic, taille=13)
        if col < 3:
            s.fleche(x + 215, y + 47, x + 235, y + 47, 'gris', sw=1.6)
    s.chemin([(910, 155), (910, 178), (127, 178), (127, 195)], 'gris', sw=1.6)
    s.note(20, 335, 920, 80, 'Puis : 9. vérifications (ping passerelle, ping 1.1.1.1, ping deb.debian.org, hostname -f, timedatectl, apt update, SSH depuis le PC)\n'
           '10. redémarrage et nouvelle vérification  →  11. MCIE Mail Server : sudo mc-email-admin --reparer (ISO) ou sudo sh install.sh\n'
           'Faites les étapes 4 à 6 sur la CONSOLE du serveur : un changement d\'adresse coupe la session SSH.', 'jaune', 12.5)
    return s


# ------------------------------------------------------------------ 27 ifupdown ou NetworkManager
@reg('27-ip-fixe-choix')
def _():
    s = Svg(960, 470, 'Adresse IP fixe : quel outil gère la carte réseau ?')
    s.box(330, 55, 300, 70, 'systemctl is-active', 'NetworkManager', 'navy', 'serveur', mono_sous=True, taille=14)
    s.box(40, 175, 400, 75, 'inactive → ifupdown', 'serveur sans bureau (ISO MCIE)', 'teal', 'routeur', taille=14)
    s.box(520, 175, 400, 75, 'active → NetworkManager', 'Debian avec bureau (GNOME, Xfce…)', 'orange', 'routeur', taille=14)
    s.fleche(400, 125, 240, 175, 'teal', sw=1.8)
    s.fleche(560, 125, 720, 175, 'orange', sw=1.8)
    s.rect(40, 270, 400, 180, '#1E2633', '#1E2633', 8, 0)
    s.text(55, 295, '/etc/network/interfaces\n\nauto ens33\niface ens33 inet static\n    address 192.168.1.20/24\n    gateway 192.168.1.254\n\n/etc/resolv.conf : nameserver …', 12.5, '#E8EDF4', mono=True)
    s.rect(520, 270, 400, 180, '#1E2633', '#1E2633', 8, 0)
    s.text(535, 295, 'nmcli connection modify "$C" \\\n  ipv4.method manual \\\n  ipv4.addresses 192.168.1.20/24 \\\n  ipv4.gateway 192.168.1.254 \\\n  ipv4.dns "192.168.1.254 1.1.1.1"\nnmcli connection up "$C"\n(ou : sudo nmtui)', 12.5, '#E8EDF4', mono=True)
    return s


# ------------------------------------------------------------------ 28 plan d'adressage
@reg('28-plan-adressage')
def _():
    s = Svg(960, 470, 'Plan d\'adressage du réseau local (exemple 192.168.1.0/24)')
    s.nuage(20, 70, 170, 95, 'Internet', 'IP publique')
    s.box(250, 80, 210, 80, 'Box / routeur', 'passerelle + DNS\n192.168.1.254', 'orange', 'box', taille=13)
    s.fleche(190, 120, 250, 120, 'gris', double=True)
    s.box(540, 60, 190, 70, 'Serveur MAIL', 'IP FIXE 192.168.1.20', 'navy', 'serveur', taille=13)
    s.box(540, 145, 190, 70, 'PC d\'administration', 'DHCP (ex. .123)', 'gris', 'pc', taille=13)
    s.box(760, 60, 180, 70, 'NAS / AD', 'fixe .2 à .9', 'vert', 'nas', taille=13)
    s.box(760, 145, 180, 70, 'Imprimante…', 'fixe ou bail', 'gris', 'pc', taille=13)
    s.fleche(460, 110, 540, 95, 'gris', sw=1.6)
    s.fleche(460, 125, 540, 180, 'gris', sw=1.6)
    # barre des adresses
    y = 270
    s.text(20, y - 18, 'Répartition des adresses 192.168.1.1 → 192.168.1.254', 13, C['navy'], 'start', 700)
    seg = [(1, 49, 'Adresses fixes : NAS, AD,\nserveurs (MAIL = .20)', 'teal'), (50, 99, 'libre', 'gris'),
           (100, 200, 'Plage DHCP de la box\n(PC, téléphones, invités)', 'bleu'), (201, 253, 'libre', 'gris')]
    X0, L = 20, 920
    def px(a): return X0 + (a - 1) / 253.0 * L
    for a, b, t, c in seg:
        if t:
            s.rect(px(a), y, px(b + 1) - px(a), 44, C.get(c + 'c', C['grisc']), C[c], 4, 1.2)
            s.text((px(a) + px(b + 1)) / 2, y + 18, t, 11, C['texte'], 'middle', 600)
    s.rect(px(254) - 4, y - 4, 10, 52, C['orange'], C['orange'], 2, 0)
    s.text(px(254) - 8, y + 70, '.254 box', 11, C['orange'], 'end', 700)
    s.note(20, 345, 920, 105, 'Règles :\n• l\'adresse fixe du serveur est choisie HORS de la plage DHCP de la box (ici .20, alors que le DHCP distribue .100 à .200) ;\n• vérifiez qu\'elle est libre : ping 192.168.1.20 doit échouer AVANT la configuration ;\n• une adresse = une seule machine (attention aux VM de test et aux clones) ;\n• le même plan sert aux redirections de la box (guide 3) et au DNS local (guide 4).', 'jaune', 12)
    return s


# ------------------------------------------------------------------ 29 points critiques
@reg('29-points-critiques')
def _():
    s = Svg(960, 470, 'Points critiques : où ça bloque, et quoi vérifier en premier')
    cases = [('Kit ISO', 'révision 4 ? dossier vide ?\nancien kit supprimé ?', 'rouge'),
             ('Signature Debian', 'debian-keyring + gpgv\n(« Pas de clef publique »)', 'orange'),
             ('Réseau du serveur', 'IP fixe, DNS, hostname -f\n(guide 2)', 'teal'),
             ('Box / FAI', 'IPv4 full-stack, port 25,\nune seule traduction', 'orange'),
             ('DNS public', 'MX, A, SPF, DKIM, DMARC,\nPTR, Cloudflare gris', 'bleu'),
             ('Réseau local', 'nom (pas l\'IP), DNS local,\nNAT loopback', 'vert'),
             ('Machines virtuelles', 'Pont, même IP, console\n→ SSH', 'violet'),
             ('Délivrabilité', 'relais SMTP, PBL,\nmail-tester 10/10', 'jaune')]
    for i, (t, d, c) in enumerate(cases):
        col, lig = i % 4, i // 4
        x, y = 20 + col * 235, 60 + lig * 150
        s.box(x, y, 215, 120, t, d, c, taille=14)
        s.num(x + 200, y + 14, i + 1, 'navy', 12)
    s.note(20, 370, 920, 80, 'Les trois réflexes : 1) vérifier ce qui tourne vraiment (version, révision, dossier)  2) repartir d\'un dossier vide\n'
           '3) lire le journal complet : …iso.log, /var/log/mcie-installation.log, sudo mc-email-admin --reparer\n'
           'Chaque case renvoie à une section du guide 7.', 'gris', 12.5)
    return s


# ------------------------------------------------------------------ 30 ISO bureau
@reg('30-iso-bureau')
def _():
    s = Svg(960, 440, 'Type « bureau graphique » : Debian 13 + Xfce, Firefox ouvert sur l\'administration')
    et = [('Ouverture de session', 'LightDM (Xfce)', 'gris', 'pc'), ('Démarrage auto', '/etc/xdg/autostart/\nmcie-admin.desktop', 'teal', 'serveur'),
          ('Firefox ESR', 'politique d\'entreprise :\npage d\'accueil + favoris', 'orange', 'pc'), ('https://localhost:10999', 'administration MCIE\nsans alerte', 'vert', 'cert')]
    for i, (t, d, c, ic) in enumerate(et):
        x = 20 + i * 237
        s.box(x, 70, 217, 90, t, d, c, ic, taille=13)
        if i < 3:
            s.fleche(x + 217, 115, x + 237, 115, 'gris', sw=1.8)
    s.box(20, 215, 280, 80, 'Autorité locale MCIE', '/usr/local/share/mcie/\nmcie-ca.crt (10 ans)', 'jaune', 'cert', taille=13)
    s.box(340, 215, 280, 80, 'Certificat d\'administration', 'localhost, 127.0.0.1, nom,\nIP — CA:FALSE, 825 jours', 'jaune', 'cert', taille=13)
    s.box(660, 215, 280, 80, 'Firefox + système', 'Certificates.Install +\nupdate-ca-certificates', 'jaune', 'bouclier', taille=13)
    s.fleche(300, 255, 340, 255, 'jaune', 'signe', label_dy=-10)
    s.fleche(620, 255, 660, 255, 'jaune', 'reconnu', label_dy=-10)
    s.note(20, 320, 920, 100, 'Pourquoi une autorité locale ? Firefox refuse un certificat auto-signé de type « autorité » utilisé directement par un site\n'
           '(erreur CA_CERT_USED_AS_END_ENTITY). Le type bureau crée donc une petite autorité MCIE qui signe le certificat de\n'
           'l\'administration ; Firefox lui fait confiance grâce à sa politique d\'entreprise (/etc/firefox/policies/policies.json).\n'
           'Depuis un autre PC : importez mcie-ca.crt (Windows : certlm.msc › Autorités de certification racines de confiance ;\n'
           'Firefox : Paramètres › Vie privée et sécurité › Certificats › Importer) pour ouvrir https://IP-OU-NOM:10999 sans alerte.', 'jaune', 12)
    return s


# ------------------------------------------------------------------ 31 parcours de A à Z
@reg('31-parcours-a-z')
def _():
    s = Svg(960, 430, 'De A à Z : 10 étapes, du PC vide au premier e-mail')
    et = [('1. Une ISO', '2 types d\'installation', 'gris', 0), ('2. Fabriquer', 'une commande', 'orange', 6), ('3. Support', 'clé USB / VM', 'gris', 1),
          ('4. Installer', 'serveur ou bureau', 'bleu', 1), ('5. 1er démarrage', 'installation auto', 'bleu', 1),
          ('6. Base serveur', 'IP fixe, nom, SSH', 'teal', 2), ('7. Box', 'ports, FAI', 'orange', 3), ('8. DNS', 'MX, SPF, DKIM…', 'violet', 4),
          ('9. Comptes', 'clients, 2FA', 'vert', 5), ('10. Vérifier', '--reparer, 10/10', 'vert', 5)]
    for i, (t, d, c, g) in enumerate(et):
        col, lig = i % 5, i // 5
        x, y = 20 + col * 187, 65 + lig * 150
        s.box(x, y, 170, 85, t, d, c, taille=13)
        s.pill(x + 85, y + 108, 'guide %d' % g, 'navy', 11)
        if col < 4:
            s.fleche(x + 170, y + 42, x + 187, y + 42, 'gris', sw=1.6)
    s.chemin([(910, 150), (910, 192), (105, 192), (105, 215)], 'gris', sw=1.6)
    s.note(20, 370, 920, 44, 'En cas de blocage à n\'importe quelle étape : guide 8 (points critiques), puis sudo mc-email-admin --reparer.', 'jaune', 12.5)
    return s


# ------------------------------------------------------------------ 32 lien vers le portail
@reg('32-lien-portail')
def _():
    s = Svg(960, 470, 'Le lien vers le portail d\'administration, selon le type d\'installation')
    s.box(20, 60, 450, 60, 'Serveur en ligne de commande', 'pas de bureau : le lien est affiché à la console', 'teal', 'serveur', taille=14)
    s.box(490, 60, 450, 60, 'Bureau graphique Xfce', 'icône, menu et Firefox ouvert automatiquement', 'orange', 'pc', taille=14)
    g = [('Écran de connexion', '/etc/issue.d/mcie.issue\nhttps://\\4:10999 (IP réelle)'),
         ('À chaque session (console, SSH)', '/etc/update-motd.d/60-mcie\nencadré « portail d\'administration »'),
         ('Commande mcie-portail', 'adresses + état du service\n--court : une ligne')]
    d = [('Icône sur le bureau', '« MCIE Mail Server Administration »\n(posée à chaque ouverture de session)'),
         ('Menu Applications › Internet', 'même raccourci\n+ favoris Firefox « MCIE Mail Server »'),
         ('Ouverture de session', 'Firefox → https://localhost:10999\nsans alerte (autorité locale MCIE)')]
    for i, (t, x) in enumerate(g):
        s.box(20, 140 + i * 95, 450, 80, t, x, 'teal', taille=13)
    for i, (t, x) in enumerate(d):
        s.box(490, 140 + i * 95, 450, 80, t, x, 'orange', taille=13)
    s.note(20, 432, 920, 30, 'Le type bureau a aussi les trois affichages de gauche (console, SSH, mcie-portail).', 'jaune', 12)
    return s


# ------------------------------------------------------------------ 33 mise en service
@reg('33-mise-en-service')
def _():
    s = Svg(960, 500, 'Mise en service : du premier démarrage au webmail des utilisateurs')
    et = [('Premier démarrage', 'MCIE + webmail\ns\'installent seuls', 'gris'), ('sudo mcie-config', 'assistant en menus\nconsole ou SSH', 'teal'),
          ('Portail :10999', 'mot de passe perso\nassistant 9 étapes', 'orange'), ('Comptes', 'locaux ou\nLDAP / AD', 'vert'), ('Webmail :10445', 'adresse e-mail\n+ mot de passe', 'bleu')]
    for i, (t, d, c) in enumerate(et):
        x = 20 + i * 188
        s.box(x, 60, 170, 90, t, d, c, taille=13)
        if i < 4:
            s.fleche(x + 170, 105, x + 188, 105, 'gris', sw=1.8)
    m = [('1', 'Réseau', 'IP fixe, passerelle, DNS'), ('2', 'Nom', 'hostname, /etc/hosts'), ('3', 'Messagerie', 'domaine, contact@'),
         ('4', 'Annuaire', 'local, LDAP, AD + test'), ('5', 'Admin MCIE', 'mot de passe, accès'), ('6', 'Appliquer', 'puis vérifier et réparer'),
         ('7', 'Webmail', 'adresse, port, service'), ('8', 'Portail', 'adresses du portail')]
    for i, (n, t, d) in enumerate(m):
        col, lig = i % 4, i // 4
        x, y = 20 + col * 235, 190 + lig * 95
        s.box(x, y, 215, 78, '%s. %s' % (n, t), d, 'teal', taille=13)
    s.chemin([(293, 150), (293, 172)], 'teal', sw=1.6)
    s.note(20, 390, 920, 96, 'Puis, pour Internet : redirections sur la box (25, 80, 443, 10465, 10587, 10993 et 10445 pour le webmail ; jamais 10999) — guide 4 ;\n'
           'DNS public A, MX, SPF, DKIM, DMARC et PTR — guide 5. Les utilisateurs n\'ont rien à configurer : ils ouvrent le webmail\n'
           'et saisissent leur adresse e-mail (ou prenom.nom) et le mot de passe de leur boîte — guide 10.', 'jaune', 12.5)
    return s


def main():
    for nom, fn in S.items():
        fn().ecrire(os.path.join(OUT, nom + '.svg'))
    print('%d schémas écrits dans %s' % (len(S), os.path.abspath(OUT)))


if __name__ == '__main__':
    main()
