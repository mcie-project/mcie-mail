# -*- coding: utf-8 -*-
"""Accès IMAP de MCIE Webmail : connexion, dossiers, liste, lecture, déplacement, ajout de messages."""
import base64, email, imaplib, re, ssl, time
from email import policy
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime, getaddresses

imaplib._MAXLINE = 10_000_000

ROLES = {  # rôle → (attribut SPECIAL-USE, noms usuels, libellé affiché, ordre)
    'inbox': (None, ('INBOX',), 'Boîte de réception', 0),
    'drafts': ('\\Drafts', ('Drafts', 'Brouillons', 'INBOX.Drafts'), 'Brouillons', 1),
    'sent': ('\\Sent', ('Sent', 'Sent Messages', 'Sent Items', 'Envoyés', 'Éléments envoyés', 'INBOX.Sent'), 'Envoyés', 2),
    'junk': ('\\Junk', ('Junk', 'Spam', 'Indésirables', 'Courrier indésirable', 'INBOX.Junk'), 'Indésirables', 3),
    'trash': ('\\Trash', ('Trash', 'Deleted Messages', 'Deleted Items', 'Corbeille', 'INBOX.Trash'), 'Corbeille', 4),
    'archive': ('\\Archive', ('Archive', 'Archives'), 'Archives', 5),
}


class ErreurIMAP(Exception):
    pass


# ------------------------------------------------------------------ UTF-7 modifié (noms de dossiers IMAP, RFC 3501)
def utf7_dec(s):
    r, i = [], 0
    while i < len(s):
        c = s[i]
        if c == '&':
            j = s.index('-', i)
            if j == i + 1:
                r.append('&')
            else:
                b = s[i + 1:j].replace(',', '/')
                b += '=' * (-len(b) % 4)
                r.append(base64.b64decode(b).decode('utf-16-be'))
            i = j + 1
        else:
            r.append(c)
            i += 1
    return ''.join(r)


def utf7_enc(s):
    r, tampon = [], ''

    def vider():
        if tampon:
            r.append('&' + base64.b64encode(tampon.encode('utf-16-be')).decode().rstrip('=').replace('/', ',') + '-')
    for c in s:
        if 0x20 <= ord(c) <= 0x7e:
            vider()
            tampon = ''
            r.append('&-' if c == '&' else c)
        else:
            tampon += c
    vider()
    return ''.join(r)


def q(nom):
    """Nom de dossier entre guillemets pour une commande IMAP."""
    return '"%s"' % utf7_enc(nom).replace('\\', '\\\\').replace('"', '\\"')


# ------------------------------------------------------------------ connexion
def _ctx(verifier):
    c = ssl.create_default_context()
    if not verifier:
        c.check_hostname = False
        c.verify_mode = ssl.CERT_NONE
    return c


def connecter(cfg, utilisateur, mot_de_passe):
    i = cfg['imap']
    try:
        if i['securite'] == 'ssl':
            c = imaplib.IMAP4_SSL(i['hote'], int(i['port']), ssl_context=_ctx(i.get('verifier_cert')), timeout=20)
        else:
            c = imaplib.IMAP4(i['hote'], int(i['port']), timeout=20)
            if i['securite'] == 'starttls':
                c.starttls(ssl_context=_ctx(i.get('verifier_cert')))
    except (OSError, imaplib.IMAP4.error) as ex:
        raise ErreurIMAP('Serveur de messagerie injoignable (%s:%s) : %s' % (i['hote'], i['port'], ex))
    try:
        c._encoding = 'utf-8'
        c.login(utilisateur, mot_de_passe)
    except imaplib.IMAP4.error:
        try:
            c.logout()
        except Exception:  # noqa
            pass
        raise ErreurIMAP('Adresse ou mot de passe incorrect.')
    return c


def fermer(c):
    try:
        c.logout()
    except Exception:  # noqa
        pass


def _ok(rep, quoi):
    typ, data = rep
    if typ != 'OK':
        raise ErreurIMAP('%s : %s' % (quoi, (data[0] or b'').decode('utf-8', 'replace') if data else typ))
    return data


# ------------------------------------------------------------------ dossiers
RE_LIST = re.compile(r'\((?P<attrs>[^)]*)\) (?P<sep>"[^"]*"|NIL) (?P<nom>.+)$')


def dossiers(c):
    data = _ok(c.list(), 'Liste des dossiers')
    L = []
    for ligne in data:
        if not ligne:
            continue
        if isinstance(ligne, tuple):
            ligne = ligne[0] + b' "' + ligne[1].replace(b'"', b'\\"') + b'"'
        m = RE_LIST.match(ligne.decode('utf-8', 'replace'))
        if not m:
            continue
        attrs = m.group('attrs').split()
        if '\\Noselect' in attrs or '\\NonExistent' in attrs:
            continue
        brut = m.group('nom').strip()
        if brut.startswith('"'):
            brut = brut[1:-1].replace('\\"', '"').replace('\\\\', '\\')
        nom = utf7_dec(brut)
        sep = m.group('sep').strip('"') if m.group('sep') != 'NIL' else '/'
        L.append({'nom': nom, 'attrs': attrs, 'sep': sep, 'role': '', 'libelle': nom})
    pris = set()
    for role, (attr, noms, lib, _) in ROLES.items():
        d = next((x for x in L if attr and attr in x['attrs'] and not x['role']), None) or \
            next((x for x in L if not x['role'] and x['nom'].lower() in [n.lower() for n in noms]), None)
        if d and role not in pris:
            d['role'], d['libelle'] = role, lib
            pris.add(role)
    for d in L:
        if not d['role'] and d['sep'] and d['sep'] in d['nom']:
            d['libelle'] = d['nom'].split(d['sep'])[-1]
            d['niveau'] = d['nom'].count(d['sep'])
    L.sort(key=lambda x: (ROLES[x['role']][3] if x['role'] else 9, x['nom'].lower()))
    for d in L:
        d['non_lus'] = 0
        try:
            typ, st = c.status(q(d['nom']), '(UNSEEN)')
            if typ == 'OK' and st and st[0]:
                m = re.search(rb'UNSEEN (\d+)', st[0])
                d['non_lus'] = int(m.group(1)) if m else 0
        except imaplib.IMAP4.error:
            pass
    return L


def dossier_role(L, role):
    d = next((x for x in L if x['role'] == role), None)
    return d['nom'] if d else None


def creer_dossier(c, nom):
    typ, _ = c.create(q(nom))
    if typ == 'OK':
        c.subscribe(q(nom))
    return typ == 'OK'


# ------------------------------------------------------------------ en-têtes
def dec(v):
    if v is None:
        return ''
    try:
        return str(make_header(decode_header(str(v))))
    except Exception:  # noqa
        return str(v)


def adresses(v):
    return [(dec(n), a) for n, a in getaddresses([dec(v)]) if a]


def date_courte(v):
    try:
        d = parsedate_to_datetime(v)
        d = d.astimezone() if d.tzinfo else d
        aujourd = time.localtime()
        if (d.year, d.month, d.day) == (aujourd.tm_year, aujourd.tm_mon, aujourd.tm_mday):
            return d.strftime('%H:%M')
        if d.year == aujourd.tm_year:
            return d.strftime('%d/%m %H:%M')
        return d.strftime('%d/%m/%Y')
    except Exception:  # noqa
        return ''


def date_longue(v):
    try:
        d = parsedate_to_datetime(v)
        d = d.astimezone() if d.tzinfo else d
        j = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'][d.weekday()]
        m = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'][d.month - 1]
        return '%s %d %s %d, %s' % (j, d.day, m, d.year, d.strftime('%H:%M'))
    except Exception:  # noqa
        return v or ''


# ------------------------------------------------------------------ liste des messages
def selectionner(c, dossier, lecture_seule=True):
    typ, data = c.select(q(dossier), readonly=lecture_seule)
    if typ != 'OK':
        raise ErreurIMAP('Dossier introuvable : %s' % dossier)
    return int(data[0] or 0)


def chercher(c, recherche=''):
    if recherche:
        r = recherche.replace('\\', ' ').replace('"', ' ').strip()
        try:
            typ, data = c.uid('SEARCH', 'CHARSET', 'UTF-8', 'TEXT', '"%s"' % r)
        except imaplib.IMAP4.error:
            typ, data = c.uid('SEARCH', 'TEXT', '"%s"' % r.encode('ascii', 'ignore').decode())
    else:
        typ, data = c.uid('SEARCH', 'ALL')
    if typ != 'OK':
        return []
    return sorted((int(x) for x in (data[0] or b'').split()), reverse=True)


def liste(c, dossier, page=1, par_page=50, recherche=''):
    selectionner(c, dossier)
    uids = chercher(c, recherche)
    total = len(uids)
    tranche = uids[(page - 1) * par_page: page * par_page]
    msgs = []
    if tranche:
        typ, data = c.uid('FETCH', ','.join(map(str, tranche)),
                          '(UID FLAGS RFC822.SIZE BODYSTRUCTURE BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)])')
        if typ == 'OK':
            for item in data:
                if not isinstance(item, tuple):
                    continue
                meta = item[0].decode('utf-8', 'replace')
                m_uid = re.search(r'UID (\d+)', meta)
                if not m_uid:
                    continue
                flags = re.search(r'FLAGS \(([^)]*)\)', meta)
                taille = re.search(r'RFC822\.SIZE (\d+)', meta)
                h = email.message_from_bytes(item[1], policy=policy.compat32)
                de = adresses(h.get('From'))
                a = adresses(h.get('To'))
                msgs.append({'uid': int(m_uid.group(1)), 'flags': flags.group(1).split() if flags else [],
                             'taille': int(taille.group(1)) if taille else 0,
                             'de': de[0] if de else ('', ''), 'a': a[0] if a else ('', ''),
                             'sujet': dec(h.get('Subject')) or '(sans objet)', 'date': date_courte(h.get('Date')),
                             'pj': bool(re.search(r'"attachment"|\("name"|"filename"', meta, re.I))})
    msgs.sort(key=lambda m: m['uid'], reverse=True)
    return msgs, total


def recuperer(c, dossier, uid, marquer_lu=True):
    selectionner(c, dossier, lecture_seule=not marquer_lu)
    typ, data = c.uid('FETCH', str(uid), '(FLAGS BODY.PEEK[])')
    brut = next((x[1] for x in (data or []) if isinstance(x, tuple)), None)
    if typ != 'OK' or brut is None:
        raise ErreurIMAP('Message introuvable (il a peut-être été déplacé ou supprimé).')
    if marquer_lu:
        c.uid('STORE', str(uid), '+FLAGS.SILENT', '(\\Seen)')
    return brut


# ------------------------------------------------------------------ actions
def deplacer(c, source, uids, cible):
    try:
        _deplacer(c, source, uids, cible)
    except imaplib.IMAP4.readonly:
        raise ErreurIMAP('Le dossier « %s » est en lecture seule sur le serveur.' % cible)


def _deplacer(c, source, uids, cible):
    selectionner(c, source, lecture_seule=False)
    ens = ','.join(map(str, uids))
    if b'MOVE' in b' '.join(c.capabilities).upper() if isinstance(c.capabilities[0], bytes) else 'MOVE' in c.capabilities:
        typ, _ = c.uid('MOVE', ens, q(cible))
        if typ == 'OK':
            return
    _ok(c.uid('COPY', ens, q(cible)), 'Copie')
    c.uid('STORE', ens, '+FLAGS.SILENT', '(\\Deleted)')
    c.expunge()


def supprimer_definitivement(c, dossier, uids):
    selectionner(c, dossier, lecture_seule=False)
    c.uid('STORE', ','.join(map(str, uids)), '+FLAGS.SILENT', '(\\Deleted)')
    c.expunge()


def drapeau(c, dossier, uids, flag, mettre=True):
    selectionner(c, dossier, lecture_seule=False)
    c.uid('STORE', ','.join(map(str, uids)), ('+' if mettre else '-') + 'FLAGS.SILENT', '(%s)' % flag)


def ajouter(c, dossier, octets, flags='(\\Seen)'):
    typ, data = c.append(q(dossier), flags, imaplib.Time2Internaldate(time.time()), octets)
    if typ != 'OK':
        raise ErreurIMAP('Enregistrement dans « %s » impossible.' % dossier)
