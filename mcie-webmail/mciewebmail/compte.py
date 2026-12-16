# -*- coding: utf-8 -*-
"""Comptes liés à l'annuaire Synology (MCIE Mail Server, liaison « mail2 ») : appel de l'API interne de MCIE Mail Server
(127.0.0.1, clé partagée) pour la résolution des identifiants, la première connexion, le mot de passe oublié,
la définition et le changement du mot de passe. Le webmail ne détient ni le compte d'écriture de l'annuaire ni les jetons."""
import json
import time
import urllib.error
import urllib.request

from . import config

CLE = config.RACINE + '/etc/mc-email-admin/interne.cle'
_cache = {'t': 0, 'liaison': False}


def _port():
    try:
        m = json.load(open(config.MCIE, encoding='utf-8'))
        return int((m.get('ports') or {}).get('interne') or 10998)
    except (OSError, ValueError):
        return 10998


def api(chemin, donnees=None, delai=20):
    try:
        cle = open(CLE, encoding='ascii').read().strip()
    except OSError:
        return {'ok': False, 'msg': 'MCIE Mail Server injoignable (clé interne absente).', 'indisponible': True}
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (_port(), chemin), data=json.dumps(donnees or {}).encode('utf-8'),
                                 headers={'Content-Type': 'application/json', 'X-MCIE-Cle': cle}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            return json.loads(r.read().decode('utf-8'))
    except (urllib.error.URLError, OSError, ValueError) as ex:
        return {'ok': False, 'msg': 'MCIE Mail Server injoignable (%s).' % ex, 'indisponible': True}


def liaison_active():
    """Les liens « Première connexion » / « Mot de passe oublié » ne s'affichent que si la liaison est active (cache 60 s)."""
    if time.time() - _cache['t'] > 60:
        r = api('/etat', delai=5)
        _cache.update(t=time.time(), liaison=bool(r.get('ok') and r.get('liaison')))
    return _cache['liaison']


def resoudre(identifiant):
    r = api('/resoudre', {'identifiant': identifiant}, delai=10)
    return r if r.get('ok') else None


def demander(nature, identifiant, ip):
    return api('/demander', {'type': nature, 'identifiant': identifiant, 'ip': ip})


def jeton(j):
    r = api('/jeton', {'jeton': j}, delai=10)
    return r.get('info') if r.get('ok') else None


def definir(j, mdp, mdp2, ip):
    return api('/definir', {'jeton': j, 'mdp': mdp, 'mdp2': mdp2, 'ip': ip})


def changer(identifiant, ancien, nouveau, nouveau2, ip):
    return api('/changer', {'identifiant': identifiant, 'ancien': ancien, 'nouveau': nouveau, 'nouveau2': nouveau2, 'ip': ip})
