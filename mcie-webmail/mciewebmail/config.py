# -*- coding: utf-8 -*-
"""Configuration de MCIE Webmail : /etc/mcie-webmail/config.json, complétée automatiquement par MCIE Mail Server."""
import json, os

RACINE = os.environ.get('MCIEWM_ROOT', '')
FICHIER = RACINE + '/etc/mcie-webmail/config.json'
DONNEES = RACINE + '/var/lib/mcie-webmail'
MCIE = RACINE + '/etc/mc-email-admin/config.json'

DEFAUT = {
    'titre': 'MCIE Webmail',
    'port': 10445,
    'ecoute': '0.0.0.0',
    'imap': {'hote': '127.0.0.1', 'port': 10993, 'securite': 'ssl', 'verifier_cert': False},
    'smtp': {'hote': '127.0.0.1', 'port': 10587, 'securite': 'starttls', 'verifier_cert': False},
    'sieve': {'hote': '127.0.0.1', 'port': 4190},
    'domaines': [],
    'nom_serveur': '',
    'session_min': 30,
    'taille_max_mo': 25,
    'images_distantes': False,
    'cert': RACINE + '/etc/mc-email-admin/web.crt',
    'cle': RACINE + '/etc/mc-email-admin/web.key',
    'certificat': 'mcie',   # 'mcie' : même certificat TLS que la messagerie de MCIE Mail Server ; 'fichiers' : cert / cle ci-dessus
}


def certificat_mcie(m):
    """Certificat de la messagerie de MCIE Mail Server (Postfix / Dovecot), ou None s'il n'est pas lisible."""
    s = m.get('serveur', {})
    if s.get('tls') == 'letsencrypt' and s.get('hostname'):
        c = (RACINE + '/etc/letsencrypt/live/%s/fullchain.pem' % s['hostname'], RACINE + '/etc/letsencrypt/live/%s/privkey.pem' % s['hostname'])
    elif s.get('tls') == 'fichier' and s.get('cert') and s.get('cle'):
        c = (RACINE + s['cert'], RACINE + s['cle'])
    else:
        return None   # auto-signé : on garde le certificat du portail (web.crt)
    return c if all(os.access(x, os.R_OK) for x in c) else None


def _fusion(base, sur):
    r = dict(base)
    for k, v in (sur or {}).items():
        r[k] = _fusion(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return r


def depuis_mcie(cfg):
    """Reprend ports, nom du serveur et domaines de MCIE Mail Server (s'il est installé sur la même machine)."""
    try:
        m = json.load(open(MCIE, encoding='utf-8'))
    except (OSError, ValueError):
        return cfg
    p = m.get('ports', {})
    cfg['imap']['port'] = int(p.get('imaps') or 10993)
    cfg['imap']['securite'] = 'ssl'
    cfg['smtp']['port'] = int(p.get('submission') or 10587)
    cfg['smtp']['securite'] = 'starttls'
    cfg['port'] = int(p.get('webmail') or cfg['port'])
    cfg['sieve']['port'] = int(p.get('sieve') or 4190)
    cfg['nom_serveur'] = m.get('serveur', {}).get('hostname', '') or cfg['nom_serveur']
    cfg['domaines'] = [d['nom'] for d in m.get('domaines', []) if d.get('actif', True)] or cfg['domaines']
    cfg['taille_max_mo'] = int(m.get('serveur', {}).get('taille_max_mo') or cfg['taille_max_mo'])
    if cfg.get('certificat', 'mcie') == 'mcie':
        c = certificat_mcie(m)
        if c:
            cfg['cert'], cfg['cle'] = c
    return cfg


def charger():
    try:
        perso = json.load(open(FICHIER, encoding='utf-8'))
    except (OSError, ValueError):
        perso = {}
    cfg = _fusion(DEFAUT, perso)
    if perso.get('suivre_mcie', True):
        cfg = depuis_mcie(cfg)
    return cfg


def enregistrer(cfg):
    os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
    tmp = FICHIER + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FICHIER)
