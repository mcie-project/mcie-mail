# -*- coding: utf-8 -*-
"""Guides annexes MCIE Mail (outils/annexes/*.md) : HTML autonome et PDF, même charte que les guides 0 à 10.

    python3 outils/annexe.py chemin/vers/mcie-mail-server
Sorties : html/mcie-mail-annexe-NOM.html, pdf/mcie-mail-annexe-NOM.pdf, mcie-mail-annexe-NOM.md (GitHub)."""
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import construire as C  # noqa: E402


def lire(chemin):
    t = open(chemin, encoding='utf-8').read()
    meta = {}
    m = re.match(r'^---\n(.*?)\n---\n', t, re.S)
    if m:
        for l in m.group(1).splitlines():
            k, _, v = l.partition(':')
            meta[k.strip()] = v.strip()
        t = t[m.end():]
    for k, v in C.MARQUEURS.items():
        t = t.replace('{{%s}}' % k, v)
    return meta, t.strip() + '\n'


def main():
    dossier = os.path.join(ICI, 'annexes')
    faits = []
    for nom in sorted(os.listdir(dossier)):
        if not nom.endswith('.md'):
            continue
        meta, t = lire(os.path.join(dossier, nom))
        base = meta.get('base') or 'mcie-mail-annexe-' + nom[:-3]
        corps = C.md_html(t)
        sans_h1 = re.sub(r'<h1[^>]*>.*?</h1>', '', corps, count=1)
        menu = ('<section class="menu-integre"><div class="mi-col"><h3 class="nonum">Dans ce guide</h3><ol>%s</ol></div>'
                '<div class="mi-col"><h3 class="nonum">Voir aussi</h3><ul><li><a href="mcie-mail-04-reseau%%s">Guide 4 — Réseau</a></li><li><a href="mcie-mail-06-exploitation%%s">Guide 6 — Exploitation, § 2.2 bis</a></li>'
                '<li><a href="mcie-mail-manuel-2-mcie-mail-server%%s">Manuel 2 — MCIE Mail Server</a></li>'
                '<li><a href="mcie-mail-guide-complet%%s">Guide complet</a></li></ul></div></section>') % C.chapitres(sans_h1)
        open(os.path.join(C.DOCS, base + '.md'), 'w', encoding='utf-8').write(
            ('> **MCIE Mail %s pour Debian 13** · %s · %s · [PDF](pdf/%s.pdf) · [HTML](html/%s.html)\n\n' % (C.VERSION, meta.get('etiquette', 'Annexe'), C.DATE, base, base)) + t)
        etiquette = meta.get('etiquette', 'Annexe — LDAP Synology')
        html = C.page(meta['titre'], meta['sous_titre'], meta['numero'], corps, C.liens_cote(), meta.get('couverture', '01-architecture.svg'),
                      menu=menu.replace('%s', '.html'), etiquette=etiquette)
        open(os.path.join(C.DOCS, 'html', base + '.html'), 'w', encoding='utf-8').write(html)
        if '--sans-pdf' not in sys.argv:
            import weasyprint
            sortie = os.path.join(C.DOCS, 'pdf', base + '.pdf')
            pdf = C.page(meta['titre'], meta['sous_titre'], meta['numero'], corps, '', meta.get('couverture', '01-architecture.svg'),
                         menu=menu.replace('%s', '.pdf'), etiquette=etiquette)
            weasyprint.HTML(string=pdf, base_url=os.path.join(C.DOCS, 'html')).write_pdf(sortie)
            C.liens_relatifs(sortie)
            print('PDF', base)
        print('HTML', base)
        faits.append((base, etiquette, meta['titre'], meta['sous_titre']))
    idx = os.path.join(C.DOCS, 'html', 'index.html')
    if os.path.exists(idx):
        h = open(idx, encoding='utf-8').read()
        cartes = ''.join('<div class="carte"><h2><a href="%s.html">%s — %s</a></h2><p>%s</p><p><a href="../pdf/%s.pdf">PDF</a></p></div>' % (
            b, C.H.escape(e), C.H.escape(t), C.H.escape(st), b) for b, e, t, st in faits)
        if 'id="annexes"' not in h:
            h = h.replace('<h2>Les quatre manuels</h2>', '<h2 id="annexes">Rapport de projet et annexes</h2>%s<h2>Les quatre manuels</h2>' % cartes, 1)
            open(idx, 'w', encoding='utf-8').write(h)


if __name__ == '__main__':
    main()
