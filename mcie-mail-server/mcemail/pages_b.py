# -*- coding: utf-8 -*-
"""MCIE Mail Server : pages serveur, exploitation et administration."""
import imaplib, os, re, smtplib, ssl, subprocess, time, urllib.parse
from email.message import EmailMessage

from . import apply, checks, delivrabilite, gen, routeurs
from .core import (ACME_DIR, PORTS_LIB, Invalide, RE_CIDR, RE_HOST, audit, audit_lire, check_admin, chemin_ok, domaines_noms, email_ok, hash_admin,
                   job_start, liste_cidr, load_cfg, port, propre, run, save_cfg, totp_nouveau, totp_ok, DRY, P)
from .ui import bouton_action, cache, case, champ, e, fichier, form, liste, pastille, zone


# ------------------------------------------------------------------ fail2ban
def p_fail2ban(rq):
    o = rq.cfg['options']
    corps = '<div class="card">%s</div>' % form('/fail2ban', rq.sess, cache(do='opt') + case('fail2ban', 'Activer fail2ban', o['fail2ban'], 'bloque les adresses qui essaient de deviner des mots de passe (5 échecs en 10 min = 1 h)'), 'Enregistrer')
    for jail in ('postfix', 'dovecot'):
        rc, out = run(['fail2ban-client', 'status', jail], ro=True, timeout=10)
        ips = re.findall(r'Banned IP list:\s*(.*)', out)
        ips = ips[0].split() if ips else []
        lg = ''.join('<tr><td><code>%s</code></td><td>%s</td></tr>' % (e(ip), bouton_action('/fail2ban', rq.sess, 'Débloquer', do='unban', jail=jail, ip=ip)) for ip in ips)
        corps += '<div class="card"><h2>Prison « %s »</h2>%s</div>' % (jail, ('<table><tr><th>Adresse bloquée</th><th></th></tr>%s</table>' % lg if ips else '<p class="help">Aucune adresse bloquée.</p>') if rc == 0 else '<p class="warn">%s</p>' % e(out[:200]))
    return 'fail2ban', corps


def a_fail2ban(rq):
    cfg = rq.cfg
    if rq.f('do') == 'opt':
        cfg['options']['fail2ban'] = rq.f('fail2ban') == '1'
        save_cfg(cfg)
        return [(True, 'Enregistré. Cliquez sur « Appliquer maintenant » en haut de la page.')]
    if rq.f('do') == 'unban':
        ip, jail = rq.f('ip'), rq.f('jail')
        if jail not in ('postfix', 'dovecot') or not RE_CIDR.match(ip):
            raise Invalide('Paramètres invalides.')
        rc, out = run(['fail2ban-client', 'set', jail, 'unbanip', ip])
        return [(rc == 0, 'Adresse débloquée.' if rc == 0 else out[:200])]
    return [(False, 'Action inconnue.')]


# ------------------------------------------------------------------ pare-feu
def p_parefeu(rq):
    cfg = rq.cfg
    pf, o = cfg['pare_feu'], cfg['options']
    corps = ''
    if apply.PF['attente']:
        corps += '<div class="card"><h2 class="warn">Confirmation requise</h2><p>Les règles sont actives. Sans confirmation dans <b data-countdown="%d">…</b>, elles seront retirées automatiquement (protection contre le verrouillage).</p>%s%s</div>' % (
            int(apply.PF['attente']), form('/parefeu', rq.sess, cache(do='confirmer'), 'Je garde l\'accès : confirmer'), form('/parefeu', rq.sess, cache(do='annuler'), 'Annuler maintenant', cls='sec'))
    f = (case('pare_feu', 'Gérer le pare-feu (nftables)', o['pare_feu'], 'table dédiée « mc_email » : ne touche pas aux règles de fail2ban')
         + '<div class="row">' + champ('ssh_port', 'Port SSH', pf['ssh_port'], 'number', min='1', max='65535') + '</div>'
         + zone('admin_reseaux', 'Réseaux autorisés pour SSH et l\'administration', '\n'.join(pf['admin_reseaux']), 3, 'ex. 192.168.1.0/24 ; vide = ouvert à tous (déconseillé)')
         + '<p class="help">Ouverts à tous : %s. Administration (port %d) et SSH : réseaux ci-dessus seulement. Tout le reste est fermé. Ports modifiables dans « Réglages et TLS ».</p>' % (
             ', '.join(str(port(cfg, k)) for k in ('smtp', 'smtps', 'submission', 'imaps', 'http', 'https', 'webmail') + (('sieve',) if o['sieve'] else ())), port(cfg, 'admin')))
    corps += '<div class="card"><h2>Réglages</h2>%s</div>' % form('/parefeu', rq.sess, cache(do='opt') + f)
    if o['pare_feu']:
        corps += '<div class="card"><h2>Appliquer</h2><p>Les règles sont chargées <b>sans être enregistrées</b> ; vous avez 90 secondes pour confirmer que vous avez toujours accès.</p>%s<h3>Aperçu</h3><pre>%s</pre></div>' % (
            form('/parefeu', rq.sess, cache(do='appliquer'), 'Appliquer avec retour automatique', 'Charger les règles du pare-feu ?'), e(gen.nft(cfg)))
    return 'Pare-feu', corps


def a_parefeu(rq):
    cfg = rq.cfg
    do = rq.f('do')
    if do == 'opt':
        pf = cfg['pare_feu']
        cfg['options']['pare_feu'] = rq.f('pare_feu') == '1'
        for k in ('ssh_port',):
            try:
                pf[k] = min(max(int(rq.f(k)), 1), 65535)
            except ValueError:
                raise Invalide('Port invalide.')
        pf['admin_reseaux'] = liste_cidr(rq.f('admin_reseaux'), 'Réseaux')
        save_cfg(cfg)
        return [(True, 'Enregistré.')]
    if do == 'appliquer':
        return apply.pare_feu_appliquer(cfg, rq.sess.get('user', ''))
    if do == 'confirmer':
        return apply.pare_feu_confirmer(cfg, rq.sess.get('user', ''))
    if do == 'annuler':
        return apply.pare_feu_annuler(rq.sess.get('user', ''))
    return [(False, 'Action inconnue.')]


# ------------------------------------------------------------------ serveur
def p_serveur(rq):
    cfg = rq.cfg
    s = cfg['serveur']
    r = s['relais']
    tls = [('snakeoil', 'Auto-signé Debian (essais seulement)'), ('letsencrypt', 'Let\'s Encrypt (certbot)'), ('fichier', 'Mes propres fichiers (importés ou chemins)')]
    f = (cache(do='enreg') + '<h2>Identité</h2>' + champ('hostname', 'Nom complet du serveur', s['hostname'], aide='enregistrement A obligatoire', ph='mail.exemple.fr')
         + '<div class="row">' + champ('taille_max_mo', 'Taille maximale d\'un message (Mo)', s['taille_max_mo'], 'number', min='1', max='500') + champ('quota_defaut_mo', 'Quota de boîte par défaut (Mo)', s['quota_defaut_mo'], 'number', min='50') + '</div>'
         + '<h2>Certificat TLS</h2>' + liste('tls', 'Source du certificat', tls, s['tls'])
         + '<p class="help">Avec « Parcourir… », choisissez vos fichiers : ils sont vérifiés (la clé doit correspondre au certificat) puis installés dans <code>/etc/ssl/mc-email</code>, '
           'et la source passe automatiquement sur « Mes propres fichiers ». Formats : PEM (.crt, .pem, .key) ou DER (.cer, .der).</p>'
         + '<div class="row">' + fichier('cert_fichier', 'Certificat', '.crt,.pem,.cer,.der', 'fichier du serveur', s['cert'] if s['tls'] == 'fichier' else '')
         + fichier('cle_fichier', 'Clé privée', '.key,.pem,.der', 'non chiffrée', s['cle'] if s['tls'] == 'fichier' else '') + '</div>'
         + fichier('chaine_fichier', 'Chaîne intermédiaire (facultatif)', '.crt,.pem,.cer', 'certificat(s) de l\'autorité, ajoutés après le vôtre')
         + case('cert_web', 'Utiliser aussi ce certificat pour l\'administration (port %d)' % port(cfg, 'admin'), False)
         + '<div class="row">' + champ('cert', 'ou chemin du certificat sur le serveur', s['cert'], ph='/etc/ssl/mc-email/mail.crt') + champ('cle', 'ou chemin de la clé', s['cle'], ph='/etc/ssl/mc-email/mail.key') + '</div>'
         + champ('le_email', 'E-mail pour Let\'s Encrypt', s['le_email'], 'email')
         + '<h2>Ports</h2><p class="help">Ports d\'écoute de l\'application et des services. Si vous changez le port d\'administration, l\'interface redémarre sur le nouveau port.</p>'
         + '<div class="row">' + ''.join(champ('port_' + k, lib, port(cfg, k), 'number', min='1', max='65535') for k, lib in PORTS_LIB) + '</div>'
         + '<h2>Réseau et sécurité</h2>' + zone('reseaux', 'Réseaux de confiance (peuvent envoyer sans mot de passe)', '\n'.join(s['reseaux']), 2, 'laisser vide sauf besoin précis (imprimantes, scanners)')
         + case('anti_usurpation', 'Interdire l\'usurpation d\'expéditeur', s['anti_usurpation'], 'un utilisateur ne peut écrire que depuis sa propre adresse (et ses alias)')
         + champ('spf_extra', 'Ajouts au SPF', s['spf_extra'], aide='ex. include:_spf.exemple.net', ph='include:…')
         + champ('alerte_email', 'Alerte par e-mail si un service tombe', s['alerte_email'], 'email', aide='vérification toutes les 5 minutes'))
    f += ('<h2>Relais SMTP sortant</h2><p class="help">Sans relais, le serveur envoie directement (port 25 sortant : chez Free, désactivez « Blocage du protocole SMTP sortant » '
          'et personnalisez le reverse DNS). Avec un relais, le courrier sortant passe par un service SMTP <b>avec identifiant et mot de passe</b>. '
          'Free : serveur <code>smtp.free.fr</code>, port <b>465</b>, identifiant = votre adresse @free.fr, après avoir activé « SMTP authentifié » dans l\'espace abonné. '
          'Port 465 = SSL/TLS, port 587 = STARTTLS.</p>'
          + case('relais_actif', 'Utiliser un relais SMTP', r['actif']) + '<div class="row">' + champ('relais_hote', 'Serveur du relais', r['hote'], ph='smtp.exemple.net') + champ('relais_port', 'Port', r['port'], 'number', aide='465 (SSL/TLS) ou 587 (STARTTLS)')
          + champ('relais_user', 'Identifiant', r['utilisateur'], aide='facultatif') + champ('relais_mdp', 'Mot de passe', '', 'password', aide='vide = inchangé', autocomplete='new-password') + '</div>')
    corps = ''
    if port(cfg, 'smtp') != 25:
        corps += '<div class="card"><p class="warn">Réception sur le port %d : les autres serveurs de messagerie envoient toujours sur le port 25. Redirigez le port 25 de votre box ou routeur vers le port %d de ce serveur.</p></div>' % (port(cfg, 'smtp'), port(cfg, 'smtp'))
    corps += '<div class="card">%s</div>' % form('/serveur', rq.sess, f, fichiers=True)
    corps += ('<div class="card"><h2>Let\'s Encrypt</h2><p>Obtient le certificat pour <code>%s</code>. La validation passe par le port HTTP public de l\'application (%d) : '
              'redirigez le port 80 de votre box vers le port %d de ce serveur. Le renouvellement automatique recharge Postfix, Dovecot et l\'interface.</p>%s'
              '<p>État : <b id="jobstate">—</b></p><pre id="joblog">(aucune tâche)</pre><div data-job="certbot" hidden></div></div>') % (
        e(s['hostname'] or '…'), port(cfg, 'http'), port(cfg, 'http'), form('/serveur', rq.sess, cache(do='certbot'), 'Obtenir le certificat', 'Lancer certbot ?', 'sec'))
    return 'Réglages et TLS', corps


HOOK = ('#!/bin/sh\n# MCIE Mail Server : recharge les services après renouvellement du certificat.\n'
        'systemctl reload postfix dovecot 2>/dev/null || true\nsystemctl restart mc-email-admin 2>/dev/null || true\n'
        'systemctl restart mcie-webmail 2>/dev/null || true\n')


def a_serveur(rq):
    cfg = rq.cfg
    s = cfg['serveur']
    if rq.f('do') == 'certbot':
        if not RE_HOST.match(s['hostname'] or '') or not s['le_email']:
            return [(False, 'Enregistrez d\'abord le nom du serveur et l\'e-mail Let\'s Encrypt.')]
        def hook():
            from .core import ecrire_atomique
            ecrire_atomique('/etc/letsencrypt/renewal-hooks/deploy/mc-email', HOOK, 0o755)
            return 'Script de renouvellement installé.'
        def webroot():
            import os
            os.makedirs(ACME_DIR + '/.well-known/acme-challenge', mode=0o755, exist_ok=True)
            os.chmod(ACME_DIR, 0o755)
            return 'Dossier de validation prêt (servi sur le port %d).' % port(cfg, 'http')

        def basculer():
            c = load_cfg()
            c['serveur']['tls'] = 'letsencrypt'
            save_cfg(c)
            return 'Source du certificat : Let\'s Encrypt. Ouvrez « Appliquer » pour l\'utiliser.'
        steps = [('Préparation', webroot, None),
                 ('certbot', ['certbot', 'certonly', '--webroot', '-w', ACME_DIR, '--non-interactive', '--agree-tos', '--keep-until-expiring',
                              '-m', s['le_email'], '-d', s['hostname']], None),
                 ('Hook de renouvellement', hook, None), ('Réglage', basculer, None)]
        if not job_start('certbot', steps):
            return [(False, 'Une demande de certificat est déjà en cours.')]
        return [(True, 'Demande de certificat lancée : suivez le journal.')]
    h = propre(rq.f('hostname'), 'Nom du serveur', 253).lower()
    if h and not RE_HOST.match(h):
        raise Invalide('Nom du serveur invalide (ex. mail.exemple.fr).')
    s['hostname'] = h
    for k, mini, maxi in (('taille_max_mo', 1, 500), ('quota_defaut_mo', 50, 10000000)):
        try:
            s[k] = min(max(int(rq.f(k)), mini), maxi)
        except ValueError:
            raise Invalide('Valeur numérique invalide.')
    s['tls'] = rq.f('tls') if rq.f('tls') in ('snakeoil', 'letsencrypt', 'fichier') else 'snakeoil'
    s['cert'], s['cle'] = chemin_ok(rq.f('cert'), 'Certificat'), chemin_ok(rq.f('cle'), 'Clé')
    msgs = []
    fc, fk, fch = rq.fichier('cert_fichier'), rq.fichier('cle_fichier'), rq.fichier('chaine_fichier')
    if fc or fk or fch:
        if not (fc and fk):
            raise Invalide('Pour importer un certificat, choisissez le certificat ET la clé privée (boutons « Parcourir… »).')
        s['cert'], s['cle'], txt = apply.importer_certificat(fc[1], fk[1], fch[1] if fch else None)
        s['tls'] = 'fichier'
        msgs.append((True, txt))
        audit(rq.sess.get('user', ''), 'certificat importé', fc[0])
    vus, ancien_admin = {}, port(cfg, 'admin')
    for k, lib in PORTS_LIB:
        try:
            v = int(rq.f('port_' + k) or port(cfg, k))
        except ValueError:
            raise Invalide('Port invalide : %s.' % lib)
        if not 1 <= v <= 65535:
            raise Invalide('Port hors limites : %s.' % lib)
        if v in vus:
            raise Invalide('Le port %d est utilisé deux fois (%s et %s).' % (v, vus[v], lib))
        vus[v] = lib
        cfg['ports'][k] = v
    s['le_email'] = propre(rq.f('le_email'), 'E-mail', 200)
    s['reseaux'] = liste_cidr(rq.f('reseaux'), 'Réseaux de confiance')
    s['anti_usurpation'] = rq.f('anti_usurpation') == '1'
    s['spf_extra'] = propre(rq.f('spf_extra'), 'SPF', 200)
    if s['spf_extra'] and not re.match(r'^[A-Za-z0-9:._/+ \-]+$', s['spf_extra']):
        raise Invalide('SPF : caractères non autorisés.')
    s['alerte_email'] = email_ok(rq.f('alerte_email')) if rq.f('alerte_email').strip() else ''
    r = s['relais']
    r['actif'] = rq.f('relais_actif') == '1'
    r['hote'] = propre(rq.f('relais_hote'), 'Relais', 253).lower()
    if r['hote'] and not RE_HOST.match(r['hote']):
        raise Invalide('Serveur du relais invalide.')
    try:
        r['port'] = min(max(int(rq.f('relais_port') or 587), 1), 65535)
    except ValueError:
        raise Invalide('Port du relais invalide.')
    r['utilisateur'] = propre(rq.f('relais_user'), 'Identifiant du relais', 200)
    if rq.f('relais_mdp'):
        r['mdp'] = propre(rq.f('relais_mdp'), 'Mot de passe du relais', 200)
    save_cfg(cfg)
    msgs.append((True, 'Réglages enregistrés. Cliquez sur « Appliquer maintenant » en haut de la page.'))
    if rq.f('cert_web') == '1':
        from .gen import chemins_tls
        msgs.append((True, apply.cert_interface_web(*chemins_tls(cfg))))
    elif port(cfg, 'admin') != ancien_admin:
        run(['systemd-run', '--on-active=3', '--unit=mc-email-admin-restart-%d' % int(time.time()), 'systemctl', 'restart', 'mc-email-admin'])
        msgs.append((True, 'L\'administration redémarre sur le port %d : ouvrez https://%s:%d (pensez au pare-feu).' % (port(cfg, 'admin'), s['hostname'] or 'IP-DU-SERVEUR', port(cfg, 'admin'))))
    return msgs


# ------------------------------------------------------------------ installation
def p_installation(rq):
    cfg = rq.cfg
    ver, nom = checks.debian_version()
    lignes = ''.join('<tr><td><code>%s</code></td><td class="%s">%s</td></tr>' % (e(p), 'ok' if apply.pkg_ok(p) else 'ko', 'installé' if apply.pkg_ok(p) else 'absent') for p in apply.paquets(cfg))
    corps = '<div class="card"><h2>Système</h2><p>%s. MCIE Mail Server est conçu pour <b>Debian 13</b> (Postfix 3.10, Dovecot 2.4, Rspamd).</p></div>' % e(nom)
    corps += '<div class="card"><h2>Paquets nécessaires</h2><table><tr><th>Paquet</th><th>État</th></tr>%s</table>%s</div>' % (
        lignes, form('/installation', rq.sess, cache(do='paquets'), 'Installer ce qui manque', 'Installer les paquets manquants ?'))
    corps += '<div class="card"><h2>Journal</h2><p>État : <b id="jobstate">—</b></p><pre id="joblog">(aucune tâche)</pre><div data-job="install" hidden></div></div>'
    return 'Installation', corps


def a_installation(rq):
    if rq.f('do') == 'paquets':
        if not job_start('install', apply.installer_etapes(rq.cfg)):
            return [(False, 'Une installation est déjà en cours.')]
        audit(rq.sess.get('user', ''), 'installation', 'paquets')
        return [(True, 'Installation lancée : suivez le journal.')]
    return [(False, 'Action inconnue.')]


# ------------------------------------------------------------------ DNS
def p_dns(rq):
    cfg = rq.cfg
    if not cfg['serveur']['hostname'] or not cfg['domaines']:
        return 'DNS', '<div class="card"><p>Renseignez d\'abord le <a href="/serveur">serveur</a> et les <a href="/domaines">domaines</a>.</p></div>'
    h = cfg['serveur']['hostname']
    corps = '<div class="card"><h2>Serveur</h2><table><tr><th>Type</th><th>Nom</th><th>Valeur</th></tr><tr><td>A</td><td><code>%s</code></td><td>IP publique du serveur</td></tr><tr><td>PTR</td><td>IP publique</td><td><code>%s</code> <span class="help">— à demander à votre fournisseur d\'accès</span></td></tr></table></div>' % (e(h), e(h))
    verif = rq.sess.pop('dnsres', {})
    for d in cfg['domaines']:
        if not d['actif']:
            continue
        rows = ''.join('<tr><td>%s</td><td><code>%s</code></td><td><code>%s</code></td></tr>' % (t, e(n), e(v)) for t, n, v, _ in checks.enregistrements(cfg, d))
        res = verif.get(d['nom'])
        r = ''.join('<li>%s %s</li>' % (pastille(s), e(t)) for s, t in res) if res else ''
        corps += '<div class="card"><h2>%s</h2><table><tr><th>Type</th><th>Nom</th><th>Valeur</th></tr>%s</table>%s%s</div>' % (
            e(d['nom']), rows, form('/dns', rq.sess, cache(do='verif', dom=d['nom']), 'Vérifier le DNS public', cls='sec'), '<ul>%s</ul>' % r if r else '')
        corps += ('<h3>MTA-STS (facultatif)</h3><p class="help">L\'application sert ce texte sur son port HTTPS public (%d) : <code>/.well-known/mta-sts.txt</code>. Il doit être joignable sur <code>https://mta-sts.%s/.well-known/mta-sts.txt</code> (port 443 de la box redirigé vers %d, certificat valable pour ce nom).</p><pre>%s</pre>' % (port(cfg, 'https'), e(d['nom']), port(cfg, 'https'), e(gen.mta_sts(cfg))))
    return 'DNS', corps


def a_dns(rq):
    cfg = rq.cfg
    d = next((x for x in cfg['domaines'] if x['nom'] == rq.f('dom')), None)
    if not d:
        raise Invalide('Domaine inconnu.')
    rq.sess.setdefault('dnsres', {})[d['nom']] = checks.verifier_dns(cfg, d)
    return [(True, 'Vérification terminée.')]


# ------------------------------------------------------------------ clients
def p_clients(rq):
    cfg = rq.cfg
    h = cfg['serveur']['hostname'] or 'mail.exemple.fr'
    d = (domaines_noms(cfg) or ['exemple.fr'])[0]
    t = ('<table><tr><th></th><th>Serveur</th><th>Port</th><th>Sécurité</th><th>Identifiant</th></tr>'
         '<tr><td><b>Réception IMAP</b></td><td><code>%s</code></td><td>%d</td><td>SSL/TLS</td><td>adresse e-mail complète</td></tr>'
         '<tr><td><b>Envoi SMTP</b></td><td><code>%s</code></td><td>%d (SSL/TLS) ou %d (STARTTLS)</td><td>mot de passe normal</td><td>adresse e-mail complète</td></tr>%s</table>') % (
        e(h), port(cfg, 'imaps'), e(h), port(cfg, 'smtps'), port(cfg, 'submission'),
        '<tr><td><b>Filtres Sieve</b></td><td><code>%s</code></td><td>%d</td><td>STARTTLS</td><td>adresse e-mail complète</td></tr>' % (e(h), port(cfg, 'sieve')) if cfg['options']['sieve'] else '')
    corps = '<div class="card"><h2>Paramètres à donner aux utilisateurs</h2>%s</div>' % t
    corps += ('<div class="card"><h2>Depuis le réseau local</h2><p>Indiquez toujours le nom <code>%s</code> comme serveur, <b>jamais l\'adresse IP</b> : '
              'le certificat porte ce nom, et avec une adresse IP Outlook coupe la connexion sans explication (erreur 0x800CCC0E).</p>'
              '<p class="help">Si ce nom ne joint pas le serveur depuis chez vous (box qui ne fait pas « boucle locale »), associez-le à l\'adresse locale du serveur : '
              'dans votre DNS local, ou dans le fichier hosts du PC (<code>C:\\Windows\\System32\\drivers\\etc\\hosts</code>, ouvert en administrateur) avec la ligne '
              '<code>IP-DU-SERVEUR %s</code>.</p></div>') % (e(h), e(h))
    corps += ('<div class="card"><h2>Configuration automatique (Thunderbird)</h2><p class="help">L\'application publie ce fichier sur son port HTTPS public : '
              '<code>https://%s:%d/mail/config-v1.1.xml</code>. Pour une détection automatique, faites pointer <code>autoconfig.%s</code> vers ce serveur '
              'et redirigez le port 443 de votre box vers le port %d.</p><pre>%s</pre></div>') % (e(h), port(cfg, 'https'), e(d), port(cfg, 'https'), e(gen.autoconfig_xml(cfg, d)))
    return 'Configuration des clients', corps


# ------------------------------------------------------------------ file d'attente
def p_file(rq):
    rc, out, msgs = checks.file_attente()
    voir = (rq.query.get('voir') or [''])[0]
    lignes = ''
    for m in msgs[:200]:
        qid = str(m.get('queue_id', ''))
        if not re.match(r'^[0-9A-Za-z]{6,20}$', qid):
            continue
        dest = ', '.join(r.get('address', '') for r in m.get('recipients', []))
        raison = ' ; '.join(r.get('delay_reason', '') for r in m.get('recipients', []) if r.get('delay_reason'))
        lignes += '<tr><td><code>%s</code><br><span class="help">%s</span></td><td>%s</td><td>%s</td><td>%s</td><td><a class="btn mini" href="/file?voir=%s">Voir</a>%s%s%s</td></tr>' % (
            e(qid), e(m.get('queue_name', '')), e(m.get('sender', '')), e(dest), e(raison), e(qid),
            bouton_action('/file', rq.sess, 'Relancer', do='requeue', id=qid), bouton_action('/file', rq.sess, 'Retenir', do='hold', id=qid),
            bouton_action('/file', rq.sess, 'Supprimer', 'Supprimer ce message ?', 'danger mini', do='suppr', id=qid))
    corps = '<div class="card"><h2>Messages en attente (%d)</h2>%s<table><tr><th>Id</th><th>Expéditeur</th><th>Destinataires</th><th>Raison</th><th></th></tr>%s</table>%s%s</div>' % (
        len(msgs), '<p class="warn">%s</p>' % e(out) if rc != 0 else '', lignes or '<tr><td colspan="5">File vide.</td></tr>',
        form('/file', rq.sess, cache(do='flush'), 'Tout relancer', cls='sec'), form('/file', rq.sess, cache(do='tout'), 'Tout supprimer', 'Supprimer TOUS les messages en attente ?', 'danger'))
    if re.match(r'^[0-9A-Za-z]{6,20}$', voir):
        rc, out = run(['postcat', '-q', voir], ro=True, timeout=15)
        corps += '<div class="card"><h2>Message %s</h2><pre>%s</pre></div>' % (e(voir), e(out[:20000]))
    return 'File d\'attente', corps


def a_file(rq):
    do, i = rq.f('do'), rq.f('id')
    if do == 'flush':
        rc, out = run(['postqueue', '-f'])
        return [(rc == 0, 'File relancée.' if rc == 0 else out[:200])]
    if do == 'tout':
        rc, out = run(['postsuper', '-d', 'ALL'])
        return [(rc == 0, 'File vidée.' if rc == 0 else out[:200])]
    if not re.match(r'^[0-9A-Za-z]{6,20}$', i):
        raise Invalide('Identifiant invalide.')
    flag = {'suppr': '-d', 'requeue': '-r', 'hold': '-h'}.get(do)
    if not flag:
        return [(False, 'Action inconnue.')]
    rc, out = run(['postsuper', flag, i])
    return [(rc == 0, 'Fait.' if rc == 0 else out[:200])]


# ------------------------------------------------------------------ journaux
def p_journaux(rq):
    q = (rq.query.get('q') or [''])[0][:100]
    u = (rq.query.get('u') or ['tout'])[0]
    brut = (rq.query.get('n') or ['300'])[0]
    n = min(max(int(brut), 20), 5000) if brut.isdigit() else 300
    unites = {'tout': checks.UNITES_MAIL, 'postfix': ['postfix@-', 'postfix'], 'dovecot': ['dovecot'], 'rspamd': ['rspamd'], 'fail2ban': ['fail2ban'], 'app': ['mc-email-admin']}.get(u, checks.UNITES_MAIL)
    t = checks.journal(unites, n=n * 5 if q else n)
    lignes = t.splitlines()
    if q:
        lignes = [l for l in lignes if q.lower() in l.lower()][-n:]
    sel = '<div class="f"><label for="u">Source</label><select id="u" name="u">%s</select></div>' % ''.join('<option value="%s"%s>%s</option>' % (k, ' selected' if k == u else '', v) for k, v in (('tout', 'Tout le courrier'), ('postfix', 'Postfix'), ('dovecot', 'Dovecot'), ('rspamd', 'Rspamd'), ('fail2ban', 'fail2ban'), ('app', 'Cette application')))
    corps = '<div class="card"><form method="get" action="/journaux"><div class="row">%s%s%s</div><button>Afficher</button></form><p class="help">Suivi d\'un message : saisissez l\'adresse (expéditeur ou destinataire), un identifiant de file ou une adresse IP.</p></div>' % (
        sel, champ('q', 'Filtrer / suivre', q, ph='prenom.nom@exemple.fr'), champ('n', 'Lignes', n, 'number', min='20', max='5000'))
    corps += '<div class="card"><pre>%s</pre></div>' % e('\n'.join(lignes) or 'Aucune ligne.')
    return 'Journaux et suivi', corps


# ------------------------------------------------------------------ tests
def test_imap(adresse, mdp):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        m = imaplib.IMAP4_SSL('127.0.0.1', port(load_cfg(), 'imaps'), ssl_context=ctx, timeout=15)
        m.login(adresse, mdp)
        n = m.select('INBOX')[1][0].decode()
        m.logout()
        return True, 'Connexion IMAP réussie (%s message(s) dans la boîte de réception).' % n
    except Exception as ex:  # noqa
        return False, 'Échec IMAP : %s' % ex


def test_envoi(adresse, mdp, dest):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    msg = EmailMessage()
    msg['From'], msg['To'], msg['Subject'] = adresse, dest, 'Test MCIE Mail Server'
    msg.set_content('Message de test envoyé depuis MCIE Mail Server.')
    try:
        p = port(load_cfg(), 'submission')
        with smtplib.SMTP('127.0.0.1', p, timeout=20) as s:
            s.starttls(context=ctx)
            s.login(adresse, mdp)
            s.send_message(msg)
        return True, 'Message envoyé à %s (port %d, authentifié).' % (dest, p)
    except Exception as ex:  # noqa
        return False, 'Échec SMTP : %s' % ex


def p_tests(rq):
    doms = domaines_noms(rq.cfg)
    ph = 'prenom.nom@' + (doms[0] if doms else 'exemple.fr')
    corps = '<div class="card"><h2>Connexion IMAP</h2><p class="help">Teste l\'authentification complète (annuaire inclus) sur le port IMAPS. Le mot de passe n\'est pas conservé.</p>%s</div>' % form('/tests', rq.sess,
        cache(do='imap') + champ('email', 'Adresse', '', 'email', ph=ph) + champ('mdp', 'Mot de passe', '', 'password', autocomplete='off'), 'Tester IMAP')
    corps += '<div class="card"><h2>Envoi d\'un message de test</h2>%s</div>' % form('/tests', rq.sess,
        cache(do='smtp') + champ('email', 'Adresse expéditrice', '', 'email', ph=ph) + champ('mdp', 'Mot de passe', '', 'password', autocomplete='off') + champ('dest', 'Destinataire', '', 'email', ph='vous@exemple.com'), 'Envoyer')
    return 'Tests', corps


def a_tests(rq):
    mail = email_ok(rq.f('email'))
    if rq.f('do') == 'imap':
        return [test_imap(mail, rq.f('mdp'))]
    if rq.f('do') == 'smtp':
        return [test_envoi(mail, rq.f('mdp'), email_ok(rq.f('dest')))]
    return [(False, 'Action inconnue.')]


# ------------------------------------------------------------------ appliquer
def p_appliquer(rq):
    cfg = rq.cfg
    manque = [x for x in apply.paquets(cfg) if not apply.pkg_ok(x)]
    if manque:
        return 'Appliquer la configuration', ('<div class="card"><p class="ko">Paquets manquants : %s.</p><p>Installez-les d\'abord : <a class="btn" href="/installation">Installation</a></p></div>' % e(', '.join(manque)))
    try:
        gen.verifier(cfg)
        fic = gen.tous_fichiers(cfg)
        apercu = ''
        for ch, contenu, *_ in fic:
            cache_ = re.sub(r'(?im)^(\s*(?:bind_pw|dnpass|ldap_auth_dn_password)\s*=\s*).*$', r'\1********', contenu)
            if ch.endswith('/users'):
                cache_ = re.sub(r'(?m)^([^:]+):[^:]*(.*)$', r'\1:{…}\2', cache_)
            if ch.endswith('sasl_passwd'):
                cache_ = re.sub(r':.*$', ':********', cache_, flags=re.M)
            apercu += '<h3><code>%s</code></h3><pre>%s</pre>' % (e(ch), e(cache_ or '(vide)'))
        pc = '\n'.join('postconf -e %s = %s' % kv for kv in gen.postconf(cfg))
        corps = ('<div class="card"><p>Avant d\'écrire, un <b>instantané</b> est pris. Les fichiers sont validés (<code>postfix check</code>, <code>doveconf -n</code>, <code>rspamadm configtest</code>) ; '
                 'en cas d\'erreur, tout est <b>remis automatiquement</b> dans l\'état précédent et rien n\'est redémarré.</p>%s</div>' % form('/appliquer', rq.sess, '', 'Appliquer la configuration', 'Écrire la configuration et redémarrer les services ?'))
        corps += '<div class="card"><h2>Aperçu</h2><h3>Réglages Postfix</h3><pre>%s</pre>%s</div>' % (e(pc), apercu)
    except Invalide as ex:
        corps = '<div class="card"><p class="ko">%s</p></div>' % e(ex)
    return 'Appliquer la configuration', corps


def a_appliquer(rq):
    return apply.appliquer(rq.cfg, rq.sess.get('user', ''))


# ------------------------------------------------------------------ sauvegardes
def p_sauvegardes(rq):
    sn = apply.snapshots()
    lignes = ''.join('<tr><td><code>%s</code></td><td>%s</td><td>%s</td><td>%s</td></tr>' % (e(s['id']), e(s['libelle']), s['fichiers'], bouton_action('/sauvegardes', rq.sess, 'Restaurer les fichiers', 'Remettre les fichiers de cet instantané ? (puis « Appliquer » ou redémarrez les services)', do='restaurer', id=s['id'])) for s in sn)
    corps = '<div class="card"><h2>Instantanés (%d)</h2><p class="help">Pris automatiquement avant chaque application ; les 30 derniers sont conservés.</p><table><tr><th>Instantané</th><th>Origine</th><th>Fichiers</th><th></th></tr>%s</table>%s</div>' % (
        len(sn), lignes or '<tr><td colspan="4">Aucun.</td></tr>', form('/sauvegardes', rq.sess, cache(do='creer'), 'Créer un instantané maintenant', cls='sec'))
    corps += ('<div class="card"><h2>Sauvegarde complète</h2><p>Archive de la configuration de l\'application, des clés DKIM et des fichiers générés. <b>Elle contient des secrets : conservez-la en lieu sûr.</b> Les e-mails eux-mêmes (<code>/var/mail/vhosts</code>) se sauvegardent séparément.</p>'
              '<a class="btn" href="/telecharger/sauvegarde">Télécharger la sauvegarde</a></div>')
    corps += ('<div class="card"><h2>Restaurer une sauvegarde</h2><p class="help">Restaure la configuration et les clés DKIM (pas les fichiers système) ; ensuite, « Appliquer ».</p>'
              '%s</div>' % form('/sauvegardes/restaurer', rq.sess, fichier('archive', 'Archive de sauvegarde', '.gz,.tgz'), 'Restaurer', 'Remplacer la configuration actuelle ?', fichiers=True))
    return 'Sauvegardes', corps


def a_sauvegardes(rq):
    do = rq.f('do')
    if do == 'creer':
        return [(True, 'Instantané créé : ' + apply.snapshot_creer(rq.cfg, 'Manuel'))]
    if do == 'restaurer':
        n = apply.snapshot_restaurer(rq.f('id'))
        audit(rq.sess.get('user', ''), 'restauration', rq.f('id'))
        return [(True, '%d fichier(s) restauré(s). Redémarrez les services via « Appliquer ».' % n)]
    return [(False, 'Action inconnue.')]


# ------------------------------------------------------------------ administration
def p_securite(rq):
    cfg = rq.cfg
    me = next((a for a in cfg['admins'] if a['user'] == rq.sess.get('user')), None) or {}
    corps = '<div class="card"><h2>Mon mot de passe</h2>%s</div>' % form('/securite', rq.sess, cache(do='mdp') + champ('actuel', 'Mot de passe actuel', '', 'password', autocomplete='current-password')
        + champ('nouveau', 'Nouveau mot de passe', '', 'password', aide='12 caractères minimum', autocomplete='new-password', data_longueur='12') + champ('confirm', 'Répétez le nouveau mot de passe', '', 'password', autocomplete='new-password', data_repete='nouveau'), 'Changer')
    if me.get('totp_on'):
        corps += '<div class="card"><h2>Double authentification</h2><p class="ok">Activée.</p>%s</div>' % form('/securite', rq.sess, cache(do='totp_off') + champ('actuel', 'Mot de passe', '', 'password', autocomplete='current-password'), 'Désactiver', 'Désactiver la double authentification ?', 'danger')
    elif me.get('totp'):
        uri = 'otpauth://totp/MC-Email%%20Admin:%s?secret=%s&issuer=MC-Email%%20Admin' % (urllib.parse.quote(me['user']), me['totp'])
        corps += '<div class="card"><h2>Activer la double authentification</h2><p>Dans votre application d\'authentification (FreeOTP, Aegis, Google Authenticator…), ajoutez un compte avec cette clé :</p><pre>%s</pre><p class="help">Ou ce lien : <code>%s</code></p>%s</div>' % (
            e(me['totp']), e(uri), form('/securite', rq.sess, cache(do='totp_ok') + champ('code', 'Code à 6 chiffres', '', inputmode='numeric', maxlength='8'), 'Valider et activer'))
    else:
        corps += '<div class="card"><h2>Double authentification (TOTP)</h2><p>Protège la connexion par un code à usage unique.</p>%s</div>' % form('/securite', rq.sess, cache(do='totp_init'), 'Préparer l\'activation', cls='sec')
    lignes = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (e(a['user']), '2FA' if a.get('totp_on') else '—', bouton_action('/securite', rq.sess, 'Supprimer', 'Supprimer l\'administrateur %s ?' % a['user'], 'danger mini', do='adm_suppr', user=a['user']) if a['user'] != rq.sess.get('user') else '(vous)') for a in cfg['admins'])
    corps += '<div class="card"><h2>Administrateurs</h2><table><tr><th>Identifiant</th><th>2FA</th><th></th></tr>%s</table>%s</div>' % (lignes, form('/securite', rq.sess, cache(do='adm_ajout') + '<div class="row">%s%s</div>' % (champ('user', 'Identifiant', '', ph='prenom'), champ('mdp', 'Mot de passe', '', 'password', aide='12 caractères minimum', autocomplete='new-password')), 'Ajouter un administrateur'))
    w = cfg['web']
    corps += '<div class="card"><h2>Accès à l\'interface</h2>%s</div>' % form('/securite', rq.sess, cache(do='web') + zone('ip_autorisees', 'Adresses autorisées à se connecter', '\n'.join(w['ip_autorisees']), 3, 'vide = toutes ; ex. 192.168.1.0/24') + champ('session_min', 'Durée d\'inactivité avant déconnexion (minutes)', w['session_min'], 'number', min='5', max='480'), 'Enregistrer')
    return 'Comptes admin et 2FA', corps


def a_securite(rq):
    cfg = rq.cfg
    user = rq.sess.get('user')
    me = next((a for a in cfg['admins'] if a['user'] == user), None)
    do = rq.f('do')
    if do == 'web':
        import ipaddress
        L = liste_cidr(rq.f('ip_autorisees'), 'Adresses')
        for x in L:
            try:
                ipaddress.ip_network(x, strict=False)
            except ValueError:
                raise Invalide('Adresse invalide : %s' % x)
        cfg['web']['ip_autorisees'] = L
        try:
            cfg['web']['session_min'] = min(max(int(rq.f('session_min')), 5), 480)
        except ValueError:
            raise Invalide('Durée invalide.')
        save_cfg(cfg)
        return [(True, 'Enregistré (pris en compte à la prochaine requête). Attention à ne pas vous exclure vous-même.')]
    if do == 'adm_ajout':
        u = rq.f('user').strip().lower()
        if not re.match(r'^[a-z0-9_.\-]{3,32}$', u):
            raise Invalide('Identifiant : 3 à 32 caractères (lettres, chiffres, . _ -).')
        if any(a['user'] == u for a in cfg['admins']):
            raise Invalide('Cet identifiant existe déjà.')
        if len(rq.f('mdp')) < 12:
            raise Invalide('Mot de passe : 12 caractères minimum.')
        cfg['admins'].append({'user': u, 'hash': hash_admin(rq.f('mdp')), 'totp': '', 'totp_on': False, 'premiere': True})
        save_cfg(cfg)
        audit(user, 'admin ajouté', u)
        return [(True, 'Administrateur ajouté.')]
    if do == 'adm_suppr':
        if rq.f('user') == user or len(cfg['admins']) < 2:
            raise Invalide('Impossible de supprimer ce compte.')
        cfg['admins'] = [a for a in cfg['admins'] if a['user'] != rq.f('user')]
        save_cfg(cfg)
        audit(user, 'admin supprimé', rq.f('user'))
        return [(True, 'Administrateur supprimé.')]
    if not me:
        raise Invalide('Compte introuvable.')
    if do == 'mdp':
        if not check_admin(rq.f('actuel'), me['hash']):
            raise Invalide('Mot de passe actuel incorrect.')
        if len(rq.f('nouveau')) < 12:
            raise Invalide('Nouveau mot de passe : 12 caractères minimum.')
        if rq.f('nouveau') != rq.f('confirm'):
            raise Invalide('La confirmation ne correspond pas.')
        me['hash'], me['premiere'], me['defaut'] = hash_admin(rq.f('nouveau')), False, False
        save_cfg(cfg)
        audit(user, 'mot de passe modifié')
        return [(True, 'Mot de passe modifié.')]
    if do == 'totp_init':
        me['totp'], me['totp_on'] = totp_nouveau(), False
        save_cfg(cfg)
        return [(True, 'Clé générée : ajoutez-la dans votre application puis saisissez un code.')]
    if do == 'totp_ok':
        if not totp_ok(me.get('totp', ''), rq.f('code')):
            raise Invalide('Code incorrect.')
        me['totp_on'] = True
        save_cfg(cfg)
        audit(user, '2FA activée')
        return [(True, 'Double authentification activée.')]
    if do == 'totp_off':
        if not check_admin(rq.f('actuel'), me['hash']):
            raise Invalide('Mot de passe incorrect.')
        me['totp'], me['totp_on'] = '', False
        save_cfg(cfg)
        audit(user, '2FA désactivée')
        return [(True, 'Double authentification désactivée.')]
    return [(False, 'Action inconnue.')]


def p_audit(rq):
    L = audit_lire(300)
    corps = '<div class="card"><table><tr><th>Date</th><th>Utilisateur</th><th>Action</th><th>Détail</th></tr>%s</table></div>' % (
        ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % e(c) for c in (l + ['', '', '', ''])[:4]) for l in L) or '<tr><td colspan="4">Aucune entrée.</td></tr>')
    return 'Journal d\'audit', corps


# ------------------------------------------------------------------ délivrabilité (anti-spam sortant)
def p_delivrabilite(rq):
    cfg = rq.cfg
    if not cfg['serveur']['hostname'] or not cfg['domaines']:
        return 'Délivrabilité', '<div class="card"><p>Renseignez d\'abord le <a href="/serveur">serveur</a> et les <a href="/domaines">domaines</a>.</p></div>'
    res = rq.sess.pop('deliv', {})
    corps = ('<div class="card"><h2>Pourquoi mes messages arrivent-ils en « Indésirables » ?</h2>'
             '<p>Gmail, iCloud, Outlook.com, Orange, Free… vérifient quatre choses sur chaque message reçu. Il suffit d\'un point au rouge pour finir en indésirables :</p>'
             '<ol><li><b>SPF</b> : le domaine autorise-t-il l\'adresse IP qui envoie ?</li><li><b>DKIM</b> : le message est-il signé avec la clé publiée dans le DNS ?</li>'
             '<li><b>DMARC</b> : le domaine publie-t-il sa politique ?</li><li><b>DNS inverse (PTR)</b> et <b>listes noires</b> : l\'IP porte-t-elle le nom du serveur ?</li></ol>'
             '<p class="help">Cliquez sur « Analyser » : chaque point rouge affiche la correction exacte à faire chez votre hébergeur DNS (Amen, OVH, Gandi, Ionos…). '
             'Les changements DNS prennent de 5 minutes à quelques heures.</p></div>')
    for d in cfg['domaines']:
        if not d['actif']:
            continue
        r = res.get(d['nom'])
        tab = ''
        if r:
            tab = '<table><tr><th></th><th>Point</th><th>Constat</th><th>Correction</th></tr>%s</table>' % ''.join(
                '<tr><td>%s</td><td><b>%s</b></td><td>%s</td><td>%s</td></tr>' % (pastille(st), e(pt), e(c), '<code>%s</code>' % e(x) if x else '—') for st, pt, c, x in r['bilan'])
            nb = sum(1 for x in r['bilan'] if x[0] == 'ko')
            tab = ('<p class="%s"><b>%s</b></p>' % ('ok' if not nb else 'warn', 'Tout est correct : vos messages doivent arriver en boîte de réception.' if not nb
                    else '%d point(s) à corriger.' % nb)) + tab + '<h3>Zone DNS à recopier chez votre hébergeur</h3><pre>%s</pre>' % e(r['zone'])
        corps += '<div class="card"><h2>%s</h2>%s%s%s</div>' % (
            e(d['nom']), form('/delivrabilite', rq.sess, cache(do='analyse', dom=d['nom']), 'Analyser', cls='sec', inline=True),
            form('/delivrabilite', rq.sess, cache(do='test', dom=d['nom']) + champ('dest', 'Envoyer un message de test à', '', 'email',
                 aide='votre adresse Gmail/iCloud, ou l\'adresse donnée par www.mail-tester.com (note sur 10)', ph='vous@gmail.com'), 'Envoyer le test', cls='sec'), tab)
    corps += ('<div class="card"><h2>Courrier reçu classé à tort en indésirable</h2><p>Les messages de vos propres domaines, signés DKIM, ne sont plus jamais classés en '
              'indésirables. Pour un expéditeur extérieur : <a href="/listes">Expéditeurs autorisés</a>. Pour être moins strict : '
              '<a href="/antispam">Antispam</a> › Seuil « indésirable » (8 à 10).</p></div>')
    return 'Délivrabilité', corps


def a_delivrabilite(rq):
    cfg = rq.cfg
    d = next((x for x in cfg['domaines'] if x['nom'] == rq.f('dom')), None)
    if not d:
        raise Invalide('Domaine inconnu.')
    if rq.f('do') == 'analyse':
        ip = checks.ip_publique()
        rq.sess.setdefault('deliv', {})[d['nom']] = {'bilan': delivrabilite.bilan(cfg, d, ip), 'zone': delivrabilite.zone(cfg, d, ip)}
        return [(True, 'Analyse terminée.')]
    if rq.f('do') == 'test':
        dest = rq.f('dest').strip()
        if not email_ok(dest):
            raise Invalide('Adresse de destination invalide.')
        m = EmailMessage()
        m['From'] = 'contact@%s' % d['nom']
        m['To'] = dest
        m['Subject'] = 'Test de délivrabilité — MCIE Mail Server'
        m['Message-ID'] = '<%s.test@%s>' % (int(time.time()), cfg['serveur']['hostname'])
        m['Date'] = time.strftime('%a, %d %b %Y %H:%M:%S +0000', time.gmtime())
        m.set_content('Bonjour,\n\nCe message de test a été envoyé par le serveur %s pour le domaine %s.\n'
                      'S\'il est arrivé dans « Indésirables », ouvrez MCIE Mail Server › Délivrabilité › Analyser.\n\nCordialement,\n%s\n'
                      % (cfg['serveur']['hostname'], d['nom'], d['nom']))
        rc, out = run(['/usr/sbin/sendmail', '-f', 'contact@%s' % d['nom'], '-t'], inp=m.as_string(), timeout=30)
        return [(rc == 0, 'Message remis au serveur : vérifiez la boîte de %s (et « Journaux et suivi »).' % dest if rc == 0 else out[:200])]
    return [(False, 'Action inconnue.')]


# ------------------------------------------------------------------ ouverture des ports (box, routeurs, pare-feu)
def p_ports(rq):
    cfg = rq.cfg
    lp = ''.join('<tr><td>%s</td><td><b>%d</b></td><td>%d</td><td>TCP</td></tr>' % (e(n), a, b) for n, a, b in routeurs.ports_a_ouvrir(cfg))
    corps = ('<div class="card"><h2>Redirections à créer</h2><p>Sur la box (ou le routeur relié à Internet), redirigez vers l\'adresse locale du serveur :</p>'
             '<table><tr><th>Service</th><th>Port externe</th><th>Port interne (serveur)</th><th>Protocole</th></tr>%s</table>'
             '<p class="help">Avant tout, donnez au serveur une adresse fixe (réservation DHCP sur la box ou le routeur). '
             'Box + routeur : sur la box, redirigez vers l\'adresse WAN du routeur ; sur le routeur, vers le serveur.</p></div>') % lp
    cats = {}
    for a in routeurs.APPAREILS:
        cats.setdefault(a[2], []).append(a)
    for cat, L in cats.items():
        corps += '<div class="card"><h2>%s</h2><table><tr><th>Appareil</th><th>Adresse</th><th>Menu</th><th>Remarques</th></tr>%s</table></div>' % (
            e(cat), ''.join('<tr id="%s"><td><b>%s</b></td><td><code>%s</code></td><td>%s</td><td class="help">%s</td></tr>' % (e(i), e(n), e(ad), e(m), e(r)) for i, n, _, ad, m, r in L))
    corps += '<div class="card"><h2>Fournisseurs d\'accès : port 25 et DNS inverse</h2><table><tr><th>FAI</th><th>Port 25 sortant</th><th>DNS inverse (PTR)</th><th>Relais authentifié</th></tr>%s</table>' \
             '<p class="help">Port 25 sortant bloqué et PTR impossible : activez le relais du FAI (<a href="/serveur">Serveur</a> › Relais, port 465) pour ne pas finir en indésirables.</p></div>' % \
             ''.join('<tr><td><b>%s</b></td><td>%s</td><td>%s</td><td><code>%s</code></td></tr>' % tuple(e(x) for x in f) for f in routeurs.FAI)
    corps += ('<div class="card"><h2>Héberger le site et la messagerie chez soi : DNS chez votre hébergeur</h2>'
              '<p>Le nom de domaine reste chez votre hébergeur (Amen, OVH, IONOS…) ; seuls ses enregistrements DNS pointent vers votre box. '
              'Pour un site web local, redirigez aussi les ports <b>80</b> et <b>443</b> de la box vers le serveur web.</p>'
              '<table><tr><th>Type</th><th>Nom</th><th>Valeur</th><th>Rôle</th></tr>%s</table>'
              '<table><tr><th>Hébergeur</th><th>Interface</th><th>Menu DNS</th><th>Remarques</th></tr>%s</table>'
              '<p class="help">Adresse IP publique qui change ? Utilisez un nom dynamique (DynDNS de la box, No-IP, DuckDNS) et un CNAME « mail » vers ce nom, '
              'ou demandez une IP fixe à votre FAI.</p></div>') % (
        ''.join('<tr><td>%s</td><td><code>%s</code></td><td><code>%s</code></td><td>%s</td></tr>' % tuple(e(x) for x in r) for r in routeurs.ENREG_SITE),
        ''.join('<tr><td><b>%s</b></td><td><code>%s</code></td><td>%s</td><td class="help">%s</td></tr>' % tuple(e(x) for x in h) for h in routeurs.HEBERGEURS))
    corps += ('<div class="card"><h2>DNS local (réseau de l\'entreprise ou de la maison)</h2>'
              '<p>Depuis le réseau local, <code>%s</code> doit donner l\'adresse <b>locale</b> du serveur (sinon Outlook ne se connecte pas ou passe par Internet). '
              'Créez une zone qui porte <b>uniquement</b> ce nom, pas tout le domaine (le site et le MX publics resteraient introuvables), '
              'et vérifiez que le DHCP distribue ce serveur DNS aux postes.</p>'
              '<table><tr><th>Serveur DNS</th><th>Où</th><th>Que faire</th><th>Remarques</th></tr>%s</table></div>') % (
        e(cfg['serveur']['hostname'] or 'mail.domaine'),
        ''.join('<tr><td><b>%s</b></td><td>%s</td><td>%s</td><td class="help">%s</td></tr>' % tuple(e(x.replace('mail.domaine', cfg['serveur']['hostname'] or 'mail.domaine')) for x in r) for r in routeurs.DNS_LOCAL))
    corps += ('<div class="card"><h2>Réglages types de l\'annuaire (page Annuaire LDAP / AD)</h2>'
              '<table><tr><th>Annuaire</th><th>Serveur</th><th>DN de base</th><th>Compte de lecture</th><th>Identifiant</th><th>Filtre</th></tr>%s</table></div>') % (
        ''.join('<tr>%s</tr>' % ''.join('<td><code>%s</code></td>' % e(x) for x in r) for r in routeurs.LDAP_TYPES))
    return 'Ouverture des ports et DNS', corps


# ------------------------------------------------------------------ webmail (application séparée MCIE Webmail)
def webmail_etat():
    if DRY:
        return 'active'
    try:
        return subprocess.run(['systemctl', 'is-active', 'mcie-webmail'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5).stdout.decode().strip() or 'inconnu'
    except (OSError, subprocess.SubprocessError):
        return 'inconnu'


def p_webmail(rq):
    cfg = rq.cfg
    p = port(cfg, 'webmail')
    hote = getattr(rq, 'hote', '') or cfg['serveur']['hostname'] or 'IP-DU-SERVEUR'
    et = webmail_etat()
    installe = os.path.exists(P('/opt/mcie-webmail/mciewebmail/app.py')) or DRY
    url = 'https://%s:%d' % (hote, p)
    url_pub = 'https://%s:%d' % (cfg['serveur']['hostname'], p) if cfg['serveur']['hostname'] else ''
    corps = '<div class="card"><h2>MCIE Webmail</h2>'
    if installe:
        corps += ('<p>%s Service <b>%s</b>. Les utilisateurs se connectent avec leur <b>adresse e-mail</b> et le mot de passe de leur boîte : '
                  'serveurs, ports et chiffrement sont déjà réglés.</p><p><a class="btn" href="%s" target="_blank" rel="noopener">Ouvrir le webmail</a></p>'
                  '<table><tr><th>Accès</th><th>Adresse</th></tr><tr><td>Réseau local</td><td><code>%s</code></td></tr>%s</table>') % (
            pastille('ok' if et == 'active' else 'ko'), e(et), e(url), e(url),
            '<tr><td>Internet (après redirection du port %d sur la box)</td><td><code>%s</code></td></tr>' % (p, e(url_pub)) if url_pub else '')
    else:
        corps += ('<p class="warn">MCIE Webmail n\'est pas installé sur ce serveur.</p><p>Installation : décompressez <code>mcie-webmail-1.0.2-debian13.zip</code> puis '
                  '<code>sudo sh install.sh</code> (l\'ISO MCIE l\'installe automatiquement).</p>')
    corps += '</div><div class="card"><h2>Fonctions</h2><p>Courrier en trois volets (dossiers, liste, lecture), drapeaux de suivi, importance, accusés de lecture, brouillons, ' \
             'pièces jointes, recherche ; contacts (import/export vCard) ; calendrier avec invitations .ics ; tâches ; règles et réponse automatique (Sieve) ; signature.</p>' \
             '<p class="help">Port : %d (modifiable dans « Réglages et TLS », puis <code>sudo systemctl restart mcie-webmail</code>). Le pare-feu de MCIE l\'ouvre automatiquement. ' \
             'Journal : <code>journalctl -u mcie-webmail</code>.</p></div>' % p
    return 'Webmail', corps


PAGES = {'/webmail': p_webmail, '/fail2ban': p_fail2ban, '/parefeu': p_parefeu, '/serveur': p_serveur, '/installation': p_installation, '/dns': p_dns, '/clients': p_clients,
         '/file': p_file, '/journaux': p_journaux, '/tests': p_tests, '/appliquer': p_appliquer, '/sauvegardes': p_sauvegardes, '/securite': p_securite, '/audit': p_audit, '/delivrabilite': p_delivrabilite, '/ports': p_ports}
ACTIONS = {'/fail2ban': a_fail2ban, '/parefeu': a_parefeu, '/serveur': a_serveur, '/installation': a_installation, '/dns': a_dns, '/file': a_file,
           '/tests': a_tests, '/appliquer': a_appliquer, '/sauvegardes': a_sauvegardes, '/securite': a_securite, '/delivrabilite': a_delivrabilite}
