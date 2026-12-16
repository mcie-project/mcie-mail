"""Liaison des comptes de l'annuaire (LDAP / Synology / AD) à des adresses de messagerie du domaine.

Pour chaque compte de l'annuaire, une adresse « identifiant@domaine » est proposée ; après validation, elle
REMPLACE l'adresse enregistrée dans l'annuaire (attribut mail). Les anciennes valeurs sont sauvegardées
(fichier LDIF) et peuvent être remises d'un clic. Un message de bienvenue crée la boîte de chaque compte."""
import base64
import glob
import os
import re
import time
import unicodedata

from .core import DATA_DIR, Invalide, RE_HOST, run

EXCLUS_DEFAUT = ['root', 'admin', 'administrator', 'administrateur', 'guest', 'invite', 'anonymous', 'krbtgt', 'nobody']
SAUVE_DIR = DATA_DIR + '/ldap-adresses'


def _ascii(t):
    t = unicodedata.normalize('NFKD', t or '').encode('ascii', 'ignore').decode().lower()
    t = re.sub(r'[^a-z0-9._-]+', '.', t).strip('.-_')
    return re.sub(r'\.{2,}', '.', t)


def lire_ldif(texte):
    """LDIF (sortie ldapsearch -LLL -o ldif-wrap=no) -> liste de dict {attribut_minuscule: [valeurs]} avec 'dn'."""
    entrees, cur = [], None
    for l in texte.splitlines():
        if not l.strip():
            if cur:
                entrees.append(cur)
            cur = None
            continue
        if l.startswith('#') or ':' not in l:
            continue
        cle, _, val = l.partition(':')
        if val.startswith(':'):
            val = base64.b64decode(val[1:].strip()).decode('utf-8', 'replace')
        else:
            val = val.strip()
        cle = cle.strip().lower()
        if cle == 'dn':
            if cur:
                entrees.append(cur)
            cur = {'dn': val}
        elif cur is not None:
            cur.setdefault(cle, []).append(val)
    if cur:
        entrees.append(cur)
    return entrees


def comptes(cfg):
    """Comptes de l'annuaire (sans condition sur l'adresse) : [{dn, login, nom, actuelle, uidnumber}]."""
    from .pages_a import _ldap_run
    a = cfg['annuaire']
    if a['type'] == 'local':
        raise Invalide('Choisissez d\'abord un annuaire LDAP ou Active Directory.')
    login_attr = a.get('attr_login') or ('sAMAccountName' if a['type'] == 'ad' else 'uid')
    filtre = '(&%s%s)' % (a['filtre_base'], a['restriction'] or '')
    attrs = [login_attr, a['attr_mail'], 'cn', 'displayName', 'givenName', 'sn', 'uidNumber']
    cmd = ['ldapsearch', '-x', '-LLL', '-o', 'ldif-wrap=no', '-H', a['uri'].rstrip('/'), '-b', a['base'], '-z', '2000', filtre] + attrs
    rc, out = _ldap_run(cfg, cmd, a['bind_dn'] or None, a['bind_pw'])
    if rc not in (0, 4):
        from .pages_a import aide_ldap
        raise Invalide('Lecture de l\'annuaire impossible (code %s) : %s%s' % (rc, out[:300], aide_ldap(out)))
    L = []
    for e in lire_ldif(out):
        login = (e.get(login_attr.lower()) or [''])[0]
        if not login:
            continue
        nom = (e.get('displayname') or e.get('cn') or [''])[0]
        prenom, nomfam = (e.get('givenname') or [''])[0], (e.get('sn') or [''])[0]
        L.append({'dn': e['dn'], 'login': login, 'nom': nom, 'prenom': prenom, 'nomfam': nomfam,
                  'actuelle': (e.get(a['attr_mail'].lower()) or [''])[0], 'uidnumber': (e.get('uidnumber') or [''])[0]})
    return sorted(L, key=lambda x: x['login'].lower())


def proposer(cfg, domaine, liste=None):
    """Ajoute à chaque compte la nouvelle adresse proposée et s'il est retenu par défaut."""
    if not RE_HOST.match(domaine or ''):
        raise Invalide('Domaine invalide.')
    liste = comptes(cfg) if liste is None else liste
    exclus = set(x.lower() for x in (cfg['annuaire'].get('exclus') or EXCLUS_DEFAUT))
    prises = {u['email'] for u in cfg['locaux']} | {x['src'] for x in cfg['alias']}
    for c in liste:
        base = _ascii(c['login'].split('@')[0])
        if not re.match(r'^[a-z0-9]', base or '') and (c['prenom'] or c['nomfam']):
            base = _ascii('%s.%s' % (c['prenom'], c['nomfam']))
        adr, n = '%s@%s' % (base, domaine), 2
        while adr in prises:
            adr, n = '%s%d@%s' % (base, n, domaine), n + 1
        prises.add(adr)
        c['nouvelle'] = adr if base else ''
        c['retenu'] = bool(base) and c['login'].lower() not in exclus and c['actuelle'].lower() != adr
        c['identique'] = c['actuelle'].lower() == adr
    return liste


def appliquer(cfg, domaine, logins, bienvenue=True, utilisateur='admin'):
    """Remplace l'adresse des comptes choisis dans l'annuaire. Retourne [(ok, message)]."""
    from .core import audit, save_cfg
    a = cfg['annuaire']
    if domaine not in [d['nom'] for d in cfg['domaines'] if d['actif']]:
        raise Invalide('Le domaine %s doit d\'abord être ajouté (et actif) dans « Domaines ».' % domaine)
    choix = [c for c in proposer(cfg, domaine) if c['login'] in set(logins) and c['nouvelle'] and not c['identique']]
    if not choix:
        return [(False, 'Aucun compte à modifier.')]
    dn_ecr, pw_ecr = ecriture(a)
    if not dn_ecr:
        raise Invalide('Indiquez un compte autorisé à modifier l\'annuaire (compte d\'écriture, ex. uid=root,cn=users,dc=…).')
    attr = a['attr_mail']
    # 1. sauvegarde des valeurs actuelles (LDIF qui remet l'état d'avant)
    os.makedirs(SAUVE_DIR, mode=0o700, exist_ok=True)
    horo = time.strftime('%Y%m%d-%H%M%S')
    retour = []
    for c in choix:
        retour.append('dn: %s\nchangetype: modify\n%s\n' % (c['dn'], ('replace: %s\n%s: %s\n-' % (attr, attr, c['actuelle'])) if c['actuelle']
                                                             else ('delete: %s\n-' % attr)))
    with open('%s/avant-%s.ldif' % (SAUVE_DIR, horo), 'w', encoding='utf-8') as f:
        f.write('# Adresses avant remplacement (%s) — à réappliquer avec « Restaurer »\n\n' % horo + '\n'.join(retour))
    os.chmod('%s/avant-%s.ldif' % (SAUVE_DIR, horo), 0o600)
    # 2. modification
    ldif = '\n'.join('dn: %s\nchangetype: modify\nreplace: %s\n%s: %s\n-\n' % (c['dn'], attr, attr, c['nouvelle']) for c in choix)
    res = _modifier(cfg, ldif, dn_ecr, pw_ecr)
    if res[0] != 0:
        from .pages_a import aide_ldap
        return [(False, 'L\'annuaire a refusé la modification (code %s) : %s%s' % (res[0], res[1][:300], aide_ldap(res[1])))]
    # 3. connexion avec l'identifiant court en plus de l'adresse
    if not a.get('attr_login'):
        a['attr_login'] = 'sAMAccountName' if a['type'] == 'ad' else 'uid'
    a['dernier_domaine'] = domaine
    save_cfg(cfg)
    audit(utilisateur, 'annuaire : adresses remplacées', '%d compte(s), domaine %s' % (len(choix), domaine))
    msgs = [(True, '%d adresse(s) remplacée(s) dans l\'annuaire. Anciennes valeurs sauvegardées (bouton « Restaurer les anciennes adresses »).' % len(choix))]
    if bienvenue:
        msgs.append(creer_boites(cfg, [c['nouvelle'] for c in choix]))
    return msgs


def ecriture(a):
    """Compte utilisé pour modifier l'annuaire : compte d'écriture s'il est renseigné, sinon le compte de lecture."""
    if a.get('ecriture_dn'):
        return a['ecriture_dn'], a.get('ecriture_pw', '')
    return a['bind_dn'], a['bind_pw']


def _modifier(cfg, ldif, dn, pw):
    from .pages_a import _ldap_cmd
    cmd, env, pwf = _ldap_cmd(cfg, ['ldapmodify', '-x', '-H', cfg['annuaire']['uri'].rstrip('/')], dn, pw)
    try:
        return run(cmd, inp=ldif, env=env, timeout=60)
    finally:
        if pwf and os.path.exists(pwf):
            os.remove(pwf)


def creer_boites(cfg, adresses):
    """Envoie un message de bienvenue à chaque adresse : Dovecot crée alors la boîte (dossiers compris)."""
    import smtplib
    from email.message import EmailMessage
    from .core import port
    ok, ko = 0, []
    try:
        with smtplib.SMTP('127.0.0.1', port(cfg, 'smtp'), timeout=30) as s:
            for adr in adresses:
                m = EmailMessage()
                m['From'] = 'postmaster@' + adr.split('@')[1]
                m['To'] = adr
                m['Subject'] = 'Bienvenue : votre boîte %s est prête' % adr
                m.set_content('Bonjour,\n\nVotre adresse de messagerie %s est active.\n'
                              'Connexion : votre identifiant (ou l\'adresse complète) et le mot de passe de votre compte.\n'
                              'Serveur : %s (réception IMAP port %d SSL/TLS, envoi port %d SSL/TLS).\n' % (adr, cfg['serveur']['hostname'], port(cfg, 'imaps'), port(cfg, 'smtps')))
                try:
                    s.send_message(m)
                    ok += 1
                except Exception as ex:  # noqa
                    ko.append('%s (%s)' % (adr, ex))
    except Exception as ex:  # noqa
        return (False, 'Boîtes non créées tout de suite (serveur de messagerie injoignable : %s) ; elles seront créées au premier message reçu.' % ex)
    return (not ko, '%d boîte(s) créée(s) (message de bienvenue)%s' % (ok, ' ; échecs : ' + ', '.join(ko) if ko else '.'))


def sauvegardes():
    return sorted(glob.glob(SAUVE_DIR + '/avant-*.ldif'), reverse=True)


def restaurer(cfg, utilisateur='admin'):
    from .core import audit
    s = sauvegardes()
    if not s:
        return [(False, 'Aucune sauvegarde d\'adresses.')]
    a = cfg['annuaire']
    with open(s[0], encoding='utf-8') as f:
        ldif = '\n'.join(l for l in f.read().splitlines() if not l.startswith('#'))
    rc, out = _modifier(cfg, ldif, *ecriture(a))
    if rc != 0:
        return [(False, 'Restauration refusée par l\'annuaire (code %s) : %s' % (rc, out[:300]))]
    os.rename(s[0], s[0] + '.restauree')
    audit(utilisateur, 'annuaire : anciennes adresses restaurées', os.path.basename(s[0]))
    return [(True, 'Anciennes adresses remises dans l\'annuaire (%s).' % os.path.basename(s[0]))]
