# -*- coding: utf-8 -*-
"""Point d'entrée : python3 -m mcemail [options]."""
import argparse, getpass, os, re, sys

from . import apply, checks, core, server
from .core import VERSION, Invalide, hash_admin, load_cfg, save_cfg


def main():
    ap = argparse.ArgumentParser(prog='mc-email-admin', description='MCIE Mail Server %s : administration web d\'un serveur de messagerie Debian 13' % VERSION)
    ap.add_argument('--bind', default='0.0.0.0')
    ap.add_argument('--port', type=int, default=0, help='port de l\'administration (défaut : réglage « admin », 10999)')
    ap.add_argument('--sans-ports-publics', action='store_true', help='ne pas ouvrir les ports HTTP/HTTPS publics')
    ap.add_argument('--cert', default='/etc/mc-email-admin/web.crt')
    ap.add_argument('--key', default='/etc/mc-email-admin/web.key')
    ap.add_argument('--no-tls', action='store_true', help='HTTP simple (derrière un proxy ou pour des essais)')
    ap.add_argument('--set-password', action='store_true', help='crée ou modifie un administrateur puis quitte')
    ap.add_argument('--user', default='admin', help='identifiant (avec --set-password)')
    ap.add_argument('--password-env', default='', help='variable d\'environnement contenant le mot de passe (avec --set-password)')
    ap.add_argument('--apply', action='store_true', help='applique la configuration enregistrée (sans interface) puis quitte')
    ap.add_argument('--status', action='store_true', help='affiche l\'état des services puis quitte')
    ap.add_argument('--version', action='store_true')
    ap.add_argument('--mot-de-passe-defaut', action='store_true', help='administrateur (--user, « admin » par défaut) avec le mot de passe initial « admin », à changer obligatoirement à la première connexion')
    ap.add_argument('--mdp-defaut', action='store_true', help='code retour 0 si un administrateur a encore le mot de passe initial « admin »')
    ap.add_argument('--a-admin', action='store_true', help='code retour 0 si un administrateur existe (pour install.sh)')
    ap.add_argument('--migrer', action='store_true', help='enregistre la configuration au format actuel (mise à jour) puis quitte')
    ap.add_argument('--domaine', default='', help='ajoute ce domaine de messagerie s\'il n\'existe pas (avec --contacts)')
    ap.add_argument('--hostname', default='', help='nom complet du serveur, si non renseigné (avec --contacts)')
    ap.add_argument('--contacts', action='store_true', help='crée contact@ (et postmaster@, abuse@) pour chaque domaine puis quitte')
    ap.add_argument('--etat-applique', action='store_true', help='code retour 0 si la configuration a déjà été appliquée')
    ap.add_argument('--ports', action='store_true', help='affiche les ports configurés puis quitte')
    ap.add_argument('--assistant', action='store_true', help='assistant de configuration du serveur en console (réseau, nom, messagerie, annuaire, admin) ; aussi : sudo mcie-config')
    ap.add_argument('--pret', action='store_true', help='code retour 0 si la configuration est complète (serveur + domaine) ; sinon affiche ce qui manque')
    ap.add_argument('--installer-paquets', action='store_true', help='installe les paquets de messagerie manquants puis quitte')
    ap.add_argument('--diagnostic', action='store_true', help='affiche le diagnostic complet puis quitte')
    ap.add_argument('--lier-tous', action='store_true', help='liaison des boîtes (LDAP Synology / AD) : crée et lie une boîte identifiant@DOMAINE pour chaque compte non lié (avec --domaine ; --inviter pour envoyer les liens de première connexion) puis quitte')
    ap.add_argument('--inviter', action='store_true', help='avec --lier-tous : envoie aussi le lien de première connexion')
    ap.add_argument('--reparer', action='store_true', help='vérifie la messagerie de bout en bout, répare ce qui peut l\'être et explique le reste')
    a = ap.parse_args()
    if a.version:
        print(VERSION)
        return 0
    cfg = load_cfg()
    if a.mdp_defaut:
        return 0 if any(x.get('defaut') for x in cfg['admins']) else 1
    if a.a_admin:
        return 0 if cfg['admins'] else 1
    if a.etat_applique:
        return 0 if cfg['etat'].get('applique_le') else 1
    if a.assistant:
        from . import console
        return console.main()
    if a.ports:
        for k, lib in core.PORTS_LIB:
            print('%-6d %s' % (core.port(cfg, k), lib))
        return 0
    if a.pret:
        from . import gen
        try:
            gen.verifier(cfg)
            return 0
        except Invalide as ex:
            print(str(ex))
            return 1
    if a.installer_paquets:
        return 0 if apply.installer_maintenant(cfg) else 1
    if a.lier_tous:
        from . import liaison, pages_liaison
        if not liaison.actif(cfg):
            print('Liaison des boîtes non activée : portail > Messagerie > Boîtes liées (Synology / AD), étapes 1 et 2.')
            return 1
        dom = a.domaine or (cfg['domaines'][0]['nom'] if cfg['domaines'] else '')
        try:
            comptes = [c['dn'] for c in liaison.comptes(cfg) if not c['lie']]
            print('%d compte(s) non lié(s) : création des boîtes en @%s%s...' % (len(comptes), dom, ' et envoi des liens' if a.inviter else ''))
            res = pages_liaison.lot(cfg, comptes, 'lier', dom, a.inviter, 'console') if comptes else [(True, 'Rien à faire : tous les comptes sont déjà liés.')]
        except Exception as ex:  # noqa
            print('ERREUR : %s' % ex)
            return 1
        for ok, msg in res:
            print(('OK  ' if ok else 'KO  ') + msg)
        return 0 if all(ok for ok, _ in res[:1]) else 1
    if a.reparer:
        from . import reparer
        return 1 if reparer.reparer(cfg) else 0
    if a.diagnostic:
        for st, t, d in checks.diagnostic(cfg):
            print('%-4s %-32s %s' % ({'ok': 'OK', 'warn': 'ATT', 'ko': 'ERR'}[st], t, d))
        return 0
    if a.migrer:
        save_cfg(cfg)
        print('Configuration enregistrée au format %s.' % VERSION)
        return 0
    if a.contacts:
        if a.hostname and not cfg['serveur']['hostname']:
            h = a.hostname.strip().lower()
            if not core.RE_HOST.match(h):
                sys.exit('Nom de serveur invalide : %s' % h)
            cfg['serveur']['hostname'] = h
        if a.domaine:
            d = a.domaine.strip().lower()
            if not core.RE_HOST.match(d):
                sys.exit('Nom de domaine invalide : %s' % d)
            if not core.trouver_domaine(cfg, d):
                cfg['domaines'].append({'nom': d, 'actif': True, 'selecteur': 'mail', 'catchall': ''})
                print('Domaine %s ajouté.' % d)
        doms = core.domaines_noms(cfg)
        if not doms:
            print('Aucun domaine dans l\'application : l\'adresse contact@ sera créée dès l\'ajout d\'un domaine (page « Domaines »).')
            save_cfg(cfg)
            return 0
        for d in doms:
            adr, mdp = core.contact_assurer(cfg, d)
            print('%s : %s' % (adr, 'créée — mot de passe : ' + mdp if mdp else 'existe déjà'))
        if not cfg['serveur']['alerte_email']:
            cfg['serveur']['alerte_email'] = 'contact@' + doms[0]
        save_cfg(cfg)
        print('Mots de passe initiaux conservés dans /etc/mc-email-admin/contacts.txt (root seul).')
        return 0
    if a.mot_de_passe_defaut:
        u = a.user.strip().lower()
        adm = next((x for x in cfg['admins'] if x['user'] == u), None)
        if adm:
            adm.update({'hash': hash_admin('admin'), 'premiere': True, 'defaut': True})
        else:
            cfg['admins'].append({'user': u, 'hash': hash_admin('admin'), 'totp': '', 'totp_on': False, 'premiere': True, 'defaut': True})
        save_cfg(cfg)
        print('Administrateur « %s » : mot de passe initial « admin », à changer à la première connexion.' % u)
        return 0
    if a.set_password:
        u = a.user.strip().lower()
        if not re.match(r'^[a-z0-9_.\-]{3,32}$', u):
            sys.exit('Identifiant invalide.')
        pw = os.environ.get(a.password_env, '') if a.password_env else getpass.getpass('Mot de passe pour « %s » (12 caractères minimum) : ' % u)
        if len(pw) < 12:
            sys.exit('12 caractères minimum.')
        adm = next((x for x in cfg['admins'] if x['user'] == u), None)
        # « premiere » : à la prochaine connexion, l'interface propose de choisir un nouveau mot de passe.
        if adm:
            adm['hash'], adm['premiere'], adm['defaut'] = hash_admin(pw), True, False
        else:
            cfg['admins'].append({'user': u, 'hash': hash_admin(pw), 'totp': '', 'totp_on': False, 'premiere': True})
        save_cfg(cfg)
        print('Administrateur « %s » enregistré.' % u)
        return 0
    if a.status:
        for _, lib, et in checks.services(cfg):
            print('%-28s %s' % (lib, et))
        return 0
    if a.apply:
        try:
            res = apply.appliquer(cfg, 'cli')
        except Invalide as ex:
            sys.exit(str(ex))
        for ok, t in res:
            print(('OK  ' if ok else 'ERR ') + t)
        return 0 if all(ok for ok, _ in res) else 1
    if not cfg['admins']:
        sys.exit('Aucun administrateur : lancez « mc-email-admin --set-password ».')
    server.demarrer(a.bind, a.port or core.port(cfg, 'admin'), a.cert, a.key, tls=not a.no_tls, publics=not a.sans_ports_publics and not a.no_tls)
    return 0


if __name__ == '__main__':
    sys.exit(main())
