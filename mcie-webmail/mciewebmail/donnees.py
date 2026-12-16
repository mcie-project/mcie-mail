# -*- coding: utf-8 -*-
"""Données personnelles de chaque utilisateur (réglages, contacts, calendrier, tâches), sur le serveur :
/var/lib/mcie-webmail/utilisateurs/<empreinte de l'adresse>/*.json (droits 600)."""
import hashlib, json, os, threading, uuid

from .config import DONNEES

_verrou = threading.RLock()
PREFS = {'nom': '', 'signature': '', 'par_page': 50, 'volet': 'droite', 'images_distantes': False, 'confirmer_suppression': True,
         'repondre_en_haut': True, 'accuse_lecture': False}


def dossier(utilisateur):
    h = hashlib.sha256(utilisateur.lower().encode()).hexdigest()[:32]
    d = os.path.join(DONNEES, 'utilisateurs', h)
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


def lire(utilisateur, nom, defaut):
    with _verrou:
        try:
            with open(os.path.join(dossier(utilisateur), nom + '.json'), encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return defaut


def ecrire(utilisateur, nom, valeur):
    with _verrou:
        f = os.path.join(dossier(utilisateur), nom + '.json')
        tmp = f + '.tmp'
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as h:
            json.dump(valeur, h, ensure_ascii=False, indent=1)
        os.replace(tmp, f)


def prefs(u):
    p = dict(PREFS)
    p.update(lire(u, 'reglages', {}))
    return p


def nouvel_id():
    return uuid.uuid4().hex[:12]


# ------------------------------------------------------------------ contacts
def contacts(u):
    return sorted(lire(u, 'contacts', []), key=lambda c: (c.get('nom') or c.get('email', '')).lower())


def contact_enregistrer(u, c):
    L = lire(u, 'contacts', [])
    if c.get('id'):
        L = [c if x.get('id') == c['id'] else x for x in L]
    else:
        c['id'] = nouvel_id()
        L.append(c)
    ecrire(u, 'contacts', L)


def contact_supprimer(u, ident):
    ecrire(u, 'contacts', [x for x in lire(u, 'contacts', []) if x.get('id') != ident])


def contacts_collecter(u, adresses):
    """Ajoute au carnet les destinataires des messages envoyés (comme la liste de saisie semi-automatique d'Outlook)."""
    L = lire(u, 'contacts', [])
    connus = {x.get('email', '').lower() for x in L}
    ajout = False
    for nom, a in adresses:
        if a.lower() not in connus and a.lower() != u.lower():
            L.append({'id': nouvel_id(), 'nom': nom, 'email': a, 'tel': '', 'societe': '', 'notes': '', 'auto': True})
            connus.add(a.lower())
            ajout = True
    if ajout:
        ecrire(u, 'contacts', L)


# ------------------------------------------------------------------ calendrier et tâches
def evenements(u):
    return sorted(lire(u, 'calendrier', []), key=lambda e: (e.get('debut', ''), e.get('titre', '')))


def evenement_enregistrer(u, e):
    L = lire(u, 'calendrier', [])
    if e.get('id'):
        L = [e if x.get('id') == e['id'] else x for x in L]
    else:
        e['id'] = nouvel_id()
        L.append(e)
    ecrire(u, 'calendrier', L)


def evenement_supprimer(u, ident):
    ecrire(u, 'calendrier', [x for x in lire(u, 'calendrier', []) if x.get('id') != ident])


def taches(u):
    return sorted(lire(u, 'taches', []), key=lambda t: (t.get('fait', False), t.get('echeance') or '9999', t.get('titre', '').lower()))


def tache_enregistrer(u, t):
    L = lire(u, 'taches', [])
    if t.get('id'):
        L = [dict(x, **t) if x.get('id') == t['id'] else x for x in L]
    else:
        t['id'] = nouvel_id()
        L.append(t)
    ecrire(u, 'taches', L)


def tache_supprimer(u, ident):
    ecrire(u, 'taches', [x for x in lire(u, 'taches', []) if x.get('id') != ident])
