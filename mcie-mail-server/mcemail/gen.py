# -*- coding: utf-8 -*-
"""MCIE Mail Server : génération des configurations (Debian 13 : Postfix 3.10, Dovecot 2.4, Rspamd, fail2ban, nftables)."""
import re

from .core import domaines_noms, port, run, VERSION

DOVECOT_DEFAUT = (2, 4, 0)
SIEVE_DIR = '/var/lib/mc-email/sieve'
DKIM_DIR = '/var/lib/rspamd/dkim'


def dovecot_version():
    rc, out = run(['dovecot', '--version'], ro=True, timeout=10)  # ex. « 2.4.1 (7c1b9a2e3c) »
    m = re.match(r'^(\d+)\.(\d+)(?:\.(\d+))?', out or '')
    if rc == 0 and m:
        return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))
    return DOVECOT_DEFAUT


def chemins_tls(cfg):
    s = cfg['serveur']
    if s['tls'] == 'letsencrypt':
        return '/etc/letsencrypt/live/%s/fullchain.pem' % s['hostname'], '/etc/letsencrypt/live/%s/privkey.pem' % s['hostname']
    if s['tls'] == 'fichier':
        return s['cert'], s['cle']
    return '/etc/ssl/certs/ssl-cert-snakeoil.pem', '/etc/ssl/private/ssl-cert-snakeoil.key'


def ca_ldap(cfg):
    """Fichier des autorités de certification pour joindre l'annuaire (CA importée, sinon celles du système)."""
    return cfg['annuaire'].get('ca') or '/etc/ssl/certs/ca-certificates.crt'


def verifier(cfg):
    from .core import Invalide, P, RE_HOST, RE_URI, RE_ATTR
    import os
    s, a = cfg['serveur'], cfg['annuaire']
    if not RE_HOST.match(s['hostname'] or ''):
        raise Invalide('Serveur : nom d\'hôte complet obligatoire (ex. mail.exemple.fr).')
    if not domaines_noms(cfg):
        raise Invalide('Domaines : activez au moins un domaine de messagerie.')
    if s['hostname'] in domaines_noms(cfg, actifs=False):
        raise Invalide('Serveur : le nom du serveur (%s) ne peut pas être aussi un domaine de messagerie ; utilisez par exemple mail.%s.' % (s['hostname'], s['hostname']))
    if s['tls'] == 'fichier':
        if not (s['cert'] and s['cle']):
            raise Invalide('Serveur : indiquez ou importez (bouton « Parcourir… ») le certificat et la clé.')
        for ch, lib in ((s['cert'], 'certificat'), (s['cle'], 'clé privée')):
            if not os.path.isfile(P(ch)):
                raise Invalide('Serveur : fichier du %s introuvable : %s' % (lib, ch))
    if s['relais']['actif'] and not s['relais']['hote']:
        raise Invalide('Relais : indiquez le serveur du relais SMTP (l\'identifiant est facultatif).')
    if s['relais']['actif'] and s['relais']['utilisateur'] and not s['relais']['mdp']:
        raise Invalide('Relais : indiquez aussi le mot de passe du relais.')
    if s['relais']['actif'] and not s['relais']['utilisateur'] and s['relais']['hote'].lower().rstrip('.').endswith(('free.fr', 'orange.fr', 'sfr.fr', 'bbox.fr', 'gmail.com', 'outlook.com', 'office365.com')):
        raise Invalide('Relais : %s exige un identifiant et un mot de passe (Free : votre adresse @free.fr, port 465, après avoir activé '
                       '« SMTP authentifié » dans l\'espace abonné). Sinon, décochez le relais et envoyez directement (port 25 sortant débloqué).' % s['relais']['hote'])
    if a['type'] in ('ldap', 'ad'):
        if not RE_URI.match(a['uri'] or ''):
            raise Invalide('Annuaire : adresse du serveur invalide (ex. ldap://192.168.0.10:389).')
        if not a['base']:
            raise Invalide('Annuaire : base DN obligatoire.')
        if not a['filtre_base'] or not RE_ATTR.match(a['attr_mail'] or ''):
            raise Invalide('Annuaire : filtre et attribut de messagerie obligatoires.')
        if a.get('attr_login') and not RE_ATTR.match(a['attr_login']):
            raise Invalide('Annuaire : attribut d\'identifiant invalide.')
        if a['bind_dn'] and not a['bind_pw']:
            raise Invalide('Annuaire : mot de passe du compte de lecture manquant.')
        if a.get('ca') and not os.path.isfile(P(a['ca'])):
            raise Invalide('Annuaire : certificat d\'autorité introuvable (%s) : réimportez-le.' % a['ca'])


def liaison_mail2(a):
    """Mode « liaison des boîtes » (LDAP Synology) : boîte dans mail2, adresse d'inscription dans mail."""
    return a.get('type') in ('ldap', 'ad') and a.get('liaison') == 'mail2'


def attr_boite(a):
    if not liaison_mail2(a):
        return a['attr_mail']
    return 'msDS-cloudExtensionAttribute1' if a.get('type') == 'ad' else 'mail2'


def attr_etat(a):
    return 'msDS-cloudExtensionAttribute2' if a.get('type') == 'ad' else 'mcieMailEtat'


def filtre_user(a, jeton, login=False):
    """Filtre de recherche d'un compte. login=True : accepte aussi l'identifiant court (uid, sAMAccountName)."""
    if liaison_mail2(a):
        # boîte liée par MCIE (classe mcieMailCompte) ; connexion avec l'identifiant, l'adresse d'inscription (mail)
        # ou l'adresse de la boîte (mail2), seulement si la boîte est active (mot de passe initialisé)
        ad = a.get('type') == 'ad'
        lg = a.get('attr_login') or ('sAMAccountName' if ad else 'uid')
        b, et = attr_boite(a), attr_etat(a)
        lie = '(%s=*)' % b if ad else '(objectClass=mcieMailCompte)'
        if login:
            upn = '(userPrincipalName=%s)' % jeton if ad else ''
            cible = '%s(%s=actif)(|(%s=%s)(mail=%s)(%s=%s)%s)' % (lie, et, b, jeton, jeton, lg, jeton, upn)
            if ad:   # compte AD désactivé : refusé
                cible += '(!(userAccountControl:1.2.840.113556.1.4.803:=2))'
        else:
            cible = '%s(%s=%s)' % (lie, b, jeton)
        return '(&%s%s%s)' % (a['filtre_base'], cible, a['restriction'] or '')
    if login and a.get('attr_login'):
        # un compte trouvé par son identifiant court doit quand même avoir une adresse
        cible = '(%s=*)(|(%s=%s)(%s=%s))' % (a['attr_mail'], a['attr_mail'], jeton, a['attr_login'], jeton)
    else:
        cible = '(%s=%s)' % (a['attr_mail'], jeton)
    f = '(&%s%s' % (a['filtre_base'], cible)
    if a['restriction']:
        f += a['restriction']
    return f + ')'


def ldap_starttls(a):
    return bool(a['starttls']) and a['uri'].startswith('ldap://')


def _q(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def _mo(n):
    return '%dM' % int(n)


# ------------------------------------------------------------------ Dovecot 2.4
def dovecot(cfg):
    a, o, s = cfg['annuaire'], cfg['options'], cfg['serveur']
    doms = domaines_noms(cfg)
    cert, cle = chemins_tls(cfg)
    ver = dovecot_version()
    v = '%d.%d.%d' % ver
    vmail = '/var/mail/vhosts/%{user | domain}/%{user | username}'
    annuaire = a['type'] in ('ldap', 'ad')
    L = ['# Généré par MCIE Mail Server %s : ne pas modifier à la main (l\'original est conservé en .mc-orig).' % VERSION,
         'dovecot_config_version = ' + v, 'dovecot_storage_version = ' + v,
         'protocols = imap lmtp' + (' sieve' if o['sieve'] else ''), 'listen = *', 'log_path = syslog',
         'auth_mechanisms = plain login', 'auth_username_format = %{user | lower}',
         'mail_driver = maildir', 'mail_path = ' + vmail, 'mail_home = ' + vmail,
         'mail_uid = vmail', 'mail_gid = vmail', 'postmaster_address = postmaster@' + doms[0],
         'ssl = required', 'ssl_server_cert_file = ' + cert, 'ssl_server_key_file = ' + cle,
         'ssl_min_protocol = TLSv1.2', 'ssl_client_ca_dir = /etc/ssl/certs', '']
    if o['quota']:
        L += ['quota_storage_size = ' + _mo(s['quota_defaut_mo']), 'quota_exceeded_message = Boîte pleine : libérez de la place ou contactez l\'administrateur.',
              'quota "User quota" {', '}', '', 'mail_plugins {', '  quota = yes', '}',
              'protocol imap {', '  mail_plugins {', '    imap_quota = yes', '  }', '}']
    if o['sieve']:
        L += ['protocol lmtp {', '  mail_plugins {', '    sieve = yes', '  }', '}', '']
        L += ['sieve_script before_global {', '  type = before', '  path = %s/global.sieve' % SIEVE_DIR, '}']
        # règles (absence, redirection) des comptes locaux ; un fichier absent est simplement ignoré
        L += ['sieve_script before_user {', '  type = before', '  path = %s/users/%%{user | domain}/%%{user | username}.sieve' % SIEVE_DIR, '}']
        L += ['sieve_script personal {', '  driver = file', '  path = ~/sieve', '  active_path = ~/.dovecot.sieve', '}', '']
        L += ['service managesieve-login {', '  inet_listener sieve {', '    port = %d' % port(cfg, 'sieve'), '  }', '}']
    L += ['']
    L += ['namespace inbox {', '  inbox = yes']
    for nom in ('Drafts', 'Junk', 'Sent', 'Trash'):
        L += ['  mailbox %s {' % nom, '    special_use = \\%s' % nom, '    auto = subscribe', '  }']
    L += ['}', '']
    # Comptes locaux : toujours présents (en mode annuaire, ils servent aux boîtes de service comme contact@).
    L += ['# Comptes locaux (gérés dans MCIE Mail Server)',
          'passdb passwd-file {', '  passwd_file_path = /etc/dovecot/users', '  default_password_scheme = SHA512-CRYPT', '}']
    if annuaire:
        L += ['', '# Annuaire %s : le mot de passe est vérifié par l\'annuaire (liaison « bind »), il n\'est jamais copié.' % ('Active Directory' if a['type'] == 'ad' else 'LDAP'),
              'ldap_uris = ' + a['uri'].rstrip('/'), 'ldap_base = ' + a['base'], 'ldap_version = 3']
        if a['bind_dn']:
            L += ['ldap_auth_dn = ' + a['bind_dn'], 'ldap_auth_dn_password = ' + _q(a['bind_pw'])]
        if ldap_starttls(a):
            L.append('ldap_starttls = yes')
        if a['ignorer_cert']:
            L.append('ssl_client_require_valid_cert = no')
        else:
            L.append('ssl_client_ca_file = ' + ca_ldap(cfg))
        L += ['passdb ldap {', '  bind = yes', '  filter = ' + filtre_user(a, '%{user}', login=True),
              '  fields {', '    user = %{ldap:' + attr_boite(a) + ' | lower}', '  }', '}']
    L += ['', 'userdb passwd-file {', '  passwd_file_path = /etc/dovecot/users', '}']
    if annuaire:
        # Postfix vérifie déjà les destinataires dans l'annuaire : la livraison LMTP accepte donc tous les comptes.
        L += ['userdb static {', '  allow_all_users = yes', '}']
    L += ['', 'service imap-login {', '  inet_listener imap {', '    port = 0', '  }', '  inet_listener imaps {', '    port = %d' % port(cfg, 'imaps'), '    ssl = yes', '  }', '}',
          'service lmtp {', '  unix_listener /var/spool/postfix/private/dovecot-lmtp {', '    mode = 0600', '    user = postfix', '    group = postfix', '  }', '}',
          'service auth {', '  unix_listener /var/spool/postfix/private/auth {', '    mode = 0660', '    user = postfix', '    group = postfix', '  }', '}', '']
    lignes = []
    for u in cfg['locaux']:
        h = u['hash'] if u['actif'] else '{SHA512-CRYPT}!'
        extra = 'userdb_quota_storage_size=%s' % _mo(u['quota_mo']) if u.get('quota_mo') else ''
        lignes.append('%s:%s::::::%s' % (u['email'], h, extra))
    mode = 0o600 if annuaire else 0o644
    return [('/etc/dovecot/dovecot.conf', '\n'.join(L), mode, 'root', 'root'),
            ('/etc/dovecot/users', '\n'.join(lignes) + ('\n' if lignes else ''), 0o640, 'root', 'dovecot')]


# ------------------------------------------------------------------ Sieve
def sieve(cfg):
    if not cfg['options']['sieve']:
        return []
    f = [(SIEVE_DIR + '/global.sieve',
          '# MCIE Mail Server : classe le courrier indésirable (Rspamd) dans « Junk ».\nrequire ["fileinto", "mailbox"];\n'
          'if anyof (header :contains "X-Spam" "Yes", header :contains "X-Spam-Status" "Yes") {\n  fileinto :create "Junk";\n  stop;\n}\n', 0o644, 'vmail', 'vmail')]
    for u in cfg['locaux']:
        req, corps = set(), []
        ab = u.get('absence', {})
        if ab.get('actif') and u['actif']:
            req.add('vacation')
            corps.append('vacation :days %d :subject %s %s;' % (max(1, min(int(ab.get('jours', 7)), 60)), _q(ab.get('sujet') or 'Absence'), _q(ab.get('texte') or 'Je suis absent(e).')))
        if u.get('transfert'):
            if u.get('garder', True):
                req.add('copy')
                corps.append('redirect :copy %s;' % _q(u['transfert']))
            else:
                corps.append('redirect %s;' % _q(u['transfert']))
        ent = '# MCIE Mail Server : règles de %s\n' % u['email']
        if req:
            ent += 'require [%s];\n' % ', '.join(_q(x) for x in sorted(req))
        loc, dom = u['email'].split('@')
        f.append(('%s/users/%s/%s.sieve' % (SIEVE_DIR, dom, loc), ent + '\n'.join(corps) + ('\n' if corps else ''), 0o644, 'vmail', 'vmail'))
    return f


# ------------------------------------------------------------------ Postfix
def _ldap_cf(cfg, filtre):
    a = cfg['annuaire']
    L = ['# Généré par MCIE Mail Server', 'server_host = ' + a['uri'].rstrip('/'), 'version = 3', 'search_base = ' + a['base'], 'scope = sub',
         'query_filter = ' + filtre, 'result_attribute = ' + attr_boite(a), 'domain = ' + ', '.join(domaines_noms(cfg))]
    if a['bind_dn']:
        L += ['bind = yes', 'bind_dn = ' + a['bind_dn'], 'bind_pw = ' + a['bind_pw']]
    else:
        L.append('bind = no')
    if ldap_starttls(a):
        L.append('start_tls = yes')
    if a['ignorer_cert']:
        L.append('tls_require_cert = no')
    elif ldap_starttls(a) or a['uri'].startswith('ldaps://'):
        L += ['tls_require_cert = yes', 'tls_ca_cert_file = ' + ca_ldap(cfg)]
    return '\n'.join(L) + '\n'


def postfix_fichiers(cfg):
    a, s = cfg['annuaire'], cfg['serveur']
    f = []
    lignes = []
    for d in cfg['domaines']:
        if d['actif'] and d.get('catchall'):
            lignes.append('@%s %s' % (d['nom'], d['catchall']))
    lignes += ['%s %s' % (x['src'], ', '.join(x['dst'])) for x in cfg['alias']]
    f.append(('/etc/postfix/virtual', '\n'.join(lignes) + ('\n' if lignes else ''), 0o644, 'root', 'root'))
    f.append(('/etc/postfix/vmailbox', ''.join('%s %s/%s/\n' % (u['email'], u['email'].split('@')[1], u['email'].split('@')[0]) for u in cfg['locaux']), 0o644, 'root', 'root'))
    sl = ['%s %s' % (u['email'], u['email']) for u in cfg['locaux']]
    for x in cfg['alias']:
        logins = [d for d in x['dst'] if any(u['email'] == d for u in cfg['locaux'])]
        if logins and not x['src'].startswith('@'):
            sl.append('%s %s' % (x['src'], ', '.join(logins)))
    f.append(('/etc/postfix/sender_logins', '\n'.join(sl) + ('\n' if sl else ''), 0o644, 'root', 'root'))
    if a['type'] != 'local':
        f.append(('/etc/postfix/ldap-users.cf', _ldap_cf(cfg, filtre_user(a, '%s')), 0o640, 'root', 'postfix'))
        if a['filtre_alias']:
            f.append(('/etc/postfix/ldap-aliases.cf', _ldap_cf(cfg, a['filtre_alias']), 0o640, 'root', 'postfix'))
    r = s['relais']
    if r['actif'] and r['utilisateur']:
        f.append(('/etc/postfix/sasl_passwd', '[%s]:%d %s:%s\n' % (r['hote'], int(r['port']), r['utilisateur'], r['mdp']), 0o600, 'root', 'root'))
    return f


def postmaps(cfg):
    m = ['/etc/postfix/virtual', '/etc/postfix/vmailbox', '/etc/postfix/sender_logins']
    if cfg['serveur']['relais']['actif'] and cfg['serveur']['relais']['utilisateur']:
        m.append('/etc/postfix/sasl_passwd')
    return m


PROXY_DEFAUT = ('$local_recipient_maps $mydestination $virtual_alias_maps $virtual_alias_domains $virtual_mailbox_maps $virtual_mailbox_domains '
                '$relay_recipient_maps $relay_domains $canonical_maps $sender_canonical_maps $recipient_canonical_maps $relocated_maps '
                '$transport_maps $mynetworks $smtpd_sender_login_maps $sender_bcc_maps $recipient_bcc_maps $smtp_generic_maps $lmtp_generic_maps '
                '$alias_maps $smtpd_client_restrictions $smtpd_helo_restrictions $smtpd_sender_restrictions $smtpd_relay_restrictions '
                '$smtpd_recipient_restrictions')


def proxy_read_maps(ldap):
    """Valeur par défaut de Postfix + nos tables LDAP (le paramètre smtpd_sender_login_maps n'est défini que dans master.cf)."""
    rc, out = run(['postconf', '-dh', 'proxy_read_maps'], ro=True, timeout=10)
    base = out.strip() if rc == 0 and out.strip().startswith('$') else PROXY_DEFAUT
    return base + ('' if not ldap else ' ' + ' '.join(ldap))


def cartes_ldap(cfg):
    """Tables LDAP interrogées via « proxy: » : processus hors chroot, connexions partagées, CA lisible."""
    a = cfg['annuaire']
    if a['type'] == 'local':
        return []
    L = ['proxy:ldap:/etc/postfix/ldap-users.cf']
    if a['filtre_alias']:
        L.append('proxy:ldap:/etc/postfix/ldap-aliases.cf')
    return L


def sender_login_maps(cfg):
    return ', '.join(['hash:/etc/postfix/sender_logins'] + cartes_ldap(cfg)[:1])


def postconf(cfg):
    s, _, o = cfg['serveur'], cfg['annuaire'], cfg['options']
    doms = domaines_noms(cfg)
    cert, cle = chemins_tls(cfg)
    ldap = cartes_ldap(cfg)
    maps = ['hash:/etc/postfix/virtual'] + ldap[1:]
    mbox = ['hash:/etc/postfix/vmailbox'] + ldap[:1]
    reseaux = ['127.0.0.0/8', '[::ffff:127.0.0.0]/104', '[::1]/128'] + ['[%s]/%s' % tuple(x.split('/')) if ':' in x and '/' in x else ('[%s]' % x if ':' in x else x) for x in s['reseaux']]
    P = [('myhostname', s['hostname']), ('mydomain', doms[0]), ('myorigin', '$myhostname'),
         ('mydestination', '$myhostname, localhost.$mydomain, localhost'), ('mynetworks', ', '.join(reseaux)), ('inet_interfaces', 'all'), ('inet_protocols', 'all'), ('smtp_address_preference', 'ipv4'),
         ('smtpd_banner', '$myhostname ESMTP'), ('biff', 'no'), ('append_dot_mydomain', 'no'), ('compatibility_level', '3.6'),
         ('virtual_mailbox_domains', ', '.join(doms)), ('virtual_mailbox_maps', ', '.join(mbox)), ('virtual_alias_maps', ', '.join(maps)),
         ('virtual_transport', 'lmtp:unix:private/dovecot-lmtp'), ('message_size_limit', str(int(s['taille_max_mo']) * 1024 * 1024)),
         ('mailbox_size_limit', '0'),
         ('smtpd_sasl_type', 'dovecot'), ('smtpd_sasl_path', 'private/auth'), ('smtpd_sasl_auth_enable', 'no'),
         ('smtpd_tls_cert_file', cert), ('smtpd_tls_key_file', cle), ('smtpd_tls_security_level', 'may'),
         ('smtpd_tls_protocols', '>=TLSv1.2'), ('smtp_tls_protocols', '>=TLSv1.2'), ('smtpd_tls_mandatory_protocols', '>=TLSv1.2'),
         ('smtpd_tls_auth_only', 'yes'), ('smtp_tls_CAfile', '/etc/ssl/certs/ca-certificates.crt'), ('smtpd_tls_received_header', 'yes'),
         ('smtpd_relay_restrictions', 'permit_mynetworks, permit_sasl_authenticated, defer_unauth_destination'),
         ('smtpd_sender_restrictions', 'permit_mynetworks, permit_sasl_authenticated, reject_non_fqdn_sender, reject_unknown_sender_domain'),
         ('smtpd_recipient_restrictions', 'permit_mynetworks, permit_sasl_authenticated, reject_non_fqdn_recipient, reject_unknown_recipient_domain, reject_unauth_destination'),
         ('disable_vrfy_command', 'yes'), ('smtpd_helo_required', 'yes'),
         ('smtpd_client_connection_count_limit', '20'), ('smtpd_client_connection_rate_limit', '60'), ('anvil_rate_time_unit', '60s'),
         ('smtpd_soft_error_limit', '3'), ('smtpd_hard_error_limit', '10'),
         ('proxy_read_maps', proxy_read_maps(ldap))]
    if o['rspamd']:
        P += [('smtpd_milters', 'inet:127.0.0.1:11332'), ('non_smtpd_milters', 'inet:127.0.0.1:11332'), ('milter_default_action', 'accept'),
              ('milter_protocol', '6'), ('milter_mail_macros', 'i {mail_addr} {client_addr} {client_name} {auth_authen}')]
    else:
        P += [('smtpd_milters', ''), ('non_smtpd_milters', '')]
    r = s['relais']
    if r['actif']:
        P += [('relayhost', '[%s]:%d' % (r['hote'], int(r['port'])))]
        # port 465 = SSL/TLS dès la connexion (« wrapper mode »), 587 = STARTTLS
        ssl_direct = int(r['port']) == 465
        P += [('smtp_tls_wrappermode', 'yes' if ssl_direct else 'no')]
        if r['utilisateur']:
            P += [('smtp_sasl_auth_enable', 'yes'), ('smtp_sasl_password_maps', 'hash:/etc/postfix/sasl_passwd'),
                  ('smtp_sasl_security_options', 'noanonymous'), ('smtp_sasl_tls_security_options', 'noanonymous'),
                  ('smtp_sasl_mechanism_filter', ''), ('smtp_tls_security_level', 'encrypt')]
        else:
            P += [('smtp_sasl_auth_enable', 'no'), ('smtp_tls_security_level', 'encrypt' if ssl_direct else 'may')]
    else:
        P += [('relayhost', ''), ('smtp_sasl_auth_enable', 'no'), ('smtp_tls_wrappermode', 'no'), ('smtp_tls_security_level', 'may')]
    return P


MASTER_PARAMS = ['syslog_name', 'smtpd_sasl_auth_enable', 'smtpd_tls_auth_only', 'smtpd_reject_unlisted_recipient', 'smtpd_client_restrictions',
                 'smtpd_relay_restrictions', 'milter_macro_daemon_name', 'smtpd_sender_login_maps', 'smtpd_sender_restrictions',
                 'smtpd_tls_security_level', 'smtpd_tls_wrappermode', 'smtpd_recipient_restrictions']


STANDARD = {'smtp': 25, 'smtps': 465, 'submission': 587}


def nom_service(cfg, cle):
    """Nom du service dans master.cf : nom standard sur le port standard, sinon le numéro de port (ex. 10587/inet)."""
    p = port(cfg, cle)
    return '%s/inet' % (cle if p == STANDARD[cle] else p)


def master(cfg):
    """[(service/type, ligne master.cf, [paramètres -o])] ; les anciens -o listés dans MASTER_PARAMS sont retirés avant."""
    s = cfg['serveur']
    base = ['syslog_name=postfix/%s', 'smtpd_sasl_auth_enable=yes', 'smtpd_tls_auth_only=yes', 'smtpd_reject_unlisted_recipient=no',
            'smtpd_client_restrictions=permit_sasl_authenticated,reject', 'smtpd_relay_restrictions=permit_sasl_authenticated,reject',
            'milter_macro_daemon_name=ORIGINATING']
    if s['anti_usurpation']:
        base += ['smtpd_sender_login_maps=' + sender_login_maps(cfg).replace(' ', ''), 'smtpd_sender_restrictions=reject_sender_login_mismatch,permit_sasl_authenticated']
    sub = [b % 'submission' if '%s' in b else b for b in base] + ['smtpd_tls_security_level=encrypt']
    sm = [b % 'smtps' if '%s' in b else b for b in base] + ['smtpd_tls_wrappermode=yes', 'smtpd_tls_security_level=encrypt']
    L = []
    for cle, params in (('smtp', []), ('submission', sub), ('smtps', sm)):
        nom = nom_service(cfg, cle)
        L.append((nom, '%s inet n - y - - smtpd' % nom.split('/')[0], params))
    return L


def master_a_retirer(cfg):
    """Services d'écoute SMTP à supprimer de master.cf (anciens ports)."""
    garder = {n for n, _, _ in master(cfg)}
    anciens = {'smtp/inet', 'submission/inet', 'smtps/inet'} | set(cfg['etat'].get('services_postfix') or [])
    return sorted(anciens - garder)


# ------------------------------------------------------------------ Rspamd, ClamAV
def rspamd(cfg):
    o, _ = cfg['options'], cfg['serveur']
    if not o['rspamd']:
        return []
    ent = '# Généré par MCIE Mail Server\n'
    f = []
    L = '/etc/rspamd/local.d/'
    f.append((L + 'worker-proxy.inc', ent + 'milter = yes;\ntimeout = 120s;\nupstream "local" {\n  default = yes;\n  self_scan = yes;\n}\nbind_socket = "127.0.0.1:11332";\n', 0o644, 'root', 'root'))
    f.append((L + 'redis.conf', ent + 'servers = "127.0.0.1";\n', 0o644, 'root', 'root'))
    act = 'reject = %.1f;\nadd_header = %.1f;\n' % (float(o['seuil_rejet']), float(o['seuil_ajout']))
    if o['greylist']:
        act += 'greylist = %.1f;\n' % max(1.0, float(o['seuil_ajout']) - 2)
    f.append((L + 'actions.conf', ent + act, 0o644, 'root', 'root'))
    f.append((L + 'greylist.conf', ent + 'enabled = %s;\n' % ('true' if o['greylist'] else 'false'), 0o644, 'root', 'root'))
    f.append((L + 'rbl.conf', ent + 'enabled = %s;\n' % ('true' if o['rbl'] else 'false'), 0o644, 'root', 'root'))
    f.append((L + 'milter_headers.conf', ent + 'use = ["x-spamd-result", "x-spam-level", "x-spam-status", "authentication-results"];\nauthenticated_headers = ["authentication-results"];\nextended_spam_headers = true;\n', 0o644, 'root', 'root'))
    sel = ''.join('%s %s\n' % (d['nom'], d.get('selecteur', 'mail')) for d in cfg['domaines'] if d['actif'])
    f.append((L + 'dkim_selectors.map', sel, 0o644, 'root', 'root'))
    f.append((L + 'dkim_signing.conf', ent + 'enabled = true;\npath = "%s/$domain.$selector.key";\nselector_map = "%sdkim_selectors.map";\nallow_username_mismatch = true;\nsign_authenticated = true;\nsign_local = true;\nuse_domain = "header";\ntry_fallback = false;\n' % (DKIM_DIR, L), 0o644, 'root', 'root'))
    aut, blo = cfg['listes']['autorises'], cfg['listes']['bloques']
    def carte(lst):
        return ''.join('%s\n' % x for x in lst if '@' in x), ''.join('%s\n' % x.lstrip('@') for x in lst if '@' not in x or x.startswith('@'))
    a_adr, a_dom = carte(aut)
    b_adr, b_dom = carte(blo)
    f += [(L + 'mc-allow-from.map', a_adr, 0o644, 'root', 'root'), (L + 'mc-allow-domain.map', a_dom, 0o644, 'root', 'root'),
          (L + 'mc-block-from.map', b_adr, 0o644, 'root', 'root'), (L + 'mc-block-domain.map', b_dom, 0o644, 'root', 'root')]
    mm = [ent]
    for nom, fic, filt, extra in (('MC_ALLOW_FROM', 'mc-allow-from.map', '', 'score = -20.0;'), ('MC_ALLOW_DOMAIN', 'mc-allow-domain.map', 'email:domain', 'score = -20.0;'),
                                  ('MC_BLOCK_FROM', 'mc-block-from.map', '', 'prefilter = true;\n  action = "reject";'), ('MC_BLOCK_DOMAIN', 'mc-block-domain.map', 'email:domain', 'prefilter = true;\n  action = "reject";')):
        mm.append('%s {\n  type = "from";\n  map = "%s%s";\n%s  symbol = "%s";\n  %s\n}\n' % (nom, L, fic, '  filter = "%s";\n' % filt if filt else '', nom, extra))
    # Vos propres domaines, signés DKIM valides : jamais classés en indésirables (MCIE 2.5.1)
    f.append((L + 'mc-own-domains.map', ''.join('%s\n' % d['nom'] for d in cfg['domaines'] if d['actif']), 0o644, 'root', 'root'))
    mm.append('MC_OWN_DOMAIN_DKIM {\n  type = "from";\n  filter = "email:domain";\n  map = "%smc-own-domains.map";\n  require_symbols = "R_DKIM_ALLOW";\n  symbol = "MC_OWN_DOMAIN_DKIM";\n  score = -10.0;\n}\n' % L)
    f.append((L + 'multimap.conf', '\n'.join(mm), 0o644, 'root', 'root'))
    # Messages envoyés par vos utilisateurs authentifiés : pas de greylisting ni de classement en indésirable
    f.append((L + 'settings.conf', ent + 'authenticated {\n  priority = high;\n  authenticated = yes;\n  apply {\n    groups_disabled = ["rbl", "spf"];\n    actions {\n      greylist = null;\n      "add header" = 30.0;\n      reject = 50.0;\n    }\n  }\n}\n', 0o644, 'root', 'root'))
    if o['clamav']:
        f.append((L + 'antivirus.conf', ent + 'clamav {\n  action = "reject";\n  scan_mime_parts = true;\n  symbol = "CLAM_VIRUS";\n  type = "clamav";\n  servers = "/run/clamav/clamd.ctl";\n}\n', 0o644, 'root', 'root'))
    return f


# ------------------------------------------------------------------ fail2ban, nftables
def fail2ban(cfg):
    if not cfg['options']['fail2ban']:
        return []
    # Le réseau local n'est jamais bloqué : sinon quelques essais ratés dans Outlook coupent l'accès depuis la maison pendant 1 h.
    ign = ' '.join(['127.0.0.1/8', '::1', '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', 'fe80::/10'] + cfg['serveur']['reseaux'] + cfg['pare_feu']['admin_reseaux'])
    txt = ('# Généré par MCIE Mail Server\n[DEFAULT]\nbackend = systemd\nbantime = 1h\nfindtime = 10m\nmaxretry = 5\nignoreip = %s\n\n'
           '[postfix]\nenabled = true\nmode = aggressive\nport = %s\n'
           'journalmatch = SYSLOG_IDENTIFIER=postfix/smtpd + SYSLOG_IDENTIFIER=postfix/submission/smtpd + SYSLOG_IDENTIFIER=postfix/smtps/smtpd\n\n'
           '[dovecot]\nenabled = true\nport = %s\njournalmatch = _SYSTEMD_UNIT=dovecot.service\n') % (
        ign, ','.join(str(port(cfg, k)) for k in ('smtp', 'smtps', 'submission')), ','.join(str(port(cfg, k)) for k in ('imaps', 'sieve')))
    return [('/etc/fail2ban/jail.d/mc-email.local', txt, 0o644, 'root', 'root')]


def nft(cfg):
    pf, s = cfg['pare_feu'], cfg['serveur']  # noqa
    v4 = [x for x in pf['admin_reseaux'] if ':' not in x]
    v6 = [x for x in pf['admin_reseaux'] if ':' in x]
    ports = [port(cfg, k) for k in ('smtp', 'smtps', 'submission', 'imaps', 'http', 'https', 'webmail')] + ([port(cfg, 'sieve')] if cfg['options']['sieve'] else [])
    L = ['#!/usr/sbin/nft -f', '# Généré par MCIE Mail Server : table dédiée, sans toucher aux autres tables (fail2ban).',
         'table inet mc_email', 'delete table inet mc_email', 'table inet mc_email {', '  chain input {',
         '    type filter hook input priority 0; policy drop;', '    iif lo accept', '    ct state established,related accept', '    ct state invalid drop',
         '    meta l4proto { icmp, ipv6-icmp } accept', '    tcp dport { %s } accept' % ', '.join(str(p) for p in ports)]
    admin = (pf['ssh_port'], port(cfg, 'admin'))
    if v4 or v6:
        for p in admin:
            if v4:
                L.append('    tcp dport %d ip saddr { %s } accept' % (p, ', '.join(v4)))
            if v6:
                L.append('    tcp dport %d ip6 saddr { %s } accept' % (p, ', '.join(v6)))
    else:
        for p in admin:
            L.append('    tcp dport %d accept' % p)
    L += ['  }', '}', '']
    return '\n'.join(L)


def pare_feu_fichiers(cfg):
    if not cfg['options']['pare_feu']:
        return []
    return [('/etc/nftables.conf', nft(cfg), 0o755, 'root', 'root')]


def tous_fichiers(cfg):
    """Tous les fichiers gérés : [(chemin, contenu, mode, propriétaire, groupe)]."""
    return dovecot(cfg) + postfix_fichiers(cfg) + sieve(cfg) + rspamd(cfg) + fail2ban(cfg)


# ------------------------------------------------------------------ fichiers publics (port HTTPS public)
def autoconfig_xml(cfg, d):
    h = cfg['serveur']['hostname'] or 'mail.exemple.fr'
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<clientConfig version="1.1">\n  <emailProvider id="%s">\n    <domain>%s</domain>\n'
            '    <displayName>Messagerie %s</displayName>\n    <displayShortName>%s</displayShortName>\n'
            '    <incomingServer type="imap">\n      <hostname>%s</hostname>\n      <port>%d</port>\n      <socketType>SSL</socketType>\n'
            '      <authentication>password-cleartext</authentication>\n      <username>%%EMAILADDRESS%%</username>\n    </incomingServer>\n'
            '    <outgoingServer type="smtp">\n      <hostname>%s</hostname>\n      <port>%d</port>\n      <socketType>SSL</socketType>\n'
            '      <authentication>password-cleartext</authentication>\n      <username>%%EMAILADDRESS%%</username>\n    </outgoingServer>\n'
            '    <outgoingServer type="smtp">\n      <hostname>%s</hostname>\n      <port>%d</port>\n      <socketType>STARTTLS</socketType>\n'
            '      <authentication>password-cleartext</authentication>\n      <username>%%EMAILADDRESS%%</username>\n    </outgoingServer>\n'
            '  </emailProvider>\n</clientConfig>\n') % (d, d, d, d, h, port(cfg, 'imaps'), h, port(cfg, 'smtps'), h, port(cfg, 'submission'))


def mta_sts(cfg):
    return 'version: STSv1\nmode: testing\nmx: %s\nmax_age: 604800\n' % (cfg['serveur']['hostname'] or 'mail.exemple.fr')
