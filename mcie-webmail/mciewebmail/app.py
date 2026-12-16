# -*- coding: utf-8 -*-
"""MCIE Webmail : serveur web (HTTPS, sessions en mémoire, CSRF, limitation des tentatives) et pages."""
import calendar, datetime, hmac, json, re, secrets, smtplib, ssl, sys, threading, time, urllib.parse
from email import policy
from email.parser import BytesParser
from email.utils import formataddr
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import VERSION, compte, config, donnees, imap, mime, sieve
from .ui import CSS, JS, EMBLEME, guide_fichier, page_aide, cadre, doc, e, icone, page_connexion, page_demande, page_mdp, regles_mdp

SESSIONS, ECHECS, DEMANDES = {}, {}, {}
_verrou = threading.Lock()


class Invalide(Exception):
    pass


# ------------------------------------------------------------------ outils
def taille_lisible(n):
    for u in ('o', 'Ko', 'Mo', 'Go'):
        if n < 1024 or u == 'Go':
            return ('%d %s' if u == 'o' else '%.1f %s') % (n, u)
        n /= 1024.0


def lien(chemin, **kv):
    kv = {k: v for k, v in kv.items() if v not in (None, '')}
    return chemin + ('?' + urllib.parse.urlencode(kv) if kv else '')


def jeton(s):
    return '<input type="hidden" name="csrf" value="%s">' % e(s['csrf'])


def formulaire(action, s, corps, bouton, cls='', confirm='', inline=True, **cache):
    return '<form method="post" action="%s"%s>%s%s%s<button class="%s">%s</button></form>' % (
        action, ' data-confirm="%s"' % e(confirm) if confirm else '', jeton(s),
        ''.join('<input type="hidden" name="%s" value="%s">' % (e(k), e(v)) for k, v in cache.items()), corps, cls, bouton)


def lire_multipart(ctype, brut):
    m = BytesParser(policy=policy.HTTP).parsebytes(b'Content-Type: ' + ctype.encode() + b'\r\n\r\n' + brut)
    champs, fichiers = {}, []
    for part in m.iter_parts():
        nom = part.get_param('name', header='content-disposition')
        if not nom:
            continue
        fn = part.get_filename()
        data = part.get_payload(decode=True) or b''
        if fn is not None:
            if fn and data:
                fichiers.append((nom, fn.replace('\\', '/').split('/')[-1], part.get_content_type(), data))
        else:
            champs.setdefault(nom, []).append(data.decode('utf-8', 'replace'))
    return champs, fichiers


# ------------------------------------------------------------------ requête
class Rq:
    def __init__(self, h, s, cfg, query, form=None, fichiers=()):
        self.h, self.s, self.cfg, self.query, self.form, self.fichiers = h, s, cfg, query, form or {}, fichiers
        self.u = s['user'] if s else ''

    def q(self, k, d=''):
        return (self.query.get(k) or [d])[0]

    def f(self, k, d=''):
        return (self.form.get(k) or [d])[0]

    def fl(self, k):
        return self.form.get(k) or []

    def imap(self):
        return imap.connecter(self.cfg, self.s['user'], self.s['mdp'])


# ------------------------------------------------------------------ courrier
def volet_courrier(rq, c, actif):
    L = imap.dossiers(c)
    rq.s['dossiers'] = L
    h = '<a class="btn nouveau" href="/ecrire" data-touche="n">%s Nouveau message</a><h6>Dossiers</h6><div class="dossiers">' % icone('ecrire')
    for d in L:
        h += '<a href="%s" class="%s%s">%s%s</a>' % (lien('/boite', d=d['nom']), 'on' if d['nom'] == actif else '', ' n%d' % min(d.get('niveau', 0), 2) if d.get('niveau') else '',
                                                    e(d['libelle']), '<i>%d</i>' % d['non_lus'] if d['non_lus'] else '')
    h += '</div><h6>Gérer</h6><div class="dossiers"><a href="/dossiers">Gérer les dossiers</a></div>'
    return h, L


def p_boite(rq):
    d = rq.q('d', 'INBOX')
    page = max(1, int(rq.q('p', '1') or 1))
    rech = rq.q('q')
    uid = rq.q('u')
    pr = donnees.prefs(rq.u)
    c = rq.imap()
    try:
        volet, L = volet_courrier(rq, c, d)
        lib = next((x['libelle'] for x in L if x['nom'] == d), d)
        role = next((x['role'] for x in L if x['nom'] == d), '')
        msgs, total = imap.liste(c, d, page, int(pr['par_page']), rech)
        lecteur = lire_html(rq, c, d, int(uid), pr) if uid else ''
    finally:
        imap.fermer(c)
    autres = [x for x in L if x['nom'] != d]
    barre = ('<h1>%s</h1><form method="get" action="/boite" class="cherche"><input type="hidden" name="d" value="%s">'
             '<input type="search" name="q" value="%s" placeholder="Rechercher dans %s"></form><span class="esp"></span>'
             '<button type="button" class="sec mini" data-lot="lu">Lu</button><button type="button" class="sec mini" data-lot="nonlu">Non lu</button>'
             '<button type="button" class="sec mini" data-lot="drapeau">%s Suivi</button>'
             '<select id="lot-cible" class="mini">%s</select><button type="button" class="sec mini" data-lot="deplacer">Déplacer</button>'
             '<button type="button" class="sec mini" data-lot="indesirable">Indésirable</button>'
             '<button type="button" class="danger mini" data-lot="supprimer"%s>Supprimer</button>%s') % (
        e(lib), e(d), e(rech), e(lib), icone('drapeau'),
        ''.join('<option value="%s">%s</option>' % (e(x['nom']), e(x['libelle'])) for x in autres),
        ' data-confirm="Supprimer définitivement les messages cochés ?"' if role == 'trash' else '',
        formulaire('/action', rq.s, '', 'Vider la corbeille', 'danger mini', 'Vider la corbeille ? Les messages seront supprimés définitivement.', do='vider', d=d) if role in ('trash', 'junk') else '')
    lignes = ''
    for m in msgs:
        nonlu = '\\Seen' not in m['flags']
        qui = m['a'] if role in ('sent', 'drafts') else m['de']
        url = lien('/ecrire', mode='brouillon', d=d, u=m['uid']) if role == 'drafts' else lien('/boite', d=d, u=m['uid'], q=rech, p=page if page > 1 else '')
        lignes += ('<tr class="%s%s" data-href="%s"><td class="chk"><input type="checkbox" name="u" value="%d" aria-label="sélectionner"></td>'
                   '<td><a class="l" href="%s"><span class="exp">%s%s%s%s</span><span class="suj">%s</span></a></td><td class="dt">%s<br>%s</td></tr>') % (
            'nonlu' if nonlu else '', ' sel' if str(m['uid']) == uid else '', e(url), m['uid'], e(url),
            '', e(qui[0] or qui[1]),
            '<span class="ic drap">%s</span>' % icone('drapeau') if '\\Flagged' in m['flags'] else '',
            '<span class="ic pjc">%s</span>' % icone('trombone') if m['pj'] else '',
            e(m['sujet']), e(m['date']), e(taille_lisible(m['taille'])))
    nb_pages = max(1, (total + int(pr['par_page']) - 1) // int(pr['par_page']))
    pagin = '<div class="pagin">%d message(s)%s · page %d / %d %s %s</div>' % (
        total, ' trouvé(s) pour « %s »' % e(rech) if rech else '', page, nb_pages,
        '<a class="btn sec mini" href="%s">‹ Précédente</a>' % e(lien('/boite', d=d, q=rech, p=page - 1)) if page > 1 else '',
        '<a class="btn sec mini" href="%s">Suivante ›</a>' % e(lien('/boite', d=d, q=rech, p=page + 1)) if page < nb_pages else '')
    table = ('<form method="post" action="/action" id="lot">%s<input type="hidden" name="do"><input type="hidden" name="uids">'
             '<input type="hidden" name="cible"><input type="hidden" name="d" value="%s"></form>'
             '<table class="msgs"><tr><td class="chk"><input type="checkbox" id="tout" aria-label="tout sélectionner"></td><td colspan="2" class="help">Tout sélectionner</td></tr>%s</table>%s') % (
        jeton(rq.s), e(d), lignes or '<tr><td colspan="3"><div class="vide">Aucun message%s.</div></td></tr>' % (' trouvé' if rech else ' dans ce dossier'), pagin)
    contenu = '<div class="zone%s"><div class="liste">%s</div>%s</div>' % (' lecture' if lecteur else '', table, '<div class="lecteur">%s</div>' % lecteur if lecteur else '')
    return cadre(rq.u, 'courrier', volet, barre, contenu, rq.s.pop('flash', []), lib, rq.s['csrf'])


def lire_html(rq, c, d, uid, pr):
    try:
        brut = imap.recuperer(c, d, uid)
    except imap.ErreurIMAP as ex:
        return '<div class="vide">%s</div>' % e(ex)
    a = mime.analyser(brut)
    acts = '<div class="actions">'
    acts += '<a class="btn mini" href="%s" data-touche="r">Répondre</a>' % e(lien('/ecrire', mode='repondre', d=d, u=uid))
    acts += '<a class="btn sec mini" href="%s">Répondre à tous</a>' % e(lien('/ecrire', mode='tous', d=d, u=uid))
    acts += '<a class="btn sec mini" href="%s" data-touche="f">Transférer</a>' % e(lien('/ecrire', mode='transferer', d=d, u=uid))
    acts += formulaire('/action', rq.s, '', 'Non lu', 'sec mini', do='nonlu', d=d, uids=uid)
    acts += formulaire('/action', rq.s, '', 'Suivi', 'sec mini', do='drapeau', d=d, uids=uid)
    acts += formulaire('/action', rq.s, '', 'Supprimer', 'danger mini', do='supprimer', d=d, uids=uid)
    acts += '<a class="btn sec mini" href="%s" target="_blank" rel="noopener">Source</a>' % e(lien('/source', d=d, u=uid))
    acts += '<a class="btn sec mini" href="%s" target="_blank" rel="noopener">Imprimer</a>' % e(lien('/imprimer', d=d, u=uid))
    acts += '</div>'
    meta = '<div class="meta"><b>De</b><span>%s</span><b>À</b><span>%s</span>%s<b>Date</b><span>%s</span>%s</div>' % (
        e(', '.join(formataddr(x) for x in a['de'])), e(', '.join(formataddr(x) for x in a['a'])) or '—',
        '<b>Cc</b><span>%s</span>' % e(', '.join(formataddr(x) for x in a['cc'])) if a['cc'] else '', e(a['date']),
        '<b>Importance</b><span class="imp">%s</span>' % e(a['importance']) if a['importance'] != 'normale' else '')
    bandeaux = ''
    if a['accuse']:
        bandeaux += '<div class="bandeau">L\'expéditeur demande un accusé de lecture. %s</div>' % formulaire('/action', rq.s, '', 'Envoyer l\'accusé de lecture', 'sec mini', do='accuse', d=d, uids=uid)
    img = rq.q('img') == '1' or pr['images_distantes']
    if a['html']:
        _, bloquees = mime.nettoyer_html(a['html'], img, a['cid'])
        if bloquees and not img:
            bandeaux += '<div class="bandeau">%d image(s) distante(s) bloquée(s) pour protéger votre vie privée. <a href="%s">Afficher les images</a></div>' % (
                bloquees, e(lien('/boite', d=d, u=uid, img='1')))
        corps = '<div class="corps"><iframe sandbox="allow-popups allow-popups-to-escape-sandbox" src="%s" title="contenu du message"></iframe></div>' % e(lien('/corps', d=d, u=uid, img='1' if img else ''))
    else:
        corps = '<div class="corps">%s</div>' % mime.texte_en_html(a['texte'])
    pjs = ''
    if a['pj']:
        pjs = '<div class="pjs">%s</div>' % ''.join('<a href="%s">%s %s (%s)</a>' % (e(lien('/piece', d=d, u=uid, n=p['n'])), icone('trombone'), e(p['nom']), taille_lisible(p['taille'])) for p in a['pj'])
    return '<div class="entete-msg"><h2>%s</h2>%s%s</div>%s%s%s' % (e(a['sujet']), meta, acts, bandeaux, pjs, corps)


def r_corps(rq):
    c = rq.imap()
    try:
        brut = imap.recuperer(c, rq.q('d', 'INBOX'), int(rq.q('u')), marquer_lu=False)
    finally:
        imap.fermer(c)
    a = mime.analyser(brut)
    img = rq.q('img') == '1'
    code, _ = mime.nettoyer_html(a['html'] or '', img, a['cid']) if a['html'] else (mime.texte_en_html(a['texte']), 0)
    page = '<!doctype html><html><head><meta charset="utf-8"><base target="_blank"><style>body{margin:12px 14px;font:14px/1.5 system-ui,sans-serif;color:#111;background:#fff;word-wrap:break-word}img{max-width:100%%;height:auto}</style></head><body>%s</body></html>' % code
    csp = "default-src 'none'; style-src 'unsafe-inline'; img-src data:%s; font-src data:; sandbox allow-popups allow-popups-to-escape-sandbox; frame-ancestors 'self'" % (' https: http:' if img else '')
    return ('html', page, [('Content-Security-Policy', csp)])


def r_piece(rq):
    c = rq.imap()
    try:
        brut = imap.recuperer(c, rq.q('d', 'INBOX'), int(rq.q('u')), marquer_lu=False)
    finally:
        imap.fermer(c)
    p = mime.piece(brut, int(rq.q('n', '-1')))
    if not p:
        raise Invalide('Pièce jointe introuvable.')
    nom, ctype, data = p
    return ('fichier', data, [('Content-Disposition', "attachment; filename*=UTF-8''%s" % urllib.parse.quote(nom)), ('X-Content-Type-Options', 'nosniff')], 'application/octet-stream')


def r_source(rq):
    c = rq.imap()
    try:
        brut = imap.recuperer(c, rq.q('d', 'INBOX'), int(rq.q('u')), marquer_lu=False)
    finally:
        imap.fermer(c)
    return ('fichier', brut, [('X-Content-Type-Options', 'nosniff')], 'text/plain; charset=utf-8')


def r_imprimer(rq):
    c = rq.imap()
    try:
        brut = imap.recuperer(c, rq.q('d', 'INBOX'), int(rq.q('u')), marquer_lu=False)
    finally:
        imap.fermer(c)
    a = mime.analyser(brut)
    t = mime.corps_texte(a)
    corps = ('<div class="page"><div class="card"><h2>%s</h2><div class="meta"><b>De</b><span>%s</span><b>À</b><span>%s</span><b>Date</b><span>%s</span></div>'
             '<div class="corps">%s</div><p class="help">Imprimez avec Ctrl+P.</p></div></div>') % (
        e(a['sujet']), e(', '.join(formataddr(x) for x in a['de'])), e(', '.join(formataddr(x) for x in a['a'])), e(a['date']), mime.texte_en_html(t))
    return ('html', doc(a['sujet'], corps), [])


def a_action(rq):
    d = rq.f('d', 'INBOX')
    do = rq.f('do')
    uids = [int(x) for x in re.findall(r'\d+', rq.f('uids'))]
    c = rq.imap()
    try:
        L = imap.dossiers(c) if do in ('supprimer', 'indesirable', 'deplacer', 'vider') else []
        role = next((x['role'] for x in L if x['nom'] == d), '')
        if do == 'vider':
            imap.selectionner(c, d, False)
            tous = imap.chercher(c)
            if tous:
                imap.supprimer_definitivement(c, d, tous)
            return [(True, 'Dossier vidé (%d message(s)).' % len(tous))], lien('/boite', d=d)
        if not uids:
            raise Invalide('Aucun message sélectionné.')
        if do == 'lu':
            imap.drapeau(c, d, uids, '\\Seen')
        elif do == 'nonlu':
            imap.drapeau(c, d, uids, '\\Seen', False)
        elif do == 'drapeau':
            imap.selectionner(c, d, False)
            typ, data = c.uid('FETCH', str(uids[0]), '(FLAGS)')
            deja = b'\\Flagged' in b' '.join(x if isinstance(x, bytes) else x[0] for x in data or [])
            imap.drapeau(c, d, uids, '\\Flagged', not deja)
        elif do == 'supprimer':
            corb = imap.dossier_role(L, 'trash')
            if role == 'trash' or not corb:
                imap.supprimer_definitivement(c, d, uids)
            else:
                imap.deplacer(c, d, uids, corb)
            return [(True, '%d message(s) supprimé(s).' % len(uids))], lien('/boite', d=d)
        elif do == 'indesirable':
            cible = imap.dossier_role(L, 'junk') or 'Junk'
            if not imap.dossier_role(L, 'junk'):
                imap.creer_dossier(c, cible)
            imap.deplacer(c, d, uids, cible)
            return [(True, '%d message(s) déplacé(s) dans Indésirables.' % len(uids))], lien('/boite', d=d)
        elif do == 'deplacer':
            cible = rq.f('cible')
            if not any(x['nom'] == cible for x in L):
                raise Invalide('Dossier de destination inconnu.')
            imap.deplacer(c, d, uids, cible)
            return [(True, '%d message(s) déplacé(s).' % len(uids))], lien('/boite', d=d)
        elif do == 'accuse':
            brut = imap.recuperer(c, d, uids[0], marquer_lu=False)
            a = mime.analyser(brut)
            dest = mime.liste_adresses(a['msg']['Disposition-Notification-To'])
            m = mime.fabriquer(rq.u, donnees.prefs(rq.u)['nom'], dest, [], [], 'Lu : ' + a['sujet'],
                               'Votre message\n\n  À : %s\n  Objet : %s\n  Date : %s\n\na été lu le %s.' % (rq.u, a['sujet'], a['date'], time.strftime('%d/%m/%Y à %H:%M')))
            envoyer_smtp(rq, m, [x[1] for x in dest])
            return [(True, 'Accusé de lecture envoyé.')], lien('/boite', d=d, u=uids[0])
        else:
            raise Invalide('Action inconnue.')
    finally:
        imap.fermer(c)
    return [(True, 'Fait.')], lien('/boite', d=d, u=uids[0] if len(uids) == 1 and do != 'nonlu' else '')


# ------------------------------------------------------------------ écrire
def p_ecrire(rq):
    pr = donnees.prefs(rq.u)
    mode, d, uid = rq.q('mode', 'nouveau'), rq.q('d'), rq.q('u')
    a_, cc, sujet, texte, ref_id, refs, pieces_orig = rq.q('a'), '', '', '', '', '', ''
    signature = ('\n\n-- \n' + pr['signature']) if pr['signature'] else ''
    c = rq.imap()
    try:
        volet, L = volet_courrier(rq, c, '')
        if mode in ('repondre', 'tous', 'transferer', 'brouillon') and uid:
            brut = imap.recuperer(c, d, int(uid), marquer_lu=False)
            a = mime.analyser(brut)
            if mode == 'brouillon':
                a_ = ', '.join(formataddr(x) for x in a['a'])
                cc = ', '.join(formataddr(x) for x in a['cc'])
                sujet, texte, signature = a['sujet'], mime.corps_texte(a), ''
                pieces_orig = '%s|%s' % (d, uid) if a['pj'] else ''
            else:
                cite = mime.citer(a, mode)
                if mode == 'transferer':
                    sujet = a['sujet'] if a['sujet'].lower().startswith(('tr:', 'fwd:', 'fw:')) else 'TR: ' + a['sujet']
                    pieces_orig = '%s|%s' % (d, uid) if a['pj'] else ''
                else:
                    sujet = a['sujet'] if a['sujet'].lower().startswith(('re:', 'réf:')) else 'RE: ' + a['sujet']
                    dest = a['repondre_a'] or a['de']
                    a_ = ', '.join(formataddr(x) for x in dest)
                    if mode == 'tous':
                        autres = [x for x in a['a'] + a['cc'] if x[1].lower() != rq.u.lower() and x[1].lower() not in a_.lower()]
                        cc = ', '.join(formataddr(x) for x in autres)
                    ref_id, refs = a['message_id'], a['references']
                texte = (signature + cite) if pr['repondre_en_haut'] else (cite + '\n\n' + signature)
                signature = ''
    finally:
        imap.fermer(c)
    contacts = donnees.contacts(rq.u)
    datalist = '<datalist id="carnet">%s</datalist>' % ''.join('<option value="%s">' % e(formataddr((x.get('nom', ''), x['email']))) for x in contacts if x.get('email'))
    f = ('<form method="post" action="/envoyer" enctype="multipart/form-data" class="ecrire card">%s'
         '<input type="hidden" name="ref_id" value="%s"><input type="hidden" name="refs" value="%s"><input type="hidden" name="pieces_orig" value="%s">'
         '<input type="hidden" name="brouillon_d" value="%s"><input type="hidden" name="brouillon_u" value="%s">'
         '<div class="ligne"><label for="a">À</label><input type="text" id="a" name="a" value="%s" list="carnet" autocomplete="off" required></div>'
         '<div class="ligne%s"><label for="cc">Cc</label><input type="text" id="cc" name="cc" value="%s" list="carnet"></div>'
         '<div class="ligne cc"><label for="cci">Cci</label><input type="text" id="cci" name="cci" list="carnet"></div>%s'
         '<div class="ligne"><label for="sujet">Objet</label><input type="text" id="sujet" name="sujet" value="%s"></div>'
         '<textarea name="texte" id="texte" rows="18">%s</textarea>'
         '<div class="row"><div><label for="importance">Importance</label><select id="importance" name="importance"><option value="normale">Normale</option><option value="haute">Haute</option><option value="basse">Basse</option></select></div>'
         '<div><label>&nbsp;</label><label class="help"><input type="checkbox" name="accuse" value="1"%s> Demander un accusé de lecture</label></div>'
         '<div><label for="pj">Pièces jointes</label><div class="fichier"><input type="file" id="pj" name="pj" multiple><label class="btn sec mini" for="pj">Joindre des fichiers…</label> <span class="nom help">%s</span></div></div></div>'
         '<p><button name="go" value="envoyer">Envoyer</button> <button name="go" value="brouillon" class="sec">Enregistrer le brouillon</button> '
         '<a class="btn sec" href="/">Annuler</a> <span class="help">Ctrl+Entrée : envoyer · taille maximale %d Mo</span></p></form>%s') % (
        jeton(rq.s), e(ref_id), e(refs), e(pieces_orig), e(d if mode == 'brouillon' else ''), e(uid if mode == 'brouillon' else ''),
        e(a_), '' if cc else ' cc', e(cc), '' if cc else '<p><button type="button" class="sec mini" id="aj-cc">Cc / Cci</button></p>',
        e(sujet), e(texte + signature), ' checked' if pr['accuse_lecture'] else '',
        'les pièces jointes du message d\'origine seront jointes' if pieces_orig else 'aucun fichier', int(rq.cfg['taille_max_mo']), datalist)
    titre = {'repondre': 'Répondre', 'tous': 'Répondre à tous', 'transferer': 'Transférer', 'brouillon': 'Brouillon'}.get(mode, 'Nouveau message')
    return cadre(rq.u, 'courrier', volet, '<h1>%s</h1>' % titre, '<div class="page">%s</div>' % f, rq.s.pop('flash', []), titre, rq.s['csrf'])


def envoyer_smtp(rq, m, destinataires):
    sm = rq.cfg['smtp']
    ctx = ssl.create_default_context()
    if not sm.get('verifier_cert'):
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    try:
        if sm['securite'] == 'ssl':
            s = smtplib.SMTP_SSL(sm['hote'], int(sm['port']), context=ctx, timeout=30)
        else:
            s = smtplib.SMTP(sm['hote'], int(sm['port']), timeout=30)
            s.ehlo()
            if sm['securite'] == 'starttls':
                s.starttls(context=ctx)
                s.ehlo()
        with s:
            if s.has_extn('auth'):
                s.login(rq.s['user'], rq.s['mdp'])
            s.send_message(m, from_addr=rq.u, to_addrs=destinataires)
    except smtplib.SMTPAuthenticationError:
        raise Invalide('Envoi refusé : authentification SMTP impossible.')
    except smtplib.SMTPRecipientsRefused as ex:
        raise Invalide('Destinataire refusé : %s' % ', '.join(ex.recipients))
    except (smtplib.SMTPException, OSError) as ex:
        raise Invalide('Envoi impossible : %s' % ex)


def a_envoyer(rq):
    pr = donnees.prefs(rq.u)
    try:
        a, cc, cci = (mime.liste_adresses(rq.f(k)) for k in ('a', 'cc', 'cci'))
    except ValueError as ex:
        raise Invalide(str(ex))
    brouillon = rq.f('go') == 'brouillon'
    if not brouillon and not (a or cc or cci):
        raise Invalide('Indiquez au moins un destinataire.')
    pieces = [(fn, ct, data) for nom, fn, ct, data in rq.fichiers if nom == 'pj']
    c = rq.imap()
    try:
        L = imap.dossiers(c)
        if rq.f('pieces_orig'):
            dd, uu = rq.f('pieces_orig').rsplit('|', 1)
            brut = imap.recuperer(c, dd, int(uu), marquer_lu=False)
            for p in mime.analyser(brut)['pj']:
                x = mime.piece(brut, p['n'])
                if x:
                    pieces.append(x)
        if sum(len(x[2]) for x in pieces) > int(rq.cfg['taille_max_mo']) * 1024 * 1024 * 0.73:
            raise Invalide('Pièces jointes trop volumineuses (maximum %d Mo, encodage compris).' % int(rq.cfg['taille_max_mo']))
        m = mime.fabriquer(rq.u, pr['nom'], a, cc, cci, rq.f('sujet') or '(sans objet)', rq.f('texte').replace('\r\n', '\n'), pieces,
                           rq.f('ref_id') or None, rq.f('refs'), rq.f('importance', 'normale'), rq.f('accuse') == '1')
        if brouillon:
            bd = imap.dossier_role(L, 'drafts') or 'Drafts'
            if not imap.dossier_role(L, 'drafts'):
                imap.creer_dossier(c, bd)
            imap.ajouter(c, bd, m.as_bytes(policy=policy.SMTP), '(\\Seen \\Draft)')
            if rq.f('brouillon_u'):
                imap.supprimer_definitivement(c, rq.f('brouillon_d'), [int(rq.f('brouillon_u'))])
            return [(True, 'Brouillon enregistré dans « %s ».' % bd)], lien('/boite', d=bd)
        envoyer_smtp(rq, m, [x[1] for x in a + cc + cci])
        env = imap.dossier_role(L, 'sent') or 'Sent'
        if not imap.dossier_role(L, 'sent'):
            imap.creer_dossier(c, env)
        try:
            imap.ajouter(c, env, m.as_bytes(policy=policy.SMTP), '(\\Seen)')
        except imap.ErreurIMAP:
            pass
        if rq.f('brouillon_u'):
            imap.supprimer_definitivement(c, rq.f('brouillon_d'), [int(rq.f('brouillon_u'))])
        if rq.f('ref_id'):
            pass
    finally:
        imap.fermer(c)
    donnees.contacts_collecter(rq.u, a + cc + cci)
    return [(True, 'Message envoyé à %s.' % ', '.join(x[1] for x in a + cc + cci))], '/'


# ------------------------------------------------------------------ dossiers
def p_dossiers(rq):
    c = rq.imap()
    try:
        volet, L = volet_courrier(rq, c, '')
    finally:
        imap.fermer(c)
    lignes = ''
    for d in L:
        actions = '—' if d['role'] else (formulaire('/dossiers', rq.s, '<input type="text" name="nouveau" value="%s" aria-label="nouveau nom">' % e(d['nom']), 'Renommer', 'sec mini', do='renommer', nom=d['nom'])
                                         + ' ' + formulaire('/dossiers', rq.s, '', 'Supprimer', 'danger mini', 'Supprimer le dossier « %s » et tout son contenu ?' % d['nom'], do='supprimer', nom=d['nom']))
        lignes += '<tr><td>%s</td><td>%s</td><td>%d</td><td>%s</td></tr>' % (e(d['libelle']), e(d['nom']), d['non_lus'], actions)
    sep = (L[0]['sep'] if L else '/') or '/'
    corps = ('<div class="page"><div class="card"><h2>Nouveau dossier</h2>%s<p class="help">Sous-dossier : écrivez « Parent%sEnfant », par exemple « Clients%sDupont ».</p></div>'
             '<div class="card"><h2>Dossiers</h2><table class="t"><tr><th>Dossier</th><th>Nom IMAP</th><th>Non lus</th><th></th></tr>%s</table>'
             '<p class="help">Les dossiers spéciaux (réception, envoyés, brouillons, indésirables, corbeille) ne peuvent être ni renommés ni supprimés.</p></div></div>') % (
        formulaire('/dossiers', rq.s, '<input type="text" name="nom" required placeholder="Nom du dossier"> ', 'Créer', do='creer'), e(sep), e(sep), lignes)
    return cadre(rq.u, 'courrier', volet, '<h1>Gérer les dossiers</h1>', corps, rq.s.pop('flash', []), 'Dossiers', rq.s['csrf'])


def a_dossiers(rq):
    do, nom = rq.f('do'), rq.f('nom').strip()
    if not nom or len(nom) > 200 or any(ch in nom for ch in '*%"\r\n'):
        raise Invalide('Nom de dossier invalide.')
    c = rq.imap()
    try:
        if do == 'creer':
            if not imap.creer_dossier(c, nom):
                raise Invalide('Création impossible (le dossier existe peut-être déjà).')
            return [(True, 'Dossier « %s » créé.' % nom)], '/dossiers'
        L = imap.dossiers(c)
        d = next((x for x in L if x['nom'] == nom), None)
        if not d or d['role']:
            raise Invalide('Ce dossier ne peut pas être modifié.')
        if do == 'renommer':
            nv = rq.f('nouveau').strip()
            if not nv or any(ch in nv for ch in '*%"\r\n'):
                raise Invalide('Nouveau nom invalide.')
            typ, _ = c.rename(imap.q(nom), imap.q(nv))
            if typ != 'OK':
                raise Invalide('Renommage impossible.')
            c.subscribe(imap.q(nv))
            return [(True, 'Dossier renommé en « %s ».' % nv)], '/dossiers'
        if do == 'supprimer':
            c.unsubscribe(imap.q(nom))
            typ, _ = c.delete(imap.q(nom))
            if typ != 'OK':
                raise Invalide('Suppression impossible (sous-dossiers ?).')
            return [(True, 'Dossier « %s » supprimé.' % nom)], '/dossiers'
    finally:
        imap.fermer(c)
    raise Invalide('Action inconnue.')


# ------------------------------------------------------------------ contacts
def volet_simple(titre, liens):
    return '<a class="btn nouveau" href="/ecrire">%s Nouveau message</a><h6>%s</h6><div class="dossiers">%s</div>' % (
        icone('ecrire'), e(titre), ''.join('<a href="%s">%s</a>' % (e(u), e(t)) for u, t in liens))


def p_contacts(rq):
    L = donnees.contacts(rq.u)
    r = rq.q('q').lower()
    if r:
        L = [x for x in L if r in json.dumps(x, ensure_ascii=False).lower()]
    ed = next((x for x in L if x.get('id') == rq.q('e')), {}) if rq.q('e') else {}
    lignes = ''.join('<tr><td><b>%s</b>%s</td><td><a href="%s">%s</a></td><td>%s</td><td>%s</td><td><a class="btn sec mini" href="%s">Modifier</a> %s</td></tr>' % (
        e(x.get('nom') or '—'), ' <span class="help">(ajouté automatiquement)</span>' if x.get('auto') else '', e(lien('/ecrire', a=formataddr((x.get('nom', ''), x['email'])))),
        e(x['email']), e(x.get('tel', '')), e(x.get('societe', '')), e(lien('/contacts', e=x['id'])),
        formulaire('/contacts', rq.s, '', 'Supprimer', 'danger mini', 'Supprimer ce contact ?', do='supprimer', id=x['id'])) for x in L)
    champs = ''.join('<div><label for="%s">%s</label><input type="%s" id="%s" name="%s" value="%s"%s></div>' % (
        k, lib, t, k, k, e(ed.get(k, '')), ' required' if k == 'email' else '') for k, lib, t in (
        ('nom', 'Nom', 'text'), ('email', 'Adresse e-mail', 'email'), ('tel', 'Téléphone', 'text'), ('societe', 'Société', 'text')))
    form = formulaire('/contacts', rq.s, '<div class="row">%s</div><label for="notes">Notes</label><textarea id="notes" name="notes" rows="3">%s</textarea>' % (champs, e(ed.get('notes', ''))),
                      'Enregistrer le contact', inline=False, do='enregistrer', id=ed.get('id', ''))
    corps = ('<div class="page"><div class="card"><h2>%s</h2>%s</div><div class="card"><h2>Carnet d\'adresses (%d)</h2>'
             '<form method="get" action="/contacts"><input type="search" name="q" value="%s" placeholder="Rechercher un contact"></form>'
             '<table class="t"><tr><th>Nom</th><th>Adresse</th><th>Téléphone</th><th>Société</th><th></th></tr>%s</table>'
             '<p><a class="btn sec mini" href="/contacts.vcf">Exporter (vCard)</a></p>'
             '<form method="post" action="/contacts" enctype="multipart/form-data">%s<input type="hidden" name="do" value="importer">'
             '<label for="vcf">Importer des contacts (fichier .vcf ou .csv « nom;adresse »)</label><div class="fichier"><input type="file" id="vcf" name="vcf" accept=".vcf,.csv,text/vcard,text/csv"><label class="btn sec mini" for="vcf">Choisir le fichier…</label> <span class="nom help">aucun fichier</span></div><p><button class="sec">Importer</button></p></form>'
             '</div></div>') % ('Modifier le contact' if ed else 'Nouveau contact', form, len(L), e(rq.q('q')), lignes or '<tr><td colspan="5" class="help">Aucun contact. Les destinataires de vos messages sont ajoutés automatiquement.</td></tr>', jeton(rq.s))
    return cadre(rq.u, 'contacts', volet_simple('Contacts', [('/contacts', 'Tous les contacts')]), '<h1>Contacts</h1>', corps, rq.s.pop('flash', []), 'Contacts', rq.s['csrf'])


def lire_vcf(texte):
    L, cur = [], None
    for l in re.sub(r'\r?\n[ \t]', '', texte).splitlines():
        k, _, v = l.partition(':')
        k = k.split(';')[0].upper()
        if k == 'BEGIN':
            cur = {'nom': '', 'email': '', 'tel': '', 'societe': '', 'notes': ''}
        elif k == 'END' and cur is not None:
            if cur['email']:
                L.append(cur)
            cur = None
        elif cur is not None:
            if k == 'FN':
                cur['nom'] = v
            elif k == 'EMAIL' and not cur['email']:
                cur['email'] = v.strip()
            elif k == 'TEL' and not cur['tel']:
                cur['tel'] = v
            elif k == 'ORG':
                cur['societe'] = v.replace(';', ' ').strip()
            elif k == 'NOTE':
                cur['notes'] = v.replace('\\n', '\n')
    if not L:
        for l in texte.splitlines():
            p = [x.strip() for x in re.split(r'[;,\t]', l)]
            if len(p) >= 2 and '@' in p[1]:
                L.append({'nom': p[0], 'email': p[1], 'tel': p[2] if len(p) > 2 else '', 'societe': '', 'notes': ''})
    return L


def a_contacts(rq):
    do = rq.f('do')
    if do == 'supprimer':
        donnees.contact_supprimer(rq.u, rq.f('id'))
        return [(True, 'Contact supprimé.')], '/contacts'
    if do == 'importer':
        f = next((x for x in rq.fichiers if x[0] == 'vcf'), None)
        if not f:
            raise Invalide('Choisissez un fichier.')
        L = lire_vcf(f[3].decode('utf-8', 'replace'))
        connus = {x['email'].lower() for x in donnees.contacts(rq.u)}
        n = 0
        for c in L:
            if c['email'].lower() not in connus:
                donnees.contact_enregistrer(rq.u, c)
                connus.add(c['email'].lower())
                n += 1
        return [(True, '%d contact(s) importé(s).' % n)], '/contacts'
    email_ = rq.f('email').strip()
    if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email_):
        raise Invalide('Adresse e-mail invalide.')
    donnees.contact_enregistrer(rq.u, {'id': rq.f('id'), 'nom': rq.f('nom').strip()[:120], 'email': email_, 'tel': rq.f('tel').strip()[:40],
                                       'societe': rq.f('societe').strip()[:120], 'notes': rq.f('notes')[:2000]})
    return [(True, 'Contact enregistré.')], '/contacts'


def r_vcf(rq):
    out = []
    for x in donnees.contacts(rq.u):
        out += ['BEGIN:VCARD', 'VERSION:3.0', 'FN:%s' % (x.get('nom') or x['email']), 'EMAIL;TYPE=INTERNET:%s' % x['email']]
        if x.get('tel'):
            out.append('TEL:%s' % x['tel'])
        if x.get('societe'):
            out.append('ORG:%s' % x['societe'])
        if x.get('notes'):
            out.append('NOTE:%s' % x['notes'].replace('\n', '\\n'))
        out.append('END:VCARD')
    return ('fichier', ('\r\n'.join(out) + '\r\n').encode(), [('Content-Disposition', 'attachment; filename="contacts.vcf"')], 'text/vcard; charset=utf-8')


# ------------------------------------------------------------------ calendrier
MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']


def p_calendrier(rq):
    auj = datetime.date.today()
    try:
        an, mo = (int(x) for x in rq.q('m', auj.strftime('%Y-%m')).split('-'))
        datetime.date(an, mo, 1)
    except ValueError:
        an, mo = auj.year, auj.month
    evs = donnees.evenements(rq.u)
    ed = next((x for x in evs if x.get('id') == rq.q('e')), {}) if rq.q('e') else {}
    jour = rq.q('j') or ed.get('debut', '')[:10] or auj.isoformat()
    cal = calendar.Calendar(0)
    cases = '<div class="mois">%s' % ''.join('<div class="nomj">%s</div>' % j for j in ('lun', 'mar', 'mer', 'jeu', 'ven', 'sam', 'dim'))
    for dt in cal.itermonthdates(an, mo):
        iso = dt.isoformat()
        du_jour = [x for x in evs if x.get('debut', '')[:10] <= iso <= (x.get('fin') or x.get('debut', ''))[:10]]
        cases += '<div class="j%s%s"><a href="%s"><b>%d</b></a>%s</div>' % (
            ' hors' if dt.month != mo else '', ' auj' if dt == auj else '', e(lien('/calendrier', m='%d-%02d' % (an, mo), j=iso)), dt.day,
            ''.join('<a class="ev" href="%s" title="%s">%s %s</a>' % (e(lien('/calendrier', m='%d-%02d' % (an, mo), e=x['id'])), e(x.get('titre')),
                                                                     e(x.get('heure', '')), e(x.get('titre'))) for x in du_jour[:4]))
    cases += '</div>'
    prec = datetime.date(an, mo, 1) - datetime.timedelta(days=1)
    suiv = datetime.date(an, mo, 28) + datetime.timedelta(days=5)
    barre = '<h1>Calendrier · %s %d</h1><a class="btn sec mini" href="%s">‹</a><a class="btn sec mini" href="/calendrier">Aujourd\'hui</a><a class="btn sec mini" href="%s">›</a>' % (
        MOIS[mo - 1], an, e(lien('/calendrier', m=prec.strftime('%Y-%m'))), e(lien('/calendrier', m=suiv.strftime('%Y-%m'))))
    champs = ('<label for="titre">Titre</label><input type="text" id="titre" name="titre" required value="%s">'
              '<div class="row"><div><label for="debut">Date</label><input type="date" id="debut" name="debut" required value="%s"></div>'
              '<div><label for="fin">Jusqu\'au (facultatif)</label><input type="date" id="fin" name="fin" value="%s"></div>'
              '<div><label for="heure">Heure</label><input type="time" id="heure" name="heure" value="%s"></div>'
              '<div><label for="duree">Durée (minutes)</label><input type="number" id="duree" name="duree" min="0" value="%s"></div></div>'
              '<label for="lieu">Lieu</label><input type="text" id="lieu" name="lieu" value="%s">'
              '<label for="invites">Participants (adresses, une invitation est envoyée)</label><input type="text" id="invites" name="invites" list="carnet" value="%s">'
              '<label for="notes">Notes</label><textarea id="notes" name="notes" rows="3">%s</textarea>') % (
        e(ed.get('titre', '')), e((ed.get('debut') or jour)[:10]), e(ed.get('fin', '')), e(ed.get('heure', '')), e(ed.get('duree', '60')),
        e(ed.get('lieu', '')), e(ed.get('invites', '')), e(ed.get('notes', '')))
    form = formulaire('/calendrier', rq.s, champs, 'Enregistrer', inline=False, do='enregistrer', id=ed.get('id', ''), m='%d-%02d' % (an, mo))
    if ed:
        form += formulaire('/calendrier', rq.s, '', 'Supprimer l\'événement', 'danger mini', 'Supprimer cet événement ?', do='supprimer', id=ed['id'], m='%d-%02d' % (an, mo))
    prochains = [x for x in evs if (x.get('fin') or x.get('debut', ''))[:10] >= auj.isoformat()][:8]
    liste = ''.join('<li><a href="%s">%s %s — %s</a></li>' % (e(lien('/calendrier', m=x['debut'][:7], e=x['id'])), e(x['debut'][:10]), e(x.get('heure', '')), e(x['titre'])) for x in prochains)
    datalist = '<datalist id="carnet">%s</datalist>' % ''.join('<option value="%s">' % e(x['email']) for x in donnees.contacts(rq.u))
    corps = ('<div class="page"><div class="card">%s</div><div class="row"><div class="card"><h2>%s</h2>%s</div>'
             '<div class="card"><h2>Prochains événements</h2><ul>%s</ul><p><a class="btn sec mini" href="/calendrier.ics">Exporter (iCalendar .ics)</a></p></div></div></div>%s') % (
        cases, 'Modifier l\'événement' if ed else 'Nouvel événement', form, liste or '<li class="help">Aucun.</li>', datalist)
    return cadre(rq.u, 'calendrier', volet_simple('Calendrier', [('/calendrier', 'Mois en cours'), ('/taches', 'Tâches')]), barre, corps, rq.s.pop('flash', []), 'Calendrier', rq.s['csrf'])


def ics(evs, methode=None):
    L = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//MCIE//MCIE Webmail %s//FR' % VERSION] + (['METHOD:%s' % methode] if methode else [])
    for x in evs:
        d = x['debut'][:10].replace('-', '')
        L += ['BEGIN:VEVENT', 'UID:%s@mcie-webmail' % x['id'], 'DTSTAMP:%s' % time.strftime('%Y%m%dT%H%M%SZ', time.gmtime()), 'SUMMARY:%s' % x['titre']]
        if x.get('heure'):
            h = x['heure'].replace(':', '')
            fin = datetime.datetime.strptime(d + h, '%Y%m%d%H%M') + datetime.timedelta(minutes=int(x.get('duree') or 60))
            L += ['DTSTART:%sT%s00' % (d, h), 'DTEND:%s' % fin.strftime('%Y%m%dT%H%M00')]
        else:
            f = datetime.date.fromisoformat((x.get('fin') or x['debut'])[:10]) + datetime.timedelta(days=1)
            L += ['DTSTART;VALUE=DATE:%s' % d, 'DTEND;VALUE=DATE:%s' % f.strftime('%Y%m%d')]
        if x.get('lieu'):
            L.append('LOCATION:%s' % x['lieu'])
        if x.get('notes'):
            L.append('DESCRIPTION:%s' % x['notes'].replace('\n', '\\n'))
        L.append('END:VEVENT')
    return '\r\n'.join(L + ['END:VCALENDAR']) + '\r\n'


def r_ics(rq):
    return ('fichier', ics(donnees.evenements(rq.u)).encode(), [('Content-Disposition', 'attachment; filename="calendrier.ics"')], 'text/calendar; charset=utf-8')


def a_calendrier(rq):
    m = rq.f('m')
    if rq.f('do') == 'supprimer':
        donnees.evenement_supprimer(rq.u, rq.f('id'))
        return [(True, 'Événement supprimé.')], lien('/calendrier', m=m)
    try:
        datetime.date.fromisoformat(rq.f('debut'))
        if rq.f('fin'):
            datetime.date.fromisoformat(rq.f('fin'))
        if rq.f('heure') and not re.match(r'^\d\d:\d\d$', rq.f('heure')):
            raise ValueError
    except ValueError:
        raise Invalide('Date ou heure invalide.')
    ev = {'id': rq.f('id'), 'titre': rq.f('titre').strip()[:200] or 'Sans titre', 'debut': rq.f('debut'), 'fin': rq.f('fin') if rq.f('fin') > rq.f('debut') else '',
          'heure': rq.f('heure'), 'duree': re.sub(r'\D', '', rq.f('duree'))[:4] or '60', 'lieu': rq.f('lieu')[:200], 'invites': rq.f('invites')[:1000], 'notes': rq.f('notes')[:4000]}
    donnees.evenement_enregistrer(rq.u, ev)
    res = [(True, 'Événement enregistré.')]
    if ev['invites'].strip():
        try:
            dest = mime.liste_adresses(ev['invites'])
        except ValueError as ex:
            raise Invalide(str(ex))
        if dest:
            ev_id = ev['id'] or next((x['id'] for x in reversed(donnees.evenements(rq.u)) if x['titre'] == ev['titre'] and x['debut'] == ev['debut']), '')
            ev['id'] = ev_id
            txt = 'Invitation : %s\nDate : %s %s\nLieu : %s\n\n%s' % (ev['titre'], ev['debut'], ev['heure'], ev['lieu'] or '—', ev['notes'])
            msg = mime.fabriquer(rq.u, donnees.prefs(rq.u)['nom'], dest, [], [], 'Invitation : %s' % ev['titre'], txt,
                                 [('invitation.ics', 'text/calendar', ics([ev], 'PUBLISH').encode())])
            envoyer_smtp(rq, msg, [x[1] for x in dest])
            res.append((True, 'Invitation envoyée à %s.' % ', '.join(x[1] for x in dest)))
    return res, lien('/calendrier', m=ev['debut'][:7])


# ------------------------------------------------------------------ tâches
def p_taches(rq):
    L = donnees.taches(rq.u)
    auj = datetime.date.today().isoformat()
    lignes = ''.join('<tr><td>%s</td><td class="%s">%s%s</td><td class="%s">%s</td><td>%s</td><td>%s</td></tr>' % (
        formulaire('/taches', rq.s, '', '✓' if not x.get('fait') else '↺', 'sec mini', do='basculer', id=x['id']),
        'fait' if x.get('fait') else '', '<b class="imp">! </b>' if x.get('priorite') == 'haute' else '', e(x['titre']),
        'retard' if x.get('echeance') and x['echeance'] < auj and not x.get('fait') else '', e(x.get('echeance', '')), e(x.get('notes', '')),
        formulaire('/taches', rq.s, '', 'Supprimer', 'danger mini', 'Supprimer cette tâche ?', do='supprimer', id=x['id'])) for x in L)
    form = formulaire('/taches', rq.s, ('<div class="row"><div><label for="titre">Tâche</label><input type="text" id="titre" name="titre" required></div>'
                                        '<div><label for="echeance">Échéance</label><input type="date" id="echeance" name="echeance"></div>'
                                        '<div><label for="priorite">Priorité</label><select id="priorite" name="priorite"><option value="normale">Normale</option><option value="haute">Haute</option></select></div></div>'
                                        '<label for="notes">Notes</label><input type="text" id="notes" name="notes">'), 'Ajouter la tâche', inline=False, do='ajouter')
    corps = '<div class="page"><div class="card"><h2>Nouvelle tâche</h2>%s</div><div class="card"><h2>Mes tâches (%d à faire)</h2><table class="t"><tr><th></th><th>Tâche</th><th>Échéance</th><th>Notes</th><th></th></tr>%s</table></div></div>' % (
        form, sum(1 for x in L if not x.get('fait')), lignes or '<tr><td colspan="5" class="help">Aucune tâche.</td></tr>')
    return cadre(rq.u, 'taches', volet_simple('Tâches', [('/taches', 'Toutes les tâches'), ('/calendrier', 'Calendrier')]), '<h1>Tâches</h1>', corps, rq.s.pop('flash', []), 'Tâches', rq.s['csrf'])


def a_taches(rq):
    do = rq.f('do')
    if do == 'supprimer':
        donnees.tache_supprimer(rq.u, rq.f('id'))
    elif do == 'basculer':
        t = next((x for x in donnees.taches(rq.u) if x['id'] == rq.f('id')), None)
        if t:
            donnees.tache_enregistrer(rq.u, {'id': t['id'], 'fait': not t.get('fait')})
    elif do == 'ajouter':
        if rq.f('echeance'):
            try:
                datetime.date.fromisoformat(rq.f('echeance'))
            except ValueError:
                raise Invalide('Date invalide.')
        donnees.tache_enregistrer(rq.u, {'titre': rq.f('titre').strip()[:200] or 'Sans titre', 'echeance': rq.f('echeance'),
                                         'priorite': 'haute' if rq.f('priorite') == 'haute' else 'normale', 'notes': rq.f('notes')[:1000], 'fait': False})
    return [(True, 'Tâches mises à jour.')], '/taches'


# ------------------------------------------------------------------ règles et absence
CHAMPS = [('from', 'l\'expéditeur'), ('to', 'les destinataires (À, Cc)'), ('subject', 'l\'objet')]
ACTIONS = [('fileinto', 'déplacer dans le dossier'), ('seen', 'marquer comme lu'), ('flag', 'marquer pour suivi'), ('redirect', 'rediriger une copie vers'), ('delete', 'supprimer')]


def p_regles(rq):
    regles = donnees.lire(rq.u, 'regles', [])
    ab = donnees.lire(rq.u, 'absence', {'actif': False, 'sujet': 'Absent du bureau', 'message': '', 'jours': 3, 'debut': '', 'fin': ''})
    noms = [x['nom'] for x in rq.s.get('dossiers', [])]
    lignes = ''.join('<tr><td>%s</td><td>si %s %s « %s »</td><td>%s %s%s</td><td>%s</td></tr>' % (
        e(r.get('nom', '')), e(dict(CHAMPS).get(r['champ'])), 'est' if r.get('op') == 'is' else 'contient', e(r['valeur']), e(dict(ACTIONS).get(r['action'])),
        e(r.get('cible', '')), ' puis arrêter' if r.get('stop') else '', formulaire('/regles', rq.s, '', 'Supprimer', 'danger mini', 'Supprimer cette règle ?', do='supprimer', i=i)) for i, r in enumerate(regles))
    opts = lambda L: ''.join('<option value="%s">%s</option>' % (k, e(v)) for k, v in L)  # noqa
    f_regle = formulaire('/regles', rq.s, (
        '<div class="row"><div><label for="nom">Nom de la règle</label><input type="text" id="nom" name="nom" placeholder="Factures"></div>'
        '<div><label for="champ">Si</label><select id="champ" name="champ">%s</select></div>'
        '<div><label for="op">Condition</label><select id="op" name="op"><option value="contains">contient</option><option value="is">est exactement</option></select></div>'
        '<div><label for="valeur">Texte</label><input type="text" id="valeur" name="valeur" required placeholder="factures@fournisseur.fr"></div></div>'
        '<div class="row"><div><label for="action">Alors</label><select id="action" name="action">%s</select></div>'
        '<div><label for="cible">Dossier ou adresse</label><input type="text" id="cible" name="cible" list="dossiers-l" placeholder="Factures ou collegue@exemple.fr"></div>'
        '<div><label>&nbsp;</label><label class="help"><input type="checkbox" name="stop" value="1"> Ne pas appliquer les règles suivantes</label></div></div>'
        '<datalist id="dossiers-l">%s</datalist>') % (opts(CHAMPS), opts(ACTIONS), ''.join('<option value="%s">' % e(n) for n in noms)), 'Ajouter la règle', inline=False, do='ajouter')
    f_abs = formulaire('/regles', rq.s, (
        '<label class="help"><input type="checkbox" name="actif" value="1"%s> <b>Envoyer des réponses automatiques</b></label>'
        '<div class="row"><div><label for="debut">Du (facultatif)</label><input type="date" id="debut" name="debut" value="%s"></div>'
        '<div><label for="fin">Au (facultatif)</label><input type="date" id="fin" name="fin" value="%s"></div>'
        '<div><label for="jours">Une réponse par expéditeur tous les … jours</label><input type="number" id="jours" name="jours" min="1" max="30" value="%s"></div></div>'
        '<label for="sujet">Objet</label><input type="text" id="sujet" name="sujet" value="%s">'
        '<label for="message">Message</label><textarea id="message" name="message" rows="6">%s</textarea>') % (
        ' checked' if ab.get('actif') else '', e(ab.get('debut', '')), e(ab.get('fin', '')), e(ab.get('jours', 3)), e(ab.get('sujet', '')), e(ab.get('message', ''))),
        'Enregistrer la réponse automatique', inline=False, do='absence')
    corps = ('<div class="page"><div class="card"><h2>Réponse automatique (absence)</h2>%s</div>'
             '<div class="card"><h2>Règles de courrier</h2><p class="help">Les règles s\'appliquent sur le serveur à l\'arrivée du courrier, même quand le webmail est fermé '
             '(comme les règles d\'Outlook). Elles sont appliquées dans l\'ordre.</p><table class="t"><tr><th>Nom</th><th>Condition</th><th>Action</th><th></th></tr>%s</table></div>'
             '<div class="card"><h2>Nouvelle règle</h2>%s</div></div>') % (f_abs, lignes or '<tr><td colspan="4" class="help">Aucune règle.</td></tr>', f_regle)
    return cadre(rq.u, 'regles', volet_simple('Règles', [('/regles', 'Règles et absence'), ('/reglages', 'Réglages')]), '<h1>Règles et réponse automatique</h1>', corps, rq.s.pop('flash', []), 'Règles', rq.s['csrf'])


def a_regles(rq):
    regles = donnees.lire(rq.u, 'regles', [])
    ab = donnees.lire(rq.u, 'absence', {})
    do = rq.f('do')
    if do == 'supprimer':
        i = int(rq.f('i', '-1') or -1)
        if 0 <= i < len(regles):
            regles.pop(i)
    elif do == 'ajouter':
        r = {'nom': rq.f('nom').strip()[:80] or 'Règle', 'champ': rq.f('champ'), 'op': rq.f('op'), 'valeur': rq.f('valeur').strip()[:200],
             'action': rq.f('action'), 'cible': rq.f('cible').strip()[:200], 'stop': rq.f('stop') == '1', 'actif': True}
        if r['champ'] not in dict(CHAMPS) or r['action'] not in dict(ACTIONS) or not r['valeur']:
            raise Invalide('Règle incomplète.')
        if r['action'] == 'fileinto' and not r['cible']:
            raise Invalide('Indiquez le dossier de destination.')
        if r['action'] == 'redirect':
            try:
                if len(mime.liste_adresses(r['cible'])) != 1:
                    raise ValueError
            except ValueError:
                raise Invalide('Indiquez une adresse de redirection valide.')
        regles.append(r)
    elif do == 'absence':
        ab = {'actif': rq.f('actif') == '1', 'sujet': rq.f('sujet').strip()[:200] or 'Réponse automatique', 'message': rq.f('message')[:4000],
              'jours': max(1, min(int(re.sub(r'\D', '', rq.f('jours')) or 3), 30)), 'debut': rq.f('debut'), 'fin': rq.f('fin')}
        for k in ('debut', 'fin'):
            if ab[k]:
                try:
                    datetime.date.fromisoformat(ab[k])
                except ValueError:
                    raise Invalide('Date invalide.')
        if ab['actif'] and not ab['message'].strip():
            raise Invalide('Écrivez le message de réponse automatique.')
    try:
        sieve.publier(rq.cfg, rq.s['user'], rq.s['mdp'], regles, ab)
    except (OSError, ValueError) as ex:
        raise Invalide('Le serveur n\'a pas accepté les règles (ManageSieve, port %s) : %s' % (rq.cfg.get('sieve', {}).get('port', 4190), ex))
    donnees.ecrire(rq.u, 'regles', regles)
    donnees.ecrire(rq.u, 'absence', ab)
    return [(True, 'Règles et réponse automatique enregistrées sur le serveur.')], '/regles'


# ------------------------------------------------------------------ réglages
def p_reglages(rq):
    p = donnees.prefs(rq.u)
    chk = lambda k, lib: '<label class="help"><input type="checkbox" name="%s" value="1"%s> %s</label><br>' % (k, ' checked' if p[k] else '', e(lib))  # noqa
    form = formulaire('/reglages', rq.s, (
        '<label for="nom">Nom affiché (expéditeur)</label><input type="text" id="nom" name="nom" value="%s" placeholder="Prénom Nom">'
        '<label for="signature">Signature</label><textarea id="signature" name="signature" rows="5">%s</textarea>'
        '<label for="par_page">Messages par page</label><select id="par_page" name="par_page">%s</select><br><br>%s%s%s') % (
        e(p['nom']), e(p['signature']), ''.join('<option%s>%d</option>' % (' selected' if p['par_page'] == n else '', n) for n in (25, 50, 100, 200)),
        chk('repondre_en_haut', 'Répondre au-dessus du message cité (comme Outlook)'), chk('images_distantes', 'Toujours afficher les images distantes (déconseillé : pistage)'),
        chk('accuse_lecture', 'Demander un accusé de lecture par défaut')), 'Enregistrer', inline=False)
    i, s = rq.cfg['imap'], rq.cfg['smtp']
    info = ('<table class="t"><tr><th>Réglage</th><th>Valeur (pour Outlook, Thunderbird, téléphone)</th></tr>'
            '<tr><td>Adresse et identifiant</td><td>%s</td></tr><tr><td>Serveur</td><td>%s</td></tr>'
            '<tr><td>IMAP (réception)</td><td>port %s, %s</td></tr><tr><td>SMTP (envoi)</td><td>port %s, %s, authentification</td></tr></table>'
            '<p class="help">%s</p>') % (
        e(rq.u), e(rq.cfg.get('nom_serveur') or '—'), i['port'], 'SSL/TLS' if i['securite'] == 'ssl' else i['securite'], s['port'], 'STARTTLS' if s['securite'] == 'starttls' else s['securite'],
        'Identifiant accepté : votre identifiant, votre adresse d\'inscription ou cette adresse. Mot de passe : voir « Mon mot de passe » ci-dessous.' if compte.liaison_active()
        else 'Le mot de passe de la boîte se change auprès de l\'administrateur du serveur (portail MCIE Mail Server, Messagerie › Comptes).')
    secu = ''
    if compte.liaison_active() and compte.resoudre(rq.u):
        secu = ('<div class="card"><h2>Mon mot de passe</h2>%s<p class="help">Le mot de passe est celui de votre compte de l\'annuaire (même mot de passe pour les autres '
                'services qui l\'utilisent). Après le changement, vos autres sessions de webmail sont fermées et un e-mail de confirmation est envoyé à votre adresse d\'inscription.</p></div>') % formulaire(
            '/reglages', rq.s, '<input type="text" name="username" value="%s" autocomplete="username" hidden>'
            '<label for="ancien">Mot de passe actuel</label><input type="password" id="ancien" name="ancien" autocomplete="current-password" required>'
            '<label for="nmdp">Nouveau mot de passe</label><input type="password" id="nmdp" name="nouveau" autocomplete="new-password" required minlength="12" maxlength="128">'
            '<label for="nmdp2">Confirmez le nouveau mot de passe</label><input type="password" id="nmdp2" name="nouveau2" autocomplete="new-password" required minlength="12" maxlength="128">%s' % (
                e(rq.u), regles_mdp()), 'Changer mon mot de passe', inline=False, do='mdp')
    sec = donnees.lire(rq.u, 'securite', {})
    if sec.get('precedente'):
        info += '<p class="help">Connexion précédente : %s depuis %s.</p>' % (time.strftime('%d/%m/%Y à %H:%M', time.localtime(sec['precedente'][0])), e(sec['precedente'][1]))
    corps = '<div class="page"><div class="card"><h2>Mes réglages</h2>%s</div><div class="card"><h2>Ma boîte aux lettres</h2>%s</div>%s</div>' % (form, info, secu)
    return cadre(rq.u, 'reglages', volet_simple('Réglages', [('/reglages', 'Mes réglages'), ('/regles', 'Règles et absence')]), '<h1>Réglages</h1>', corps, rq.s.pop('flash', []), 'Réglages', rq.s['csrf'])


def a_reglages(rq):
    if rq.f('do') == 'mdp':
        r = compte.changer(rq.u, rq.f('ancien'), rq.f('nouveau'), rq.f('nouveau2'), rq.h.client_address[0])
        if not r.get('ok'):
            raise Invalide(r.get('msg') or 'Changement impossible.')
        rq.s['mdp'] = rq.f('nouveau')
        with _verrou:
            for k in [k for k, v in SESSIONS.items() if v['user'] == rq.u and v is not rq.s]:
                SESSIONS.pop(k, None)
        return [(True, r.get('msg', 'Mot de passe changé.') + ' Vos autres sessions ont été fermées.')], '/reglages'
    p = donnees.prefs(rq.u)
    p.update({'nom': rq.f('nom').strip()[:120], 'signature': rq.f('signature').replace('\r\n', '\n')[:2000],
              'par_page': int(rq.f('par_page')) if rq.f('par_page') in ('25', '50', '100', '200') else 50,
              'repondre_en_haut': rq.f('repondre_en_haut') == '1', 'images_distantes': rq.f('images_distantes') == '1', 'accuse_lecture': rq.f('accuse_lecture') == '1'})
    donnees.ecrire(rq.u, 'reglages', p)
    return [(True, 'Réglages enregistrés.')], '/reglages'


PAGES = {'/': p_boite, '/boite': p_boite, '/ecrire': p_ecrire, '/dossiers': p_dossiers, '/contacts': p_contacts, '/calendrier': p_calendrier,
         '/taches': p_taches, '/regles': p_regles, '/reglages': p_reglages}
BRUTS = {'/corps': r_corps, '/piece': r_piece, '/source': r_source, '/imprimer': r_imprimer, '/contacts.vcf': r_vcf, '/calendrier.ics': r_ics}
ACTIONS_POST = {'/action': a_action, '/envoyer': a_envoyer, '/dossiers': a_dossiers, '/contacts': a_contacts, '/calendrier': a_calendrier,
                '/taches': a_taches, '/regles': a_regles, '/reglages': a_reglages}


# ------------------------------------------------------------------ serveur HTTP
class Gestionnaire(BaseHTTPRequestHandler):
    server_version = 'MCIE-Webmail'
    sys_version = ''

    def log_message(self, fmt, *args):
        sys.stderr.write('%s %s\n' % (self.client_address[0], fmt % args))

    def envoyer(self, code, corps, ctype='text/html; charset=utf-8', extra=()):
        data = corps.encode('utf-8') if isinstance(corps, str) else corps
        self.send_response(code)
        noms = {k.lower() for k, _ in extra}
        if 'content-security-policy' not in noms:
            self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self' data:; frame-src 'self'; "
                                                        "form-action 'self'; frame-ancestors 'self'; base-uri 'none'")
        self.send_header('X-Frame-Options', 'SAMEORIGIN')
        if 'referrer-policy' not in noms:
            self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        if self.server.tls:
            self.send_header('Strict-Transport-Security', 'max-age=31536000')
        for k, v in extra:
            self.send_header(k, v)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def rediriger(self, url, extra=()):
        self.send_response(303)
        self.send_header('Location', url)
        for k, v in extra:
            self.send_header(k, v)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def cookie(self, sid, age):
        return ('Set-Cookie', 'mciewm=%s; Path=/; HttpOnly; SameSite=Strict; Max-Age=%d%s' % (sid, age, '; Secure' if self.server.tls else ''))

    def session(self, cfg):
        m = re.search(r'(?:^|;\s*)mciewm=([A-Za-z0-9_\-]{20,80})', self.headers.get('Cookie', ''))
        if not m:
            return None
        with _verrou:
            s = SESSIONS.get(m.group(1))
            if s and s['exp'] > time.time() and s['ip'] == self.client_address[0]:
                s['exp'] = time.time() + int(cfg['session_min']) * 60
                s['sid'] = m.group(1)
                return s
            SESSIONS.pop(m.group(1), None)
        return None

    def do_GET(self):
        cfg = config.charger()
        u = urllib.parse.urlparse(self.path)
        if u.path == '/static/app.css':
            return self.envoyer(200, CSS, 'text/css; charset=utf-8', [('Cache-Control', 'max-age=3600')])
        if u.path == '/static/app.js':
            return self.envoyer(200, JS, 'application/javascript; charset=utf-8')
        if u.path == '/static/icone.svg':
            return self.envoyer(200, EMBLEME.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" '), 'image/svg+xml')
        if u.path in ('/premiere-connexion', '/mot-de-passe-oublie', '/mot-de-passe'):
            return self.public_get(u)
        if u.path == '/aide':
            return self.envoyer(200, page_aide(bool(self.session(cfg)), (cfg.get('domaines') or ['exemple.fr'])[0]))
        if u.path.startswith('/aide/'):
            f = guide_fichier(u.path[6:])
            if not f:
                return self.envoyer(404, 'Guide introuvable', 'text/plain; charset=utf-8')
            with open(f, 'rb') as fh:
                data = fh.read()
            return self.envoyer(200, data, 'application/pdf' if f.endswith('.pdf') else 'text/html; charset=utf-8')
        s = self.session(cfg)
        if not s:
            if u.path not in ('/', '/connexion'):
                return self.rediriger('/connexion')
            return self.envoyer(200, page_connexion('', cfg['domaines'], liaison=compte.liaison_active()))
        rq = Rq(self, s, cfg, urllib.parse.parse_qs(u.query))
        try:
            if u.path in BRUTS:
                r = BRUTS[u.path](rq)
                if r[0] == 'html':
                    return self.envoyer(200, r[1], extra=r[2])
                return self.envoyer(200, r[1], r[3], r[2])
            fn = PAGES.get(u.path)
            if u.path == '/connexion':
                return self.rediriger('/')
            if not fn:
                return self.envoyer(404, doc('Introuvable', '<div class="accueil"><div class="card"><h2>Page introuvable</h2><p><a href="/">Retour au courrier</a></p></div></div>'))
            return self.envoyer(200, fn(rq))
        except imap.ErreurIMAP as ex:
            if 'mot de passe' in str(ex):
                with _verrou:
                    SESSIONS.pop(s['sid'], None)
                return self.envoyer(401, page_connexion('Session refusée par le serveur : reconnectez-vous.', cfg['domaines']))
            return self.erreur(ex)
        except (Invalide, ValueError) as ex:
            return self.erreur(ex)
        except Exception as ex:  # noqa
            sys.stderr.write('Erreur %s : %r\n' % (u.path, ex))
            return self.erreur('Erreur interne : %s' % ex)

    def erreur(self, msg):
        return self.envoyer(400, doc('Erreur', '<div class="accueil"><div class="card"><h2>Impossible d\'afficher la page</h2><p class="help">%s</p><p><a class="btn" href="/">Retour au courrier</a></p></div></div>' % e(msg)))

    def do_POST(self):
        cfg = config.charger()
        u = urllib.parse.urlparse(self.path)
        try:
            n = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            n = 0
        if n < 0 or n > (int(cfg['taille_max_mo']) + 5) * 1024 * 1024:
            return self.envoyer(413, 'Trop volumineux')
        brut = self.rfile.read(n)
        sf = self.headers.get('Sec-Fetch-Site')
        orig = self.headers.get('Origin') or ''
        refuse = (sf not in ('same-origin', 'none')) if sf else (orig not in ('', 'null') and urllib.parse.urlparse(orig).netloc != self.headers.get('Host', ''))
        if refuse:
            return self.envoyer(403, 'Origine refusée')
        ctype = self.headers.get('Content-Type') or ''
        fichiers = []
        if ctype.startswith('multipart/form-data'):
            try:
                form, fichiers = lire_multipart(ctype, brut)
            except Exception:  # noqa
                return self.envoyer(400, 'Formulaire illisible')
        else:
            form = urllib.parse.parse_qs(brut.decode('utf-8', 'replace'), keep_blank_values=True)
        if u.path == '/connexion':
            return self.connexion(cfg, form)
        if u.path in ('/premiere-connexion', '/mot-de-passe-oublie', '/mot-de-passe'):
            return self.public_post(u, form)
        s = self.session(cfg)
        if not s:
            return self.rediriger('/connexion')
        if not hmac.compare_digest((form.get('csrf') or [''])[0], s['csrf']):
            return self.envoyer(403, 'Jeton de sécurité invalide : rechargez la page.')
        if u.path == '/deconnexion':
            with _verrou:
                SESSIONS.pop(s['sid'], None)
            return self.rediriger('/connexion', [self.cookie('x', 0)])
        fn = ACTIONS_POST.get(u.path)
        if not fn:
            return self.envoyer(404, 'Action inconnue')
        rq = Rq(self, s, cfg, {}, form, fichiers)
        retour = u.path if u.path != '/action' else '/'
        try:
            res, retour = fn(rq)
        except (Invalide, imap.ErreurIMAP, ValueError) as ex:
            res = [(False, str(ex))]
            if u.path == '/envoyer':
                return self.envoyer(400, doc('Envoi impossible', '<div class="accueil"><div class="card"><h2>Message non envoyé</h2><p class="help">%s</p>'
                                                                 '<p>Revenez en arrière (bouton « Précédent » du navigateur) : votre texte est conservé.</p></div></div>' % e(ex)))
            retour = self.headers.get('Referer', '/') or '/'
            ref = urllib.parse.urlparse(retour)
            retour = (ref.path or '/') + ('?' + ref.query if ref.query else '')
        except Exception as ex:  # noqa
            sys.stderr.write('Erreur action %s : %r\n' % (u.path, ex))
            res = [(False, 'Erreur interne : %s' % ex)]
        s['flash'] = res
        self.rediriger(retour)

    # -- première connexion, mot de passe oublié, choix du mot de passe (sans session)
    SECURISE = [('Referrer-Policy', 'no-referrer'), ('X-Robots-Tag', 'noindex, nofollow')]

    def public_get(self, u):
        if not compte.liaison_active():
            cfg = config.charger()
            return self.envoyer(200, page_connexion('', cfg['domaines'], info=(
                'La première connexion en libre-service n\'est pas encore activée sur ce serveur : utilisez le mot de passe communiqué '
                'par votre administrateur, ou contactez-le.' if u.path == '/premiere-connexion' else
                'La réinitialisation en libre-service n\'est pas encore activée : contactez votre administrateur.')))
        if u.path == '/premiere-connexion':
            return self.envoyer(200, page_demande('premiere'), extra=self.SECURISE)
        if u.path == '/mot-de-passe-oublie':
            return self.envoyer(200, page_demande('oubli'), extra=self.SECURISE)
        j = (urllib.parse.parse_qs(u.query).get('j') or [''])[0][:80]
        return self.envoyer(200, page_mdp(compte.jeton(j) if j else None, j), extra=self.SECURISE)

    def public_post(self, u, form):
        ip = self.client_address[0]
        if not compte.liaison_active():
            return self.rediriger('/connexion')
        now = time.time()
        with _verrou:
            DEMANDES[ip] = [t for t in DEMANDES.get(ip, []) if now - t < 900]
            trop = len(DEMANDES[ip]) >= 10
            DEMANDES[ip].append(now)
        if u.path in ('/premiere-connexion', '/mot-de-passe-oublie'):
            nature = 'premiere' if u.path == '/premiere-connexion' else 'oubli'
            if trop:
                return self.envoyer(429, page_demande(nature, 'Trop de demandes depuis votre connexion : réessayez dans 15 minutes.'), extra=self.SECURISE)
            ident = (form.get('ident') or [''])[0].strip().lower()[:200]
            if ident:
                compte.demander(nature, ident, ip)
            return self.envoyer(200, page_demande(nature, envoye=True), extra=self.SECURISE)
        j = (form.get('j') or [''])[0][:80]
        if trop:
            return self.envoyer(429, page_mdp(compte.jeton(j), j, 'Trop d\'essais : réessayez dans 15 minutes.'), extra=self.SECURISE)
        r = compte.definir(j, (form.get('mdp') or [''])[0], (form.get('mdp2') or [''])[0], ip)
        if r.get('ok'):
            boite = r.get('boite', '')
            with _verrou:   # toutes les sessions ouvertes de ce compte sont fermées
                for k in [k for k, v in SESSIONS.items() if v['user'] == boite]:
                    SESSIONS.pop(k, None)
            return self.envoyer(200, page_mdp(boite, '', r.get('msg', ''), fait=True), extra=self.SECURISE)
        return self.envoyer(400, page_mdp(compte.jeton(j), j, r.get('msg', 'Erreur.')), extra=self.SECURISE)

    def connexion(self, cfg, form):
        ip = self.client_address[0]
        now = time.time()
        ECHECS[ip] = [t for t in ECHECS.get(ip, []) if now - t < 300]
        adresse = (form.get('adresse') or [''])[0].strip().lower()
        if len(ECHECS[ip]) >= 5:
            return self.envoyer(429, page_connexion('Trop de tentatives : réessayez dans 5 minutes.', cfg['domaines'], adresse, liaison=compte.liaison_active()))
        mdp = (form.get('mdp') or [''])[0]
        liaison = compte.liaison_active()
        if not liaison and not re.match(r'^[^@\s]+@[^@\s]+$', adresse) and cfg['domaines']:
            adresse = '%s@%s' % (adresse, cfg['domaines'][0]) if adresse and '@' not in adresse else adresse
        try:
            c = imap.connecter(cfg, adresse, mdp)
            imap.fermer(c)
        except imap.ErreurIMAP as ex:
            if 'injoignable' not in str(ex):
                ECHECS[ip].append(now)
                time.sleep(1)
            msg = str(ex)
            if liaison and 'injoignable' not in msg:
                msg += ' Première connexion ? Activez d\'abord votre compte avec le lien « Première connexion ».'
            return self.envoyer(401, page_connexion(msg, cfg['domaines'], adresse, liaison=liaison))
        if liaison:
            r = compte.resoudre(adresse)   # identifiant ou adresse d'inscription -> adresse de la boîte (mail2)
            if r and r.get('boite'):
                adresse = r['boite']
        sid = secrets.token_urlsafe(32)
        with _verrou:
            SESSIONS[sid] = {'user': adresse, 'mdp': mdp, 'csrf': secrets.token_urlsafe(24), 'ip': ip,
                             'exp': now + int(cfg['session_min']) * 60, 'flash': []}
        sec = donnees.lire(adresse, 'securite', {})
        avant = sec.get('derniere')
        donnees.ecrire(adresse, 'securite', {'derniere': [int(now), ip], 'precedente': avant})
        if avant:
            with _verrou:
                SESSIONS[sid]['flash'] = [(True, 'Dernière connexion : %s depuis %s.' % (time.strftime('%d/%m/%Y à %H:%M', time.localtime(avant[0])), avant[1]))]
        p = donnees.prefs(adresse)
        if not p['nom']:
            # Première connexion : nom affiché proposé à partir de l'adresse (prenom.nom@ → Prenom Nom)
            p['nom'] = ' '.join(x.capitalize() for x in re.split(r'[._-]+', adresse.split('@')[0]) if x)
            donnees.ecrire(adresse, 'reglages', p)
        return self.rediriger('/', [self.cookie(sid, int(cfg['session_min']) * 60)])


def nettoyage():
    while True:
        time.sleep(60)
        with _verrou:
            for k in [k for k, v in SESSIONS.items() if v['exp'] < time.time()]:
                SESSIONS.pop(k, None)


def demarrer(cfg, tls=True):
    class Serveur(ThreadingHTTPServer):
        daemon_threads = True
    srv = Serveur((cfg['ecoute'], int(cfg['port'])), Gestionnaire)
    srv.tls = False
    if tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(cfg['cert'], cfg['cle'])
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
        srv.tls = True
    threading.Thread(target=nettoyage, daemon=True).start()
    print('MCIE Webmail %s : %s://%s:%s' % (VERSION, 'https' if tls else 'http', cfg['ecoute'], cfg['port']), flush=True)
    srv.serve_forever()
