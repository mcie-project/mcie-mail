# -*- coding: utf-8 -*-
"""MCIE Mail Server : application de la configuration, instantanés, retour arrière, DKIM, pare-feu, sauvegardes."""
import io, json, os, re, shutil, tarfile, threading, time

from . import gen
from .core import (CONF, DATA_DIR, ROOT, SNAP_DIR, TLS_DIR, VERSION, Invalide, P, audit, ecrire_atomique, lire, run,
                   save_cfg, load_cfg, RE_HOST)

DKIM_TXT_DIR = DATA_DIR + '/dkim'
SERVICES = ['postfix', 'dovecot', 'rspamd', 'redis-server', 'clamav-daemon', 'fail2ban', 'nftables']
FIXES = ['/etc/postfix/main.cf', '/etc/postfix/master.cf']


# ------------------------------------------------------------------ paquets et préparation
def paquets(cfg):
    o = cfg['options']
    base = ['postfix', 'postfix-ldap', 'dovecot-core', 'dovecot-imapd', 'dovecot-lmtpd', 'dovecot-ldap', 'ssl-cert', 'openssl', 'ldap-utils', 'bind9-dnsutils', 'certbot', 'iputils-arping', 'libsasl2-modules']
    if o['sieve']:
        base += ['dovecot-sieve', 'dovecot-managesieved']
    if o['rspamd']:
        base += ['rspamd', 'redis-server']
    if o['clamav']:
        base += ['clamav-daemon', 'clamav-freshclam']
    if o['fail2ban']:
        base += ['fail2ban']
    if o['pare_feu']:
        base += ['nftables']
    return base


def preparer_systeme(cfg):
    """Utilisateur vmail, dossiers, droits (sans erreur si tout existe déjà)."""
    if run(['getent', 'group', 'vmail'], ro=True)[0] != 0:
        if run(['groupadd', '-g', '5000', 'vmail'])[0] != 0:
            run(['groupadd', '--system', 'vmail'])
    if run(['getent', 'passwd', 'vmail'], ro=True)[0] != 0:
        maison = gen.SIEVE_DIR.rsplit('/', 1)[0]
        if run(['useradd', '-g', 'vmail', '-u', '5000', '-d', maison, '-s', '/usr/sbin/nologin', 'vmail'])[0] != 0:
            run(['useradd', '--system', '-g', 'vmail', '-d', maison, '-s', '/usr/sbin/nologin', 'vmail'])
    for d, mode in (('/var/mail/vhosts', '770'), (gen.SIEVE_DIR.rsplit('/', 1)[0], '755'), (gen.SIEVE_DIR, '775'), (gen.SIEVE_DIR + '/users', '775')):
        run(['mkdir', '-p', P(d)])
        run(['chmod', mode, P(d)])
    run(['chown', '-R', 'vmail:vmail', P('/var/mail/vhosts'), P(gen.SIEVE_DIR.rsplit('/', 1)[0])])
    if cfg['options']['rspamd']:
        # Rspamd tourne sous _rspamd : il doit pouvoir traverser le dossier des clés DKIM.
        run(['mkdir', '-p', P(gen.DKIM_DIR)])
        run(['chown', '-R', '_rspamd:_rspamd', P(gen.DKIM_DIR)])
        run(['chmod', '750', P(gen.DKIM_DIR)])
    if cfg['options']['clamav']:
        run(['usermod', '-aG', 'clamav', '_rspamd'])
    return 'Utilisateur vmail et dossiers prêts.'


def installer_etapes(cfg):
    env = {'DEBIAN_FRONTEND': 'noninteractive'}
    h = cfg['serveur']['hostname'] or 'mail.exemple.fr'
    sel = 'postfix postfix/main_mailer_type select Internet Site\npostfix postfix/mailname string %s\n' % h
    manque = [p for p in paquets(cfg) if not pkg_ok(p)]
    return [('debconf-set-selections', lambda: run(['debconf-set-selections'], inp=sel)[1] or 'OK', None),
            ('apt-get update', ['apt-get', 'update'], env),
            ('apt-get install ' + ' '.join(manque), ['apt-get', 'install', '-y', '--no-install-recommends'] + manque, env) if manque else ('Paquets déjà installés', lambda: 'rien à installer', None),
            ('Préparation du système', lambda: preparer_systeme(cfg), None),
            ('Activation des services', ['systemctl', 'enable', '--now', 'postfix', 'dovecot'], None)]


def pkg_ok(nom):
    from .core import pkg_installe
    return pkg_installe(nom)


# ------------------------------------------------------------------ DKIM
def dkim_fichier(nom, sel):
    return P('%s/%s.%s.key' % (gen.DKIM_DIR, nom, sel))


def dkim_public(nom, sel='mail'):
    txt = lire('%s/%s.%s.txt' % (DKIM_TXT_DIR.replace(ROOT, '', 1) if ROOT else DKIM_TXT_DIR, nom, sel))
    return ''.join(re.findall(r'"([^"]*)"', txt))


def dkim_assurer(cfg, forcer=None):
    """Crée les clés DKIM manquantes ; forcer = nom de domaine à régénérer."""
    res = []
    for d in cfg['domaines']:
        if not d['actif']:
            continue
        sel = d.get('selecteur', 'mail')
        cle = dkim_fichier(d['nom'], sel)
        if os.path.exists(cle) and forcer != d['nom']:
            continue
        if not RE_HOST.match(d['nom']):
            continue
        os.makedirs(os.path.dirname(cle), exist_ok=True)
        os.makedirs(DKIM_TXT_DIR, mode=0o700, exist_ok=True)
        if os.path.exists(cle):
            os.remove(cle)
        rc, out = run(['rspamadm', 'dkim_keygen', '-s', sel, '-b', '2048', '-d', d['nom'], '-k', cle])
        if rc == 0:
            with open('%s/%s.%s.txt' % (DKIM_TXT_DIR, d['nom'], sel), 'w', encoding='utf-8') as f:
                f.write(out)
            run(['chown', '_rspamd:_rspamd', cle])
            run(['chmod', '640', cle])
        res.append((rc == 0, 'Clé DKIM %s (%s) : %s' % (d['nom'], sel, 'créée' if rc == 0 else out[:200])))
    return res


# ------------------------------------------------------------------ instantanés
def chemins_geres(cfg):
    return sorted(set([c for c, *_ in gen.tous_fichiers(cfg)] + FIXES + ['/etc/nftables.conf'] + gen.postmaps(cfg)))


def snapshot_creer(cfg, libelle):
    sid = time.strftime('%Y%m%d-%H%M%S')
    base = '%s/%s' % (SNAP_DIR, sid)
    os.makedirs(base + '/files', mode=0o700, exist_ok=True)
    n = 0
    for ch in chemins_geres(cfg):
        src = P(ch)
        if os.path.isfile(src):
            dst = base + '/files' + ch
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            n += 1
    if os.path.exists(CONF):
        shutil.copy2(CONF, base + '/config.json')
    with open(base + '/meta.json', 'w', encoding='utf-8') as f:
        json.dump({'id': sid, 'libelle': libelle, 'fichiers': n, 'version': VERSION, 'date': time.strftime('%Y-%m-%d %H:%M:%S')}, f)
    os.chmod(base, 0o700)
    for ancien in snapshots()[30:]:
        shutil.rmtree('%s/%s' % (SNAP_DIR, ancien['id']), ignore_errors=True)
    return sid


def snapshots():
    out = []
    try:
        for sid in sorted(os.listdir(SNAP_DIR), reverse=True):
            try:
                with open('%s/%s/meta.json' % (SNAP_DIR, sid), encoding='utf-8') as f:
                    out.append(json.load(f))
            except (OSError, ValueError):
                pass
    except OSError:
        pass
    return out


def snapshot_restaurer(sid, avec_config=False):
    if not re.match(r'^\d{8}-\d{6}$', sid):
        raise Invalide('Instantané invalide.')
    base = '%s/%s' % (SNAP_DIR, sid)
    if not os.path.isdir(base):
        raise Invalide('Instantané introuvable.')
    n = 0
    racine = base + '/files'
    for dp, _, fs in os.walk(racine):
        for fn in fs:
            src = os.path.join(dp, fn)
            ch = src[len(racine):]
            dst = P(ch)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            n += 1
    if avec_config and os.path.exists(base + '/config.json'):
        shutil.copy2(base + '/config.json', CONF)
        os.chmod(CONF, 0o600)
    return n


# ------------------------------------------------------------------ application
def valider(cfg):
    """Contrôles de syntaxe après écriture ; retourne [(ok, texte)]."""
    res = []
    rc, out = run(['postfix', 'check'], ro=True)
    res.append((rc in (0, 127), 'Contrôle Postfix : ' + (out or 'OK')[:600]))
    rc, out = run(['doveconf', '-n'], ro=True)
    res.append((rc in (0, 127), 'Contrôle Dovecot : ' + ('OK' if rc == 0 else out[:1500])))
    if cfg['options']['rspamd']:
        rc, out = run(['rspamadm', 'configtest'], ro=True, timeout=60)
        res.append((rc in (0, 127), 'Contrôle Rspamd : ' + ('OK' if rc == 0 else out[:1000])))
    return res


def postmap_tout(cfg, e):
    for m in gen.postmaps(cfg):
        if os.path.exists(P(m)):
            rc, out = run(['postmap', P(m)])
            if rc != 0:
                e(False, 'postmap %s : %s' % (m, out[:200]))


def appliquer(cfg, user='admin'):
    """Écrit la configuration, valide, redémarre ; retour arrière automatique si un contrôle échoue."""
    gen.verifier(cfg)
    etapes = []

    def e(ok, t):
        etapes.append((ok, t))
    sid = snapshot_creer(cfg, 'Avant application')
    e(True, 'Instantané de sauvegarde créé : ' + sid)
    preparer_systeme(cfg)
    if cfg['options']['rspamd']:
        for ok, t in dkim_assurer(cfg):
            e(ok, t)
    for ch, contenu, mode, prop, grp in gen.tous_fichiers(cfg):
        ecrire_atomique(ch, contenu, mode, prop, grp)
    e(True, 'Fichiers de configuration écrits.')
    pairs = ['%s=%s' % kv for kv in gen.postconf(cfg)]
    rc, out = run(['postconf', '-e'] + pairs)
    e(rc == 0, 'Réglages Postfix (%d paramètres)%s' % (len(pairs), '' if rc == 0 else ' : ' + out[:300]))
    for nom in gen.master_a_retirer(cfg):
        run(['postconf', '-MX', nom])
    for nom, ligne, params in gen.master(cfg):
        rc, out = run(['postconf', '-M', '%s=%s' % (nom, ligne)])
        # retire d'abord nos anciens « -o » (ex. anti-usurpation désactivée), puis pose les nouveaux
        run(['postconf', '-PX'] + ['%s/%s' % (nom, k) for k in gen.MASTER_PARAMS])
        rc2, out2 = run(['postconf', '-P'] + ['%s/%s' % (nom, p) for p in params])
        e(rc == 0 and rc2 == 0, 'Service Postfix ' + nom.split('/')[0] + ('' if rc == 0 and rc2 == 0 else ' : ' + (out or out2)[:200]))
    postmap_tout(cfg, e)
    if cfg['options']['sieve']:
        run(['chown', '-R', 'vmail:vmail', P(gen.SIEVE_DIR)])
    if cfg['options']['rspamd']:
        run(['chown', '-R', '_rspamd:_rspamd', P(gen.DKIM_DIR)])
    verifs = valider(cfg)
    for ok, t in verifs:
        e(ok, t)
    if not all(ok for ok, _ in etapes):
        try:
            n = snapshot_restaurer(sid)
            postmap_tout(cfg, lambda ok, t: None)
            e(False, 'Retour arrière automatique : %d fichier(s) remis dans leur état précédent. Services non redémarrés.' % n)
        except Invalide as ex:
            e(False, 'Retour arrière impossible : %s' % ex)
        audit(user, 'appliquer', 'échec')
        return etapes
    ordre = ['postfix', 'dovecot']
    if cfg['options']['rspamd']:
        ordre = ['redis-server', 'rspamd'] + ordre
    if cfg['options']['clamav']:
        ordre = ['clamav-daemon'] + ordre
    if cfg['options']['fail2ban']:
        ordre.append('fail2ban')
    from .core import assurer_service
    for sv in ordre:
        ok, msg = assurer_service(sv)
        if msg:
            e(ok, 'Service %s : %s' % (sv, msg))
        if not ok:
            continue
        run(['systemctl', 'enable', sv])
        rc, out = run(['systemctl', 'restart', sv])
        if rc != 0:
            # 2e essai après un court délai (services lents à s'arrêter sur carte SD)
            time.sleep(3)
            rc, out = run(['systemctl', 'restart', sv])
        if rc != 0:
            _, jr = run(['journalctl', '-u', sv, '-n', '15', '--no-pager', '-o', 'cat'], ro=True, timeout=20)
            out = (out[:200] + ' | journal : ' + jr[-400:]) if jr else out[:200]
            if rc == 5:
                out += ' (code 5 : service introuvable, lancez « sudo mcie-reparer »)'
        e(rc == 0, 'Redémarrage %s%s' % (sv, '' if rc == 0 else ' : ' + out))
    cfg['etat']['applique_le'] = int(time.time())
    cfg['etat']['services_postfix'] = [n for n, _, _ in gen.master(cfg)]
    save_cfg(cfg)
    audit(user, 'appliquer', 'ok' if all(ok for ok, _ in etapes) else 'avec erreurs')
    return etapes


# ------------------------------------------------------------------ pare-feu avec retour arrière automatique
PF = {'attente': 0, 'minuteur': None}
PF_DELAI = 90


def pare_feu_appliquer(cfg, user='admin'):
    if not cfg['options']['pare_feu']:
        raise Invalide('Pare-feu désactivé dans les options.')
    contenu = gen.nft(cfg)
    tmp = P('/run/mc-email-nft.nft') if not ROOT else ROOT + '/mc-email-nft.nft'
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(contenu)
    rc, out = run(['nft', '-c', '-f', tmp])
    if rc != 0:
        return [(False, 'Règles refusées par nft : %s' % out[:500])]
    rc, out = run(['nft', '-f', tmp])
    if rc != 0:
        return [(False, 'Échec de l\'application : %s' % out[:500])]

    def retour():
        if PF['attente']:
            run(['nft', 'delete', 'table', 'inet', 'mc_email'])
            PF['attente'] = 0
            audit('système', 'pare-feu', 'retour arrière automatique')
    PF['attente'] = time.time() + PF_DELAI
    if PF['minuteur']:
        PF['minuteur'].cancel()
    PF['minuteur'] = threading.Timer(PF_DELAI, retour)
    PF['minuteur'].daemon = True
    PF['minuteur'].start()
    audit(user, 'pare-feu', 'appliqué en attente de confirmation')
    return [(True, 'Règles actives. Si vous voyez ce message, confirmez dans les %d secondes, sinon elles seront retirées automatiquement.' % PF_DELAI)]


def pare_feu_confirmer(cfg, user='admin'):
    if not PF['attente']:
        return [(False, 'Aucune application en attente (délai dépassé : règles retirées).')]
    PF['attente'] = 0
    if PF['minuteur']:
        PF['minuteur'].cancel()
    ecrire_atomique('/etc/nftables.conf', gen.nft(cfg), 0o755)
    run(['systemctl', 'enable', 'nftables'])
    audit(user, 'pare-feu', 'confirmé et enregistré')
    return [(True, 'Pare-feu confirmé et enregistré (actif aussi après un redémarrage).')]


def pare_feu_annuler(user='admin'):
    PF['attente'] = 0
    if PF['minuteur']:
        PF['minuteur'].cancel()
    rc, out = run(['nft', 'delete', 'table', 'inet', 'mc_email'])
    audit(user, 'pare-feu', 'retiré')
    return [(rc == 0, 'Règles du pare-feu MCIE retirées.' if rc == 0 else out[:300])]


# ------------------------------------------------------------------ sauvegardes
def sauvegarde_tar():
    """Archive tar.gz : configuration de l'application + clés DKIM + instantané des fichiers gérés."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz') as t:
        if os.path.exists(CONF):
            t.add(CONF, arcname='config.json')
        d = P(gen.DKIM_DIR)
        if os.path.isdir(d):
            t.add(d, arcname='dkim')
        if os.path.isdir(DKIM_TXT_DIR):
            t.add(DKIM_TXT_DIR, arcname='dkim-txt')
        cfg = load_cfg()
        for ch in chemins_geres(cfg):
            if os.path.isfile(P(ch)) and 'users' not in ch.split('/')[-1:]:
                t.add(P(ch), arcname='etc-gerees' + ch)
    return buf.getvalue()


def sauvegarde_restaurer(data):
    """Restaure config.json et les clés DKIM depuis une archive MC-Email (sans écraser autre chose)."""
    n = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as t:
        for m in t.getmembers():
            if not m.isfile() or m.size > 5_000_000:
                continue
            nom = m.name
            if nom == 'config.json':
                dest = CONF
            elif re.match(r'^dkim/[A-Za-z0-9._\-]+\.key$', nom):
                dest = P(gen.DKIM_DIR) + '/' + nom.split('/', 1)[1]
            elif re.match(r'^dkim-txt/[A-Za-z0-9._\-]+\.txt$', nom):
                dest = DKIM_TXT_DIR + '/' + nom.split('/', 1)[1]
            else:
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with t.extractfile(m) as src, open(dest, 'wb') as out:
                out.write(src.read())
            os.chmod(dest, 0o600 if nom == 'config.json' else 0o640)
            n += 1
    if n and not ROOT:
        run(['chown', '-R', '_rspamd:_rspamd', P(gen.DKIM_DIR)])
    return n


# ------------------------------------------------------------------ import de certificats (bouton « Parcourir… »)
def _pem(data, nom):
    try:
        t = data.decode('ascii')
    except (UnicodeDecodeError, AttributeError):
        t = ''
    if '-----BEGIN ' not in t:
        # fichier DER (binaire) : conversion en PEM par openssl
        import subprocess
        typ = 'pkey' if 'clé' in nom.lower() else 'x509'
        try:
            r = subprocess.run(['openssl', typ, '-inform', 'DER', '-outform', 'PEM'], input=data or b'', capture_output=True, timeout=15)
            rc, out = r.returncode, r.stdout.decode('ascii', 'replace')
        except (OSError, subprocess.TimeoutExpired):
            rc, out = 1, ''
        if rc != 0 or '-----BEGIN ' not in out:
            raise Invalide('%s : fichier non reconnu (formats acceptés : PEM .crt/.pem/.key, ou DER .cer/.der).' % nom)
        t = out
    t = t.replace('\r\n', '\n').strip() + '\n'
    if len(t) > 200000:
        raise Invalide('%s : fichier trop volumineux.' % nom)
    return t


def _openssl_txt(args, contenu):
    rc, out = run(['openssl'] + args, inp=contenu, ro=True, timeout=15)
    return rc, out


def _cle_publique_cert(pem):
    rc, out = _openssl_txt(['x509', '-noout', '-pubkey'], pem)
    return out.strip() if rc == 0 else ''


def importer_certificat(cert, cle, chaine=None):
    """Vérifie et installe un certificat serveur et sa clé. Retourne (chemin_cert, chemin_cle, résumé)."""
    import re as _re
    pem = _pem(cert, 'Certificat')
    if 'BEGIN CERTIFICATE' not in pem:
        raise Invalide('Certificat : ce fichier ne contient pas de certificat (BEGIN CERTIFICATE).')
    k = _pem(cle, 'Clé privée')
    if 'ENCRYPTED' in k:
        raise Invalide('Clé privée : elle est protégée par une phrase secrète ; exportez-la sans mot de passe.')
    if 'PRIVATE KEY' not in k:
        raise Invalide('Clé privée : ce fichier ne contient pas de clé privée (BEGIN PRIVATE KEY).')
    if 'BEGIN CERTIFICATE' in k and 'PRIVATE KEY' in k:
        k = ''.join(_re.findall(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----\n?', k, _re.S))
    ch = _pem(chaine, 'Chaîne') if chaine else ''
    if ch and 'BEGIN CERTIFICATE' not in ch:
        raise Invalide('Chaîne : ce fichier ne contient pas de certificat intermédiaire.')
    rc, out = _openssl_txt(['x509', '-noout', '-subject', '-enddate', '-ext', 'subjectAltName'], pem)
    if rc != 0:
        raise Invalide('Certificat illisible : %s' % out[:200])
    rc2, pub = _openssl_txt(['pkey', '-pubout'], k)
    if rc2 != 0:
        raise Invalide('Clé privée illisible : %s' % pub[:200])
    if pub.strip() != _cle_publique_cert(pem):
        raise Invalide('La clé privée ne correspond pas à ce certificat (choisissez la clé qui a servi à le créer).')
    dossier = TLS_DIR
    run(['mkdir', '-p', P(dossier)])
    run(['chmod', '755', P(dossier)])
    pc, pk = dossier + '/mail.crt', dossier + '/mail.key'
    complet = pem if not ch or ch.strip() in pem else pem.rstrip('\n') + '\n' + ch
    ecrire_atomique(pc, complet, 0o644)
    ecrire_atomique(pk, k, 0o600)
    fin = _re.search(r'notAfter=(.+)', out)
    noms = _re.findall(r'DNS:([^,\s]+)', out)
    return pc, pk, 'Certificat importé (%s%s).' % (', '.join(noms) or 'sans nom DNS', ', expire le ' + fin.group(1).strip() if fin else '')


def importer_ca_ldap(data):
    pem = _pem(data, 'Certificat d\'autorité')
    if 'BEGIN CERTIFICATE' not in pem:
        raise Invalide('Certificat d\'autorité : fichier non reconnu (BEGIN CERTIFICATE attendu).')
    rc, out = _openssl_txt(['x509', '-noout', '-subject'], pem)
    if rc != 0:
        raise Invalide('Certificat d\'autorité illisible : %s' % out[:200])
    run(['mkdir', '-p', P(TLS_DIR)])
    run(['chmod', '755', P(TLS_DIR)])
    ch = TLS_DIR + '/ldap-ca.crt'
    ecrire_atomique(ch, pem, 0o644)
    return ch, 'Autorité importée : %s' % out.strip().replace('subject=', '')


def cert_interface_web(chemin_cert, chemin_cle):
    """Copie le certificat importé pour l'interface MCIE Mail Server (prise en compte au redémarrage du service)."""
    from .core import lire
    ecrire_atomique('/etc/mc-email-admin/web.crt', lire(chemin_cert), 0o644)
    ecrire_atomique('/etc/mc-email-admin/web.key', lire(chemin_cle), 0o600)
    run(['systemd-run', '--on-active=3', '--unit=mc-email-admin-restart-%d' % int(time.time()), 'systemctl', 'restart', 'mc-email-admin'])
    return 'Certificat aussi installé pour cette interface : elle redémarre dans quelques secondes (rechargez la page).'


def installer_maintenant(cfg, afficher=print):
    """Installe les paquets manquants sans passer par l'interface (utilisé par install.sh). Retourne True si tout va bien."""
    for lib, cmd, env in installer_etapes(cfg):
        afficher('-- ' + lib)
        if callable(cmd):
            afficher(str(cmd()))
            continue
        rc, out = run(cmd, timeout=3600, env=env)
        if rc != 0:
            afficher(out[-2000:])
            afficher('ÉCHEC (code %s)' % rc)
            return False
    return True


# ------------------------------------------------------------------ application immédiate des comptes
FICHIERS_COMPTES = ('/etc/dovecot/users', '/etc/postfix/virtual', '/etc/postfix/vmailbox', '/etc/postfix/sender_logins')


def appliquer_comptes(cfg, user='admin'):
    """Met en service tout de suite les comptes, mots de passe, alias et règles (absence, transfert),
    sans tout régénérer ni redémarrer : Dovecot relit ses comptes, Postfix ses tables."""
    if not cfg['etat'].get('applique_le'):
        return [(False, 'La configuration complète n\'a encore jamais été appliquée : cliquez sur « Appliquer maintenant ».')]
    ecrits = 0
    for ch, contenu, mode, prop, grp in gen.tous_fichiers(cfg):
        if ch in FICHIERS_COMPTES or ch.startswith(gen.SIEVE_DIR + '/users/'):
            ecrire_atomique(ch, contenu, mode, prop, grp)
            ecrits += 1
    erreurs = []
    postmap_tout(cfg, lambda ok, t: None if ok else erreurs.append(t))
    if cfg['options']['sieve']:
        run(['chown', '-R', 'vmail:vmail', P(gen.SIEVE_DIR)])
    for sv in ('dovecot', 'postfix'):
        rc, out = run(['systemctl', 'reload', sv], timeout=60)
        if rc != 0:
            rc, out = run(['systemctl', 'restart', sv], timeout=60)
        if rc != 0:
            erreurs.append('%s : %s' % (sv, out[:200]))
    run(['doveadm', 'auth', 'cache', 'flush'], timeout=20)
    audit(user, 'comptes appliqués', '%d fichier(s)' % ecrits)
    if erreurs:
        return [(False, 'Mise en service partielle : ' + ' ; '.join(erreurs))]
    return [(True, 'Changement en service immédiatement (mots de passe, comptes et alias à jour).')]
