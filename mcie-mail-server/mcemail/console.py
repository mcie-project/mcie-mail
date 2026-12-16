# -*- coding: utf-8 -*-
"""MCIE Mail Server : assistant de configuration du serveur en console (« sudo mcie-config »).

Menus (whiptail si disponible, sinon questions au clavier) :
  1 Réseau : adresse IP fixe, passerelle, DNS (ifupdown ou NetworkManager)
  2 Nom du serveur : hostname, /etc/hosts
  3 Messagerie : domaine, nom public du serveur, adresses de contact
  4 Annuaire : comptes locaux, LDAP (Synology, OpenLDAP) ou Active Directory, test de liaison
  5 Administration MCIE : mot de passe admin, adresses autorisées, portail
  6 Appliquer la configuration et vérifier (réparer)
  7 Webmail : adresse, service, port
  8 Afficher l'adresse du portail d'administration
"""
import getpass, ipaddress, os, re, shutil, subprocess, sys, time

from . import core
from .core import P, DRY, Invalide, load_cfg, save_cfg, hash_admin, RE_HOST, RE_URI, RE_ATTR, PRESETS

TITRE = 'MCIE Mail Server %s — configuration du serveur' % core.VERSION
FAIT = P(str(core.DATA_DIR) + '/.assistant-console')
WT = shutil.which('whiptail') if sys.stdin.isatty() and not os.environ.get('MCIE_TEXTE') else None


# ------------------------------------------------------------------ dialogue (whiptail ou texte)
def _wt(args):
    r = subprocess.run(['whiptail', '--backtitle', TITRE] + args, stderr=subprocess.PIPE)
    return r.returncode, r.stderr.decode('utf-8', 'replace')


def message(titre, texte):
    if WT:
        _wt(['--title', titre, '--msgbox', texte, '22', '78'])
    else:
        print('\n== %s\n%s\n' % (titre, texte))
        input('[Entrée] pour continuer ')


def question(titre, texte, defaut=True):
    if WT:
        rc, _ = _wt(['--title', titre, '--yes-button', 'Oui', '--no-button', 'Non'] + ([] if defaut else ['--defaultno']) + ['--yesno', texte, '20', '78'])
        return rc == 0
    r = input('%s\n%s [%s] ' % (titre, texte, 'O/n' if defaut else 'o/N')).strip().lower()
    return defaut if not r else r.startswith('o') or r.startswith('y')


def saisie(titre, texte, defaut=''):
    if WT:
        rc, out = _wt(['--title', titre, '--inputbox', texte, '14', '78', defaut])
        if rc != 0:
            raise KeyboardInterrupt
        return out.strip()
    r = input('%s — %s [%s] : ' % (titre, texte.replace('\n', ' '), defaut)).strip()
    return r or defaut


def secret(titre, texte):
    if WT:
        rc, out = _wt(['--title', titre, '--passwordbox', texte, '12', '78'])
        if rc != 0:
            raise KeyboardInterrupt
        return out
    return getpass.getpass('%s — %s : ' % (titre, texte))


def choix(titre, texte, options, defaut=None):
    """options : liste de (clé, libellé)."""
    if WT:
        args = ['--title', titre, '--ok-button', 'Choisir', '--cancel-button', 'Retour']
        if defaut:
            args += ['--default-item', defaut]
        rc, out = _wt(args + ['--menu', texte, '22', '78', str(min(len(options), 12))] + [x for o in options for x in o])
        return out.strip() if rc == 0 else None
    print('\n== %s\n%s' % (titre, texte))
    for k, v in options:
        print('  %s) %s' % (k, v))
    r = input('Votre choix [%s] (vide = retour) : ' % (defaut or '')).strip()
    return r if any(r == k for k, _ in options) else (None if not r else defaut)


def lancer(cmd, ok_codes=(0,)):
    """Exécute une commande système (rien en simulation MCEMAIL_DRY=1)."""
    if DRY:
        print('[simulation] ' + ' '.join(cmd))
        return 0, ''
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


def sortie(cmd):
    try:
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode('utf-8', 'replace')
    except OSError:
        return ''


# ------------------------------------------------------------------ 1. réseau
def etat_reseau():
    route = sortie(['ip', '-4', 'route', 'show', 'default'])
    m = re.search(r'default via (\S+) dev (\S+)', route)
    gw, dev = (m.group(1), m.group(2)) if m else ('', '')
    if not dev:
        cartes = [l.split()[0] for l in sortie(['ip', '-br', 'link']).splitlines() if l and not l.startswith('lo')]
        dev = cartes[0] if cartes else 'ens33'
    adr = ''
    m = re.search(r'inet (\d+\.\d+\.\d+\.\d+/\d+)', sortie(['ip', '-4', 'addr', 'show', 'dev', dev]))
    if m:
        adr = m.group(1)
    dns = re.findall(r'^nameserver\s+(\S+)', open(P('/etc/resolv.conf')).read() if os.path.exists(P('/etc/resolv.conf')) else '', re.M)
    nm = bool(shutil.which('nmcli') and shutil.which('systemctl')) and subprocess.run(
        ['systemctl', 'is-active', '--quiet', 'NetworkManager'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    return dev, adr, gw, dns, nm


def _ipv4(x, masque=False):
    try:
        if masque:
            n = ipaddress.ip_interface(x)
            return n.version == 4 and '/' in x
        return ipaddress.ip_address(x).version == 4
    except ValueError:
        return False


def ecrire_interfaces(dev, adr, gw):
    """Remplace le bloc de la carte dans /etc/network/interfaces par une adresse fixe (sauvegarde .avant-mcie-config)."""
    f = P('/etc/network/interfaces')
    lignes = open(f).read().splitlines() if os.path.exists(f) else ['source /etc/network/interfaces.d/*', '', 'auto lo', 'iface lo inet loopback']
    if os.path.exists(f):
        shutil.copy(f, f + '.avant-mcie-config')
    garde, dans = [], False
    for l in lignes:
        mots = l.split()
        if mots and not l[0].isspace() and not mots[0].startswith('#'):
            dans = False
            if mots[0] == 'auto' or mots[0].startswith('allow-'):
                reste = [m for m in mots[1:] if m != dev]
                if reste:
                    garde.append(' '.join([mots[0]] + reste))
                continue
            if mots[0] == 'iface' and len(mots) > 1 and mots[1] == dev:
                dans = True
                continue
        elif dans and mots:
            continue
        garde.append(l)
    while garde and not garde[-1].strip():
        garde.pop()
    garde += ['', '# Carte principale : adresse fixe (mcie-config, %s)' % time.strftime('%Y-%m-%d'), 'auto %s' % dev,
              'iface %s inet static' % dev, '    address %s' % adr, '    gateway %s' % gw, '']
    open(f, 'w').write('\n'.join(garde))


def ecrire_resolv(dns, recherche):
    f = P('/etc/resolv.conf')
    if os.path.islink(f) and not DRY:
        os.unlink(f)
    txt = ('search %s\n' % recherche if recherche else '') + ''.join('nameserver %s\n' % d for d in dns)
    open(f, 'w').write('# Écrit par mcie-config\n' + txt)


def menu_reseau():
    dev, adr, gw, dns, nm = etat_reseau()
    outil = 'NetworkManager (bureau graphique)' if nm else 'ifupdown, /etc/network/interfaces (serveur)'
    message('Réseau : situation actuelle',
            'Carte réseau : %s\nAdresse actuelle : %s\nPasserelle : %s\nDNS : %s\nOutil qui gère la carte : %s\n\n'
            'Un serveur de messagerie a besoin d\'une adresse FIXE, en dehors de la plage DHCP de la box, '
            'par exemple 192.168.1.20/24 si la box est 192.168.1.254 et distribue de .100 à .200.\n\n'
            'Si vous êtes connecté en SSH, la connexion sera coupée : reconnectez-vous à la nouvelle adresse.'
            % (dev, adr or '(aucune)', gw or '(aucune)', ', '.join(dns) or '(aucun)', outil))
    dev = saisie('Réseau', 'Nom de la carte réseau (ip -br link) :', dev)
    while True:
        nouv = saisie('Réseau', 'Adresse IP fixe avec le masque (ex. 192.168.1.20/24) :', adr or '192.168.1.20/24')
        if _ipv4(nouv, True):
            break
        message('Réseau', 'Adresse invalide : écrivez-la sous la forme 192.168.1.20/24.')
    while True:
        gw2 = saisie('Réseau', 'Passerelle (adresse de la box ou du routeur) :', gw or str(next(ipaddress.ip_interface(nouv).network.hosts())))
        if _ipv4(gw2) and ipaddress.ip_address(gw2) in ipaddress.ip_interface(nouv).network:
            break
        message('Réseau', 'La passerelle doit être une adresse IPv4 du même réseau que %s.' % nouv)
    while True:
        d = saisie('Réseau', 'Serveurs DNS, séparés par un espace (ex. box puis 1.1.1.1) :', ' '.join(dns) or '%s 1.1.1.1' % gw2)
        dns2 = d.split()
        if dns2 and all(_ipv4(x) for x in dns2):
            break
        message('Réseau', 'Indiquez une ou plusieurs adresses IPv4, séparées par un espace.')
    cfg = load_cfg()
    dom_def = (core.domaines_noms(cfg) or [''])[0]
    rech = saisie('Réseau', 'Domaine de recherche DNS (facultatif, ex. exemple.fr) :', dom_def)
    if not question('Réseau : confirmer',
                    'Carte : %s\nAdresse : %s\nPasserelle : %s\nDNS : %s\nDomaine de recherche : %s\nOutil : %s\n\nAppliquer maintenant ?'
                    % (dev, nouv, gw2, ' '.join(dns2), rech or '-', outil)):
        return
    if nm:
        r = sortie(['nmcli', '-t', '-f', 'NAME,DEVICE', 'connection', 'show'])
        con = next((l.rsplit(':', 1)[0] for l in r.splitlines() if l.endswith(':' + dev)), '')
        if not con:
            message('Réseau', 'Aucune connexion NetworkManager sur %s. Utilisez « nmtui » (guide 2, § 6.2).' % dev)
            return
        rc, out = lancer(['nmcli', 'connection', 'modify', con, 'ipv4.method', 'manual', 'ipv4.addresses', nouv,
                          'ipv4.gateway', gw2, 'ipv4.dns', ' '.join(dns2), 'ipv4.dns-search', rech])
        if rc == 0:
            rc, out = lancer(['nmcli', 'connection', 'up', con])
    else:
        ecrire_interfaces(dev, nouv, gw2)
        ecrire_resolv(dns2, rech)
        rc, out = lancer(['systemctl', 'restart', 'networking'])
    if rc != 0:
        message('Réseau : erreur', 'La commande a échoué :\n%s\n\nSauvegarde : /etc/network/interfaces.avant-mcie-config' % out[-900:])
        return
    ip = nouv.split('/')[0]
    cfg = load_cfg()
    reseau = str(ipaddress.ip_interface(nouv).network)
    if reseau not in cfg['web']['ip_autorisees'] and cfg['web']['ip_autorisees']:
        cfg['web']['ip_autorisees'].append(reseau)
        save_cfg(cfg)
    message('Réseau : terminé', 'Adresse fixe appliquée : %s\n\nPortail d\'administration : https://%s:%d\n\n'
            'Pensez à mettre à jour le nom (menu 2) : /etc/hosts doit associer %s au nom complet.' % (nouv, ip, core.port(cfg, 'admin'), ip))


# ------------------------------------------------------------------ 2. nom du serveur
def menu_nom():
    cfg = load_cfg()
    actuel = (sortie(['hostname', '-f']).strip() or cfg['serveur']['hostname'] or 'mail.exemple.fr')
    while True:
        fq = saisie('Nom du serveur', 'Nom complet (FQDN) du serveur, identique au MX et au certificat\n(ex. mail.exemple.fr) :',
                    cfg['serveur']['hostname'] or actuel).lower()
        if RE_HOST.match(fq) and '.' in fq:
            break
        message('Nom du serveur', 'Nom invalide : il faut un nom complet comme mail.exemple.fr.')
    court = fq.split('.')[0]
    _, adr, _, _, _ = etat_reseau()
    ip = (adr or '127.0.1.1/8').split('/')[0]
    if not question('Nom du serveur : confirmer', 'hostname : %s\n/etc/hosts : %s %s %s\nNom du serveur dans MCIE : %s\n\nAppliquer ?' % (court, ip, fq, court, fq)):
        return
    lancer(['hostnamectl', 'set-hostname', court])
    if DRY:
        open(P('/etc/hostname'), 'w').write(court + '\n')
    f = P('/etc/hosts')
    lignes = open(f).read().splitlines() if os.path.exists(f) else ['127.0.0.1\tlocalhost']
    if os.path.exists(f):
        shutil.copy(f, f + '.avant-mcie-config')
    garde = [l for l in lignes if not (l.split() and l.split()[0] in ('127.0.1.1', ip) and l.split()[0] != '127.0.0.1')
             and not (len(l.split()) > 1 and fq in l.split()[1:])]
    pos = 1 if garde and garde[0].startswith('127.0.0.1') else 0
    garde.insert(pos, '%s\t%s %s' % (ip, fq, court))
    open(f, 'w').write('\n'.join(garde) + '\n')
    cfg = load_cfg()
    cfg['serveur']['hostname'] = fq
    save_cfg(cfg)
    message('Nom du serveur : terminé', 'hostname -f doit maintenant répondre %s.\n\nAppliquez la configuration (menu 6) pour que Postfix et Dovecot utilisent ce nom.' % fq)


# ------------------------------------------------------------------ 3. messagerie
def menu_messagerie():
    cfg = load_cfg()
    doms = core.domaines_noms(cfg)
    while True:
        d = saisie('Messagerie', 'Domaine de messagerie (adresses prenom@DOMAINE), ex. exemple.fr :', doms[0] if doms else '').lower()
        if RE_HOST.match(d) and '.' in d:
            break
        message('Messagerie', 'Domaine invalide (ex. exemple.fr).')
    if not core.trouver_domaine(cfg, d):
        cfg['domaines'].append({'nom': d, 'actif': True, 'selecteur': 'mail', 'catchall': ''})
    if not cfg['serveur']['hostname']:
        cfg['serveur']['hostname'] = 'mail.' + d
    h = saisie('Messagerie', 'Nom public du serveur (enregistrements A et MX) :', cfg['serveur']['hostname']).lower()
    if RE_HOST.match(h):
        cfg['serveur']['hostname'] = h
    alerte = saisie('Messagerie', 'Adresse qui reçoit les alertes du serveur :', cfg['serveur']['alerte_email'] or 'contact@' + d)
    if re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', alerte):
        cfg['serveur']['alerte_email'] = alerte
    save_cfg(cfg)
    adr, mdp = core.contact_assurer(cfg, d)
    save_cfg(cfg)
    message('Messagerie : enregistré',
            'Domaine : %s\nServeur : %s\nAdresse de contact : %s%s\n\n'
            'postmaster@ et abuse@ sont redirigés vers contact@. Les boîtes des utilisateurs se créent dans le portail '
            '(Messagerie › Comptes) ou viennent de l\'annuaire (menu 4).\n\nAppliquez ensuite (menu 6), puis publiez le DNS (guide 5).'
            % (d, cfg['serveur']['hostname'], adr, ' — mot de passe : ' + mdp if mdp else ' (existe déjà)'))


# ------------------------------------------------------------------ 4. annuaire
def menu_annuaire():
    cfg = load_cfg()
    a = cfg['annuaire']
    t = choix('Annuaire', 'D\'où viennent les comptes de messagerie ?',
              [('local', 'Comptes locaux (créés dans le portail MCIE)'),
               ('ldap', 'Annuaire LDAP (Synology Directory Server, OpenLDAP)'),
               ('ad', 'Active Directory (Windows Server, Samba AD)')], a['type'])
    if not t:
        return
    a['type'] = t
    if t == 'local':
        save_cfg(cfg)
        message('Annuaire', 'Comptes locaux : créez les boîtes dans le portail, Messagerie › Comptes.')
        return
    pr = PRESETS[t]
    exemple = 'ldaps://dc01.exemple.local:636' if t == 'ad' else 'ldap://192.168.1.10:389'
    while True:
        a['uri'] = saisie('Annuaire', 'Adresse du serveur d\'annuaire (ex. %s) :' % exemple, a['uri'] or pr['uri'])
        if RE_URI.match(a['uri']):
            break
        message('Annuaire', 'Adresse invalide : ldap://IP:389 ou ldaps://nom:636.')
    base_def = a['base'] or ('dc=' + ',dc='.join((core.domaines_noms(cfg) or ['exemple.fr'])[0].split('.')))
    a['base'] = saisie('Annuaire', 'Base de recherche (Base DN), ex. dc=exemple,dc=fr :', base_def)
    exemple_dn = 'CN=svc-mail,CN=Users,DC=exemple,DC=local' if t == 'ad' else 'uid=root,cn=users,dc=exemple,dc=fr'
    a['bind_dn'] = saisie('Annuaire', 'Compte de lecture (DN), ex. %s :' % exemple_dn, a['bind_dn'])
    if a['bind_dn']:
        pw = secret('Annuaire', 'Mot de passe du compte de lecture (vide = inchangé) :')
        if pw:
            a['bind_pw'] = pw
    else:
        a['bind_pw'] = ''
    if a['filtre_base'] in ('', DEFAULT_FILTRE) or a['type'] != t:
        a['filtre_base'] = pr['filtre_base']
    a['attr_mail'] = saisie('Annuaire', 'Attribut de l\'adresse e-mail :', a['attr_mail'] or pr['attr_mail'])
    a['attr_login'] = saisie('Annuaire', 'Attribut de l\'identifiant de connexion :', a['attr_login'] or pr['attr_login'])
    for k in ('attr_mail', 'attr_login'):
        if a[k] and not RE_ATTR.match(a[k]):
            message('Annuaire', 'Attribut invalide : %s' % a[k])
            return
    if a['uri'].startswith('ldap://'):
        a['starttls'] = question('Annuaire', 'Chiffrer la liaison avec STARTTLS ? (conseillé si le serveur le permet)', a['starttls'])
    a['ignorer_cert'] = question('Annuaire', 'Accepter un certificat auto-signé de l\'annuaire ? (Synology, AD sans autorité publique)', a['ignorer_cert'] or True)
    save_cfg(cfg)
    if question('Annuaire', 'Configuration enregistrée. Tester la liaison maintenant ?'):
        from . import pages_a
        try:
            rc, out, adr = pages_a.ldap_recherche(load_cfg(), taille=50)
            if rc in (0, 4):
                message('Annuaire : test', 'Liaison réussie : %d adresse(s) trouvée(s).\n%s' % (len(adr), '\n'.join(adr[:12])))
            else:
                message('Annuaire : échec', 'Code %s :\n%s%s' % (rc, (out or '')[:600], pages_a.aide_ldap(out)))
        except Invalide as ex:
            message('Annuaire : erreur', str(ex))
    message('Annuaire', 'Appliquez la configuration (menu 6). Dans le portail, Messagerie › Annuaire LDAP / AD permet ensuite '
            'de choisir les comptes et de leur attribuer une adresse.')


DEFAULT_FILTRE = core.DEFAULT['annuaire']['filtre_base']


# ------------------------------------------------------------------ 5. administration MCIE
def menu_admin():
    cfg = load_cfg()
    c = choix('Administration MCIE', 'Que voulez-vous régler ?',
              [('mdp', 'Mot de passe d\'un administrateur (admin…)'),
               ('ip', 'Adresses autorisées à ouvrir le portail'),
               ('duree', 'Déconnexion après inactivité (minutes)')])
    if c == 'mdp':
        noms = [x['user'] for x in cfg['admins']] or ['admin']
        u = saisie('Administration MCIE', 'Identifiant (%s) :' % ', '.join(noms), noms[0]).strip().lower()
        if not re.match(r'^[a-z0-9_.\-]{3,32}$', u):
            message('Administration MCIE', 'Identifiant invalide.')
            return
        while True:
            p1 = secret('Administration MCIE', 'Nouveau mot de passe de %s (12 caractères minimum) :' % u)
            p2 = secret('Administration MCIE', 'Répétez le mot de passe :')
            if len(p1) >= 12 and p1 == p2:
                break
            message('Administration MCIE', 'Les deux saisies doivent être identiques et faire au moins 12 caractères.')
        adm = next((x for x in cfg['admins'] if x['user'] == u), None)
        if adm:
            adm['hash'], adm['premiere'], adm['defaut'] = hash_admin(p1), True, False
        else:
            cfg['admins'].append({'user': u, 'hash': hash_admin(p1), 'totp': '', 'totp_on': False, 'premiere': True})
        save_cfg(cfg)
        core.audit('console', 'mot de passe défini', u)
        message('Administration MCIE', 'Mot de passe de %s enregistré. Au prochain accès, le portail proposera de le personnaliser.' % u)
    elif c == 'ip':
        _, adr, _, _, _ = etat_reseau()
        sugg = str(ipaddress.ip_interface(adr).network) if adr else '192.168.1.0/24'
        v = saisie('Administration MCIE', 'Réseaux autorisés, séparés par un espace (vide = tous)\nconseillé : le réseau local, ex. %s :' % sugg,
                   ' '.join(cfg['web']['ip_autorisees']) or sugg)
        L = v.split()
        try:
            for x in L:
                ipaddress.ip_network(x, strict=False)
        except ValueError:
            message('Administration MCIE', 'Réseau invalide.')
            return
        cfg['web']['ip_autorisees'] = L
        save_cfg(cfg)
        message('Administration MCIE', 'Enregistré : %s' % (', '.join(L) or 'toutes les adresses'))
    elif c == 'duree':
        v = saisie('Administration MCIE', 'Minutes d\'inactivité avant déconnexion (5 à 480) :', str(cfg['web']['session_min']))
        if v.isdigit():
            cfg['web']['session_min'] = min(max(int(v), 5), 480)
            save_cfg(cfg)


# ------------------------------------------------------------------ 6. appliquer, 7. portail
def menu_appliquer():
    if not question('Appliquer', 'Écrire la configuration de Postfix, Dovecot, Rspamd… et redémarrer les services ?'):
        return
    from . import apply, reparer
    try:
        res = apply.appliquer(load_cfg(), 'console')
    except Invalide as ex:
        message('Appliquer : configuration incomplète', str(ex))
        return
    txt = '\n'.join(('OK   ' if ok else 'ERR  ') + t for ok, t in res)
    message('Appliquer', txt[-1500:] or 'Terminé.')
    if question('Vérifier', 'Lancer « Vérifier et réparer » (contrôle de bout en bout) ?'):
        reparer.reparer(load_cfg())
        input('\n[Entrée] pour revenir au menu ')


def menu_webmail():
    cfg = load_cfg()
    p = core.port(cfg, 'webmail')
    installe = os.path.exists(P('/opt/mcie-webmail/mciewebmail/app.py'))
    if not installe:
        src = next((d for d in ('/opt/mcie-installation/mcie-webmail-1.0.2',) if os.path.exists(d + '/install.sh')), '')
        if src and question('Webmail', 'MCIE Webmail n\'est pas installé. L\'installer maintenant ?'):
            rc, out = lancer(['sh', src + '/install.sh'])
            message('Webmail', out[-1500:] or 'Terminé.')
        else:
            message('Webmail', 'MCIE Webmail n\'est pas installé. Installation : sudo sh install.sh dans le dossier mcie-webmail-1.0.2.')
        return
    et = sortie(['systemctl', 'is-active', 'mcie-webmail']).strip() or 'inconnu'
    ips = [x for x in sortie(['hostname', '-I']).split() if ':' not in x]
    c = choix('Webmail', 'MCIE Webmail : service %s, port %d\n\n%s\n\nLes utilisateurs se connectent avec leur adresse e-mail et le mot de passe de leur boîte.'
              % (et, p, '\n'.join('  https://%s:%d' % (ip, p) for ip in ips) or '  https://IP-DU-SERVEUR:%d' % p),
              [('redemarrer', 'Redémarrer le webmail'), ('port', 'Changer le port (actuel : %d)' % p), ('arreter', 'Arrêter et désactiver le webmail'),
               ('activer', 'Activer et démarrer le webmail')])
    if c == 'redemarrer':
        lancer(['systemctl', 'restart', 'mcie-webmail'])
    elif c == 'arreter':
        lancer(['systemctl', 'disable', '--now', 'mcie-webmail'])
    elif c == 'activer':
        lancer(['systemctl', 'enable', '--now', 'mcie-webmail'])
    elif c == 'port':
        v = saisie('Webmail', 'Nouveau port HTTPS du webmail (1024 à 65535) :', str(p))
        if v.isdigit() and 1024 <= int(v) <= 65535:
            cfg['ports']['webmail'] = int(v)
            save_cfg(cfg)
            lancer(['systemctl', 'restart', 'mcie-webmail'])
            message('Webmail', 'Port %s enregistré. Appliquez la configuration (menu 6) pour ouvrir le pare-feu, et redirigez ce port sur la box pour Internet.' % v)


def adresses_portail():
    cfg = load_cfg()
    p = core.port(cfg, 'admin')
    ips = [x for x in sortie(['hostname', '-I']).split() if ':' not in x]
    return ['https://%s:%d' % (ip, p) for ip in ips] or ['https://IP-DU-SERVEUR:%d' % p]


def menu_portail():
    cfg = load_cfg()
    message('Portail d\'administration', 'Ouvrez dans le navigateur d\'un ordinateur du réseau :\n\n  %s\n\n'
            'Identifiant : %s\nSur le bureau graphique : icône « MCIE Mail Server Administration ».\n'
            'Webmail des utilisateurs : port %d\nRappel à tout moment : mcie-portail' % ('\n  '.join(adresses_portail()), ', '.join(a['user'] for a in cfg['admins']) or 'admin', core.port(cfg, 'webmail')))


# ------------------------------------------------------------------ boucle principale
def etat_resume():
    cfg = load_cfg()
    dev, adr, gw, dns, nm = etat_reseau()
    a = cfg['annuaire']
    return ('Réseau : %s %s (passerelle %s)\nServeur : %s · domaines : %s\nAnnuaire : %s · administrateurs : %s'
            % (dev, adr or '?', gw or '?', cfg['serveur']['hostname'] or '(non défini)', ', '.join(core.domaines_noms(cfg)) or '(aucun)',
               {'local': 'comptes locaux', 'ldap': 'LDAP', 'ad': 'Active Directory'}.get(a['type'], a['type']) + (' ' + a['uri'] if a['uri'] and a['type'] != 'local' else ''),
               ', '.join(x['user'] for x in cfg['admins']) or 'aucun'))


def main():
    if os.geteuid() != 0 and not DRY:
        sys.exit('Lancez l\'assistant en administrateur : sudo mcie-config')
    os.makedirs(P(str(core.DATA_DIR)), exist_ok=True)
    defaut = '1'
    ordre = ['1', '2', '3', '4', '5', '6', '7', '8']
    try:
        while True:
            c = choix('Assistant de configuration',
                      etat_resume() + '\n\nFaites les étapes dans l\'ordre (1 à 6). Flèches + Entrée ; Échap pour quitter.',
                      [('1', 'Réseau : adresse IP fixe, passerelle, DNS'),
                       ('2', 'Nom du serveur (hostname, /etc/hosts)'),
                       ('3', 'Messagerie : domaine, nom public, contact'),
                       ('4', 'Annuaire : local, LDAP ou Active Directory'),
                       ('5', 'Administration MCIE : mot de passe, accès'),
                       ('6', 'Appliquer la configuration et vérifier'),
                       ('7', 'Webmail : adresse, service, port'),
                       ('8', 'Adresse du portail d\'administration'),
                       ('Q', 'Quitter')], defaut)
            if c in (None, 'Q', 'q'):
                break
            {'1': menu_reseau, '2': menu_nom, '3': menu_messagerie, '4': menu_annuaire, '5': menu_admin,
             '6': menu_appliquer, '7': menu_webmail, '8': menu_portail}[c]()
            if c in ordre[:-1]:
                defaut = ordre[ordre.index(c) + 1]
    except KeyboardInterrupt:
        pass
    open(FAIT, 'w').write(time.strftime('%F %T') + '\n')
    print('Assistant terminé. Relancer : sudo mcie-config   ·   Portail : ' + '  '.join(adresses_portail()))
    return 0
