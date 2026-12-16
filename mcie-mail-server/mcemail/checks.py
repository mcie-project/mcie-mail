# -*- coding: utf-8 -*-
"""MCIE Mail Server : état, statistiques, diagnostics, DNS."""
import json, os, re, shutil, smtplib, socket, time

from . import gen
from .apply import dkim_public
from .core import P, lire, pkg_installe, port, run, svc_etat


def debian_version():
    t = lire('/etc/os-release')
    m = re.search(r'^VERSION_ID="?(\d+)', t, re.M)
    n = re.search(r'^PRETTY_NAME="?([^"\n]+)', t, re.M)
    return (int(m.group(1)) if m else 0), (n.group(1) if n else 'inconnu')


def services(cfg):
    o = cfg['options']
    L = [('postfix', 'Postfix (SMTP)'), ('dovecot', 'Dovecot (IMAP)')]
    if o['rspamd']:
        L += [('rspamd', 'Rspamd (antispam)'), ('redis-server', 'Redis (base d\'Rspamd)')]
    if o['clamav']:
        L.append(('clamav-daemon', 'ClamAV (antivirus)'))
    if o['fail2ban']:
        L.append(('fail2ban', 'fail2ban'))
    if o['pare_feu']:
        L.append(('nftables', 'nftables (pare-feu)'))
    return [(u, lib, svc_etat(u)) for u, lib in L]


def port_ouvert(p):
    try:
        with socket.create_connection(('127.0.0.1', p), timeout=1):
            return True
    except OSError:
        return False


def ecouteurs():
    """{port: processus} des ports TCP en écoute (ss)."""
    rc, out = run(['ss', '-ltnpH'], ro=True, timeout=10)
    res = {}
    for l in out.splitlines() if rc == 0 else []:
        m = re.search(r':(\d+)\s+\S+:\*?\S*\s*(?:users:\(\("([^"]+)")?', l)
        if m:
            res.setdefault(int(m.group(1)), m.group(2) or '?')
    return res


def cause_port_ferme(cfg, p, etats=None):
    """Explique pourquoi un port de messagerie ne répond pas, avec l'action à faire."""
    etats = etats or {u: et for u, _, et in services(cfg)}
    svc = 'dovecot' if p in (port(cfg, 'imaps'), port(cfg, 'sieve')) else 'postfix'
    if not pkg_installe(svc if svc == 'postfix' else 'dovecot-core'):
        return '%s n\'est pas installé : page « Installation », puis « Appliquer »' % svc.capitalize()
    if not cfg['etat'].get('applique_le'):
        return 'configuration jamais appliquée : ouvrez « Appliquer »'
    if etats.get(svc) != 'active':
        return '%s est arrêté (%s) : ouvrez « Appliquer » ou lancez « systemctl restart %s » ; détail dans « Journaux »' % (svc.capitalize(), etats.get(svc, '?'), svc)
    autre = ecouteurs().get(p)
    if autre:
        return 'le port est déjà pris par « %s » : choisissez un autre port dans « Réglages et TLS »' % autre
    return 'le service tourne mais n\'écoute pas sur ce port (ports modifiés depuis la dernière application ?) : ouvrez « Appliquer »'


def ports_a_jour(cfg):
    """False si master.cf ne contient pas les services SMTP sur les ports configurés (configuration à réappliquer)."""
    rc, out = run(['postconf', '-M'], ro=True, timeout=10)
    if rc != 0:
        return True
    from .gen import master
    noms = {l.split()[0] for l in out.splitlines() if l.strip()}
    return all(n.split('/')[0] in noms for n, _, _ in master(cfg))


def ports(cfg):
    L = [(port(cfg, 'smtp'), 'SMTP (réception)'), (port(cfg, 'smtps'), 'SMTP SSL (envoi)'), (port(cfg, 'submission'), 'SMTP STARTTLS (envoi)'),
         (port(cfg, 'imaps'), 'IMAPS')]
    if cfg['options']['sieve']:
        L.append((port(cfg, 'sieve'), 'ManageSieve'))
    return [(p, n, port_ouvert(p)) for p, n in L]


def ressources():
    try:
        charge = os.getloadavg()[0]
    except OSError:
        charge = 0.0
    mem = {}
    for l in lire('/proc/meminfo').splitlines():
        k, _, v = l.partition(':')
        mem[k] = int(re.sub(r'\D', '', v) or 0)
    total, dispo = mem.get('MemTotal', 0), mem.get('MemAvailable', 0)
    chemin = P('/var/mail') if os.path.isdir(P('/var/mail')) else '/'
    du = shutil.disk_usage(chemin)
    return {'charge': charge, 'mem_pct': round(100 * (total - dispo) / total) if total else 0,
            'disque_pct': round(100 * du.used / du.total) if du.total else 0, 'disque_libre_go': round(du.free / 1e9, 1)}


def journal(unites, n=300, depuis=None):
    cmd = ['journalctl', '-n', str(n), '--no-pager', '-o', 'short-iso']
    for u in unites:
        cmd += ['-u', u]
    if depuis:
        cmd += ['--since', depuis]
    rc, out = run(cmd, ro=True, timeout=30)
    if rc != 0 and os.path.exists(P('/var/log/mail.log')):
        rc, out = run(['tail', '-n', str(n), P('/var/log/mail.log')], ro=True)
    return out if rc == 0 else ''


UNITES_MAIL = ['postfix@-', 'postfix', 'dovecot', 'rspamd', 'clamav-daemon', 'fail2ban']


def stats_24h():
    t = journal(['postfix@-', 'postfix', 'dovecot', 'rspamd'], n=60000, depuis='24 hours ago')
    c = {'envoyes': len(re.findall(r'status=sent', t)), 'differes': len(re.findall(r'status=deferred', t)), 'rebonds': len(re.findall(r'status=bounced', t)),
         'rejets': len(re.findall(r'NOQUEUE: reject', t)), 'connexions': len(re.findall(r'imap-login: Login:', t)),
         'echecs_auth': len(re.findall(r'auth failed|authentication failure|SASL \w+ authentication failed', t)),
         'spam': len(re.findall(r'(?i)action=(?:reject|add header|rewrite subject)|X-Spam: Yes', t))}
    return c


def file_attente():
    rc, out = run(['postqueue', '-j'], ro=True, timeout=15)
    msgs = []
    for l in out.splitlines():
        try:
            msgs.append(json.loads(l))
        except ValueError:
            pass
    return rc, out, msgs


# ------------------------------------------------------------------ DNS
RESOLVEURS_SECOURS = ['1.1.1.1', '9.9.9.9']
DNS_REPLI = {'utilise': ''}


def _dig1(typ, nom, serveur):
    cmd = ['dig', '+short', '+time=3', '+tries=1', typ, nom] + (['@' + serveur] if serveur else [])
    rc, out = run(cmd, ro=True, timeout=12)
    lignes = [l.strip() for l in out.splitlines() if l.strip()]
    if rc != 0 or any(l.startswith(';;') or 'connection timed out' in l for l in lignes):
        return None
    return [l for l in lignes if not l.startswith(';')]


def dig(typ, nom, serveur=None, court=True):
    """Liste des réponses ; [] si aucune ; None si aucun résolveur ne répond.
    Si le résolveur du serveur échoue, essaie des résolveurs publics."""
    r = _dig1(typ, nom, serveur)
    if r is not None or serveur:
        return r
    for s in RESOLVEURS_SECOURS:
        r = _dig1(typ, nom, s)
        if r is not None:
            DNS_REPLI['utilise'] = s
            return r
    return None


def ip_publique():
    r = dig('A', 'myip.opendns.com', 'resolver1.opendns.com')
    return (r or [''])[0].strip('"')


def enregistrements(cfg, d, ip='IP_PUBLIQUE'):
    """Enregistrements attendus pour un domaine : [(type, nom, valeur, cle)]."""
    h = cfg['serveur']['hostname']
    nom = d['nom']
    sel = d.get('selecteur', 'mail')
    pub = dkim_public(nom, sel)
    spf = 'v=spf1 mx%s -all' % (' ' + cfg['serveur']['spf_extra'].strip() if cfg['serveur']['spf_extra'].strip() else '')
    return [('MX', nom, '10 %s.' % h, 'mx'), ('TXT', nom, spf, 'spf'),
            ('TXT', '%s._domainkey.%s' % (sel, nom), pub or '(clé non générée : page « Domaines »)', 'dkim'),
            ('TXT', '_dmarc.' + nom, 'v=DMARC1; p=quarantine; rua=mailto:postmaster@%s; adkim=r; aspf=r' % nom, 'dmarc'),
            ('TXT', '_mta-sts.' + nom, 'v=STSv1; id=%s' % time.strftime('%Y%m%d'), 'mtasts'),
            ('TXT', '_smtp._tls.' + nom, 'v=TLSRPTv1; rua=mailto:postmaster@' + nom, 'tlsrpt'),
            ('SRV', '_submissions._tcp.' + nom, '0 1 %d %s.' % (port(cfg, 'smtps'), h), 'srv'), ('SRV', '_imaps._tcp.' + nom, '0 1 %d %s.' % (port(cfg, 'imaps'), h), 'srv'),
            ('SRV', '_imap._tcp.' + nom, '0 0 0 .', 'srv'), ('SRV', '_submission._tcp.' + nom, '0 0 0 .', 'srv')]


def verifier_dns(cfg, d):
    """Compare le DNS public aux enregistrements attendus : [(statut, texte)]."""
    h = cfg['serveur']['hostname']
    nom = d['nom']
    sel = d.get('selecteur', 'mail')
    res = []
    DNS_REPLI['utilise'] = ''
    mx = dig('MX', nom)
    if mx is None:
        return [('warn', 'DNS injoignable : le résolveur du serveur (voir /etc/resolv.conf) et les résolveurs publics ne répondent pas, ou « dig » est absent (paquet bind9-dnsutils). Vérifiez le DNS du serveur et sa connexion Internet.')]
    if DNS_REPLI['utilise']:
        res.append(('warn', 'Le résolveur DNS du serveur ne répond pas : vérification faite via %s. Corrigez /etc/resolv.conf du serveur.' % DNS_REPLI['utilise']))
    res.append(('ok' if any(h in m for m in mx) else 'ko', 'MX : %s' % (', '.join(mx) or 'introuvable')))
    spf = [t for t in (dig('TXT', nom) or []) if 'v=spf1' in t]
    res.append(('ok' if spf else 'ko', 'SPF : %s' % (spf[0] if spf else 'aucun enregistrement v=spf1')))
    dk = ''.join(dig('TXT', '%s._domainkey.%s' % (sel, nom)) or []).replace('" "', '').replace('"', '')
    pub = dkim_public(nom, sel).replace(' ', '')
    p = re.search(r'p=([A-Za-z0-9+/=]+)', pub)
    if not dk:
        res.append(('ko', 'DKIM : enregistrement %s._domainkey absent' % sel))
    elif p and p.group(1)[:40] in dk.replace(' ', ''):
        res.append(('ok', 'DKIM : la clé publiée correspond à celle du serveur'))
    else:
        res.append(('warn', 'DKIM : un enregistrement existe mais diffère de la clé du serveur'))
    dm = [t for t in (dig('TXT', '_dmarc.' + nom) or []) if 'v=DMARC1' in t]
    res.append(('ok' if dm else 'warn', 'DMARC : %s' % (dm[0] if dm else 'absent (recommandé)')))
    return res


def dnsbl(ip):
    if not re.match(r'^\d+\.\d+\.\d+\.\d+$', ip or ''):
        return []
    rev = '.'.join(reversed(ip.split('.')))
    out = []
    for zone in ('zen.spamhaus.org', 'bl.spamcop.net', 'b.barracudacentral.org', 'dnsbl.sorbs.net'):
        r = dig('A', '%s.%s' % (rev, zone))
        listed = bool(r) and any(x.startswith('127.') for x in r)
        out.append((zone, listed, r))
    return out


# ------------------------------------------------------------------ certificat
def cert_info(cfg):
    cert, _ = gen.chemins_tls(cfg)
    rc, out = run(['openssl', 'x509', '-in', P(cert), '-noout', '-enddate', '-subject', '-ext', 'subjectAltName'], ro=True, timeout=10)
    if rc != 0:
        return None
    m = re.search(r'notAfter=(.+)', out)
    jours = None
    if m:
        try:
            jours = int((time.mktime(time.strptime(m.group(1).strip(), '%b %d %H:%M:%S %Y %Z')) - time.time()) // 86400)
        except ValueError:
            jours = None
    noms = re.findall(r'DNS:([^,\s]+)', out)
    return {'jours': jours, 'noms': noms, 'sujet': (re.search(r'subject=(.+)', out) or [None, ''])[1]}


# ------------------------------------------------------------------ diagnostic complet
def test_relais_ouvert(cfg):
    try:
        with smtplib.SMTP('127.0.0.1', port(cfg, 'smtp'), timeout=8) as s:
            s.ehlo('test.local')
            s.mail('<test@exemple-externe.invalid>')
            code, _ = s.rcpt('<test@exemple-destination.invalid>')
            return code
    except Exception:  # noqa
        return None


def test_port25_sortant():
    try:
        with socket.create_connection(('gmail-smtp-in.l.google.com', 25), timeout=6) as s:
            return 'banner' if s.recv(100).startswith(b'220') else 'autre'
    except OSError:
        return None


def diagnostic(cfg):
    """Retourne [(statut, titre, détail)] ; statut ok|warn|ko."""
    L = []
    ver, nom_os = debian_version()
    L.append(('ok' if ver == 13 else 'warn', 'Système', '%s%s' % (nom_os, '' if ver == 13 else ' (cette version est prévue pour Debian 13)')))
    dv = gen.dovecot_version()
    L.append(('ok' if dv[:2] >= (2, 4) else 'ko', 'Dovecot', 'version %d.%d.%d' % dv + ('' if dv[:2] >= (2, 4) else ' : Dovecot 2.4 requis')))
    h = cfg['serveur']['hostname']
    ip = ip_publique()
    L.append(('ok' if ip else 'warn', 'Adresse IP publique', ip or 'non détectée (accès DNS sortant bloqué ?)'))
    if h:
        a = dig('A', h)
        if a is None:
            L.append(('warn', 'DNS', 'outil dig indisponible'))
        else:
            L.append(('ok' if ip and ip in a else ('warn' if a else 'ko'), 'Enregistrement A de %s' % h, ', '.join(a) or 'introuvable'))
            if ip:
                ptr = [x.rstrip('.') for x in (dig('-x', ip) or [])]
                if h in ptr:
                    L.append(('ok', 'DNS inverse (PTR)', ', '.join(ptr)))
                else:
                    conseil = ('Free : Espace Abonné › Ma Freebox › « Personnaliser mon reverse DNS », indiquez %s' % h
                               if any('proxad.net' in x or 'free.fr' in x for x in ptr) else 'demandez à votre fournisseur d\'accès de l\'associer à %s' % h)
                    L.append(('ko', 'DNS inverse (PTR)', '%s — doit être %s : %s' % (', '.join(ptr) or 'absent', h, conseil)))
    for _, lib, et in services(cfg):
        L.append(('ok' if et == 'active' else 'ko', lib, et))
    etats = {u: et for u, _, et in services(cfg)}
    for p, lib, ouvert in ports(cfg):
        L.append(('ok' if ouvert else 'ko', 'Port %d' % p, lib + (' : ouvert' if ouvert else ' : fermé — ' + cause_port_ferme(cfg, p, etats))))
    ci = cert_info(cfg)
    if ci is None:
        L.append(('ko', 'Certificat TLS', 'illisible'))
    else:
        etat = 'ok'
        if ci['jours'] is not None and ci['jours'] < 14:
            etat = 'ko'
        elif ci['jours'] is not None and ci['jours'] < 30:
            etat = 'warn'
        if h and ci['noms'] and h not in ci['noms'] and not any(n.startswith('*.') and h.endswith(n[1:]) for n in ci['noms']):
            etat = 'warn'
        L.append((etat, 'Certificat TLS', 'expire dans %s jours ; noms : %s' % (ci['jours'], ', '.join(ci['noms']) or ci['sujet'])))
        if cfg['serveur']['tls'] == 'snakeoil':
            L.append(('warn', 'Certificat auto-signé', 'les autres serveurs et les clients ne lui feront pas confiance : utilisez Let\'s Encrypt'))
    code = test_relais_ouvert(cfg)
    if code is None:
        L.append(('warn', 'Test de relais ouvert', 'Postfix injoignable'))
    else:
        L.append(('ok' if 500 <= code < 600 or 400 <= code < 500 else 'ko', 'Test de relais ouvert', 'réponse %d : %s' % (code, 'refusé (correct)' if code >= 400 else 'ACCEPTÉ : serveur ouvert à tous !')))
    p25 = test_port25_sortant()
    L.append(('ok' if p25 else 'warn', 'Port 25 sortant', 'joignable' if p25 else
              'bloqué : chez Free, Espace Abonné › Ma Freebox › « Blocage du protocole SMTP sortant » (désactiver puis redémarrer la box), sinon utilisez un relais SMTP dans « Réglages et TLS »'))
    if port(cfg, 'smtp') != 25:
        L.append(('warn', 'Réception sur le port %d' % port(cfg, 'smtp'), 'les autres serveurs de messagerie envoient toujours sur le port 25 : '
                  'votre box ou routeur doit rediriger le port 25 public vers le port %d de ce serveur' % port(cfg, 'smtp')))
    for d in cfg['domaines']:
        if d['actif'] and cfg['options']['rspamd']:
            L.append(('ok' if dkim_public(d['nom'], d.get('selecteur', 'mail')) else 'warn', 'Clé DKIM %s' % d['nom'], 'présente' if dkim_public(d['nom'], d.get('selecteur', 'mail')) else 'à générer'))
    r = ressources()
    L.append(('ok' if r['disque_pct'] < 85 else 'ko', 'Espace disque', '%d %% utilisé, %s Go libres' % (r['disque_pct'], r['disque_libre_go'])))
    _, _, msgs = file_attente()
    L.append(('ok' if len(msgs) < 20 else 'warn', 'File d\'attente', '%d message(s)' % len(msgs)))
    return L


def suivi(requete, n=2000):
    """Recherche d'une adresse, d'un identifiant de file ou d'une IP dans les journaux."""
    t = journal(UNITES_MAIL, n=n)
    q = requete.lower()
    return [l for l in t.splitlines() if q in l.lower()][-300:]
