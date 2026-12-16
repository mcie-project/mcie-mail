# -*- coding: utf-8 -*-
"""MCIE Mail Server : noyau (configuration, validation, commandes, tâches, sécurité)."""
import base64, hashlib, hmac, json, os, re, secrets, shlex, shutil, struct, subprocess, threading, time

VERSION = '2.5.2'
ROOT = os.environ.get('MCEMAIL_ROOT', '')
DRY = os.environ.get('MCEMAIL_DRY') == '1'


def P(p):
    return ROOT + p


CONF_DIR = P('/etc/mc-email-admin')
CONF = CONF_DIR + '/config.json'
DATA_DIR = P('/var/lib/mc-email-admin')
ACME_DIR = DATA_DIR + '/acme'
SNAP_DIR = DATA_DIR + '/snapshots'
AUDIT = DATA_DIR + '/audit.log'
VMAIL_DIR = '/var/mail/vhosts'
TLS_DIR = '/etc/ssl/mc-email'
CONTACTS = CONF_DIR + '/contacts.txt'

# ------------------------------------------------------------------ configuration
DEFAULT = {
    'version': 2,
    'admins': [],
    'web': {'ip_autorisees': [], 'session_min': 60},
    'serveur': {
        'hostname': '', 'taille_max_mo': 50, 'tls': 'snakeoil', 'cert': '', 'cle': '', 'le_email': '',
        'reseaux': [], 'alerte_email': '', 'quota_defaut_mo': 2048, 'spf_extra': '',
        'relais': {'actif': False, 'hote': '', 'port': 587, 'utilisateur': '', 'mdp': ''},
        'anti_usurpation': False,
    },
    'domaines': [],
    'options': {
        'rspamd': True, 'clamav': False, 'greylist': False, 'rbl': True, 'fail2ban': True, 'pare_feu': False,
        'sieve': True, 'quota': True, 'seuil_ajout': 6.0, 'seuil_rejet': 15.0,
    },
    'annuaire': {'type': 'local', 'uri': '', 'starttls': False, 'ignorer_cert': False, 'base': '', 'bind_dn': '', 'bind_pw': '',
                 'filtre_base': '(objectClass=posixAccount)', 'attr_mail': 'mail', 'attr_login': '', 'restriction': '', 'filtre_alias': '',
                 'ca': '', 'ecriture_dn': '', 'ecriture_pw': '', 'exclus': [], 'dernier_domaine': '', 'liaison': ''},
    'locaux': [],
    'alias': [],
    'listes': {'autorises': [], 'bloques': []},
    'pare_feu': {'ssh_port': 22, 'admin_reseaux': []},
    # Ports par défaut de MCIE Mail Server (modifiables dans « Réglages et TLS »)
    'ports': {'admin': 10999, 'http': 10080, 'https': 10443, 'imaps': 10993, 'smtp': 10025, 'smtps': 10465, 'submission': 10587, 'sieve': 4190, 'webmail': 10445, 'interne': 10998},
    'etat': {'applique_le': 0, 'modifie_le': 0, 'dkim': {}, 'services_postfix': []},
}
PRESETS = {
    'ldap': {'uri': 'ldap://192.168.0.10:389', 'filtre_base': '(objectClass=posixAccount)', 'attr_mail': 'mail', 'attr_login': 'uid', 'filtre_alias': ''},
    'ad': {'uri': 'ldaps://dc01.exemple.local:636',
           'filtre_base': '(&(objectClass=user)(objectCategory=person)(!(userAccountControl:1.2.840.113556.1.4.803:=2)))',
           'attr_mail': 'mail', 'attr_login': 'sAMAccountName', 'filtre_alias': '(&(objectClass=user)(proxyAddresses=smtp:%s))'},
}
_cfg_lock = threading.RLock()


def _merge(base, over):
    out = json.loads(json.dumps(base))
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def _migrer_v1(old):
    """Importe la configuration de MCIE Mail Admin 1.x."""
    new = {}
    if old.get('admin', {}).get('hash'):
        new['admins'] = [{'user': old['admin'].get('user', 'admin'), 'hash': old['admin']['hash'], 'totp': '', 'totp_on': False}]
    s = old.get('serveur', {})
    new['serveur'] = {k: s[k] for k in ('hostname', 'taille_max_mo', 'tls', 'cert', 'cle', 'le_email') if k in s}
    new['domaines'] = [{'nom': d, 'actif': True, 'selecteur': 'mail', 'catchall': ''} for d in s.get('domaines', [])]
    for k in ('annuaire', 'alias'):
        if k in old:
            new[k] = old[k]
    new['locaux'] = [{'email': u['email'], 'hash': u['hash'], 'nom': '', 'quota_mo': None, 'actif': True, 'transfert': '', 'garder': True,
                      'absence': {'actif': False, 'sujet': '', 'texte': '', 'jours': 7}} for u in old.get('locaux', [])]
    return new


def load_cfg():
    with _cfg_lock:
        try:
            with open(CONF, encoding='utf-8') as f:
                return _merge(DEFAULT, json.load(f))
        except (OSError, ValueError):
            pass
        ancien = P('/etc/mcie-mailadmin/config.json')
        try:
            with open(ancien, encoding='utf-8') as f:
                return _merge(DEFAULT, _migrer_v1(json.load(f)))
        except (OSError, ValueError):
            return _merge(DEFAULT, {})


def save_cfg(cfg):
    with _cfg_lock:
        os.makedirs(CONF_DIR, mode=0o700, exist_ok=True)
        tmp = CONF + '.tmp'
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp, CONF)


def domaines_noms(cfg, actifs=True):
    return [d['nom'] for d in cfg['domaines'] if d['actif'] or not actifs]


def trouver_domaine(cfg, nom):
    for d in cfg['domaines']:
        if d['nom'] == nom:
            return d
    return None


# ------------------------------------------------------------------ validation
RE_CTRL = re.compile(r'[\x00-\x1f\x7f]')
RE_HOST = re.compile(r'^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$')
RE_LOCAL = re.compile(r'^[A-Za-z0-9._%+\-]{1,64}$')
RE_URI = re.compile(r'^ldaps?://[A-Za-z0-9._\-]+(:\d{1,5})?/?$')
RE_ATTR = re.compile(r'^[A-Za-z][A-Za-z0-9\-]{0,60}$')
RE_CIDR = re.compile(r'^(\d{1,3}\.){3}\d{1,3}(/\d{1,2})?$|^[0-9a-fA-F:]+(/\d{1,3})?$')
RE_SEL = re.compile(r'^[a-z0-9][a-z0-9\-]{0,30}$')


class Invalide(Exception):
    pass


def propre(s, nom, maxi=512, vide=True):
    s = (s or '').strip()
    if RE_CTRL.search(s):
        raise Invalide('%s : caractères interdits.' % nom)
    if len(s) > maxi:
        raise Invalide('%s : trop long.' % nom)
    if not vide and not s:
        raise Invalide('%s : obligatoire.' % nom)
    return s


def filtre_ok(s, nom, vide=True):
    s = propre(s, nom, 1024, vide)
    if not s:
        return s
    prof = 0
    for ch in s:
        prof += (ch == '(') - (ch == ')')
        if prof < 0:
            break
    if not (s.startswith('(') and s.endswith(')')) or prof != 0:
        raise Invalide('%s : filtre LDAP invalide (parenthèses).' % nom)
    return s


def email_ok(s, domaines=None):
    s = (s or '').strip().lower()
    if '@' not in s:
        raise Invalide('Adresse invalide : %s' % s)
    loc, dom = s.rsplit('@', 1)
    if not RE_LOCAL.match(loc) or not RE_HOST.match(dom):
        raise Invalide('Adresse invalide : %s' % s)
    if domaines is not None and dom not in domaines:
        raise Invalide('Domaine non géré : %s' % dom)
    return s


def liste_cidr(texte, nom):
    out = []
    for x in re.split(r'[\s,;]+', texte or ''):
        if x:
            if not RE_CIDR.match(x):
                raise Invalide('%s : « %s » n\'est pas une adresse ou un réseau valide.' % (nom, x))
            out.append(x)
    return out


def chemin_ok(s, nom):
    s = propre(s, nom, 300)
    if s and not re.match(r'^/[A-Za-z0-9_./\-]+$', s):
        raise Invalide('%s : chemin invalide.' % nom)
    return s


# ------------------------------------------------------------------ exécution de commandes
DRYLOG = []


def run(cmd, inp=None, timeout=90, ro=False, env=None):
    """Exécute une commande (liste, jamais de shell). ro=True : lecture seule, toujours exécutée."""
    if DRY and not ro:
        DRYLOG.append(' '.join(shlex.quote(c) for c in cmd))
        return 0, '(simulation) ' + ' '.join(shlex.quote(c) for c in cmd)
    e = dict(os.environ)
    e.update(env or {})
    try:
        r = subprocess.run(cmd, input=inp, capture_output=True, text=True, timeout=timeout, env=e)
        return r.returncode, (r.stdout + r.stderr).strip()
    except FileNotFoundError:
        return 127, 'commande introuvable : ' + cmd[0]
    except subprocess.TimeoutExpired:
        return 124, 'délai dépassé : ' + cmd[0]
    except OSError as ex:
        return 5 if ex.errno == 5 else 1, expliquer(ex)


AIDES_ERRNO = {
    5: 'Erreur d\'entrée/sortie du disque (errno 5) : le support de stockage (carte SD, clé USB, disque) a renvoyé une erreur. '
       'Vérifiez avec « sudo dmesg | grep -i error » et « findmnt / » (système repassé en lecture seule ?), lancez « sudo mcie-reparer », '
       'puis remplacez la carte SD si les erreurs persistent.',
    13: 'Permission refusée (errno 13) : MCIE Mail Server doit tourner en root (service mc-email-admin) ; lancez « sudo mcie-reparer ».',
    28: 'Disque plein (errno 28) : libérez de la place (« df -h », « sudo journalctl --vacuum-size=100M ») puis réessayez.',
    30: 'Système de fichiers en lecture seule (errno 30) : le noyau a protégé le disque après des erreurs ; vérifiez la carte SD '
        '(« sudo dmesg | tail -50 »), puis redémarrez.',
}


def expliquer(ex):
    """Message d'erreur lisible, avec la marche à suivre pour les erreurs système connues (ex. « error 5 »)."""
    n = getattr(ex, 'errno', None)
    if n is None:
        import re as _re
        m = _re.search(r'(?:errno|error|code)\s*(\d+)', str(ex), _re.I)
        n = int(m.group(1)) if m and isinstance(ex, OSError) else None
    base = str(ex) or ex.__class__.__name__
    return base + (' — ' + AIDES_ERRNO[n] if n in AIDES_ERRNO else '')


SERVICES_PAQUETS = {'postfix': 'postfix', 'dovecot': 'dovecot-core', 'redis-server': 'redis-server', 'rspamd': 'rspamd',
                    'clamav-daemon': 'clamav-daemon', 'fail2ban': 'fail2ban', 'nftables': 'nftables', 'mcie-webmail': None}


def service_existe(nom):
    rc, out = run(['systemctl', 'list-unit-files', nom + '.service', '--no-legend'], ro=True, timeout=15)
    return rc == 0 and nom + '.service' in out


def assurer_service(nom):
    """Correctif 2.5.2 : si le service n'existe pas (systemctl renvoie le code 5 « unit not found »),
    installe le paquet correspondant avant de le redémarrer. Retourne (ok, message)."""
    if service_existe(nom):
        return True, ''
    paquet = SERVICES_PAQUETS.get(nom)
    if not paquet:
        return False, 'service %s introuvable' % nom
    run(['apt-get', 'update'], timeout=600, env={'DEBIAN_FRONTEND': 'noninteractive'})
    rc, out = run(['apt-get', 'install', '-y', '--no-install-recommends', paquet], timeout=1800, env={'DEBIAN_FRONTEND': 'noninteractive'})
    if rc != 0:
        return False, 'service %s introuvable et installation du paquet %s impossible (code %s) : %s' % (nom, paquet, rc, out[-300:])
    run(['systemctl', 'daemon-reload'], timeout=60)
    return service_existe(nom), 'paquet %s installé automatiquement' % paquet


def pkg_installe(nom):
    rc, out = run(['dpkg-query', '-W', '-f=${Status}', nom], ro=True, timeout=10)
    return rc == 0 and 'install ok installed' in out


def svc_etat(nom):
    rc, out = run(['systemctl', 'is-active', nom], ro=True, timeout=10)
    return out.splitlines()[-1] if out else 'inconnu'


def lire(chemin, defaut=''):
    try:
        with open(P(chemin), encoding='utf-8') as f:
            return f.read()
    except OSError:
        return defaut


def ecrire_atomique(chemin, contenu, mode=0o644, prop='root', grp='root', brut=False):
    """Écrit un fichier de façon atomique ; conserve l'original distribution une seule fois (.mc-orig)."""
    p = P(chemin)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p) and not os.path.exists(p + '.mc-orig') and not os.path.islink(p):
        try:
            shutil.copy2(p, p + '.mc-orig')
        except OSError:
            pass
    tmp = p + '.mc-tmp'
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, 'wb' if brut else 'w', **({} if brut else {'encoding': 'utf-8'})) as fh:
        fh.write(contenu)
    os.chmod(tmp, mode)
    if not ROOT and not DRY:
        try:
            shutil.chown(tmp, prop, grp)
        except (LookupError, PermissionError, OSError):
            pass
    os.replace(tmp, p)


# ------------------------------------------------------------------ tâches longues
JOBS = {}
_job_lock = threading.Lock()


def job_start(nom, steps):
    """steps : liste de (libellé, commande | callable, env). Exécutées l'une après l'autre dans un fil."""
    with _job_lock:
        j = JOBS.get(nom)
        if j and j['etat'] == 'en cours':
            return False
        JOBS[nom] = {'etat': 'en cours', 'log': '', 't': time.time()}

    def travail():
        j = JOBS[nom]
        ok = True
        for lib, cmd, env in steps:
            j['log'] += '\n$ %s\n' % lib
            if callable(cmd):
                try:
                    j['log'] += str(cmd()) + '\n'
                except Exception as ex:  # noqa
                    j['log'] += 'Erreur : %s\n' % ex
                    ok = False
                    break
                continue
            rc, out = run(cmd, timeout=3600, env=env)
            j['log'] += out + '\n'
            if rc != 0:
                j['log'] += '[code %s]\n' % rc
                ok = False
                break
        j['etat'] = 'terminé' if ok else 'erreur'
    threading.Thread(target=travail, daemon=True).start()
    return True


# ------------------------------------------------------------------ mots de passe, 2FA, audit
def hash_admin(pw, salt=None, n=300000):
    salt = salt or secrets.token_hex(16)
    return 'pbkdf2$%d$%s$%s' % (n, salt, hashlib.pbkdf2_hmac('sha256', pw.encode(), salt.encode(), n).hex())


def check_admin(pw, stored):
    try:
        _, n, salt, h = stored.split('$')
        return hmac.compare_digest(hash_admin(pw, salt, int(n)).split('$')[3], h)
    except (ValueError, AttributeError):
        return False


def hash_mdp(pw):
    """Hachage SHA512-CRYPT pour Dovecot (openssl lit le mot de passe sur l'entrée standard)."""
    rc, out = run(['openssl', 'passwd', '-6', '-stdin'], inp=pw + '\n', ro=True, timeout=15)
    if rc == 0 and out.startswith('$6$'):
        return '{SHA512-CRYPT}' + out.strip()
    salt = os.urandom(16)
    return '{SSHA512}' + base64.b64encode(hashlib.sha512(pw.encode() + salt).digest() + salt).decode()


def totp_nouveau():
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip('=')


def totp_code(secret, t=None):
    cle = base64.b32decode(secret + '=' * (-len(secret) % 8), casefold=True)
    c = int((t if t is not None else time.time()) // 30)
    h = hmac.new(cle, struct.pack('>Q', c), hashlib.sha1).digest()
    o = h[-1] & 15
    return '%06d' % ((struct.unpack('>I', h[o:o + 4])[0] & 0x7fffffff) % 1000000)


def totp_ok(secret, code):
    code = re.sub(r'\s', '', code or '')
    if not secret or not re.match(r'^\d{6}$', code):
        return False
    now = time.time()
    return any(hmac.compare_digest(totp_code(secret, now + d * 30), code) for d in (-1, 0, 1))


def audit(user, action, detail=''):
    try:
        os.makedirs(os.path.dirname(AUDIT), mode=0o700, exist_ok=True)
        with open(AUDIT, 'a', encoding='utf-8') as f:
            f.write('%s\t%s\t%s\t%s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), user, action, RE_CTRL.sub(' ', detail)[:300]))
    except OSError:
        pass


def audit_lire(n=300):
    try:
        with open(AUDIT, encoding='utf-8') as f:
            return [l.rstrip('\n').split('\t') for l in f.readlines()[-n:]][::-1]
    except OSError:
        return []


# ------------------------------------------------------------------ adresse contact@ de chaque domaine
def mdp_aleatoire(n=16):
    alpha = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789'
    return ''.join(secrets.choice(alpha) for _ in range(n))


def contacts_noter(email, mdp):
    """Garde le mot de passe initial dans un fichier lisible par root seul (pour ne pas le perdre)."""
    try:
        os.makedirs(CONF_DIR, mode=0o700, exist_ok=True)
        lignes = [l for l in lire_brut(CONTACTS).splitlines() if l and not l.startswith('#') and not l.startswith(email + '\t')]
        lignes.append('%s\t%s\t%s' % (email, mdp, time.strftime('%Y-%m-%d %H:%M')))
        fd = os.open(CONTACTS + '.tmp', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write('# Mots de passe initiaux des adresses contact@ (changez-les dans « Comptes »)\n' + '\n'.join(lignes) + '\n')
        os.replace(CONTACTS + '.tmp', CONTACTS)
    except OSError:
        pass


def lire_brut(chemin):
    try:
        with open(chemin, encoding='utf-8') as f:
            return f.read()
    except OSError:
        return ''


def contact_existe(cfg, dom):
    return any(u['email'] == 'contact@' + dom for u in cfg['locaux'])


def contact_assurer(cfg, dom, nouveau_mdp=False):
    """Crée la boîte contact@domaine (compte local, aussi en mode LDAP) et les alias postmaster@ et abuse@.
    Retourne (adresse, mot de passe en clair ou '' si rien n'a changé). Ne sauvegarde pas cfg."""
    adr = 'contact@' + dom
    u = next((x for x in cfg['locaux'] if x['email'] == adr), None)
    mdp = ''
    if not u:
        mdp = mdp_aleatoire()
        cfg['locaux'].append({'email': adr, 'hash': hash_mdp(mdp), 'nom': 'Contact ' + dom, 'quota_mo': None, 'actif': True,
                              'transfert': '', 'garder': True, 'absence': {'actif': False, 'sujet': '', 'texte': '', 'jours': 7}})
        cfg['locaux'].sort(key=lambda x: x['email'])
    elif nouveau_mdp:
        mdp = mdp_aleatoire()
        u['hash'] = hash_mdp(mdp)
        u['actif'] = True
    sources = {x['src'] for x in cfg['alias']} | {x['email'] for x in cfg['locaux']}
    for nom in ('postmaster', 'abuse'):
        src = '%s@%s' % (nom, dom)
        if src not in sources:
            cfg['alias'].append({'src': src, 'dst': [adr]})
    if mdp:
        contacts_noter(adr, mdp)
    return adr, mdp


PORTS_LIB = [('admin', 'MCIE Mail Server Administration (HTTPS)'), ('https', 'HTTPS public (autoconfiguration, MTA-STS)'),
             ('http', 'HTTP public (Let\'s Encrypt, renvoi vers HTTPS)'), ('smtp', 'SMTP (réception)'),
             ('smtps', 'SMTP SSL/TLS (envoi)'), ('submission', 'SMTP STARTTLS (envoi)'), ('imaps', 'IMAPS'), ('sieve', 'ManageSieve'), ('webmail', 'Webmail MCIE (HTTPS)')]


def port(cfg, nom):
    return int(cfg.get('ports', {}).get(nom) or DEFAULT['ports'][nom])
