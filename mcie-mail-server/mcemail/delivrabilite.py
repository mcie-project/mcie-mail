# -*- coding: utf-8 -*-
"""MCIE Mail Server : délivrabilité (vos messages arrivent en « Boîte de réception », pas en « Indésirables »).

Les grands fournisseurs (Gmail, iCloud, Outlook.com, Orange, Free…) classent en indésirables un message dont :
- le domaine n'autorise pas, dans son SPF, l'adresse IP qui envoie ;
- la signature DKIM est absente ou ne correspond pas à la clé publiée ;
- le domaine n'a pas de politique DMARC ;
- l'adresse IP n'a pas de DNS inverse (PTR) au nom du serveur, ou figure sur une liste noire.
Ce module vérifie chaque point et donne la correction exacte à faire.
"""
import re
import socket

from . import checks
from .apply import dkim_public


def _spf_mecanismes(spf):
    return [m for m in (spf or '').split()[1:] if not re.match(r'^[~?+-]?all$', m) and not m.startswith('redirect=')]


def spf_recommande(cfg, d, ip, actuel=''):
    """SPF qui autorise ce serveur ET garde les autorisations existantes (hébergeur du site, relais)."""
    h = cfg['serveur']['hostname']
    meca = ['mx', 'a:%s' % h]
    if ip and re.match(r'^\d+\.\d+\.\d+\.\d+$', ip):
        meca.append('ip4:%s' % ip)
    for m in _spf_mecanismes(actuel) + (cfg['serveur'].get('spf_extra') or '').split():
        if m not in meca:
            meca.append(m)
    return 'v=spf1 %s ~all' % ' '.join(meca)


def dmarc_recommande(d):
    return 'v=DMARC1; p=none; rua=mailto:postmaster@%s; adkim=r; aspf=r; pct=100' % d['nom']


def _resout(nom):
    r = [x for x in (checks.dig('A', nom) or []) if re.match(r'^\d+\.\d+\.\d+\.\d+$', x)]
    if r:
        return sorted(set(r))
    try:
        return sorted({x[4][0] for x in socket.getaddrinfo(nom, None, socket.AF_INET)})
    except Exception:
        return []


def spf_autorise(spf, ip, h, mx_hotes):
    """L'IP publique est-elle autorisée par le SPF publié ? (mécanismes simples ip4, a, mx, include)."""
    if not spf or not ip:
        return None
    for m in _spf_mecanismes(spf):
        m = m.lstrip('+')
        if m == 'ip4:' + ip or (m.startswith('ip4:') and '/' in m and _dans(ip, m[4:])):
            return True
        if m.startswith('a:') and ip in _resout(m[2:]):
            return True
        if m == 'mx' and any(ip in _resout(x) for x in mx_hotes):
            return True
        if m.startswith('include:'):
            sous = [t for t in (checks.dig('TXT', m[8:]) or []) if 'v=spf1' in t]
            if sous and spf_autorise(sous[0], ip, h, []):
                return True
    return False


def _dans(ip, cidr):
    try:
        import ipaddress
        return ipaddress.ip_address(ip) in ipaddress.ip_network(cidr, strict=False)
    except ValueError:
        return False


def bilan(cfg, d, ip=None):
    """[(statut ok|warn|ko, point, constat, correction)] pour un domaine."""
    h = cfg['serveur']['hostname']
    nom = d['nom']
    sel = d.get('selecteur', 'mail')
    ip = ip if ip is not None else checks.ip_publique()
    R = []
    mx = checks.dig('MX', nom)
    if mx is None:
        return [('warn', 'DNS', 'le serveur ne peut pas interroger le DNS public', 'vérifiez sa connexion Internet et /etc/resolv.conf')]
    mx_hotes = [x.split()[-1].rstrip('.') for x in mx]
    if any(x == h for x in mx_hotes):
        R.append(('ok', 'MX (réception)', ', '.join(mx), ''))
    else:
        R.append(('ko', 'MX (réception)', '%s — le courrier pour %s arrive chez un autre serveur, pas ici' % (', '.join(mx) or 'absent', nom),
                  'chez votre hébergeur DNS, remplacez le MX par « 10 %s. » (supprimez l\'ancien MX)' % h))
    a = _resout(h)
    if ip and ip in a:
        R.append(('ok', 'Nom du serveur (A)', '%s → %s' % (h, ip), ''))
    else:
        R.append(('ko', 'Nom du serveur (A)', '%s → %s (IP publique actuelle : %s)' % (h, ', '.join(a) or 'introuvable', ip or '?'),
                  'créez/corrigez l\'enregistrement A « %s » → %s' % (h.split('.')[0], ip or 'IP publique')))
    spfs = [t.strip('"') for t in (checks.dig('TXT', nom) or []) if 'v=spf1' in t]
    reco = spf_recommande(cfg, d, ip, spfs[0] if spfs else '')
    if len(spfs) > 1:
        R.append(('ko', 'SPF', 'plusieurs enregistrements SPF (invalide)', 'n\'en gardez qu\'un : %s' % reco))
    elif not spfs:
        R.append(('ko', 'SPF', 'absent', 'TXT sur « %s » : %s' % (nom, reco)))
    else:
        ok = spf_autorise(spfs[0], ip, h, mx_hotes)
        if ok:
            R.append(('ok', 'SPF', spfs[0], ''))
        else:
            R.append(('ko', 'SPF', '%s — n\'autorise PAS ce serveur (%s) : les messages partent en indésirables' % (spfs[0], ip or '?'),
                      'remplacez le TXT par : %s' % reco))
    dk = ''.join(checks.dig('TXT', '%s._domainkey.%s' % (sel, nom)) or []).replace('" "', '').replace('"', '').replace(' ', '')
    pub = dkim_public(nom, sel)
    p = re.search(r'p=([A-Za-z0-9+/=]+)', (pub or '').replace(' ', ''))
    if not pub:
        R.append(('ko', 'DKIM (signature)', 'clé non générée', 'Domaines › Générer la clé DKIM, puis publiez-la'))
    elif not dk:
        R.append(('ko', 'DKIM (signature)', 'clé absente du DNS', 'TXT sur « %s._domainkey » : %s' % (sel, pub)))
    elif p and p.group(1)[:40] in dk:
        R.append(('ok', 'DKIM (signature)', 'la clé publiée correspond', ''))
    else:
        R.append(('ko', 'DKIM (signature)', 'la clé publiée ne correspond pas à celle du serveur', 'remplacez le TXT « %s._domainkey » par : %s' % (sel, pub)))
    dm = [t.strip('"') for t in (checks.dig('TXT', '_dmarc.' + nom) or []) if 'v=DMARC1' in t]
    if dm:
        R.append(('ok', 'DMARC', dm[0], ''))
    else:
        R.append(('ko', 'DMARC', 'absent — Gmail, Yahoo, iCloud classent souvent en indésirables', 'TXT sur « _dmarc » : %s' % dmarc_recommande(d)))
    if ip:
        ptr = [x.rstrip('.') for x in (checks.dig('-x', ip) or [])]
        if h in ptr:
            R.append(('ok', 'DNS inverse (PTR)', ', '.join(ptr), ''))
        else:
            free = any('proxad.net' in x or 'free.fr' in x for x in ptr)
            R.append(('ko', 'DNS inverse (PTR)', '%s au lieu de %s' % (', '.join(ptr) or 'absent', h),
                      'Free : espace abonné › Ma Freebox › « Personnaliser mon reverse DNS » → %s (IP fixe Full-Stack requise)' % h if free
                      else 'demandez à votre fournisseur d\'accès d\'associer %s à %s' % (ip, h)))
        # 127.255.255.x = refus du service de listes (résolveur public), pas une inscription
        listes = [z for z, lst, r in checks.dnsbl(ip) if lst and any(x.startswith('127.0.0.') for x in (r or []))]
        if listes:
            R.append(('ko', 'Listes noires', ', '.join(listes),
                      'adresse résidentielle listée : utilisez le relais authentifié de votre FAI (Serveur › Relais, port 465) ou demandez le retrait'))
        else:
            R.append(('ok', 'Listes noires', 'IP absente des listes consultées', ''))
    rel = cfg['serveur'].get('relais') or {}
    if rel.get('actif') and rel.get('hote'):
        R.append(('warn', 'Envoi par relais', '%s:%s' % (rel['hote'], rel.get('port')),
                  'le message part de l\'IP du relais : ajoutez son SPF (ex. « include:… » fourni par le relais) dans « Ajouts au SPF » ; '
                  'la signature DKIM de ce serveur reste valable et suffit à DMARC'))
    return R


def zone(cfg, d, ip=None):
    """Texte prêt à recopier dans l'interface DNS de l'hébergeur (Amen, OVH, Gandi…)."""
    h = cfg['serveur']['hostname']
    nom = d['nom']
    sel = d.get('selecteur', 'mail')
    ip = ip if ip is not None else checks.ip_publique()
    spfs = [t.strip('"') for t in (checks.dig('TXT', nom) or []) if 'v=spf1' in t]
    court = h[:-len(nom) - 1] if h.endswith('.' + nom) else h + '.'
    L = ['; MCIE Mail Server — zone DNS pour %s (sous-domaine = « Nom » chez l\'hébergeur)' % nom,
         '%-28s A     %s' % (court, ip or 'IP_PUBLIQUE'),
         '%-28s MX    10 %s.' % ('@', h),
         '%-28s TXT   "%s"' % ('@', spf_recommande(cfg, d, ip, spfs[0] if spfs else '')),
         '%-28s TXT   "%s"' % (sel + '._domainkey', dkim_public(nom, sel) or '(générez la clé DKIM)'),
         '%-28s TXT   "%s"' % ('_dmarc', dmarc_recommande(d))]
    return '\n'.join(L)
