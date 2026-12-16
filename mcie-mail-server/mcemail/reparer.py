"""Vérification et réparation de la messagerie : « mc-email-admin --reparer ».
Contrôle dans l'ordre ce qui empêche un client (Outlook…) de se connecter, répare ce qui peut l'être
et explique clairement le reste."""
import imaplib
import re
import socket
import ssl
import smtplib

from . import apply, checks, gen
from .core import CONTACTS, P, domaines_noms, lire_brut, load_cfg, port, run, svc_etat


def _ouvert(p, timeout=4):
    try:
        with socket.create_connection(('127.0.0.1', p), timeout=timeout):
            return True
    except OSError:
        return False


def _ip_locale():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1', 9))
            return s.getsockname()[0]
    except OSError:
        return '?'


def _mdp_contact(adr):
    for l in lire_brut(CONTACTS).splitlines():
        if l.startswith(adr + '\t'):
            return l.split('\t')[1]
    return ''


def _journal(unite, n=12):
    rc, out = run(['journalctl', '-u', unite, '-n', str(n), '--no-pager', '-o', 'cat'], ro=True, timeout=15)
    return out.strip() if rc == 0 else ''


def reparer(cfg, afficher=print):
    """Retourne le nombre de problèmes restants."""
    restants = 0

    def ok(t):
        afficher('  OK   ' + t)

    def ko(t):
        nonlocal restants
        restants += 1
        afficher('  ERR  ' + t)

    def info(t):
        afficher('  ->   ' + t)

    afficher('== 1. Configuration')
    try:
        gen.verifier(cfg)
        ok('configuration complète (%s, domaines : %s)' % (cfg['serveur']['hostname'], ', '.join(domaines_noms(cfg))))
    except Exception as ex:  # noqa
        ko(str(ex))
        info('complétez l\'assistant de démarrage de l\'interface, puis relancez cette commande')
        return restants

    afficher('== 2. Paquets')
    manque = [x for x in apply.paquets(cfg) if not apply.pkg_ok(x)]
    if manque:
        info('installation de : ' + ', '.join(manque))
        if apply.installer_maintenant(cfg, afficher=lambda t: None):
            ok('paquets installés')
        else:
            ko('installation impossible : lancez « apt-get install %s » pour voir l\'erreur' % ' '.join(manque))
            return restants
    else:
        ok('tous les paquets sont installés')

    afficher('== 3. Application de la configuration')
    a_jour = cfg['etat'].get('applique_le') and checks.ports_a_jour(cfg) and _ouvert(port(cfg, 'imaps')) and _ouvert(port(cfg, 'smtp'))
    if a_jour:
        ok('déjà appliquée, services sur les bons ports')
    else:
        info('application en cours (ports, Postfix, Dovecot…)')
        res = apply.appliquer(cfg, user='reparer')
        erreurs = [t for o, t in res if not o]
        if erreurs:
            for t in erreurs:
                ko(t)
        else:
            ok('configuration appliquée')
        cfg = load_cfg()

    afficher('== 4. Dovecot')
    rc, out = run(['doveconf', '-n'], ro=True, timeout=20)
    if rc != 0:
        ko('la configuration de Dovecot est refusée : ' + ' | '.join(out.strip().splitlines()[-3:]))
    else:
        ok('configuration acceptée par doveconf')
    if svc_etat('dovecot') != 'active':
        run(['systemctl', 'restart', 'dovecot'], timeout=60)
    if svc_etat('dovecot') == 'active':
        ok('Dovecot démarré')
    else:
        ko('Dovecot ne démarre pas. Dernières lignes du journal :')
        for l in _journal('dovecot').splitlines()[-8:]:
            info(l)
    pi = port(cfg, 'imaps')
    if _ouvert(pi):
        ok('Dovecot écoute sur le port %d (IMAPS)' % pi)
    else:
        autre = checks.ecouteurs().get(pi)
        ko('rien n\'écoute sur le port %d%s' % (pi, ' (pris par %s)' % autre if autre else ''))

    afficher('== 5. Postfix')
    if svc_etat('postfix') != 'active':
        run(['systemctl', 'restart', 'postfix'], timeout=60)
    if svc_etat('postfix') == 'active':
        ok('Postfix démarré')
    else:
        ko('Postfix ne démarre pas :')
        for l in _journal('postfix@-').splitlines()[-8:]:
            info(l)
    for k, lib in (('smtp', 'réception'), ('smtps', 'envoi SSL/TLS'), ('submission', 'envoi STARTTLS')):
        p = port(cfg, k)
        (ok if _ouvert(p) else ko)('port %d (%s) %s' % (p, lib, 'ouvert' if _ouvert(p) else 'fermé'))

    afficher('== 6. Connexion IMAP réelle (comme Outlook) avec contact@')
    dom = domaines_noms(cfg)[0]
    adr = 'contact@' + dom
    mdp = _mdp_contact(adr)
    if _ouvert(pi):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        try:
            m = imaplib.IMAP4_SSL('127.0.0.1', pi, ssl_context=ctx, timeout=15)
            ok('poignée de main TLS réussie sur %d' % pi)
            if mdp:
                try:
                    m.login(adr, mdp)
                    typ, d = m.select('INBOX', readonly=True)
                    ok('connexion de %s acceptée (%s message(s) dans la boîte de réception)' % (adr, d[0].decode() if d and d[0] else '?'))
                    m.logout()
                except imaplib.IMAP4.error as ex:
                    ko('mot de passe de %s refusé (%s) : régénérez-le dans « Domaines › Nouveau mot de passe » puis « Appliquer »' % (adr, ex))
            else:
                info('mot de passe de %s inconnu (pas dans %s) : test de connexion sauté' % (adr, CONTACTS.replace(P(''), '/') if P('') != '/' else CONTACTS))
        except Exception as ex:  # noqa
            ko('connexion IMAPS impossible en local : %s' % ex)

    afficher('== 7. Remise locale d\'un message à %s' % adr)
    if _ouvert(port(cfg, 'smtp')):
        try:
            with smtplib.SMTP('127.0.0.1', port(cfg, 'smtp'), timeout=20) as s:
                s.sendmail('root@' + cfg['serveur']['hostname'], [adr], 'Subject: Test MCIE Mail Server (--reparer)\r\n\r\nSi vous lisez ce message, la reception fonctionne.\r\n')
            ok('message de test accepté par Postfix (il doit apparaître dans la boîte de %s)' % adr)
        except Exception as ex:  # noqa
            ko('Postfix refuse le message de test : %s' % ex)

    afficher('== 7b. Envoi vers Internet')
    rel = cfg['serveur']['relais']
    if rel['actif']:
        hote, prt = rel['hote'], int(rel['port'])
        try:
            if prt == 465:
                c = smtplib.SMTP_SSL(hote, prt, timeout=20, context=ssl.create_default_context())
            else:
                c = smtplib.SMTP(hote, prt, timeout=20)
                c.ehlo()
                if c.has_extn('starttls'):
                    c.starttls(context=ssl.create_default_context())
                    c.ehlo()
            if rel['utilisateur']:
                c.login(rel['utilisateur'], rel['mdp'])
                ok('relais %s:%d : connexion et identification réussies (%s)' % (hote, prt, rel['utilisateur']))
            else:
                ko('relais %s:%d sans identifiant : la plupart des relais refusent (Free : « 554 Access denied »). '
                   'Renseignez identifiant et mot de passe dans « Réglages et TLS », ou décochez le relais.' % (hote, prt))
            c.quit()
        except smtplib.SMTPAuthenticationError as ex:
            ko('relais %s : identifiant ou mot de passe refusé (%s). Free : activez « SMTP authentifié » dans l\'espace abonné.' % (hote, str(ex)[:120]))
        except Exception as ex:  # noqa
            ko('relais %s:%d injoignable : %s' % (hote, prt, ex))
    else:
        if checks.test_port25_sortant():
            ok('envoi direct possible (port 25 sortant ouvert)')
        else:
            ko('port 25 sortant bloqué : le courrier ne peut pas partir. Free : Espace Abonné › Ma Freebox › « Blocage du protocole SMTP sortant » '
               '(désactiver puis redémarrer la box), ou configurez un relais avec identifiant dans « Réglages et TLS ».')

    afficher('== 8. Certificat')
    ci = checks.cert_info(cfg)
    h = cfg['serveur']['hostname']
    if not ci:
        ko('certificat illisible')
    else:
        auto = cfg['serveur']['tls'] == 'snakeoil'
        if auto:
            ko('certificat auto-signé : le nouvel Outlook et la plupart des téléphones refusent la connexion. '
               'Obtenez un certificat Let\'s Encrypt (« Réglages et TLS ») ou importez le vôtre avec « Parcourir… »')
        elif h not in ci['noms'] and not any(n.startswith('*.') and h.endswith(n[1:]) for n in ci['noms']):
            ko('le certificat ne couvre pas %s (noms : %s)' % (h, ', '.join(ci['noms']) or '?'))
        else:
            ok('certificat valable pour %s (%s jours restants)' % (h, ci['jours']))

    afficher('== 9. Pare-feu du serveur')
    if cfg['options']['pare_feu']:
        rc, out = run(['nft', 'list', 'table', 'inet', 'mc_email'], ro=True, timeout=10)
        manquants = [str(port(cfg, k)) for k in ('smtp', 'smtps', 'submission', 'imaps') if not re.search(r'\b%d\b' % port(cfg, k), out)]
        if rc != 0 or manquants:
            info('mise à jour des règles nftables')
            ecr = gen.nft(cfg)
            from .core import ecrire_atomique
            ecrire_atomique('/etc/nftables.conf', ecr, 0o755)
            rc2, out2 = run(['nft', '-f', P('/etc/nftables.conf')], timeout=20)
            (ok if rc2 == 0 else ko)('pare-feu : ports de messagerie ouverts' if rc2 == 0 else 'pare-feu : ' + out2[:200])
        else:
            ok('ports de messagerie autorisés')
    else:
        ok('pare-feu non géré par l\'application')
    rc, out = run(['ufw', 'status'], ro=True, timeout=10)
    if rc == 0 and 'Status: active' in out:
        info('ufw est actif : autorisez aussi les ports (ufw allow %s/tcp, etc.)' % port(cfg, 'imaps'))

    afficher('== 10. Adresses bloquées par fail2ban')
    if cfg['options']['fail2ban']:
        import ipaddress
        from .core import ecrire_atomique
        for ch, contenu, mode, *_ in gen.fail2ban(cfg):
            ecrire_atomique(ch, contenu, mode)
        run(['fail2ban-client', 'reload'], timeout=30)
        debloquees = []
        for jail in ('dovecot', 'postfix'):
            rc, out = run(['fail2ban-client', 'status', jail], ro=True, timeout=10)
            m = re.search(r'Banned IP list:\s*(.*)', out)
            for ip in (m.group(1).split() if m else []):
                try:
                    privee = ipaddress.ip_address(ip).is_private
                except ValueError:
                    privee = False
                if privee:
                    run(['fail2ban-client', 'set', jail, 'unbanip', ip], timeout=10)
                    debloquees.append('%s (%s)' % (ip, jail))
                else:
                    info('bloquée depuis Internet : %s (%s)' % (ip, jail))
        if debloquees:
            ko('fail2ban bloquait votre réseau local : ' + ', '.join(debloquees) + ' — DÉBLOQUÉ (le réseau local ne sera plus jamais bloqué)')
            restants -= 1
        else:
            ok('aucune adresse du réseau local bloquée')
    else:
        ok('fail2ban désactivé')

    afficher('== 11. Adresse IP du serveur sur le réseau local')
    ip = _ip_locale()
    rc, dev = run(['sh', '-c', "ip -4 -o route get 192.0.2.1 | sed -n 's/.* dev \\([^ ]*\\).*/\\1/p'"], ro=True, timeout=10)
    dev = dev.strip()
    if ip != '?' and dev:
        rc, out = run(['arping', '-D', '-c', '2', '-w', '3', '-I', dev, ip], ro=True, timeout=10)
        if rc == 127:
            info('arping absent (paquet iputils-arping) : contrôle des doublons d\'adresse sauté')
        elif rc == 1 and re.search(r'reply from', out, re.I):
            mac = (re.search(r'\[([0-9A-Fa-f:]{17})\]', out) or [None, '?'])[1]
            ko('CONFLIT D\'ADRESSE : un autre appareil (MAC %s) utilise aussi %s. Le courrier sera coupé par moments : '
               'donnez une adresse différente à l\'un des deux (réservation DHCP sur le routeur).' % (mac, ip))
        else:
            ok('%s n\'est utilisée par aucun autre appareil' % ip)
    else:
        info('adresse locale introuvable')

    afficher('== 12. Accès depuis Internet (à faire sur la box / le routeur)')
    rc, out = run(['dig', '+short', h, 'A'], ro=True, timeout=10)
    pub = out.strip().splitlines()[-1] if rc == 0 and out.strip() else '?'
    info('%s pointe vers %s ; IP locale de ce serveur : %s' % (h, pub, ip))
    info('Créez ces redirections TCP (box internet, ou chaque appareil s\'il y a un routeur derrière la box) :')
    for ext, inte, lib in ((25, port(cfg, 'smtp'), 'réception du courrier (obligatoire)'), (port(cfg, 'imaps'), port(cfg, 'imaps'), 'IMAPS (Outlook, téléphones)'),
                           (port(cfg, 'smtps'), port(cfg, 'smtps'), 'envoi SSL/TLS'), (port(cfg, 'submission'), port(cfg, 'submission'), 'envoi STARTTLS'),
                           (port(cfg, 'https'), port(cfg, 'https'), 'HTTPS public (autoconfiguration, MTA-STS)')):
        info('   port public %-5d -> %s port %-5d  %s' % (ext, ip, inte, lib))
    info('Box + routeur (ex. Freebox + TP-Link) : la box envoie le port public vers le MÊME port du routeur (25 -> 25),')
    info('puis le routeur envoie vers ce serveur avec le port interne ci-dessus (25 -> %s:%d). Une seule traduction de port, sur le dernier appareil.' % (ip, port(cfg, 'smtp')))
    info('Le nouvel Outlook se connecte depuis les serveurs de Microsoft : il faut ces redirections et un certificat valide.')
    info('Clients sur le réseau local : utilisez toujours le NOM %s, jamais l\'adresse %s (le certificat porte le nom :' % (h, ip))
    info('avec l\'adresse, Outlook coupe la connexion sans message, erreur 0x800CCC0E). Si le nom ne marche pas depuis chez vous,')
    info('ajoutez « %s %s » dans le fichier hosts du PC (C:\\Windows\\System32\\drivers\\etc\\hosts, en administrateur) ou dans votre DNS local.' % (ip, h))

    afficher('')
    afficher('Bilan : %s' % ('tout est bon côté serveur.' if not restants else '%d problème(s) à corriger ci-dessus (lignes ERR).' % restants))
    return restants
