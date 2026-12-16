# -*- coding: utf-8 -*-
"""Construit les guides MCIE Mail : Markdown (GitHub), HTML autonome et PDF.

    python3 outils/construire.py [chemin/vers/mcie-mail-server-X.Y.Z]

Sources : outils/sources/*.md (avec {{MARQUEURS}}), images : images/*.svg (outils/schemas.py).
Sorties : *.md (racine docs, pour GitHub), html/*.html, pdf/*.pdf.
"""
import base64
import datetime
import html as H
import os
import re
import sys

import markdown

ICI = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.dirname(ICI)
APP = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else os.path.join(DOCS, '..')
sys.path.insert(0, os.path.abspath(APP))
from mcemail import routeurs  # noqa: E402

VERSION = re.search(r"^VERSION = '(.+)'", open(os.path.join(APP, 'mcemail', 'core.py'), encoding='utf-8').read(), re.M).group(1)
MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
AUJ = datetime.date.today()
DATE = '%d %s %d' % (AUJ.day, MOIS[AUJ.month - 1], AUJ.year)

app_md, fai_md = routeurs.markdown()
heb_md, enreg_md = routeurs.markdown_hebergeurs()
dnsl_md, ldap_md = routeurs.markdown_dns_local()
MARQUEURS = {'VERSION': VERSION, 'TABLE_APPAREILS': app_md, 'TABLE_FAI': fai_md, 'TABLE_HEBERGEURS': heb_md,
             'TABLE_ENREG': enreg_md, 'TABLE_DNS_LOCAL': dnsl_md, 'TABLE_LDAP': ldap_md}


def lire(nom):
    t = open(os.path.join(ICI, 'sources', nom), encoding='utf-8').read()
    meta = {}
    m = re.match(r'^---\n(.*?)\n---\n', t, re.S)
    if m:
        for l in m.group(1).splitlines():
            k, _, v = l.partition(':')
            meta[k.strip()] = v.strip()
        t = t[m.end():]
    for k, v in MARQUEURS.items():
        t = t.replace('{{%s}}' % k, v)
        meta = {mk: mv.replace('{{%s}}' % k, v) for mk, mv in meta.items()}
    return meta, t.strip() + '\n'


GUIDES = [lire(n) + (n,) for n in sorted(os.listdir(os.path.join(ICI, 'sources'))) if n.endswith('.md')]


_CACHE = {}


def svg_data(nom):
    """Image intégrée (fichier autonome) : SVG tel quel, PNG converti en JPEG (taille réduite)."""
    if nom in _CACHE:
        return _CACHE[nom]
    chemin = os.path.join(DOCS, 'images', nom)
    if nom.endswith('.svg'):
        with open(chemin, 'rb') as f:
            r = 'data:image/svg+xml;base64,' + base64.b64encode(f.read()).decode()
    else:
        import io
        from PIL import Image
        im = Image.open(chemin).convert('RGB')
        if im.width > 1400:
            im = im.resize((1400, int(im.height * 1400 / im.width)))
        b = io.BytesIO()
        im.save(b, 'JPEG', quality=84, optimize=True)
        r = 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()
    _CACHE[nom] = r
    return r


def md_html(t):
    corps = markdown.markdown(t, extensions=['tables', 'fenced_code', 'toc', 'sane_lists', 'attr_list'],
                              extension_configs={'toc': {'permalink': False, 'slugify': slug}})
    # images : figure + légende, SVG intégré (fichier autonome)
    corps = re.sub(r'<p><img alt="([^"]*)" src="images/([^"]+)" ?/?></p>',
                   lambda m: '<figure><img alt="%s" src="%s"><figcaption>%s</figcaption></figure>' % (m.group(1), svg_data(m.group(2)), m.group(1)), corps)
    # encadrés
    corps = corps.replace('<blockquote>', '<div class="encadre">').replace('</blockquote>', '</div>')
    # tableaux larges
    corps = re.sub(r'<table>', '<div class="tw"><table>', corps).replace('</table>', '</table></div>')
    return corps


def slug(v, sep):
    import unicodedata
    v = unicodedata.normalize('NFKD', v).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', sep, v).strip(sep)


def sommaire(corps):
    L = []
    for niv, ident, txt in re.findall(r'<h([123]) id="([^"]+)">(.*?)</h\1>', corps):
        L.append('<li class="n%s"><a href="#%s">%s</a></li>' % (niv, ident, re.sub('<[^>]+>', '', txt)))
    return '<ul class="sommaire">%s</ul>' % ''.join(L)


COURT = {'0': 'De A à Z', '1': 'Installation', '2': 'Configuration de base', '3': 'Interface', '4': 'Réseau', '5': 'DNS',
         '6': 'Exploitation', '7': 'Construction ISO', '8': 'Points critiques', '9': 'Mise en service', '10': 'Webmail'}
POUR = {'0': 'Tous, pour commencer : le parcours complet en 10 étapes, une ISO pour serveur ou bureau, règles essentielles',
        '1': 'Tous : installer par l\'ISO (menu MCIE, type serveur ou bureau, écrans de l\'installateur) ou install.sh, lien vers le portail, première connexion',
        '2': 'Tous, juste après l\'installation : adresse IP fixe en ligne de commande ou en mode graphique, nom complet, DNS, heure, sudo, SSH',
        '3': 'Tous : l\'interface d\'administration page par page, captures d\'écran annotées',
        '4': 'Mise en ligne : ports, box des FAI, routeurs, pare-feu, DMZ, port 25, IPv6',
        '5': 'Mise en ligne : zone DNS, hébergeurs, PTR, SPF/DKIM/DMARC, DNS local, certificats',
        '6': 'Au quotidien : comptes, annuaire LDAP/AD, clients, sécurité, sauvegardes, dépannage, commandes',
        '7': 'Formateurs, mainteneurs : fabriquer l\'ISO, thème MCIE du menu de démarrage, personnaliser, tester, publier',
        '8': 'Quand ça bloque : symptôme → cause → solution',
        '9': 'Tous, au premier démarrage : l\'assistant mcie-config (IP, DNS, nom, messagerie, LDAP/AD, admin, webmail) puis le portail, de bout en bout',
        '10': 'Utilisateurs et administrateur : le webmail (courrier, calendrier, contacts, tâches, règles, absence), installation, GitHub'}
PARCOURS = [('Avoir une vue d\'ensemble avant de commencer', '0 (De A à Z)'),
            ('Mettre en service pas à pas, avec l\'assistant de configuration', '1 (installer) → 9 (mcie-config puis portail) → 4 → 5'),
            ('Former ou aider les utilisateurs du webmail', '10 (§ 2 à 11) ; fiche utilisateur : 9 (§ 11.2)'),
            ('Installer un serveur sur une machine vide', '0 → 1 (méthode A) → 2 → 3 → 4 → 5 → 6'),
            ('Poste autonome avec interface graphique (démonstration, TP)', '1 (§ 3.1 bis : type « bureau », § 3.5) → 2 (§ 6.1, IP à la souris) → 9 → 3'),
            ('Installer sur un Debian 13 existant', '1 (méthode B) → 2 → 3 → 4 → 5 → 6'),
            ('Découvrir l\'interface d\'administration', '3 (page par page, captures annotées)'),
            ('Fabriquer l\'ISO pour une classe ou un client', '7 (§ 4 bis : une seule commande) → 1 (§ 3) → 8 (§ 2)'),
            ('Mettre le serveur sur le réseau local seulement (TP, maquette)', '1 → 2 → 3 → 5 (§ 7, DNS local) → 6 (§ 3, clients)'),
            ('Recevoir et envoyer avec Internet', '4 (box, FAI) → 5 (DNS, délivrabilité)'),
            ('Résoudre un problème', '8 → 6 (§ 8, dépannage) → sudo mc-email-admin --reparer')]


PREFIXE = 'mcie-mail-'
TOUS = [str(i) for i in range(11)]
RECUEILS = [
    ('mcie-mail-manuel-1-installation-iso', 'Installer et configurer l\'ISO Debian 13 avec les applications web',
     'De la machine vide au serveur en service : ISO (serveur ou bureau graphique), installation pas à pas, configuration de base en ligne de commande ou en mode graphique, '
     'assistant mcie-config (IP, DNS, nom, messagerie, LDAP/AD, admin), portail MCIE Mail Server et webmail, points critiques',
     'terminal/i04-menu-bios.png', ['0', '1', '2', '9', '8'], 'Manuel 1', 'Ce manuel réunit tout ce qu\'il faut pour installer l\'ISO MCIE et mettre le serveur en service avec ses deux applications web '
     '(portail d\'administration MCIE Mail Server et webmail MCIE Webmail) : guides 0, 1, 2, 9 et 8.'),
    ('mcie-mail-manuel-2-mcie-mail-server', 'MCIE Mail Server : l\'application d\'administration',
     'L\'interface page par page (captures annotées), la mise en ligne (ports, box, FAI, pare-feu, DNS, délivrabilité) et l\'exploitation au quotidien '
     '(comptes, annuaire, clients, sécurité, sauvegardes, dépannage)',
     'captures/tableau-de-bord.png', ['3', '4', '5', '6'], 'Manuel 2', 'Ce manuel est celui de l\'administrateur de MCIE Mail Server : guides 3, 4, 5 et 6.'),
    ('mcie-mail-manuel-3-mcie-webmail', 'MCIE Webmail : la messagerie web des utilisateurs',
     'Connexion par la seule adresse e-mail, courrier en trois volets, calendrier, contacts, tâches, règles et réponse automatique ; installation, configuration et administration',
     'webmail/lecture-html.png', ['10'], 'Manuel 3', 'Ce manuel est celui du webmail, pour les utilisateurs (§ 1 à 11) et pour l\'administrateur (§ 12 et 13) : guide 10.'),
    ('mcie-mail-manuel-4-creation-iso', 'Créer l\'ISO Debian 13 avec les applications intégrées',
     'Le kit de construction (révision 7) : fabrication en une commande, sous Linux ou Windows, thème MCIE du menu de démarrage, choix serveur / bureau, '
     'webmail intégré, personnalisation, tests, publication GitHub, points critiques',
     'terminal/t07-fabriquer.png', ['7', '8'], 'Manuel 4', 'Ce manuel s\'adresse à celui qui fabrique l\'ISO (formateur, mainteneur) : guides 7 et 8.'),
    ('mcie-mail-guide-complet', 'Guide complet',
     'Tous les guides en un seul document : installation, configuration, interface, réseau, DNS, exploitation, construction de l\'ISO, points critiques, mise en service, webmail',
     '01-architecture.svg', TOUS, 'Guides 0 à 10', 'Le guide complet réunit les onze parties (0 à 10) ; les renvois « guide N, § x » désignent la partie N.'),
]


def chapitres(corps, prefixe_id=''):
    """Liste des chapitres (h2) d'un guide, en liens."""
    L = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', corps)
    return ''.join('<li><a href="#%s%s">%s</a></li>' % (prefixe_id, i, re.sub('<[^>]+>', '', t)) for i, t in L)


def menu_integre(noms, actuel, corps, ext='.html'):
    """Menu placé en tête de chaque guide : tous les guides (actuel en évidence) + chapitres du guide."""
    guides = ''.join('<li%s><a href="%s%s"><span class="mnum2">%s</span> %s</a></li>' % (
        ' class="ici"' if b == actuel else '', b, ext, m['numero'], H.escape(m['titre'])) for b, m in noms)
    guides += ''.join('<li><a href="%s%s"><span class="mnum2">%s</span> %s</a></li>' % (r[0], ext, '★' if r[0] == PREFIXE + 'guide-complet' else r[5][-1], H.escape(r[1] if r[0] != PREFIXE + 'guide-complet' else 'Guide complet (toutes les parties)')) for r in RECUEILS)
    return ('<section class="menu-integre"><div class="mi-col"><h3 class="nonum">Les guides</h3><ul>%s</ul></div>'
            '<div class="mi-col"><h3 class="nonum">Dans ce guide</h3><ol>%s</ol></div></section>') % (guides, chapitres(corps))


def nav_bas(noms, actuel, ext='.html'):
    idx = [b for b, _ in noms].index(actuel)
    prec = noms[idx - 1] if idx > 0 else None
    suiv = noms[idx + 1] if idx + 1 < len(noms) else None
    g = '<a class="prec" href="%s%s">← Guide %s : %s</a>' % (prec[0], ext, prec[1]['numero'], H.escape(prec[1]['titre'])) if prec else '<span></span>'
    d = '<a class="suiv" href="%s%s">Guide %s : %s →</a>' % (suiv[0], ext, suiv[1]['numero'], H.escape(suiv[1]['titre'])) if suiv else '<a class="suiv" href="%sguide-complet%s">Guide complet →</a>' % (PREFIXE, ext)
    return '<nav class="nav-bas">%s%s</nav>' % (g, d)


CSS = open(os.path.join(ICI, 'style.css'), encoding='utf-8').read()


def liens_cote():
    """Menu de gauche commun à tous les guides HTML : rapport, annexe, manuels, guide complet, guides séparés."""
    noms = [(PREFIXE + src[:-3], meta) for meta, t, src in GUIDES]
    return ('<ul class="guides"><li><a href="index.html"><b>Accueil de la documentation</b></a></li>'
            '<li><a href="mcie-mail-rapport-projet.html"><b>Rapport de projet</b></a></li>'
            '<li><a href="mcie-mail-annexe-schema-synology.html"><b>Annexe A</b> · Schéma Synology</a></li>'
            '<li><a href="mcie-mail-annexe-routeur-physique.html"><b>Annexe B</b> · Routeur physique</a></li>'
            '<li><a href="mcie-mail-annexe-installation-mise-a-jour.html"><b>Annexe C</b> · Installation et mise à jour</a></li>%s'
            '<li><a href="%sguide-complet.html"><b>Guide complet</b></a></li><li class="sep">Les guides séparés</li>%s</ul>') % (
        ''.join('<li><a href="%s.html"><b>%s</b> · %s</a></li>' % (r[0], H.escape(r[5]), H.escape(r[1])) for r in RECUEILS if r[0] != PREFIXE + 'guide-complet'),
        PREFIXE, ''.join('<li><a href="%s.html">%s. %s</a></li>' % (b, m.get('numero'), H.escape(m.get('titre'))) for b, m in noms))


def page(titre, sous, num, corps, guides_liens='', image='01-architecture.svg', menu='', barre='', bas='', etiquette=None):
    corps = re.sub(r'<h1[^>]*>.*?</h1>', '', corps, count=1)
    som = sommaire(corps)
    couv = ('<section class="couverture"><div class="bandeau"></div><div class="marque">MCIE Mail pour Debian 13</div>'
            '<div class="num">%s</div><h1 class="titre">%s</h1><p class="sous">%s</p>'
            '<img class="couv-img" alt="" src="%s">'
            '<div class="pied"><b>Version %s</b> — MCIE Mail pour Debian 13 « trixie » · version Rocky Linux prévue prochainement<br>%s — Serge Martins · Martins &amp; Cie · inframcie.fr</div></section>'
            % (H.escape(etiquette or 'Guide %s' % num), H.escape(titre), H.escape(sous), svg_data(image), VERSION, DATE))
    return ('<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>%s — MCIE Mail %s pour Debian 13</title><style>%s</style></head><body>'
            '<nav class="cote"><div class="cote-titre">MCIE Mail %s<br><small>pour Debian 13</small></div>%s<div class="cote-som">%s</div></nav>'
            '%s<main data-titre="%s">%s%s<section class="som-page"><h2 class="nonum">Sommaire</h2>%s</section>%s'
            '%s<p class="haut"><a href="#">↑ Haut de page</a></p></main></body></html>'
            % (H.escape(titre), VERSION, CSS, VERSION, guides_liens, som, barre, H.escape(titre), couv, menu, som, corps, bas))


def liens_relatifs(chemin):
    """Liens vers les autres PDF : action GoToR (fichier voisin, chemin relatif) au lieu d'une URI absolue."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, TextStringObject
    r = PdfReader(chemin)
    w = PdfWriter(clone_from=r)
    w._root_object[NameObject('/PageMode')] = NameObject('/UseOutlines')  # menu des chapitres affiché à gauche à l'ouverture
    n = 0
    for page in w.pages:
        for a in page.get('/Annots') or []:
            o = a.get_object()
            act = o.get('/A')
            if not act:
                continue
            act = act.get_object()
            uri = act.get('/URI')
            if uri and str(uri).startswith('file://') and str(uri).endswith('.pdf'):
                nom = str(uri).rsplit('/', 1)[1]
                o[NameObject('/A')] = DictionaryObject({NameObject('/S'): NameObject('/GoToR'), NameObject('/F'): TextStringObject(nom),
                                                       NameObject('/D'): ArrayObject([NumberObject(0), NameObject('/Fit')]), NameObject('/NewWindow'): __import__('pypdf').generic.BooleanObject(False)})
                n += 1
    w.write(chemin)
    return n


def main():
    os.makedirs(os.path.join(DOCS, 'html'), exist_ok=True)
    os.makedirs(os.path.join(DOCS, 'pdf'), exist_ok=True)
    noms = []
    for meta, t, src in GUIDES:
        base = PREFIXE + src[:-3]
        noms.append((base, meta))
        # Markdown pour GitHub (marqueurs remplacés, images relatives)
        entete = '> **MCIE Mail %s** · Guide %s · %s · [PDF](pdf/%s.pdf) · [HTML](html/%s.html)\n\n' % (
            VERSION, meta.get('numero', ''), DATE, base, base)
        open(os.path.join(DOCS, base + '.md'), 'w', encoding='utf-8').write(entete + t)
    liens = liens_cote()
    textes = []
    pdf_html = {}
    for meta, t, src in GUIDES:
        base = PREFIXE + src[:-3]
        corps = md_html(t)
        corps_sans_h1 = re.sub(r'<h1[^>]*>.*?</h1>', '', corps, count=1)
        textes.append((meta, corps))
        barre = ('<nav class="menu-haut">%s<a href="' + PREFIXE + 'guide-complet.html">Guide complet</a></nav>') % ''.join(
            '<a href="%s.html"%s>%s. %s</a>' % (bb, ' class="actif"' if bb == base else '', mm['numero'], H.escape(COURT.get(mm['numero'], mm['titre']))) for bb, mm in noms)
        for ext in ('.html', '.pdf'):
            p = page(meta['titre'], meta['sous_titre'], meta['numero'], corps, liens if ext == '.html' else '',
                     meta.get('couverture', '01-architecture.svg'), menu=menu_integre(noms, base, corps_sans_h1, ext),
                     barre=barre if ext == '.html' else '', bas=nav_bas(noms, base, ext))
            if ext == '.html':
                open(os.path.join(DOCS, 'html', base + '.html'), 'w', encoding='utf-8').write(p)
            else:
                pdf_html[base] = p
    # Guide complet et manuels : un menu « Dans cette partie » au début de chaque partie
    def prefixe(i, c):
        c = re.sub(r' id="([^"]+)"', r' id="g%s-\1"' % i, c)
        return re.sub(r' href="#([^"]+)"', r' href="#g%s-\1"' % i, c)

    def recueil(fichier, titre, sous, nums, image, etiquette, intro):
        choisis = sorted([(m, c) for m, c in textes if m['numero'] in nums], key=lambda x: nums.index(x[0]['numero']))
        parties = []
        for m, c in choisis:
            n = m['numero']
            cp = prefixe(n, c)
            autres = ' · '.join('<a href="#partie-%s">%s. %s</a>' % (mm['numero'], mm['numero'], H.escape(COURT.get(mm['numero'], ''))) for mm, _ in choisis if mm['numero'] != n)
            mini = '<section class="menu-partie"><h3 class="nonum">Dans cette partie (guide %s)</h3><ol>%s</ol>%s</section>' % (
                n, chapitres(c, 'g%s-' % n), '<p class="mp-autres">Autres parties de ce document : %s</p>' % autres if autres else '')
            cp = re.sub(r'(</h1>)', r'\1' + mini.replace('\\', '\\\\'), cp, count=1)
            parties.append('<div class="partie" id="partie-%s">%s</div>' % (n, cp))
        lignes = ''.join('<tr><td class="mnum">%s</td><td><a href="#partie-%s"><b>%s</b></a><br><span>%s</span></td><td>%s</td></tr>' % (
            m['numero'], m['numero'], H.escape(m['titre']), H.escape(m['sous_titre']), POUR.get(m['numero'], '')) for m, _ in choisis)
        ailleurs = [(mm, rr) for mm in textes for rr in RECUEILS if mm[0]['numero'] not in nums and mm[0]['numero'] in rr[4] and rr[0] != PREFIXE + 'guide-complet']
        renvois = ''
        if fichier != PREFIXE + 'guide-complet':
            vus, L = set(), []
            for (mm, _), rr in ailleurs:
                if mm['numero'] in vus:
                    continue
                vus.add(mm['numero'])
                L.append('<tr><td class="mnum">%s</td><td>%s</td><td><a href="%s.pdf">%s</a></td></tr>' % (mm['numero'], H.escape(mm['titre']), rr[0], H.escape(rr[5])))
            renvois = ('<h3 class="nonum">Les autres guides, dans les autres documents</h3><p>Les renvois « guide N, § x » vers une partie absente de ce document '
                       'se trouvent dans :</p><table class="menu-table"><tr><th>N°</th><th>Guide</th><th>Document</th></tr>%s</table>' % ''.join(L)) if L else ''
        menu = ('<section class="menu-guide"><h2 class="nonum">Menu du document</h2><p>%s</p><p>Chaque partie commence par son propre menu « Dans cette partie ». '
                'Dans le PDF, les <b>signets</b> (volet latéral du lecteur), ce menu et le sommaire sont cliquables ; dans la version HTML, le menu du haut et la colonne de gauche aussi.</p>'
                '<table class="menu-table"><tr><th>N°</th><th>Partie</th><th>Pour qui, pour quoi</th></tr>%s</table>%s%s</section>') % (intro, lignes, renvois,
            '<h3 class="nonum">Parcours de lecture</h3><table class="menu-table"><tr><th>Vous voulez…</th><th>Lisez, dans l\'ordre</th></tr>%s</table>' % ''.join(
                '<tr><td>%s</td><td>%s</td></tr>' % (a_, b_) for a_, b_ in PARCOURS) if fichier == PREFIXE + 'guide-complet' else '')
        barre = '<nav class="menu-haut">%s</nav>' % ''.join('<a href="#partie-%s">%s. %s</a>' % (m['numero'], m['numero'], H.escape(COURT.get(m['numero'], m['titre']))) for m, _ in choisis)
        num = ', '.join(m['numero'] for m, _ in choisis)
        tout = ''.join(parties)
        html_menu = menu.replace('.pdf">', '.html">')
        open(os.path.join(DOCS, 'html', fichier + '.html'), 'w', encoding='utf-8').write(
            page(titre, sous, num, '<h1>x</h1>' + tout, liens, image, menu=html_menu, barre=barre, etiquette=etiquette))
        pdf_html[fichier] = page(titre, sous, num, '<h1>x</h1>' + tout, '', image, menu=menu, barre='', etiquette=etiquette)

    for fichier, titre, sous, image, nums, etiquette, intro in RECUEILS:
        recueil(fichier, titre, sous, nums, image, etiquette, intro)
    # Index HTML
    cartes_m = ''.join('<div class="carte manuel"><h2><a href="%s.html">%s — %s</a></h2><p>%s</p><p>Guides %s · <a href="../pdf/%s.pdf">PDF</a></p></div>' % (
        r[0], H.escape(r[5]), H.escape(r[1]), H.escape(r[2]), ', '.join(r[4]), r[0]) for r in RECUEILS)
    idx = ('<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>Guides MCIE Mail %s pour Debian 13</title><style>%s</style></head>'
           '<body class="index"><nav class="cote"><div class="cote-titre">MCIE Mail %s<br><small>pour Debian 13</small></div><ul class="guides">%s</ul></nav><main><h1>Documentation MCIE Mail %s pour Debian 13</h1><p>%s</p><p><b>MCIE Mail pour Debian 13</b> « trixie » — une <b>version pour Rocky Linux</b> est prévue prochainement. Active Directory : pas encore testé (liaison testée avec le LDAP Server du Synology).</p><h2>Les quatre manuels</h2>%s<h2>Les guides séparés</h2>%s</main></body></html>') % (
        VERSION, CSS, VERSION, ''.join('<li><a href="%s.html">%s</a></li>' % (b, H.escape(t)) for b, t in
            [('mcie-mail-rapport-projet', 'Rapport de projet'), ('mcie-mail-annexe-schema-synology', 'Annexe A — Schéma Synology'), ('mcie-mail-annexe-routeur-physique', 'Annexe B — Routeur physique'), ('mcie-mail-annexe-installation-mise-a-jour', 'Annexe C — Installation et mise à jour')] +
            [(r[0], r[5] + ' — ' + r[1]) for r in RECUEILS] + [('mcie-mail-guide-complet', 'Guide complet')] +
            [(b, 'Guide %s — %s' % (m['numero'], m['titre'])) for b, m in noms]), VERSION, DATE, cartes_m, ''.join('<div class="carte"><h2><a href="%s.html">Guide %s — %s</a></h2><p>%s</p><p><a href="../pdf/%s.pdf">PDF</a></p></div>' % (
            b, m['numero'], H.escape(m['titre']), H.escape(m['sous_titre']), b) for b, m in noms))
    open(os.path.join(DOCS, 'html', 'index.html'), 'w', encoding='utf-8').write(idx)
    # PDF
    if '--sans-pdf' not in sys.argv:
        import weasyprint
        for f, h in pdf_html.items():
            sortie = os.path.join(DOCS, 'pdf', f + '.pdf')
            weasyprint.HTML(string=h, base_url=os.path.join(DOCS, 'html')).write_pdf(sortie)
            liens_relatifs(sortie)
            print('PDF', f)
    print('Version', VERSION, '-', len(noms), 'guides')


if __name__ == '__main__':
    main()
