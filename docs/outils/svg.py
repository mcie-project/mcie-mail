# -*- coding: utf-8 -*-
"""Petite bibliothèque de schémas SVG pour les guides MCIE Mail Server."""
from xml.sax.saxutils import escape

C = {
    'navy': '#1F3A5F', 'bleu': '#2F6FB0', 'bleuc': '#E8F0FA', 'teal': '#0E7C86', 'tealc': '#E2F3F4',
    'orange': '#D9731A', 'orangec': '#FCEEDF', 'rouge': '#C0392B', 'rougec': '#FBE5E2', 'vert': '#2E8B57',
    'vertc': '#E3F4EA', 'gris': '#5F6B7A', 'grisc': '#F2F4F7', 'grism': '#C9D1DB', 'violet': '#6B4FA0', 'violetc': '#EEE9F7',
    'jaune': '#B8860B', 'jaunec': '#FFF6D9', 'texte': '#1D2430', 'blanc': '#FFFFFF',
}
FONT = "Inter, 'DejaVu Sans', Arial, sans-serif"
MONO = "'DejaVu Sans Mono', Consolas, monospace"


class Svg:
    def __init__(self, w, h, titre=None):
        self.w, self.h, self.el = w, h, []
        self.titre = titre
        if titre:
            self.text(w / 2, 30, titre, 19, C['navy'], 'middle', 700)

    def add(self, s):
        self.el.append(s)
        return self

    def rect(self, x, y, w, h, fill=C['grisc'], stroke=C['grism'], r=10, sw=1.5, dash=None, op=1):
        d = ' stroke-dasharray="%s"' % dash if dash else ''
        return self.add('<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s" stroke="%s" stroke-width="%g"%s opacity="%g"/>'
                        % (x, y, w, h, r, fill, stroke, sw, d, op))

    def text(self, x, y, t, size=13, color=C['texte'], anchor='start', weight=400, mono=False, italic=False):
        lines = str(t).split('\n')
        if mono:
            lines = [l.replace(' ', '\u00a0') for l in lines]
        fam = MONO if mono else FONT
        st = ' font-style="italic"' if italic else ''
        for i, l in enumerate(lines):
            self.add('<text x="%g" y="%g" font-family="%s" font-size="%g" fill="%s" text-anchor="%s" font-weight="%d"%s>%s</text>'
                     % (x, y + i * size * 1.3, fam, size, color, anchor, weight, st, escape(l)))
        return self

    def box(self, x, y, w, h, titre, sous=None, coul='bleu', icone=None, mono_sous=False, taille=14):
        fill, stroke = C.get(coul + 'c', C['grisc']), C.get(coul, C['gris'])
        self.rect(x, y, w, h, fill, stroke, 10, 2)
        self.rect(x, y, 6, h, stroke, stroke, 3, 0)
        nb = len(str(sous).split('\n')) if sous else 0
        ty = y + h / 2 - (nb * 12 * 1.3) / 2 + 5 if sous else y + h / 2 + 5
        cx = x + w / 2 + 3
        if icone:
            self.icone(icone, x + 14, y + h / 2 - 14, stroke)
            cx = x + w / 2 + 18
        self.text(cx, ty, titre, taille, C['texte'], 'middle', 700)
        if sous:
            self.text(cx, ty + 19, sous, 11.5, C['gris'], 'middle', 400, mono=mono_sous)
        return self

    def pill(self, x, y, t, coul='teal', size=11.5, w=None):
        w = w or (len(t) * size * 0.6 + 18)
        self.rect(x - w / 2, y - size, w, size * 1.75, C[coul], C[coul], size * 0.85, 0)
        self.text(x, y + size * 0.3, t, size, C['blanc'], 'middle', 700)
        return self

    def fleche(self, x1, y1, x2, y2, coul='gris', label=None, sw=2.2, dash=None, label_dx=0, label_dy=-8, double=False, size=11.5, lcoul=None):
        c = C[coul]
        mid = 'm' + coul + ('d' if double else '')
        self.add('<defs><marker id="%s" markerWidth="10" markerHeight="10" refX="8.5" refY="5" orient="auto-start-reverse">'
                 '<path d="M0,0 L10,5 L0,10 z" fill="%s"/></marker></defs>' % (mid, c))
        d = ' stroke-dasharray="%s"' % dash if dash else ''
        st = ' marker-start="url(#%s)"' % mid if double else ''
        self.add('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="%g"%s marker-end="url(#%s)"%s/>'
                 % (x1, y1, x2, y2, c, sw, d, mid, st))
        if label:
            lx, ly = (x1 + x2) / 2 + label_dx, (y1 + y2) / 2 + label_dy
            lines = label.split('\n')
            wmax = max(len(l) for l in lines) * size * 0.58 + 12
            self.rect(lx - wmax / 2, ly - size - 1, wmax, len(lines) * size * 1.3 + 6, C['blanc'], C['blanc'], 4, 0, op=0.92)
            self.text(lx, ly, label, size, lcoul or c, 'middle', 600)
        return self

    def chemin(self, pts, coul='gris', label=None, sw=2.2, dash=None, lpos=None, size=11.5):
        c = C[coul]
        mid = 'p' + coul
        self.add('<defs><marker id="%s" markerWidth="10" markerHeight="10" refX="8.5" refY="5" orient="auto">'
                 '<path d="M0,0 L10,5 L0,10 z" fill="%s"/></marker></defs>' % (mid, c))
        d = ' stroke-dasharray="%s"' % dash if dash else ''
        self.add('<polyline points="%s" fill="none" stroke="%s" stroke-width="%g"%s stroke-linejoin="round" marker-end="url(#%s)"/>'
                 % (' '.join('%g,%g' % p for p in pts), c, sw, d, mid))
        if label and lpos:
            self.text(lpos[0], lpos[1], label, size, c, 'middle', 600)
        return self

    def num(self, x, y, n, coul='orange', r=13):
        self.add('<circle cx="%g" cy="%g" r="%g" fill="%s"/>' % (x, y, r, C[coul]))
        self.text(x, y + 4.5, str(n), 13, C['blanc'], 'middle', 700)
        return self

    def nuage(self, x, y, w, h, t, sous=None):
        c = C['bleu']
        self.add('<path d="M%g,%g c-30,0 -38,-38 -8,-46 c4,-30 52,-36 64,-10 c14,-24 64,-18 64,14 c32,0 36,42 4,42 z" '
                 'transform="translate(%g,%g) scale(%g,%g) translate(%g,%g)" fill="%s" stroke="%s" stroke-width="1.6"/>'
                 % (40, 60, x, y, w / 160.0, h / 80.0, -2, -2, C['bleuc'], c))
        self.text(x + w / 2, y + h / 2 + (0 if sous else 6), t, 15, C['navy'], 'middle', 700)
        if sous:
            self.text(x + w / 2, y + h / 2 + 18, sous, 11, C['gris'], 'middle')
        return self

    def note(self, x, y, w, h, t, coul='jaune', size=11.5):
        self.rect(x, y, w, h, C[coul + 'c'], C[coul], 8, 1.4)
        self.text(x + 12, y + 20, t, size, C['texte'])
        return self

    def icone(self, nom, x, y, c):
        g = '<g transform="translate(%g,%g)" fill="none" stroke="%s" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' % (x, y, c)
        p = {
            'serveur': '<rect x="2" y="2" width="24" height="10" rx="2"/><rect x="2" y="16" width="24" height="10" rx="2"/><circle cx="7" cy="7" r="1" fill="%s"/><circle cx="7" cy="21" r="1" fill="%s"/>' % (c, c),
            'box': '<rect x="2" y="10" width="24" height="12" rx="3"/><path d="M8 10 L6 3 M20 10 L22 3"/><circle cx="8" cy="16" r="1" fill="%s"/><circle cx="13" cy="16" r="1" fill="%s"/>' % (c, c),
            'routeur': '<rect x="2" y="12" width="24" height="11" rx="3"/><path d="M9 12 L9 5 M19 12 L19 5 M6 18 h4 M13 18 h2"/>',
            'pc': '<rect x="2" y="3" width="24" height="16" rx="2"/><path d="M10 25 h8 M14 19 v6"/>',
            'mail': '<rect x="2" y="5" width="24" height="18" rx="2"/><path d="M2 7 L14 15 L26 7"/>',
            'bouclier': '<path d="M14 2 L25 6 V13 C25 20 20 24 14 26 C8 24 3 20 3 13 V6 Z"/><path d="M9 14 L13 18 L19 10"/>',
            'dns': '<circle cx="14" cy="14" r="11"/><path d="M3 14 h22 M14 3 c-5 6 -5 16 0 22 M14 3 c5 6 5 16 0 22"/>',
            'cle': '<circle cx="9" cy="14" r="5"/><path d="M14 14 H26 M22 14 V19 M18 14 V18"/>',
            'annuaire': '<circle cx="10" cy="9" r="4"/><path d="M3 24 c0 -6 4 -9 7 -9 s7 3 7 9"/><path d="M19 8 h7 M19 13 h7 M19 18 h5"/>',
            'tel': '<rect x="7" y="2" width="14" height="24" rx="3"/><path d="M12 22 h4"/>',
            'nas': '<rect x="4" y="2" width="20" height="24" rx="2"/><path d="M8 7 h12 M8 12 h12 M8 17 h12"/><circle cx="20" cy="22" r="1" fill="%s"/>' % c,
            'feu': '<path d="M14 26 c-6 0 -9 -4 -9 -9 c0 -5 4 -7 5 -12 c3 3 4 5 4 8 c2 -1 3 -3 3 -5 c3 3 5 6 5 10 c0 5 -3 8 -8 8 z"/>',
            'disque': '<ellipse cx="14" cy="6" rx="11" ry="4"/><path d="M3 6 v16 c0 2 5 4 11 4 s11 -2 11 -4 V6 M3 14 c0 2 5 4 11 4 s11 -2 11 -4"/>',
            'cert': '<rect x="2" y="3" width="24" height="17" rx="2"/><path d="M6 9 h12 M6 14 h8"/><circle cx="21" cy="20" r="4"/><path d="M19 23 l-1 4 l3 -2 l3 2 l-1 -4"/>',
        }.get(nom, '')
        return self.add(g + p + '</g>')

    def tableau(self, x, y, cols, lignes, larg, hl=28, entete='navy', size=12, mono_cols=()):
        tot = sum(larg)
        self.rect(x, y, tot, hl, C[entete], C[entete], 6, 0)
        cx = x
        for i, c in enumerate(cols):
            self.text(cx + 10, y + hl / 2 + 4.5, c, size, C['blanc'], 'start', 700)
            cx += larg[i]
        for j, l in enumerate(lignes):
            yy = y + hl * (j + 1)
            self.rect(x, yy, tot, hl, C['grisc'] if j % 2 else C['blanc'], C['grism'], 0, 0.6)
            cx = x
            for i, v in enumerate(l):
                self.text(cx + 10, yy + hl / 2 + 4.5, v, size, C['texte'], 'start', 700 if i == 0 else 400, mono=i in mono_cols)
                cx += larg[i]
        return self

    def svg(self):
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">'
                '<rect width="100%%" height="100%%" fill="#FFFFFF"/>%s</svg>' % (self.w, self.h, self.w, self.h, ''.join(self.el)))

    def ecrire(self, chemin):
        with open(chemin, 'w', encoding='utf-8') as f:
            f.write(self.svg())
