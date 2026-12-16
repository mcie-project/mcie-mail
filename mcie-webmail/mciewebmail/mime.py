# -*- coding: utf-8 -*-
"""Lecture des messages (corps texte/HTML nettoyé, pièces jointes) et fabrication des messages envoyés."""
import base64, email, html, mimetypes, re
from email import policy
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid, getaddresses
from html.parser import HTMLParser

from .imap import dec, adresses, date_longue

INTERDITS = {'script', 'iframe', 'object', 'embed', 'form', 'input', 'button', 'select', 'textarea', 'meta', 'link', 'base',
             'frame', 'frameset', 'applet', 'noscript', 'template', 'portal', 'svg', 'math'}
VIDES = {'br', 'hr', 'img', 'col', 'area', 'wbr', 'source', 'track'}
RE_URL_DANGER = re.compile(r'^\s*(javascript|vbscript|data|file)\s*:', re.I)


class Nettoyeur(HTMLParser):
    """Garde la mise en forme d'un e-mail HTML et retire tout ce qui peut s'exécuter ou pister."""

    def __init__(self, images_distantes, cid):
        super().__init__(convert_charrefs=True)
        self.r, self.saut, self.img, self.cid, self.bloquees = [], 0, images_distantes, cid, 0
        self.dans_style = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if self.saut or tag in INTERDITS:
            if tag not in VIDES:
                self.saut += 1
            return
        if tag in ('html', 'head', 'body', 'title'):
            if tag == 'title':
                self.saut += 1
            return
        if tag == 'style':
            self.dans_style = True
        A = []
        for k, v in attrs:
            k = (k or '').lower()
            v = v or ''
            if k.startswith('on') or k in ('srcdoc', 'formaction', 'action', 'ping', 'background'):
                continue
            if k in ('href', 'src', 'xlink:href', 'poster', 'srcset'):
                if tag == 'img' and k == 'src':
                    if v.lower().startswith('cid:'):
                        v = self.cid.get(v[4:].strip('<>'), '')
                    elif v.lower().startswith('data:image/'):
                        pass
                    elif not self.img:
                        self.bloquees += 1
                        A.append(('data-src-bloquee', v))
                        continue
                elif k == 'srcset':
                    if not self.img:
                        continue
                elif RE_URL_DANGER.match(v):
                    continue
            if k == 'style':
                v = re.sub(r'(?i)expression\s*\(|javascript:|behavior\s*:|-moz-binding', '', v)
                if not self.img:
                    v = re.sub(r'(?i)url\s*\([^)]*\)', 'none', v)
            A.append((k, v))
        if tag == 'a':
            A = [(k, v) for k, v in A if k not in ('target', 'rel')] + [('target', '_blank'), ('rel', 'noopener noreferrer')]
        self.r.append('<%s%s%s>' % (tag, ''.join(' %s="%s"' % (k, html.escape(v, quote=True)) for k, v in A), ' /' if tag in VIDES else ''))

    def handle_endtag(self, tag):
        tag = tag.lower()
        if self.saut:
            if tag in INTERDITS or tag == 'title':
                self.saut -= 1
            return
        if tag in ('html', 'head', 'body') or tag in VIDES:
            return
        if tag == 'style':
            self.dans_style = False
        self.r.append('</%s>' % tag)

    def handle_data(self, data):
        if self.saut:
            return
        if self.dans_style:
            data = re.sub(r'(?i)@import[^;]*;?|expression\s*\(|javascript:|behavior\s*:|-moz-binding', '', data)
            if not self.img:
                data = re.sub(r'(?i)url\s*\([^)]*\)', 'none', data)
            self.r.append(data)
        else:
            self.r.append(html.escape(data, quote=False))


def nettoyer_html(code, images_distantes=False, cid=None):
    n = Nettoyeur(images_distantes, cid or {})
    try:
        n.feed(code)
        n.close()
    except Exception:  # noqa
        return '<pre>%s</pre>' % html.escape(code), 0
    return ''.join(n.r), n.bloquees


RE_LIEN = re.compile(r'(https?://[^\s<>"\']+)')


def texte_en_html(t):
    t = html.escape(t)
    t = RE_LIEN.sub(r'<a href="\1" target="_blank" rel="noopener noreferrer">\1</a>', t)
    L = []
    for ligne in t.split('\n'):
        niveau = len(re.match(r'^((?:&gt; ?)*)', ligne).group(1).replace(' ', '')) // 4
        L.append(('<span class="cite%d">%s</span>' % (min(niveau, 3), ligne)) if niveau else ligne)
    return '<div class="texte">%s</div>' % '\n'.join(L)


def _texte(part):
    try:
        return part.get_content()
    except Exception:  # noqa
        p = part.get_payload(decode=True) or b''
        return p.decode(part.get_content_charset() or 'utf-8', 'replace')


def analyser(brut):
    """Retourne un dict : en-têtes, corps texte, corps html brut, pièces jointes, images cid."""
    m = email.message_from_bytes(brut, policy=policy.default)
    texte, code_html, pj, cid = None, None, [], {}
    for i, part in enumerate(m.walk()):
        if part.is_multipart():
            continue
        ctype = part.get_content_type()
        dispo = (part.get_content_disposition() or '')
        nom = dec(part.get_filename() or '')
        if ctype == 'message/rfc822' and not nom:
            nom = 'message-joint.eml'
        if part.get('Content-ID') and ctype.startswith('image/') and dispo != 'attachment':
            data = part.get_payload(decode=True) or b''
            cid[part['Content-ID'].strip('<> ')] = 'data:%s;base64,%s' % (ctype, base64.b64encode(data).decode())
            continue
        if dispo == 'attachment' or nom:
            data = part.get_payload(decode=True) or b''
            pj.append({'n': i, 'nom': nom or 'piece-%d' % i, 'type': ctype, 'taille': len(data)})
            continue
        if ctype == 'text/plain' and texte is None:
            texte = _texte(part)
        elif ctype == 'text/html' and code_html is None:
            code_html = _texte(part)
    return {'msg': m, 'de': adresses(m['From']), 'a': adresses(m['To']), 'cc': adresses(m['Cc']), 'repondre_a': adresses(m['Reply-To']),
            'sujet': dec(m['Subject']) or '(sans objet)', 'date': date_longue(m['Date']), 'date_brute': m['Date'] or '',
            'message_id': m['Message-ID'] or '', 'references': m['References'] or '',
            'importance': importance(m), 'accuse': bool(m['Disposition-Notification-To']),
            'texte': texte or '', 'html': code_html, 'pj': pj, 'cid': cid}


def importance(m):
    p = (m['X-Priority'] or '').strip()[:1]
    i = (m['Importance'] or '').lower()
    if p in ('1', '2') or i == 'high':
        return 'haute'
    if p in ('4', '5') or i == 'low':
        return 'basse'
    return 'normale'


def piece(brut, n):
    m = email.message_from_bytes(brut, policy=policy.default)
    for i, part in enumerate(m.walk()):
        if i == n and not part.is_multipart():
            nom = dec(part.get_filename() or '') or ('message-joint.eml' if part.get_content_type() == 'message/rfc822' else 'piece-%d' % i)
            if part.get_content_type() == 'message/rfc822':
                pl = part.get_payload()
                data = pl[0].as_bytes() if isinstance(pl, list) else (part.get_payload(decode=True) or b'')
            else:
                data = part.get_payload(decode=True) or b''
            return nom, part.get_content_type(), data
    return None


def html_vers_texte(code):
    code = re.sub(r'(?is)<(script|style|head).*?</\1>', '', code)
    code = re.sub(r'(?i)<br\s*/?>|</p>|</div>|</tr>|</h\d>|</li>', '\n', code)
    code = re.sub(r'<[^>]+>', '', code)
    return re.sub(r'\n{3,}', '\n\n', html.unescape(code)).strip()


def corps_texte(a):
    return a['texte'] or (html_vers_texte(a['html']) if a['html'] else '')


# ------------------------------------------------------------------ fabrication
def liste_adresses(champ):
    """« Nom <a@b.fr>, c@d.fr ; e@f.fr » → [(nom, adresse)] ; lève ValueError si une adresse est invalide."""
    champ = (champ or '').replace(';', ',')
    r = []
    for nom, a in getaddresses([champ]):
        a = a.strip()
        if not a:
            continue
        if not re.match(r'^[^@\s<>",;]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$', a):
            raise ValueError('Adresse invalide : %s' % a)
        r.append((nom.strip(), a))
    return r


def fabriquer(expediteur, nom, a, cc, cci, sujet, texte, pieces=(), en_reponse=None, references='', importance_='normale',
              accuse=False, html_corps=None):
    m = EmailMessage()
    m['From'] = formataddr((nom, expediteur)) if nom else expediteur
    if a:
        m['To'] = ', '.join(formataddr(x) for x in a)
    if cc:
        m['Cc'] = ', '.join(formataddr(x) for x in cc)
    if cci:
        m['Bcc'] = ', '.join(formataddr(x) for x in cci)
    m['Subject'] = sujet
    m['Date'] = formatdate(localtime=True)
    m['Message-ID'] = make_msgid(domain=expediteur.split('@')[-1])
    m['User-Agent'] = 'MCIE Webmail'
    if en_reponse:
        m['In-Reply-To'] = en_reponse
        m['References'] = (references + ' ' + en_reponse).strip()
    if importance_ == 'haute':
        m['X-Priority'] = '1 (Highest)'
        m['Importance'] = 'High'
    elif importance_ == 'basse':
        m['X-Priority'] = '5 (Lowest)'
        m['Importance'] = 'Low'
    if accuse:
        m['Disposition-Notification-To'] = expediteur
    m.set_content(texte)
    if html_corps:
        m.add_alternative(html_corps, subtype='html')
    for nom_f, ctype, data in pieces:
        ctype = ctype if ctype and '/' in ctype else (mimetypes.guess_type(nom_f)[0] or 'application/octet-stream')
        mt, st = ctype.split('/', 1)
        if ctype == 'message/rfc822':
            mt, st = 'application', 'octet-stream'
        m.add_attachment(data, maintype=mt, subtype=st, filename=nom_f)
    return m


def citer(a, mode):
    """Texte cité pour répondre / transférer."""
    t = corps_texte(a)
    de = ', '.join(formataddr(x) for x in a['de'])
    if mode == 'transferer':
        entete = ['', '', '-------- Message transféré --------', 'De : %s' % de, 'Date : %s' % a['date'],
                  'Objet : %s' % a['sujet'], 'À : %s' % ', '.join(formataddr(x) for x in a['a'])]
        if a['cc']:
            entete.append('Cc : %s' % ', '.join(formataddr(x) for x in a['cc']))
        return '\n'.join(entete) + '\n\n' + t
    return '\n\nLe %s, %s a écrit :\n%s' % (a['date'], de, '\n'.join('> ' + l for l in t.splitlines()))
