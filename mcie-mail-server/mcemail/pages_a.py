# -*- coding: utf-8 -*-
"""MCIE Mail Server : pages de pilotage et de messagerie."""
import json, os, re, tempfile, time

from . import apply, checks, gen, ldapsync
from .core import (PRESETS, Invalide, RE_ATTR, RE_HOST, RE_URI, contact_assurer, contact_existe, domaines_noms, email_ok, filtre_ok,
                   hash_mdp, propre, run, save_cfg, trouver_domaine)
from .ui import bouton_action, cache, case, champ, e, fichier, form, jauge, pastille, zone

ETAT_TXT = {'ok': 'OK', 'warn': 'À surveiller', 'ko': 'Problème'}


def bandeau_non_applique(rq):
    c = rq.cfg
    if c['domaines'] and not c['etat'].get('applique_le'):
        return '<div class="card"><p class="warn">La configuration n\'a jamais été appliquée. <a href="/appliquer">Ouvrir « Appliquer »</a>.</p></div>'
    if c['etat'].get('applique_le') and not checks.ports_a_jour(c):
        return '<div class="card"><p class="warn">Postfix n\'écoute pas encore sur les ports configurés (mise à jour ou ports modifiés). <a href="/appliquer">Ouvrir « Appliquer »</a>.</p></div>'
    return ''


# ------------------------------------------------------------------ tableau de bord
def p_accueil(rq):
    cfg = rq.cfg
    svc = ''.join('<div class="stat"><small>%s</small><b>%s<span class="%s">%s</span></b></div>' % (
        e(lib), pastille('ok' if et == 'active' else 'ko'), 'ok' if et == 'active' else 'ko', e(et)) for _, lib, et in checks.services(cfg))
    ports = ''.join('<div class="stat"><small>Port %d · %s</small><b class="%s">%s</b></div>' % (p, e(n), 'ok' if o else 'ko', 'ouvert' if o else 'fermé') for p, n, o in checks.ports(cfg))
    r = checks.ressources()
    res = ('<div class="stat"><small>Charge</small><b>%.2f</b></div><div class="stat"><small>Mémoire %d %%</small>%s</div><div class="stat"><small>Disque %d %% (%s Go libres)</small>%s</div>'
           % (r['charge'], r['mem_pct'], jauge(r['mem_pct']), r['disque_pct'], r['disque_libre_go'], jauge(r['disque_pct'])))
    st = checks.stats_24h()
    lib = [('envoyes', 'Messages délivrés'), ('differes', 'Reportés'), ('rebonds', 'Rebondis'), ('rejets', 'Refusés à l\'entrée'), ('connexions', 'Connexions IMAP'), ('echecs_auth', 'Échecs d\'authentification'), ('spam', 'Courriers indésirables')]
    sts = ''.join('<div class="stat"><small>%s</small><b>%d</b></div>' % (e(n), st[k]) for k, n in lib)
    ci = checks.cert_info(cfg)
    cert = '—' if not ci else '%s jours restants' % ci['jours']
    _, _, msgs = checks.file_attente()
    corps = bandeau_non_applique(rq)
    if not cfg['domaines']:
        corps += '<div class="card"><h2>Bienvenue</h2><p>Commencez par l\'<a href="/demarrage">assistant de démarrage</a>.</p></div>'
    corps += '<div class="card"><h2>Services</h2><div class="grid">%s</div></div><div class="card"><h2>Ports</h2><div class="grid">%s</div></div>' % (svc, ports)
    corps += '<div class="card"><h2>Ressources</h2><div class="grid">%s</div></div>' % res
    corps += '<div class="card"><h2>24 dernières heures</h2><div class="grid">%s</div></div>' % sts
    corps += '<div class="card"><h2>Résumé</h2><table><tr><th>Serveur</th><td>%s</td></tr><tr><th>Domaines</th><td>%s</td></tr><tr><th>Annuaire</th><td>%s</td></tr><tr><th>Certificat</th><td>%s</td></tr><tr><th>File d\'attente</th><td>%d message(s) · <a href="/file">voir</a></td></tr><tr><th>Dernière application</th><td>%s</td></tr></table></div>' % (
        e(cfg['serveur']['hostname'] or '—'), e(', '.join(domaines_noms(cfg)) or '—'),
        e({'local': 'Comptes locaux', 'ldap': 'LDAP', 'ad': 'Active Directory'}[cfg['annuaire']['type']]), e(cert), len(msgs),
        e(time.strftime('%d/%m/%Y %H:%M', time.localtime(cfg['etat']['applique_le'])) if cfg['etat'].get('applique_le') else 'jamais'))
    return 'Tableau de bord', corps + '<div data-autorefresh="90" hidden></div>'


# ------------------------------------------------------------------ assistant de démarrage
def p_demarrage(rq):
    cfg = rq.cfg
    ver, nom = checks.debian_version()
    manque = [p for p in apply.paquets(cfg) if not apply.pkg_ok(p)]
    et = [
        ('ok' if ver == 13 else 'warn', '1. Système', '%s%s' % (nom, '' if ver == 13 else ' : MCIE Mail Server est conçu pour Debian 13.'), None),
        ('ok' if not manque else 'ko', '2. Paquets', 'Tout est installé.' if not manque else 'Manquants : ' + ', '.join(manque), ('/installation', 'Installer')),
        ('ok' if RE_HOST.match(cfg['serveur']['hostname'] or '') else 'ko', '3. Nom du serveur', cfg['serveur']['hostname'] or 'à renseigner (ex. mail.exemple.fr)', ('/serveur', 'Réglages')),
        ('ok' if domaines_noms(cfg) else 'ko', '4. Domaines', ', '.join(domaines_noms(cfg)) or 'aucun domaine', ('/domaines', 'Domaines')),
        ('ok' if (cfg['annuaire']['type'] == 'local' and cfg['locaux']) or (cfg['annuaire']['type'] != 'local' and cfg['annuaire']['base']) else 'ko', '5. Comptes',
         'Annuaire : ' + {'local': 'comptes locaux (%d)' % len(cfg['locaux']), 'ldap': 'LDAP', 'ad': 'Active Directory'}[cfg['annuaire']['type']], ('/annuaire', 'Annuaire')),
        ('ok' if cfg['serveur']['tls'] != 'snakeoil' else 'warn', '6. Certificat TLS', {'snakeoil': 'auto-signé (essais seulement)', 'letsencrypt': 'Let\'s Encrypt', 'fichier': 'vos fichiers'}[cfg['serveur']['tls']], ('/serveur', 'Réglages')),
        ('ok' if cfg['etat'].get('applique_le') else 'ko', '7. Application', 'appliquée le ' + time.strftime('%d/%m/%Y %H:%M', time.localtime(cfg['etat']['applique_le'])) if cfg['etat'].get('applique_le') else 'jamais appliquée', ('/appliquer', 'Appliquer')),
        ('warn', '8. DNS', 'publiez MX, SPF, DKIM, DMARC et le DNS inverse (PTR).', ('/dns', 'Voir les enregistrements')),
        ('warn', '9. Diagnostic', 'vérifiez ports, certificat, relais ouvert, listes noires.', ('/diagnostic', 'Diagnostic')),
    ]
    L = ''.join('<li>%s<div><b>%s</b> <span class="%s">%s</span><br><span class="help">%s</span>%s</div></li>' % (
        pastille(s), e(t), s, ETAT_TXT[s], e(d), ' <a class="btn" href="%s">%s</a>' % (a[0], e(a[1])) if a and s != 'ok' else '') for s, t, d, a in et)
    return 'Assistant de démarrage', '<div class="card"><ul class="steps">%s</ul></div>' % L


# ------------------------------------------------------------------ diagnostic
def p_diagnostic(rq):
    corps = '<div class="card"><p>Contrôle complet du serveur (plusieurs secondes : DNS, ports, certificat, relais ouvert).</p>%s</div>' % form('/diagnostic', rq.sess, cache(do='lancer'), 'Lancer le diagnostic')
    corps += ('<div class="card"><h2>Vérifier et réparer</h2><p class="help">Teste tout de bout en bout comme le ferait Outlook (paquets, application de la configuration, '
              'Dovecot, Postfix, connexion IMAP de contact@, remise d\'un message, certificat, pare-feu), répare ce qui peut l\'être et indique les redirections à créer sur la box.</p>'
              '%s<p>État : <b id="jobstate">—</b></p><pre id="joblog">(aucune tâche)</pre><div data-job="reparer" hidden></div></div>') % form(
        '/diagnostic', rq.sess, cache(do='reparer'), 'Vérifier et réparer', 'Lancer la vérification et la réparation (les services peuvent redémarrer) ?')
    res = rq.sess.pop('diag', None)
    if res:
        corps += '<div class="card"><h2>Résultat</h2><table><tr><th></th><th>Contrôle</th><th>Détail</th></tr>%s</table></div>' % ''.join(
            '<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (pastille(s), e(t), e(d)) for s, t, d in res)
    bl = rq.sess.pop('dnsbl', None)
    if bl is not None:
        corps += '<div class="card"><h2>Listes noires (DNSBL)</h2>%s</div>' % ('<table>%s</table>' % ''.join('<tr><td>%s</td><td class="%s">%s</td></tr>' % (e(z), 'ko' if l else 'ok', 'LISTÉ' if l else 'non listé') for z, l, _ in bl) if bl else '<p class="warn">IP publique non détectée.</p>')
    corps += '<div class="card"><h2>Listes noires</h2><p class="help">Vérifie si l\'IP publique figure dans des listes de réputation (Spamhaus peut refuser les résolveurs publics).</p>%s</div>' % form('/diagnostic', rq.sess, cache(do='dnsbl'), 'Vérifier l\'IP', cls='sec')
    return 'Diagnostic', corps


def a_diagnostic(rq):
    if rq.f('do') == 'lancer':
        rq.sess['diag'] = checks.diagnostic(rq.cfg)
        return [(True, 'Diagnostic terminé.')]
    if rq.f('do') == 'reparer':
        from . import reparer
        from .core import job_start, load_cfg

        def tache():
            L = []
            reparer.reparer(load_cfg(), afficher=L.append)
            return '\n'.join(L)
        if not job_start('reparer', [('Vérification et réparation', tache, None)]):
            return [(False, 'Une vérification est déjà en cours.')]
        return [(True, 'Vérification lancée : suivez le journal ci-dessous.')]
    if rq.f('do') == 'dnsbl':
        rq.sess['dnsbl'] = checks.dnsbl(checks.ip_publique())
        return [(True, 'Vérification terminée.')]
    return [(False, 'Action inconnue.')]


# ------------------------------------------------------------------ domaines
def p_domaines(rq):
    cfg = rq.cfg
    lignes = ''
    for d in cfg['domaines']:
        sel = d.get('selecteur', 'mail')
        dk = bool(apply.dkim_public(d['nom'], sel))
        nb = len([u for u in cfg['locaux'] if u['email'].endswith('@' + d['nom'])])
        ct = contact_existe(cfg, d['nom'])
        lignes += ('<tr><td><b>%s</b></td><td>%s</td><td>%s</td><td><code>%s</code> %s</td><td>%s</td><td>%d</td><td>%s%s%s%s</td></tr>' % (
            e(d['nom']), '<span class="ok">actif</span>' if d['actif'] else '<span class="warn">désactivé</span>',
            ('<code>contact@%s</code> ' % e(d['nom']) + bouton_action('/domaines', rq.sess, 'Nouveau mot de passe', 'Générer un nouveau mot de passe pour contact@%s ?' % d['nom'], do='contact_mdp', nom=d['nom'])) if ct
            else bouton_action('/domaines', rq.sess, 'Créer contact@', do='contact', nom=d['nom'], cls='mini'), e(sel),
            '<span class="ok">clé présente</span>' if dk else '<span class="warn">sans clé</span>', e(d.get('catchall') or '—'), nb,
            bouton_action('/domaines', rq.sess, 'Désactiver' if d['actif'] else 'Activer', do='toggle', nom=d['nom']),
            bouton_action('/domaines', rq.sess, 'Régénérer DKIM' if dk else 'Générer DKIM', 'Une nouvelle clé remplace l\'ancienne : mettez à jour le DNS.' if dk else '', do='dkim', nom=d['nom']),
            bouton_action('/domaines', rq.sess, 'Supprimer', 'Supprimer le domaine %s ?' % d['nom'], 'danger mini', do='suppr', nom=d['nom']),
            form('/domaines', rq.sess, cache(do='catchall', nom=d['nom']) + '<input type="text" name="catchall" placeholder="fourre-tout@%s" aria-label="Adresse fourre-tout">' % e(d['nom']), 'Fourre-tout', '', 'sec mini', inline=True)))
    corps = '<div class="card"><h2>Domaines de messagerie (%d)</h2><table><tr><th>Domaine</th><th>État</th><th>Adresse de contact</th><th>DKIM</th><th>Fourre-tout</th><th>Comptes locaux</th><th>Actions</th></tr>%s</table></div>' % (
        len(cfg['domaines']), lignes or '<tr><td colspan="7">Aucun domaine.</td></tr>')
    corps += '<div class="card"><h2>Ajouter un domaine</h2>%s</div>' % form('/domaines', rq.sess, cache(do='ajout') + '<div class="row">%s%s</div>' % (
        champ('nom', 'Nom de domaine', '', ph='exemple.fr'), champ('selecteur', 'Sélecteur DKIM', 'mail', aide='laisser « mail »')), 'Ajouter')
    corps += '<p class="help">Chaque domaine reçoit une boîte <b>contact@domaine</b> (compte local, aussi en mode annuaire) ; postmaster@ et abuse@ y sont redirigés. Le mot de passe initial s\'affiche une fois et reste dans <code>/etc/mc-email-admin/contacts.txt</code> (lisible par root seul).</p>'
    corps += '<p class="help">Un « fourre-tout » reçoit tout ce qui est adressé à une adresse inconnue du domaine. Il peut attirer beaucoup de spam.</p>'
    return 'Domaines', corps


def a_domaines(rq):
    cfg = rq.cfg
    do, nom = rq.f('do'), rq.f('nom').strip().lower()
    if do == 'ajout':
        if not RE_HOST.match(nom):
            raise Invalide('Nom de domaine invalide.')
        if trouver_domaine(cfg, nom):
            raise Invalide('Ce domaine existe déjà.')
        sel = rq.f('selecteur').strip().lower() or 'mail'
        if not re.match(r'^[a-z0-9][a-z0-9\-]{0,30}$', sel):
            raise Invalide('Sélecteur invalide.')
        cfg['domaines'].append({'nom': nom, 'actif': True, 'selecteur': sel, 'catchall': ''})
        adr, mdp = contact_assurer(cfg, nom)
        if not cfg['serveur']['alerte_email']:
            cfg['serveur']['alerte_email'] = adr
        save_cfg(cfg)
        res = [(True, 'Domaine %s ajouté.' % nom)]
        if mdp:
            res.append((True, 'Boîte %s créée — mot de passe : %s (notez-le ; postmaster@ et abuse@ y sont redirigés).' % (adr, mdp)))
        if cfg['options']['rspamd']:
            res += apply.dkim_assurer(cfg, forcer=nom)
        return res + [(True, 'Cliquez sur « Appliquer maintenant » en haut de la page.')]
    d = trouver_domaine(cfg, nom)
    if not d:
        raise Invalide('Domaine inconnu.')
    if do == 'toggle':
        d['actif'] = not d['actif']
    elif do == 'suppr':
        cfg['domaines'].remove(d)
        cfg['locaux'] = [u for u in cfg['locaux'] if not u['email'].endswith('@' + nom)]
        cfg['alias'] = [x for x in cfg['alias'] if not x['src'].endswith('@' + nom) and x['src'] != '@' + nom]
    elif do == 'catchall':
        c = rq.f('catchall').strip().lower()
        d['catchall'] = email_ok(c) if c else ''
    elif do in ('contact', 'contact_mdp'):
        adr, mdp = contact_assurer(cfg, nom, nouveau_mdp=(do == 'contact_mdp'))
        save_cfg(cfg)
        return [(True, 'Boîte %s — mot de passe : %s. Cliquez sur « Appliquer maintenant » en haut de la page.' % (adr, mdp) if mdp else 'Rien à faire.')]
    elif do == 'dkim':
        res = apply.dkim_assurer(cfg, forcer=nom)
        return res or [(True, 'Clé déjà présente.')]
    else:
        return [(False, 'Action inconnue.')]
    save_cfg(cfg)
    return [(True, 'Enregistré. Cliquez sur « Appliquer maintenant » en haut de la page.')]


# ------------------------------------------------------------------ annuaire (recherche)
def _ldap_cmd(cfg, base_cmd, dn=None, mdp=None):
    """Prépare une commande ldapsearch/ldapwhoami (fichier de mot de passe temporaire, StartTLS, CA)."""
    a = cfg['annuaire']
    env = {}
    pwf = None
    cmd = list(base_cmd)
    if dn is not None:
        fd, pwf = tempfile.mkstemp(prefix='mc-')
        os.write(fd, (mdp or '').encode())
        os.close(fd)
        os.chmod(pwf, 0o600)
        cmd[1:1] = ['-D', dn, '-y', pwf]
    if gen.ldap_starttls(a):
        cmd.insert(1, '-ZZ')
    if a['ignorer_cert']:
        env['LDAPTLS_REQCERT'] = 'never'
    else:
        env['LDAPTLS_CACERT'] = gen.ca_ldap(cfg)
    return cmd, env, pwf


def _ldap_run(cfg, base_cmd, dn=None, mdp=None, timeout=30):
    cmd, env, pwf = _ldap_cmd(cfg, base_cmd, dn, mdp)
    try:
        return run(cmd, ro=True, env=env, timeout=timeout)
    finally:
        if pwf and os.path.exists(pwf):
            os.remove(pwf)


def ldap_recherche(cfg, filtre=None, attrs=None, taille=200):
    a = cfg['annuaire']
    if a['type'] == 'local':
        return 1, 'Mode comptes locaux : pas d\'annuaire.', []
    gen.verifier(cfg)
    filtre = filtre or gen.filtre_user(a, '*')
    base = ['ldapsearch', '-x', '-LLL', '-o', 'ldif-wrap=no', '-H', a['uri'].rstrip('/'), '-b', a['base'], '-z', str(taille), filtre] + (attrs or [gen.attr_boite(a)])
    rc, out = _ldap_run(cfg, base, a['bind_dn'] or None, a['bind_pw'])
    adr = sorted(set(l.split(':', 1)[1].strip().lower() for l in out.splitlines() if l.lower().startswith(gen.attr_boite(a).lower() + ':')))
    return rc, out, adr


def ldap_tester_utilisateur(cfg, ident, mdp):
    """Retrouve le compte (adresse ou identifiant court) puis vérifie son mot de passe par une liaison, comme Dovecot."""
    import base64
    a = cfg['annuaire']
    ident = ident.strip().lower()
    if not re.match(r'^[a-z0-9._%+\-@]{1,200}$', ident):
        raise Invalide('Identifiant invalide.')
    rc, out, _ = ldap_recherche(cfg, gen.filtre_user(a, ident, login=True), ['1.1'], taille=2)
    if rc not in (0, 4):
        return False, 'Recherche impossible (code %s) : %s' % (rc, out[:300]) + aide_ldap(out)
    dns = []
    for l in out.splitlines():
        if l.startswith('dn:: '):
            dns.append(base64.b64decode(l[5:]).decode('utf-8', 'replace'))
        elif l.startswith('dn: '):
            dns.append(l[4:])
    if not dns:
        return False, 'Aucun compte trouvé pour « %s » (vérifiez le filtre, l\'attribut %s%s et la restriction).' % (ident, a['attr_mail'], ' / ' + a['attr_login'] if a.get('attr_login') else '')
    if len(dns) > 1:
        return False, 'Plusieurs comptes correspondent à « %s » : rendez le filtre plus précis.' % ident
    if not mdp:
        return True, 'Compte trouvé : %s (indiquez le mot de passe pour tester la connexion).' % dns[0]
    rc, out = _ldap_run(cfg, ['ldapwhoami', '-x', '-H', a['uri'].rstrip('/')], dns[0], mdp)
    if rc == 0:
        return True, 'Connexion réussie pour %s : ce compte pourra lire son courrier.' % dns[0]
    return False, 'Compte trouvé (%s) mais mot de passe refusé : %s' % (dns[0], out[:200])


def p_annuaire(rq):
    a = rq.cfg['annuaire']
    types = (('local', 'Comptes locaux (gérés dans MCIE Mail Server)'), ('ldap', 'LDAP : Synology Directory Server / OpenLDAP'), ('ad', 'Active Directory'))
    sel = ('<div class="f"><label for="type">Type d\'annuaire</label><select id="type" name="type" data-presets="%s">%s</select></div>' % (
        e(json.dumps(PRESETS)), ''.join('<option value="%s"%s>%s</option>' % (k, ' selected' if a['type'] == k else '', e(v)) for k, v in types)))
    ch = (sel + '<p class="help">Les utilisateurs se connectent avec leur adresse e-mail (ou leur identifiant court si l\'attribut est renseigné) et le mot de passe de l\'annuaire '
          '(liaison « bind » : le mot de passe n\'est jamais copié). Les comptes locaux (ex. contact@) restent utilisables en plus.</p>'
          '<p class="help">Synology : <b>Base DN</b> et <b>Bind DN</b> sont affichés dans DSM › LDAP Server › Paramètres ; le compte de lecture est en général '
          '<code>uid=root,cn=users,dc=…</code>. Renseignez l\'adresse e-mail de chaque utilisateur (attribut <code>mail</code>).</p>'
          + '<div class="row">' + champ('uri', 'Serveur', a['uri'], ph='ldap://192.168.0.10:389 ou ldaps://nas.exemple.fr:636') + champ('base', 'Base DN', a['base'], ph='dc=exemple,dc=fr') + '</div>'
          + '<div class="row">' + champ('bind_dn', 'Compte de lecture (DN)', a['bind_dn'], ph='uid=root,cn=users,dc=exemple,dc=fr', aide='lecture seule')
          + champ('bind_pw', 'Mot de passe du compte', '', 'password', aide='vide = inchangé' if a['bind_pw'] else 'obligatoire si un compte est indiqué', autocomplete='new-password') + '</div>'
          + '<div class="row">' + champ('ecriture_dn', 'Compte d\'écriture (facultatif)', a.get('ecriture_dn', ''), ph='uid=root,cn=users,dc=exemple,dc=fr',
                                         aide='pour créer les adresses des comptes ; vide = compte de lecture')
          + champ('ecriture_pw', 'Mot de passe du compte d\'écriture', '', 'password', aide='vide = inchangé' if a.get('ecriture_pw') else '', autocomplete='new-password') + '</div>'
          + zone('exclus', 'Comptes jamais modifiés (un identifiant par ligne)', '\n'.join(a.get('exclus') or ldapsync.EXCLUS_DEFAUT), 3,
                 'comptes système, comptes de service…')
          + case('starttls', 'Utiliser StartTLS (ldap:// sur le port 389)', a['starttls'], 'inutile avec ldaps://')
          + case('ignorer_cert', 'Ne pas vérifier le certificat du serveur', a['ignorer_cert'], 'déconseillé : importez plutôt le certificat d\'autorité ci-dessous')
          + fichier('ca_fichier', 'Certificat d\'autorité de l\'annuaire (facultatif)', '.crt,.pem,.cer,.der',
                    'pour un NAS au certificat auto-signé : exportez-le depuis DSM › Sécurité › Certificat', a.get('ca', ''))
          + (case('ca_retirer', 'Retirer le certificat d\'autorité importé', False) if a.get('ca') else '')
          + '<div class="row">' + champ('attr_mail', 'Attribut de l\'adresse e-mail', a['attr_mail'])
          + champ('attr_login', 'Attribut de l\'identifiant court (facultatif)', a.get('attr_login', ''), aide='uid (LDAP) ou sAMAccountName (AD) ; vide = adresse seulement') + '</div>'
          + champ('filtre_base', 'Filtre des comptes', a['filtre_base'])
          + champ('restriction', 'Restriction (facultatif)', a['restriction'], aide='ex. limiter à un groupe', ph='(memberOf=cn=mail,cn=groups,dc=exemple,dc=fr)')
          + champ('filtre_alias', 'Filtre des alias d\'annuaire (facultatif)', a['filtre_alias'], aide='%s = adresse reçue', ph='(&(objectClass=user)(proxyAddresses=smtp:%s))'))
    corps = '<div class="card"><h2>Source des comptes</h2>%s</div>' % form('/annuaire', rq.sess, ch, fichiers=True)
    if a['type'] != 'local':
        corps += '<div class="card"><h2>1. Tester la liaison</h2><p class="help">Se connecte avec le compte de lecture et liste les adresses (50 maximum).</p>%s</div>' % form('/annuaire', rq.sess, cache(do='tester'), 'Tester l\'annuaire', cls='sec')
        corps += '<div class="card"><h2>2. Tester un utilisateur</h2><p class="help">Vérifie qu\'un compte est trouvé et que son mot de passe est accepté, comme le fera Dovecot. Le mot de passe n\'est pas conservé.</p>%s</div>' % form(
            '/annuaire', rq.sess, cache(do='tester_user') + '<div class="row">' + champ('ident', 'Adresse ou identifiant', '', ph='prenom.nom@exemple.fr') + champ('mdp', 'Mot de passe', '', 'password', autocomplete='off') + '</div>', 'Tester l\'utilisateur', cls='sec')
    if a['type'] != 'local':
        corps += carte_adresses(rq)
    return 'Annuaire LDAP / Active Directory', corps


def carte_adresses(rq):
    """3. Lier chaque compte de l'annuaire à une adresse du domaine (remplace l'adresse enregistrée dans l'annuaire)."""
    cfg, a = rq.cfg, rq.cfg['annuaire']
    doms = domaines_noms(cfg)
    dom = (rq.query.get('apercu') or [''])[0]
    choix_dom = '<div class="f"><label for="apercu">Domaine des nouvelles adresses</label><select id="apercu" name="apercu">%s</select></div>' % ''.join(
        '<option%s>%s</option>' % (' selected' if d == (dom or a.get('dernier_domaine')) else '', e(d)) for d in doms)
    corps = ('<div class="card"><h2>3. Adresses de messagerie des comptes</h2>'
             '<p>Crée pour chaque compte de l\'annuaire une adresse <code>identifiant@domaine</code>, la <b>met à la place de l\'adresse enregistrée dans l\'annuaire</b> '
             '(attribut <code>%s</code>) et crée sa boîte. Les utilisateurs se connectent ensuite avec leur identifiant ou leur nouvelle adresse, et le mot de passe de l\'annuaire. '
             'Les anciennes adresses sont sauvegardées et peuvent être remises d\'un clic.</p>'
             '<p class="warn">Les applications qui lisent l\'adresse dans l\'annuaire (intranet, NAS…) verront la nouvelle adresse. Décochez les comptes à ne pas modifier.</p>'
             '<form method="get" action="/annuaire">%s<button class="sec">Prévisualiser</button></form>') % (e(a['attr_mail']), choix_dom if doms else '<p class="ko">Ajoutez d\'abord un domaine.</p>')
    if dom and dom in doms:
        try:
            liste = ldapsync.proposer(cfg, dom)
        except Invalide as ex:
            return corps + '<p class="ko">%s</p></div>' % e(ex)
        lignes = ''.join(
            '<tr><td><input type="checkbox" name="c::%s" value="1"%s%s></td><td><code>%s</code></td><td>%s</td><td>%s</td><td><b>%s</b>%s</td></tr>' % (
                e(c['login']), ' checked' if c['retenu'] else '', ' disabled' if not c['nouvelle'] or c['identique'] else '', e(c['login']), e(c['nom']),
                e(c['actuelle'] or '—'), e(c['nouvelle'] or 'identifiant inutilisable'), ' <span class="ok">déjà fait</span>' if c['identique'] else '')
            for c in liste)
        n = sum(1 for c in liste if c['retenu'])
        corps += form('/annuaire', rq.sess, cache(do='adresses', domaine=dom)
                      + '<table><tr><th></th><th>Identifiant</th><th>Nom</th><th>Adresse actuelle (annuaire)</th><th>Nouvelle adresse</th></tr>%s</table>' % (
                          lignes or '<tr><td colspan="5">Aucun compte trouvé (vérifiez la base DN et le filtre).</td></tr>')
                      + case('bienvenue', 'Créer les boîtes tout de suite (message de bienvenue)', True),
                      'Remplacer les adresses cochées dans l\'annuaire', 'Remplacer l\'adresse de %d compte(s) dans l\'annuaire par leur adresse @%s ?' % (n, dom), 'danger')
    if ldapsync.sauvegardes():
        corps += '<h3>Revenir en arrière</h3>' + form('/annuaire', rq.sess, cache(do='adresses_restaurer'), 'Restaurer les anciennes adresses',
                                                     'Remettre dans l\'annuaire les adresses d\'avant le dernier remplacement ?', 'sec')
    return corps + '</div>'


def a_annuaire(rq):
    cfg = rq.cfg
    a = cfg['annuaire']
    if rq.f('do') == 'tester':
        try:
            rc, out, adr = ldap_recherche(cfg, taille=50)
        except Invalide as ex:
            return [(False, str(ex))]
        if rc not in (0, 4):
            return [(False, 'Échec de la liaison (code %s) : %s' % (rc, (out or '')[:300]) + aide_ldap(out))]
        return [(True, 'Liaison réussie : %d adresse(s) trouvée(s)%s.' % (len(adr), ' — ex. ' + ', '.join(adr[:5]) if adr else ' (vérifiez le filtre et l\'attribut, et que les comptes ont une adresse e-mail)'))]
    if rq.f('do') == 'adresses':
        logins = [k[3:] for k, v in getattr(rq, 'form', {}).items() if k.startswith('c::') and v == '1']
        return ldapsync.appliquer(cfg, rq.f('domaine'), logins, bienvenue=rq.f('bienvenue') == '1', utilisateur=rq.sess.get('user', ''))
    if rq.f('do') == 'adresses_restaurer':
        return ldapsync.restaurer(cfg, rq.sess.get('user', ''))
    if rq.f('do') == 'tester_user':
        try:
            return [ldap_tester_utilisateur(cfg, rq.f('ident'), rq.f('mdp'))]
        except Invalide as ex:
            return [(False, str(ex))]
    t = rq.f('type')
    if t not in ('local', 'ldap', 'ad'):
        raise Invalide('Type d\'annuaire inconnu.')
    a['type'] = t
    a['uri'] = propre(rq.f('uri'), 'Serveur', 200)
    if t != 'local' and not RE_URI.match(a['uri']):
        raise Invalide('Serveur invalide (ex. ldap://192.168.0.10:389 ou ldaps://nas.exemple.fr:636).')
    a['base'] = propre(rq.f('base'), 'Base DN', vide=(t == 'local'))
    a['bind_dn'] = propre(rq.f('bind_dn'), 'Compte de lecture')
    if rq.f('bind_pw'):
        a['bind_pw'] = propre(rq.f('bind_pw'), 'Mot de passe', 200)
    if not a['bind_dn']:
        a['bind_pw'] = ''
    a['ecriture_dn'] = propre(rq.f('ecriture_dn'), 'Compte d\'écriture')
    if rq.f('ecriture_pw'):
        a['ecriture_pw'] = propre(rq.f('ecriture_pw'), 'Mot de passe', 200)
    if not a['ecriture_dn']:
        a['ecriture_pw'] = ''
    a['exclus'] = sorted({x.strip().lower() for x in rq.f('exclus').splitlines() if re.match(r'^[A-Za-z0-9._@$-]{1,100}$', x.strip())})
    a['starttls'] = rq.f('starttls') == '1' and a['uri'].startswith('ldap://')
    a['ignorer_cert'] = rq.f('ignorer_cert') == '1'
    a['attr_mail'] = propre(rq.f('attr_mail'), 'Attribut', 60) or 'mail'
    a['attr_login'] = propre(rq.f('attr_login'), 'Identifiant', 60)
    for k in ('attr_mail', 'attr_login'):
        if a[k] and not RE_ATTR.match(a[k]):
            raise Invalide('Attribut invalide : %s' % a[k])
    a['filtre_base'] = filtre_ok(rq.f('filtre_base'), 'Filtre des comptes', vide=(t == 'local'))
    a['restriction'] = filtre_ok(rq.f('restriction'), 'Restriction')
    a['filtre_alias'] = filtre_ok(rq.f('filtre_alias'), 'Filtre des alias')
    if a['filtre_alias'] and '%s' not in a['filtre_alias']:
        raise Invalide('Le filtre des alias doit contenir %s.')
    res = []
    if rq.f('ca_retirer') == '1':
        a['ca'] = ''
        res.append((True, 'Certificat d\'autorité retiré (celles du système seront utilisées).'))
    f = rq.fichier('ca_fichier')
    if f:
        a['ca'], txt = apply.importer_ca_ldap(f[1])
        res.append((True, txt))
    if t != 'local' and a['bind_dn'] and not a['bind_pw']:
        res.append((False, 'Indiquez le mot de passe du compte de lecture.'))
    save_cfg(cfg)
    return res + [(True, 'Annuaire enregistré. Testez la liaison, puis « Appliquer maintenant » en haut de la page.')]


def aide_ldap(out):
    o = (out or '').lower()
    if 'introuvable' in o:
        return ' — Installez les outils LDAP : apt install ldap-utils (ou relancez install.sh).'
    if 'invalid credentials' in o or '(49)' in o:
        return ' — Compte de lecture ou mot de passe refusé : vérifiez le DN complet (uid=…,cn=users,dc=…).'
    if "can't contact" in o or '(-1)' in o:
        return ' — Serveur injoignable : vérifiez l\'adresse, le port (389/636) et le pare-feu du NAS ; pour un certificat auto-signé, importez son autorité.'
    if 'no such object' in o or '(32)' in o:
        return ' — Base DN introuvable : recopiez celle affichée par le serveur LDAP.'
    if 'certificate' in o or 'tls' in o:
        return ' — Problème de certificat : importez le certificat d\'autorité du NAS (ou cochez « Ne pas vérifier » pour un essai).'
    return ''


# ------------------------------------------------------------------ comptes
def p_comptes(rq):
    cfg = rq.cfg
    entete = ''
    if cfg['annuaire']['type'] != 'local':
        q = (rq.query.get('q') or [''])[0][:80].lower()
        corps = '<div class="card"><h2>Comptes de l\'annuaire</h2><p>Créez, modifiez ou désactivez-les dans l\'annuaire (attribut <code>%s</code> renseigné). Les comptes locaux ci-dessous (ex. contact@) s\'y ajoutent.</p>%s</div>' % (
            e(cfg['annuaire']['attr_mail']), '<form method="get" action="/comptes"><div class="row">%s</div><button class="sec">Lister les boîtes</button></form>' % champ('q', 'Filtrer', q, ph='prenom.nom'))
        if rq.query.get('q') is not None:
            try:
                rc, out, adr = ldap_recherche(cfg, taille=1000)
                adr = [x for x in adr if q in x]
                corps += '<div class="card"><h2>%d boîte(s)</h2>%s</div>' % (len(adr), '<pre>%s</pre>' % e('\n'.join(adr[:500])) if rc in (0, 4) else '<p class="ko">%s</p>' % e(out[:300]))
            except Invalide as ex:
                corps += '<div class="card"><p class="ko">%s</p></div>' % e(ex)
        entete = corps
    doms = domaines_noms(cfg)
    edit = (rq.query.get('edit') or [''])[0]
    u0 = next((u for u in cfg['locaux'] if u['email'] == edit), None)
    lignes = ''
    for u in cfg['locaux']:
        info = []
        if u.get('transfert'):
            info.append('→ ' + u['transfert'])
        if u.get('absence', {}).get('actif'):
            info.append('absence')
        lignes += '<tr><td>%s<br><span class="help">%s</span></td><td>%s</td><td>%s</td><td>%s</td><td><a class="btn" href="/comptes?edit=%s">Modifier</a>%s%s</td></tr>' % (
            e(u['email']), e(u.get('nom') or ''), '%s Mo' % u['quota_mo'] if u.get('quota_mo') else 'défaut', e(', '.join(info) or '—'),
            '<span class="ok">actif</span>' if u['actif'] else '<span class="warn">désactivé</span>', e(u['email']),
            bouton_action('/comptes', rq.sess, 'Désactiver' if u['actif'] else 'Activer', do='toggle', email=u['email']),
            bouton_action('/comptes', rq.sess, 'Supprimer', 'Supprimer %s ? (la boîte sur disque est conservée)' % u['email'], 'danger mini', do='suppr', email=u['email']))
    corps = entete + '<div class="card"><h2>Comptes locaux (%d)</h2><table><tr><th>Adresse</th><th>Quota</th><th>Règles</th><th>État</th><th></th></tr>%s</table></div>' % (len(cfg['locaux']), lignes or '<tr><td colspan="5">Aucun compte.</td></tr>')
    ab = (u0 or {}).get('absence', {})
    f = (cache(do='enreg') + '<div class="row">' + champ('email', 'Adresse', u0['email'] if u0 else '', 'email', ph='prenom.nom@' + (doms[0] if doms else 'exemple.fr'), readonly='readonly') if u0 else
         cache(do='enreg') + '<div class="row">' + champ('email', 'Adresse', '', 'email', ph='prenom.nom@' + (doms[0] if doms else 'exemple.fr')))
    f += champ('nom', 'Nom affiché', (u0 or {}).get('nom', '')) + champ('mdp', 'Mot de passe', '', 'password', aide=('vide = inchangé' if u0 else '12 caractères minimum'), autocomplete='new-password') + '</div>'
    f += '<div class="row">' + champ('quota_mo', 'Quota (Mo)', (u0 or {}).get('quota_mo') or '', 'number', aide='vide = %s Mo par défaut' % cfg['serveur']['quota_defaut_mo'], min='10') + champ('transfert', 'Redirection vers', (u0 or {}).get('transfert', ''), 'email', aide='facultatif') + '</div>'
    f += case('garder', 'Conserver une copie dans la boîte', (u0 or {}).get('garder', True))
    f += case('abs_actif', 'Réponse automatique d\'absence', ab.get('actif', False)) + '<div class="row">' + champ('abs_sujet', 'Objet', ab.get('sujet', '')) + champ('abs_jours', 'Rappel tous les (jours)', ab.get('jours', 7), 'number', min='1', max='60') + '</div>' + zone('abs_texte', 'Message d\'absence', ab.get('texte', ''), 3)
    corps += '<div class="card"><h2>%s</h2>%s</div>' % ('Modifier ' + e(edit) if u0 else 'Ajouter un compte', form('/comptes', rq.sess, f, 'Enregistrer le compte'))
    return 'Comptes', corps


def a_comptes(rq):
    cfg = rq.cfg
    do = rq.f('do')
    em = rq.f('email').strip().lower()
    if do == 'suppr':
        cfg['locaux'] = [u for u in cfg['locaux'] if u['email'] != em]
        cfg['alias'] = [x for x in cfg['alias'] if x['src'] != em]
        save_cfg(cfg)
        return [(True, 'Compte supprimé. Cliquez sur « Appliquer maintenant » en haut de la page.')]
    if do == 'toggle':
        for u in cfg['locaux']:
            if u['email'] == em:
                u['actif'] = not u['actif']
        save_cfg(cfg)
        return [(True, 'État modifié. Cliquez sur « Appliquer maintenant » en haut de la page.')]
    if do == 'enreg':
        mail = email_ok(em, domaines_noms(cfg))
        u = next((x for x in cfg['locaux'] if x['email'] == mail), None)
        mdp = rq.f('mdp')
        if mdp and len(mdp) < 12:
            raise Invalide('Mot de passe : 12 caractères minimum.')
        if not u and not mdp:
            raise Invalide('Mot de passe obligatoire pour un nouveau compte.')
        if not u:
            u = {'email': mail, 'hash': '', 'actif': True}
            cfg['locaux'].append(u)
        if mdp:
            u['hash'] = hash_mdp(mdp)
        u['nom'] = propre(rq.f('nom'), 'Nom', 100)
        q = rq.f('quota_mo').strip()
        u['quota_mo'] = max(10, min(int(q), 1000000)) if q.isdigit() else None
        tr = rq.f('transfert').strip()
        u['transfert'] = email_ok(tr) if tr else ''
        u['garder'] = rq.f('garder') == '1'
        j = rq.f('abs_jours')
        u['absence'] = {'actif': rq.f('abs_actif') == '1', 'sujet': propre(rq.f('abs_sujet'), 'Objet', 150), 'texte': propre(rq.f('abs_texte').replace('\n', ' '), 'Message', 1500), 'jours': max(1, min(int(j), 60)) if j.isdigit() else 7}
        cfg['locaux'].sort(key=lambda x: x['email'])
        save_cfg(cfg)
        return [(True, 'Compte %s enregistré. Cliquez sur « Appliquer maintenant » en haut de la page.' % mail)]
    return [(False, 'Action inconnue.')]


# ------------------------------------------------------------------ alias
def p_alias(rq):
    lignes = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (e(x['src']), e(', '.join(x['dst'])), bouton_action('/alias', rq.sess, 'Supprimer', 'Supprimer cet alias ?', 'danger mini', do='suppr', src=x['src'])) for x in rq.cfg['alias'])
    corps = '<div class="card"><h2>Alias (%d)</h2><table><tr><th>Adresse</th><th>Redirigée vers</th><th></th></tr>%s</table></div>' % (len(rq.cfg['alias']), lignes or '<tr><td colspan="3">Aucun alias.</td></tr>')
    corps += '<div class="card"><h2>Nouvel alias ou liste de diffusion</h2>%s</div>' % form('/alias', rq.sess, cache(do='ajout')
        + champ('src', 'Adresse d\'alias', '', aide='ex. contact@exemple.fr — ou @exemple.fr pour tout le domaine') + zone('dst', 'Destinataires', '', 3, 'une adresse par ligne ou séparées par des virgules'), 'Ajouter')
    return 'Alias et redirections', corps


def a_alias(rq):
    cfg = rq.cfg
    if rq.f('do') == 'suppr':
        cfg['alias'] = [x for x in cfg['alias'] if x['src'] != rq.f('src')]
        save_cfg(cfg)
        return [(True, 'Alias supprimé. Cliquez sur « Appliquer maintenant » en haut de la page.')]
    src = rq.f('src').strip().lower()
    doms = domaines_noms(cfg)
    if src.startswith('@'):
        if src[1:] not in doms:
            raise Invalide('Domaine non géré : %s' % src)
    else:
        src = email_ok(src, doms)
    dst = [email_ok(x) for x in re.split(r'[\s,;]+', rq.f('dst')) if x]
    if not dst:
        raise Invalide('Indiquez au moins un destinataire.')
    cfg['alias'] = [x for x in cfg['alias'] if x['src'] != src] + [{'src': src, 'dst': dst}]
    save_cfg(cfg)
    return [(True, 'Alias enregistré. Cliquez sur « Appliquer maintenant » en haut de la page.')]


# ------------------------------------------------------------------ antispam
def p_antispam(rq):
    o = rq.cfg['options']
    f = (case('rspamd', 'Antispam Rspamd (recommandé)', o['rspamd'], 'filtre le courrier, signe en DKIM, vérifie SPF/DKIM/DMARC')
         + case('rbl', 'Listes noires DNS (RBL)', o['rbl']) + case('greylist', 'Greylisting', o['greylist'], 'retarde les inconnus : moins de spam, mais premiers messages différés de quelques minutes')
         + case('clamav', 'Antivirus ClamAV', o['clamav'], 'demande environ 1 Go de mémoire vive')
         + '<div class="row">' + champ('seuil_ajout', 'Seuil « indésirable »', o['seuil_ajout'], 'number', aide='classé dans Junk', step='0.5', min='1', max='50') + champ('seuil_rejet', 'Seuil de rejet', o['seuil_rejet'], 'number', aide='refusé à l\'entrée', step='0.5', min='2', max='100') + '</div>')
    corps = '<div class="card"><h2>Protection du courrier</h2>%s<p class="help">Après modification : « Appliquer » (les paquets manquants se posent dans « Installation »).</p></div>' % form('/antispam', rq.sess, f)
    rc, out = run(['rspamc', 'stat'], ro=True, timeout=10)
    corps += '<div class="card"><h2>Statistiques Rspamd</h2><pre>%s</pre></div>' % e(out if rc == 0 else 'Rspamd injoignable (%s).' % out[:100])
    return 'Antispam et antivirus', corps


def a_antispam(rq):
    cfg = rq.cfg
    o = cfg['options']
    for k in ('rspamd', 'rbl', 'greylist', 'clamav'):
        o[k] = rq.f(k) == '1'
    try:
        a, r = float(rq.f('seuil_ajout')), float(rq.f('seuil_rejet'))
    except ValueError:
        raise Invalide('Seuils invalides.')
    if not 1 <= a < r <= 100:
        raise Invalide('Le seuil de rejet doit dépasser le seuil « indésirable ».')
    o['seuil_ajout'], o['seuil_rejet'] = a, r
    save_cfg(cfg)
    return [(True, 'Enregistré. Installez les paquets dans « Installation », puis « Appliquer maintenant ».')]


# ------------------------------------------------------------------ listes
def p_listes(rq):
    L = rq.cfg['listes']
    corps = '<div class="card">%s</div>' % form('/listes', rq.sess, zone('autorises', 'Expéditeurs autorisés', '\n'.join(L['autorises']), 6, 'adresses ou domaines (@exemple.com), un par ligne : ne seront pas classés en indésirables')
        + zone('bloques', 'Expéditeurs bloqués', '\n'.join(L['bloques']), 6, 'refusés à l\'entrée') + '<p class="help">Fonctionne avec Rspamd. Ne jamais autoriser un domaine que vous ne maîtrisez pas.</p>')
    return 'Expéditeurs autorisés / bloqués', corps


def a_listes(rq):
    cfg = rq.cfg
    def lire_liste(nom):
        out = []
        for x in re.split(r'[\s,;]+', rq.f(nom).lower()):
            if not x:
                continue
            if x.startswith('@'):
                if not RE_HOST.match(x[1:]):
                    raise Invalide('Domaine invalide : %s' % x)
            elif '@' in x:
                email_ok(x)
            elif RE_HOST.match(x):
                x = '@' + x
            else:
                raise Invalide('Entrée invalide : %s' % x)
            if x not in out:
                out.append(x)
        return out
    cfg['listes'] = {'autorises': lire_liste('autorises'), 'bloques': lire_liste('bloques')}
    save_cfg(cfg)
    return [(True, 'Listes enregistrées. Cliquez sur « Appliquer maintenant » en haut de la page.')]


PAGES = {'/': p_accueil, '/demarrage': p_demarrage, '/diagnostic': p_diagnostic, '/domaines': p_domaines, '/annuaire': p_annuaire, '/comptes': p_comptes,
         '/alias': p_alias, '/antispam': p_antispam, '/listes': p_listes}
ACTIONS = {'/diagnostic': a_diagnostic, '/domaines': a_domaines, '/annuaire': a_annuaire, '/comptes': a_comptes, '/alias': a_alias, '/antispam': a_antispam, '/listes': a_listes}
