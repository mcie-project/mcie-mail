# -*- coding: utf-8 -*-
"""MCIE Mail Server : serveur web (HTTPS, sessions, CSRF, 2FA, limitation de tentatives, alertes)."""
import hmac, ipaddress, json, re, secrets, smtplib, ssl, sys, threading, time, urllib.parse
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import apply, checks, core, gen, liaison, pages_a, pages_b, pages_liaison
from .core import ACME_DIR, DRY, JOBS, P, VERSION, Invalide, audit, check_admin, hash_admin, load_cfg, port, save_cfg, totp_ok
from .ui import CSS, JS, e, page, page_login, page_premiere

PAGES = dict(pages_a.PAGES)
PAGES.update(pages_b.PAGES)
ACTIONS = dict(pages_a.ACTIONS)
ACTIONS.update(pages_b.ACTIONS)
PAGES.update(pages_liaison.PAGES)
ACTIONS.update(pages_liaison.ACTIONS)

SESSIONS = {}
ECHECS = {}
_lock = threading.Lock()


class Req:
    pass


# Actions qui ne changent pas la configuration des services (pas de bouton « Appliquer » ensuite)
SANS_CHANGEMENT = {'/appliquer', '/diagnostic', '/tests', '/journaux', '/file', '/securite', '/sauvegardes', '/installation', '/dns'}


def apres_action(chemin, do, res, s):
    """Après une action réussie : met les comptes en service tout de suite, ou note qu'il reste à appliquer."""
    if not res or not all(ok for ok, _ in res):
        return res
    if chemin in ('/comptes', '/alias') or (chemin == '/domaines' and do in ('contact', 'contact_mdp')):
        res = [(ok, t.replace(' Cliquez sur « Appliquer maintenant » en haut de la page.', '')) for ok, t in res]
        return res + apply.appliquer_comptes(load_cfg(), s.get('user', ''))
    if chemin == '/serveur' and do == 'certbot':
        return res
    if chemin == '/liaison' and do != 'mode':
        return res   # écritures dans l'annuaire : rien à régénérer
    if chemin not in SANS_CHANGEMENT:
        c = load_cfg()
        c['etat']['modifie_le'] = int(time.time())
        from .core import save_cfg
        save_cfg(c)
    return res


def lire_multipart(ctype, brut):
    """Décode un formulaire multipart/form-data : (champs texte, fichiers {nom: (nom_de_fichier, octets)})."""
    msg = BytesParser(policy=policy.HTTP).parsebytes(b'Content-Type: ' + ctype.encode('latin-1', 'replace') + b'\r\nMIME-Version: 1.0\r\n\r\n' + brut)
    champs, fichiers = {}, {}
    if not msg.is_multipart():
        return champs, fichiers
    for part in msg.iter_parts():
        nom = part.get_param('name', header='content-disposition')
        if not nom:
            continue
        data = part.get_payload(decode=True) or b''
        fn = part.get_filename()
        if fn is not None:
            if data:
                fichiers[nom] = (fn, data)
        else:
            champs[nom] = data.decode('utf-8', 'replace')
    return champs, fichiers


def ip_autorisee(ip, cfg):
    liste = cfg['web']['ip_autorisees']
    if not liste:
        return True
    try:
        a = ipaddress.ip_address(ip.split('%')[0])
        return any(a in ipaddress.ip_network(x, strict=False) for x in liste)
    except ValueError:
        return False


class Handler(BaseHTTPRequestHandler):
    server_version = 'MCEmailAdmin'
    sys_version = ''

    def log_message(self, fmt, *args):
        sys.stderr.write('%s %s\n' % (self.client_address[0], fmt % args))

    # -- réponses
    def entetes(self, code, ctype='text/html; charset=utf-8', extra=()):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
        self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        if self.server.tls:
            self.send_header('Strict-Transport-Security', 'max-age=31536000')
        for k, v in extra:
            self.send_header(k, v)

    def envoyer(self, code, corps, ctype='text/html; charset=utf-8', extra=()):
        data = corps.encode('utf-8') if isinstance(corps, str) else corps
        self.entetes(code, ctype, extra)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def rediriger(self, url, extra=()):
        self.entetes(303, extra=[('Location', url)] + list(extra))
        self.send_header('Content-Length', '0')
        self.end_headers()

    # -- sessions
    def session(self, cfg):
        m = re.search(r'(?:^|;\s*)mce_sid=([A-Za-z0-9_\-]{20,80})', self.headers.get('Cookie', ''))
        if not m:
            return None
        with _lock:
            s = SESSIONS.get(m.group(1))
            if s and s['exp'] > time.time() and s['ip'] == self.client_address[0]:
                s['exp'] = time.time() + cfg['web']['session_min'] * 60
                s['sid'] = m.group(1)
                return s
            SESSIONS.pop(m.group(1), None)
        return None

    def cookie(self, sid, age):
        return ('Set-Cookie', 'mce_sid=%s; Path=/; HttpOnly; SameSite=Strict; Max-Age=%d%s' % (sid, age, '; Secure' if self.server.tls else ''))

    def meme_origine(self):
        sf = self.headers.get('Sec-Fetch-Site')
        if sf:
            return sf in ('same-origin', 'none')
        o = self.headers.get('Origin') or self.headers.get('Referer') or ''
        return not o or urllib.parse.urlparse(o).netloc == self.headers.get('Host', '')

    # -- GET
    def do_GET(self):
        cfg = load_cfg()
        ip = self.client_address[0]
        if not ip_autorisee(ip, cfg):
            return self.envoyer(403, 'Accès refusé depuis cette adresse.')
        u = urllib.parse.urlparse(self.path)
        if u.path == '/static/app.css':
            return self.envoyer(200, CSS, 'text/css; charset=utf-8')
        if u.path == '/static/app.js':
            return self.envoyer(200, JS, 'application/javascript; charset=utf-8')
        s = self.session(cfg)
        if not s:
            return self.envoyer(200, page_login(defaut=any(a.get('defaut') for a in cfg['admins'])))
        if s.get('premiere'):
            # Première connexion : on propose d'abord de choisir un nouveau mot de passe.
            if u.path != '/premiere-connexion':
                return self.rediriger('/premiere-connexion')
            return self.envoyer(200, page_premiere(s))
        if u.path == '/premiere-connexion':
            return self.rediriger('/')
        rq = Req()
        rq.cfg, rq.sess, rq.query = cfg, s, urllib.parse.parse_qs(u.query)
        rq.hote = (self.headers.get('Host') or '').rsplit(':', 1)[0].strip('[]')
        if u.path == '/api/job':
            nom = (rq.query.get('nom') or [''])[0]
            return self.envoyer(200, json.dumps(JOBS.get(nom, {'etat': 'aucune tâche', 'log': ''})), 'application/json')
        if u.path == '/telecharger/sauvegarde':
            audit(s['user'], 'sauvegarde téléchargée')
            return self.envoyer(200, apply.sauvegarde_tar(), 'application/gzip', [('Content-Disposition', 'attachment; filename="mc-email-sauvegarde-%s.tar.gz"' % time.strftime('%Y%m%d-%H%M'))])
        if u.path.startswith('/documentation/'):
            nom = u.path.rsplit('/', 1)[1]
            f = pages_liaison.guide(nom)
            if not f:
                return self.envoyer(404, 'Guide introuvable')
            with open(f, 'rb') as fh:
                data = fh.read()
            typ = 'application/pdf' if nom.endswith('.pdf') else 'text/html; charset=utf-8'
            return self.envoyer(200, data, typ, [('Content-Disposition', 'inline; filename="%s"' % nom)])
        if u.path == '/telecharger/schema-mcie':
            audit(s['user'], 'paquet schéma MCIE téléchargé')
            return self.envoyer(200, pages_liaison.paquet_schema(), 'application/zip', [('Content-Disposition', 'attachment; filename="mcie-schema-synology.zip"')])
        fn = PAGES.get(u.path)
        if not fn:
            return self.envoyer(404, page('Introuvable', '<div class="card"><p>Page introuvable.</p></div>', '', s))
        try:
            titre, corps = fn(rq)
        except Exception as ex:  # noqa
            sys.stderr.write('Erreur page %s : %r\n' % (u.path, ex))
            titre, corps = 'Erreur', '<div class="card"><p class="ko">Une erreur est survenue : %s</p><p class="help">Diagnostic : <code>sudo mcie-reparer</code> puis <code>sudo mcie-rapport</code>.</p></div>' % e(core.expliquer(ex))
        flash = s.pop('flash', [])
        et = cfg['etat']
        en_attente = u.path != '/appliquer' and et.get('applique_le') and et.get('modifie_le', 0) > et['applique_le']
        self.envoyer(200, page(titre, corps, u.path, s, flash, en_attente=en_attente))

    # -- POST
    def lire_corps(self):
        try:
            n = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            n = 0
        return n, (self.rfile.read(n) if 0 <= n <= 30_000_000 else None)

    def do_POST(self):
        cfg = load_cfg()
        ip = self.client_address[0]
        if not ip_autorisee(ip, cfg):
            return self.envoyer(403, 'Accès refusé depuis cette adresse.')
        u = urllib.parse.urlparse(self.path)
        n, brut = self.lire_corps()
        if brut is None:
            return self.envoyer(413, 'Trop volumineux')
        if not self.meme_origine():
            return self.envoyer(403, 'Origine refusée')
        ctype = self.headers.get('Content-Type') or ''
        fichiers = {}
        listes = {}
        if ctype.startswith('multipart/form-data'):
            try:
                form, fichiers = lire_multipart(ctype, brut)
            except Exception:  # noqa
                return self.envoyer(400, 'Formulaire illisible')
        else:
            listes = urllib.parse.parse_qs(brut.decode('utf-8', 'replace'), keep_blank_values=True)
            form = {k: v[0] for k, v in listes.items()}
        if u.path == '/login':
            return self.connexion(cfg, ip, form)
        s = self.session(cfg)
        if not s:
            return self.envoyer(401, page_login('Session expirée.', defaut=any(a.get('defaut') for a in cfg['admins'])))
        jeton = form.get('csrf') or (urllib.parse.parse_qs(u.query).get('csrf') or [''])[0]
        if not hmac.compare_digest(jeton, s['csrf']):
            return self.envoyer(403, 'Jeton de sécurité invalide : rechargez la page.')
        if u.path == '/logout':
            with _lock:
                SESSIONS.pop(s['sid'], None)
            return self.rediriger('/', [self.cookie('x', 0)])
        if u.path == '/premiere-connexion':
            return self.premiere_connexion(cfg, s, form)
        if s.get('premiere'):
            return self.rediriger('/premiere-connexion')
        if u.path == '/sauvegardes/restaurer':
            return self.restaurer(s, fichiers.get('archive'))
        fn = ACTIONS.get(u.path)
        if not fn:
            return self.envoyer(404, 'Action introuvable')
        rq = Req()
        rq.cfg, rq.sess = cfg, s
        rq.f = lambda k, d='': form.get(k, d)
        rq.form = form
        rq.liste = lambda k: listes.get(k, [])
        rq.fichier = lambda k: fichiers.get(k)
        try:
            res = fn(rq)
            audit(s['user'], u.path + ' ' + form.get('do', ''), ip)
            res = apres_action(u.path, form.get('do', ''), res, s)
        except Invalide as ex:
            res = [(False, str(ex))]
        except Exception as ex:  # noqa
            sys.stderr.write('Erreur action %s : %r\n' % (u.path, ex))
            res = [(False, 'Erreur interne : %s' % core.expliquer(ex))]
        s['flash'] = res
        self.rediriger(u.path)

    def connexion(self, cfg, ip, form):
        now = time.time()
        ECHECS[ip] = [t for t in ECHECS.get(ip, []) if now - t < 300]
        if len(ECHECS[ip]) >= 5:
            return self.envoyer(429, page_login('Trop de tentatives : réessayez dans 5 minutes.', defaut=any(a.get('defaut') for a in cfg['admins'])))
        user = form.get('user', '').strip().lower()
        adm = next((a for a in cfg['admins'] if hmac.compare_digest(a['user'], user)), None)
        ok = bool(adm and check_admin(form.get('mdp', ''), adm['hash']))
        if ok and adm.get('totp_on') and not totp_ok(adm.get('totp', ''), form.get('code', '')):
            ok = False
        if ok:
            sid = secrets.token_urlsafe(32)
            with _lock:
                SESSIONS[sid] = {'csrf': secrets.token_urlsafe(24), 'exp': now + cfg['web']['session_min'] * 60, 'flash': [], 'user': adm['user'], 'ip': ip}
                if adm.get('premiere') or adm.get('defaut'):
                    SESSIONS[sid]['premiere'] = True
                    SESSIONS[sid]['defaut'] = bool(adm.get('defaut'))
            audit(adm['user'], 'connexion', ip)
            return self.rediriger('/premiere-connexion' if (adm.get('premiere') or adm.get('defaut')) else '/', [self.cookie(sid, cfg['web']['session_min'] * 60)])
        ECHECS[ip].append(now)
        audit(user or '?', 'échec de connexion', ip)
        time.sleep(1)
        return self.envoyer(401, page_login('Identifiant, mot de passe ou code incorrect.', defaut=any(a.get('defaut') for a in cfg['admins'])))

    def premiere_connexion(self, cfg, s, form):
        """Première connexion : changer le mot de passe (saisi deux fois) ou garder celui donné à l'installation."""
        adm = next((a for a in cfg['admins'] if a['user'] == s['user']), None)
        if not adm:
            return self.rediriger('/')
        if form.get('do') == 'garder':
            if adm.get('defaut'):
                return self.envoyer(400, page_premiere(s, 'Le mot de passe par défaut « admin » doit être changé.'))
            adm['premiere'] = False
            save_cfg(cfg)
            s.pop('premiere', None)
            audit(s['user'], 'première connexion : mot de passe initial conservé')
            s['flash'] = [(True, 'Mot de passe conservé. Vous pourrez le changer plus tard dans « Comptes admin et 2FA ».')]
            return self.rediriger('/')
        p1, p2 = form.get('nouveau', ''), form.get('confirm', '')
        err = ''
        if len(p1) < 12:
            err = 'Le nouveau mot de passe doit contenir au moins 12 caractères.'
        elif p1 != p2:
            err = 'Les deux mots de passe saisis sont différents.'
        elif p1.lower() in ('admin', 'administrateur', 'motdepasse', 'password') or p1.lower().startswith('admin' * 2):
            err = 'Ce mot de passe est trop facile à deviner : choisissez-en un autre.'
        elif check_admin(p1, adm['hash']):
            err = 'Ce mot de passe est celui que vous utilisez déjà : choisissez-en un autre, ou cliquez sur « Garder le mot de passe actuel ».'
        if err:
            return self.envoyer(400, page_premiere(s, err))
        adm['hash'], adm['premiere'], adm['defaut'] = hash_admin(p1), False, False
        save_cfg(cfg)
        s.pop('premiere', None)
        s.pop('defaut', None)
        audit(s['user'], 'première connexion : mot de passe changé')
        s['flash'] = [(True, 'Nouveau mot de passe enregistré. Utilisez-le à votre prochaine connexion.')]
        return self.rediriger('/')

    def restaurer(self, s, fichier):
        try:
            if not fichier:
                raise Invalide('Aucun fichier reçu : cliquez sur « Parcourir… » pour choisir l\'archive.')
            n = apply.sauvegarde_restaurer(fichier[1])
            audit(s['user'], 'restauration', '%d fichier(s)' % n)
            s['flash'] = [(n > 0, '%d élément(s) restauré(s). Ouvrez « Appliquer » pour régénérer et redémarrer.' % n if n else 'Archive non reconnue.')]
        except Exception as ex:  # noqa
            s['flash'] = [(False, 'Restauration impossible : %s' % ex)]
        self.rediriger('/sauvegardes')


class Public(BaseHTTPRequestHandler):
    """Ports publics : HTTP (défis Let's Encrypt, sinon renvoi vers HTTPS) et HTTPS (autoconfiguration des clients, MTA-STS).
    Aucune page d'administration n'y est servie."""
    server_version = 'MCEmailAdmin'
    sys_version = ''

    def log_message(self, fmt, *args):
        pass

    def repondre(self, code, corps, ctype='text/plain; charset=utf-8', extra=()):
        data = corps.encode('utf-8') if isinstance(corps, str) else corps
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(data)

    def hote(self):
        h = (self.headers.get('Host') or '').strip().lower()
        h = h.rsplit(':', 1)[0] if not h.endswith(']') else h
        return h if re.match(r'^[a-z0-9.\-]{1,253}$', h) else ''

    def do_GET(self):
        cfg = load_cfg()
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith('/.well-known/acme-challenge/'):
            jeton = u.path.rsplit('/', 1)[1]
            if re.match(r'^[A-Za-z0-9_\-]{10,200}$', jeton):
                data = lire_acme(jeton)
                if data is not None:
                    return self.repondre(200, data, 'application/octet-stream')
            return self.repondre(404, 'Introuvable')
        if not self.server.tls:
            h = self.hote() or 'localhost'
            return self.repondre(301, '', extra=[('Location', 'https://%s:%d%s' % (h, port(cfg, 'https'), u.path if u.path.startswith('/') else '/'))])
        doms = [d['nom'] for d in cfg['domaines'] if d['actif']]
        if u.path in ('/mail/config-v1.1.xml', '/.well-known/autoconfig/mail/config-v1.1.xml'):
            adr = (urllib.parse.parse_qs(u.query).get('emailaddress') or [''])[0].lower()
            h = self.hote()
            d = next((x for x in doms if adr.endswith('@' + x) or h in ('autoconfig.' + x, x)), doms[0] if doms else '')
            if not d:
                return self.repondre(404, 'Aucun domaine')
            return self.repondre(200, gen.autoconfig_xml(cfg, d), 'application/xml; charset=utf-8')
        if u.path == '/.well-known/mta-sts.txt':
            return self.repondre(200, gen.mta_sts(cfg))
        if u.path == '/':
            return self.repondre(200, 'Serveur de messagerie %s\n' % (cfg['serveur']['hostname'] or ''))
        return self.repondre(404, 'Introuvable')

    do_HEAD = do_GET


def lire_acme(jeton):
    try:
        with open('%s/.well-known/acme-challenge/%s' % (ACME_DIR, jeton), 'rb') as f:
            return f.read(4096)
    except OSError:
        return None


# ------------------------------------------------------------------ API interne (webmail MCIE, 127.0.0.1 seulement)
CLE_INTERNE = P('/etc/mc-email-admin/interne.cle')


def cle_interne():
    """Secret partagé avec MCIE Webmail (même machine, root seul) ; créé au premier démarrage."""
    import os
    try:
        with open(CLE_INTERNE, encoding='ascii') as f:
            c = f.read().strip()
        if len(c) >= 40:
            return c
    except OSError:
        pass
    c = secrets.token_urlsafe(48)
    fd = os.open(CLE_INTERNE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        f.write(c + '\n')
    return c


class Interne(BaseHTTPRequestHandler):
    """Comptes liés (Synology) pour le webmail : résolution d'identifiant, première connexion, mot de passe oublié,
    définition et changement de mot de passe. Écoute sur 127.0.0.1, clé obligatoire, JSON uniquement."""
    server_version = 'MCIE-interne'
    sys_version = ''

    def log_message(self, fmt, *args):
        pass

    def repondre(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.client_address[0] not in ('127.0.0.1', '::1'):
            return self.repondre(403, {'ok': False})
        if not hmac.compare_digest(self.headers.get('X-MCIE-Cle', ''), self.server.cle):
            return self.repondre(403, {'ok': False, 'msg': 'clé refusée'})
        try:
            n = int(self.headers.get('Content-Length') or 0)
            d = json.loads(self.rfile.read(n).decode('utf-8')) if 0 < n < 20000 else {}
        except (ValueError, UnicodeDecodeError):
            return self.repondre(400, {'ok': False})
        cfg = load_cfg()
        ip = str(d.get('ip', ''))[:64]
        chemin = self.path.split('?')[0]
        try:
            if chemin == '/etat':
                return self.repondre(200, {'ok': True, 'liaison': liaison.actif(cfg)})
            if not liaison.actif(cfg):
                return self.repondre(200, {'ok': False, 'liaison': False, 'msg': 'Liaison des boîtes non activée.'})
            if chemin == '/resoudre':
                c = liaison.trouver(cfg, str(d.get('identifiant', '')))
                return self.repondre(200, {'ok': bool(c), 'boite': c['boite'] if c else '', 'etat': c['etat'] if c else '', 'nom': c['nom'] if c else ''})
            if chemin == '/demander':
                t0 = time.time()
                liaison.demander(cfg, str(d.get('type', '')), str(d.get('identifiant', '')), ip)
                time.sleep(max(0, 1.5 - (time.time() - t0)))   # durée constante : pas d'indice sur l'existence du compte
                return self.repondre(200, {'ok': True})
            if chemin == '/jeton':
                i = liaison.lire_jeton(cfg, str(d.get('jeton', '')))
                return self.repondre(200, {'ok': bool(i), 'info': {k: i[k] for k in ('type', 'exp', 'login', 'boite', 'mail_masque')} if i else None})
            if chemin == '/definir':
                ok, msg, i = liaison.definir(cfg, str(d.get('jeton', '')), str(d.get('mdp', '')), str(d.get('mdp2', '')), ip)
                return self.repondre(200, {'ok': ok, 'msg': msg, 'boite': i['boite'] if (ok and i) else ''})
            if chemin == '/changer':
                ok, msg = liaison.changer(cfg, str(d.get('identifiant', '')), str(d.get('ancien', '')), str(d.get('nouveau', '')), str(d.get('nouveau2', '')), ip)
                return self.repondre(200, {'ok': ok, 'msg': msg})
            if chemin == '/politique':
                return self.repondre(200, {'ok': True, 'erreurs': liaison.politique(str(d.get('mdp', '')), [str(x) for x in d.get('contexte', [])][:6])})
        except Invalide as ex:
            return self.repondre(200, {'ok': False, 'msg': str(ex)})
        except Exception as ex:  # noqa
            sys.stderr.write('API interne %s : %r\n' % (chemin, ex))
            return self.repondre(500, {'ok': False, 'msg': 'erreur interne'})
        return self.repondre(404, {'ok': False})


def _interne(cfg):
    try:
        srv = ThreadingHTTPServer(('127.0.0.1', port(cfg, 'interne')), Interne)
    except OSError as ex:
        sys.stderr.write('API interne : port %d indisponible : %s\n' % (port(cfg, 'interne'), ex))
        return
    srv.daemon_threads = True
    srv.cle = cle_interne()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print('API interne (webmail) : 127.0.0.1:%d' % port(cfg, 'interne'), flush=True)


class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    tls = False


# ------------------------------------------------------------------ alertes
def envoyer_alerte(cfg, sujet, corps):
    dest = cfg['serveur']['alerte_email']
    if not dest or DRY:
        return False
    msg = EmailMessage()
    msg['From'], msg['To'], msg['Subject'] = 'mc-email-admin@' + (cfg['serveur']['hostname'] or 'localhost'), dest, '[MCIE Mail] ' + sujet
    msg.set_content(corps)
    try:
        with smtplib.SMTP('127.0.0.1', port(cfg, 'smtp'), timeout=15) as s:
            s.send_message(msg)
        return True
    except Exception as ex:  # noqa
        sys.stderr.write('Alerte non envoyée : %r\n' % ex)
        return False


def surveillance():
    """Toutes les 5 minutes : services et certificat ; alerte par e-mail (une fois, puis toutes les 6 h)."""
    dernier = {}
    while True:
        time.sleep(300)
        try:
            cfg = load_cfg()
            if not cfg['etat'].get('applique_le'):
                continue
            pb = [lib for _, lib, et in checks.services(cfg) if et != 'active']
            ci = checks.cert_info(cfg)
            if ci and ci['jours'] is not None and ci['jours'] < 14:
                pb.append('Certificat TLS : %s jour(s) restant(s)' % ci['jours'])
            cle = '|'.join(pb)
            if pb and (cle != dernier.get('cle') or time.time() - dernier.get('t', 0) > 6 * 3600):
                if envoyer_alerte(cfg, 'Problème sur ' + cfg['serveur']['hostname'], 'Constats :\n- ' + '\n- '.join(pb)):
                    dernier = {'cle': cle, 't': time.time()}
            elif not pb:
                dernier = {}
        except Exception as ex:  # noqa
            sys.stderr.write('Surveillance : %r\n' % ex)


def _public(bind, p, tls_ctx=None):
    try:
        srv = ThreadingHTTPServer((bind, p), Public)
    except OSError as ex:
        sys.stderr.write('Port public %d indisponible : %s\n' % (p, ex))
        return
    srv.daemon_threads = True
    srv.tls = bool(tls_ctx)
    if tls_ctx:
        srv.socket = tls_ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print('Port public %s : %d' % ('HTTPS' if tls_ctx else 'HTTP', p), flush=True)


def _ctx(cert, key):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(cert, key)
    return ctx


def demarrer(bind, port_admin, cert, key, tls=True, publics=True):
    srv = Serveur((bind, port_admin), Handler)
    if tls:
        srv.socket = _ctx(cert, key).wrap_socket(srv.socket, server_side=True)
        srv.tls = True
    if publics:
        cfg = load_cfg()
        _public(bind, port(cfg, 'http'))
        ctx = None
        mc, mk = gen.chemins_tls(cfg)
        for c, k in ((P(mc), P(mk)), (cert, key)):
            try:
                ctx = _ctx(c, k)
                break
            except (OSError, ssl.SSLError):
                continue
        if ctx and port(cfg, 'https') != port_admin:
            _public(bind, port(cfg, 'https'), ctx)
    _interne(load_cfg())
    threading.Thread(target=surveillance, daemon=True).start()
    print('MCIE Mail Server %s : %s://%s:%d' % (VERSION, 'https' if srv.tls else 'http', bind, port_admin), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
