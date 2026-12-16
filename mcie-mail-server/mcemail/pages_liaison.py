# -*- coding: utf-8 -*-
"""Page « Boîtes liées à l'annuaire (Synology) » : schéma mail2, activation, création / modification / suspension /
déliaison des boîtes, envoi du lien de première connexion."""
import io
import zipfile

from . import liaison
from .core import Invalide, domaines_noms, load_cfg, save_cfg
from .ui import bouton_action, cache, case, champ, e, form

ETAT_LIB = {'attente': '<span class="warn">en attente de 1re connexion</span>', 'actif': '<span class="ok">active</span>',
            'suspendu': '<span class="ko">suspendue</span>', '': '—'}


def paquet_schema():
    """Archive à copier sur le NAS : LDIF (cn=config), .schema (slapd.conf), script d'installation, mode d'emploi."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('mcie-schema-synology/mcie-mail.ldif', liaison.schema_ldif())
        z.writestr('mcie-schema-synology/mcie-mail.schema', liaison.schema_slapd())
        z.writestr('mcie-schema-synology/mcie-schema-synology.sh', liaison.script_nas())
        z.writestr('mcie-schema-synology/LISEZ-MOI.txt', (
            'MCIE Mail : schéma LDAP (mail2, mcieMailEtat, classe auxiliaire mcieMailCompte)\r\n\r\n'
            'IMPORTANT : ce dossier n\'est PAS un paquet DSM. Ne l\'installez pas par le Centre de paquets\r\n'
            '(« Installation manuelle ») : DSM répondrait « fichier corrompu ou non valide ».\r\n\r\n'
            'Méthode sans SSH (Planificateur de tâches de DSM) :\r\n'
            '1. File Station : décompressez le zip dans un dossier partagé, par exemple /volume1/homes/admin/\r\n'
            '   (vous obtenez le dossier mcie-schema-synology avec 4 fichiers).\r\n'
            '2. Panneau de configuration > Planificateur de tâches > Créer > Tâche déclenchée >\r\n'
            '   Script défini par l\'utilisateur. Général : nom « MCIE schéma », utilisateur root, Événement : Démarrage,\r\n'
            '   décochez « Activé ». Paramètres de tâche > Script défini par l\'utilisateur :\r\n'
            '     sh /volume1/homes/admin/mcie-schema-synology/mcie-schema-synology.sh\r\n'
            '   (remplacez le chemin par le vôtre : clic droit sur le dossier > Propriétés > Emplacement).\r\n'
            '3. Sélectionnez la tâche > Exécuter. Attendez 30 secondes.\r\n'
            '4. Lisez le compte rendu mcie-schema-resultat.txt dans le même dossier (File Station).\r\n'
            '5. MCIE Mail Server > Boîtes liées (Synology / AD) > « Vérifier le schéma ». Supprimez ensuite la tâche.\r\n\r\n'
            'Méthode SSH : sudo sh /volume1/<dossier>/mcie-schema-synology/mcie-schema-synology.sh\r\n'
            'Diagnostic sans rien modifier : sudo sh …/mcie-schema-synology.sh --diagnostic\r\n'
            'Version 3 : fonctionne sans ldapadd (absent de DSM) : en configuration cn=config, LDAP Server est\r\n'
            'arrêté, le schéma ajouté hors ligne (sauvegarde slapd.d-avant-mcie-DATE.tar), la configuration testée, puis\r\n'
            'LDAP Server redémarré (attente jusqu\'à 90 s). En cas d\'échec, la configuration d\'origine est remise et la cause\r\n'
            'exacte donnée par slapd est écrite dans mcie-schema-resultat.txt (« diagnostic du démarrage »).\r\n\r\n'
            'Le script sauvegarde la configuration de slapd avant de la modifier (fichier .avant-mcie-DATE),\r\n'
            'redémarre LDAP Server et vérifie qu\'il tourne. Il ne modifie aucun compte : mail (adresse\r\n'
            'd\'inscription) reste inchangé. Le relancer ne fait rien si le schéma est déjà présent.\r\n'))
    return b.getvalue()


def p_liaison(rq):
    cfg = rq.cfg
    a = cfg['annuaire']
    if a['type'] not in ('ldap', 'ad'):
        return 'Boîtes liées à l\'annuaire', ('<div class="card"><h2>Annuaire LDAP ou Active Directory requis</h2><p>La liaison des boîtes s\'applique à l\'annuaire LDAP '
                                               'du Synology (paquet LDAP Server) ou à Active Directory. Choisissez d\'abord « LDAP » ou « Active Directory » dans '
                                               '<a href="/annuaire">Annuaire LDAP / AD</a>.</p></div>')
    ad = a['type'] == 'ad'
    B, ET = liaison.ab(a), liaison.ae(a)
    q = (rq.query.get('q') or [''])[0][:80]
    edit = (rq.query.get('edit') or [''])[0]
    corps = ('<div class="card"><h2>Principe</h2><p>Chaque compte %s garde son <b>adresse d\'inscription</b> dans l\'attribut <code>mail</code> (« mail 1 »). '
             'MCIE Mail Server crée la <b>boîte aux lettres</b> et écrit son adresse dans <code>%s</code> (« mail 2 »), avec son état dans <code>%s</code>. '
             'L\'utilisateur se connecte avec son identifiant, son adresse d\'inscription ou l\'adresse de sa boîte ; le mot de passe est celui de l\'annuaire.</p>' % (
                 'Active Directory' if ad else 'du Synology', B, ET) +
             '<p>Une boîte créée est <b>en attente</b> : l\'utilisateur l\'active par « <b>Première connexion</b> » sur la page du webmail (lien envoyé à son adresse '
             'd\'inscription), où il choisit un mot de passe sécurisé. « <b>Mot de passe oublié</b> » fonctionne de la même façon ensuite.</p>%s</div>') % (
                 '<p class="flash ko">Active Directory <b>pas encore testé</b> sur un vrai contrôleur de domaine : la liaison n\'a été testée qu\'avec le LDAP Server du Synology. '
                 'Tests AD prévus dans une prochaine version — faites d\'abord un essai sur un compte de test.</p>'
                 '<p class="help">Active Directory : attributs standard du schéma (Windows Server 2012 et plus), <b>aucune extension de schéma</b>. Le compte d\'écriture '
                 'doit pouvoir modifier ces deux attributs et réinitialiser les mots de passe des comptes concernés (délégation sur l\'OU) ; les mots de passe passent '
                 'par une connexion chiffrée (<code>ldaps://</code> port 636, ou StartTLS) et respectent aussi la stratégie de mots de passe du domaine. '
                 'Les comptes AD désactivés ne peuvent pas se connecter.</p>' if ad else '')
    # 1. schéma
    try:
        ok, txt = liaison.schema_present(cfg)
    except Invalide as ex:
        ok, txt = False, str(ex)
    if ad:
        corps += ('<div class="card"><h2>1. Attributs de l\'Active Directory</h2><p class="%s">%s</p><div class="actions">%s</div></div>') % (
            'ok' if ok else 'warn', e(txt), bouton_action('/liaison', rq.sess, 'Vérifier les attributs', do='verifier'))
    else:
        corps += ('<div class="card"><h2>1. Attributs mail2 et mcieMailEtat sur le serveur LDAP</h2><p class="%s">%s</p>'
              '<div class="actions">%s %s <a class="btn sec" href="/telecharger/schema-mcie">Télécharger le paquet schéma (NAS)</a></div>'
              '<p class="help">L\'ajout à distance utilise le compte d\'écriture (cn=config). Le Synology le refuse en général : téléchargez alors le paquet schéma. '
              '<b>Ce n\'est pas un paquet du Centre de paquets</b> (DSM le dirait « corrompu ou non valide ») : décompressez-le avec File Station dans un dossier partagé, '
              'puis lancez le script en root par <b>Panneau de configuration › Planificateur de tâches › Créer › Tâche déclenchée › Script défini par l\'utilisateur</b> '
              '(utilisateur root, commande <code>sh /volume1/…/mcie-schema-synology/mcie-schema-synology.sh</code>, puis « Exécuter »), ou en SSH avec sudo. '
              'Le compte rendu est écrit dans <code>mcie-schema-resultat.txt</code> à côté du script (voir LISEZ-MOI.txt).</p></div>') % (
        'ok' if ok else 'warn', e(txt), bouton_action('/liaison', rq.sess, 'Vérifier le schéma', do='verifier'),
        '' if ok else bouton_action('/liaison', rq.sess, 'Créer les attributs sur le serveur LDAP', 'Ajouter le schéma MCIE (mail2) au serveur LDAP ?', 'sec', do='schema'))
    # 2. activation
    on = liaison.actif(cfg)
    corps += '<div class="card"><h2>2. Activer la liaison des boîtes</h2>%s</div>' % form('/liaison', rq.sess, cache(do='mode') + case(
        'liaison', 'Boîtes liées par %s (mail = adresse d\'inscription)' % B, on,
        'Postfix livre à l\'adresse %s, Dovecot accepte l\'identifiant, mail ou %s si la boîte est active. Puis « Appliquer maintenant ».' % (B, B)),
        'Enregistrer', 'Changer le mode de l\'annuaire ? Pensez à « Appliquer maintenant » ensuite.' if ok or on else '', '')
    if not on:
        return 'Boîtes liées à l\'annuaire (Synology / AD)', corps
    # 3. comptes
    doms = domaines_noms(cfg)
    dom = (rq.query.get('dom') or [doms[0] if doms else ''])[0]
    corps += ('<div class="card"><h2>3. Comptes de l\'annuaire et boîtes</h2><form method="get" action="/liaison"><div class="row">%s'
              '<div class="f"><label for="dom">Domaine des nouvelles boîtes</label><select id="dom" name="dom">%s</select></div></div>'
              '<button class="sec">Afficher</button></form>') % (
        champ('q', 'Filtrer (identifiant, nom, adresse)', q, ph='vide = tous'), ''.join('<option%s>%s</option>' % (' selected' if d == dom else '', e(d)) for d in doms))
    try:
        L = liaison.comptes(cfg, q)
    except Invalide as ex:
        return 'Boîtes liées à l\'annuaire (Synology / AD)', corps + '<p class="ko">%s</p></div>' % e(ex)
    lignes = ''
    cocher = (rq.query.get('cocher') or [''])[0] == '1'
    for c in L:
        if c['lie']:
            act = ('<a class="btn sec mini" href="/liaison?edit=%s&amp;q=%s">Modifier</a> ' % (e(c['dn']), e(q))
                   + bouton_action('/liaison', rq.sess, 'Envoyer le lien de 1re connexion', 'Envoyer le lien de première connexion à %s ?' % liaison.masquer(c['mail']), do='inviter', dn=c['dn'])
                   + (bouton_action('/liaison', rq.sess, 'Réactiver', do='etat', etat='actif', dn=c['dn']) if c['etat'] == 'suspendu'
                      else bouton_action('/liaison', rq.sess, 'Suspendre', 'Suspendre la boîte %s ? (connexion refusée, courrier toujours reçu)' % c['boite'], do='etat', etat='suspendu', dn=c['dn']))
                   + bouton_action('/liaison', rq.sess, 'Délier', 'Délier la boîte %s du compte %s ? (plus de réception ni de connexion ; le courrier reçu reste sur le serveur)' % (c['boite'], c['login']),
                                   'danger mini', do='delier', dn=c['dn']))
        else:
            act = form('/liaison', rq.sess, cache(do='lier', dn=c['dn']) + '<input type="email" name="adresse" value="%s" aria-label="Adresse de la boîte" required> '
                       '<label class="help"><input type="checkbox" name="inviter" value="1"%s> lien de 1re connexion</label> ' % (
                           e(liaison.proposer(cfg, c, dom) if dom else ''), ' checked' if c['mail'] else ' disabled'), 'Créer la boîte', cls='mini', inline=True)
        lignes += '<tr><td><input type="checkbox" name="dn" value="%s" form="lot" aria-label="Sélectionner %s"%s></td><td><code>%s</code></td><td>%s</td><td>%s</td><td><b>%s</b></td><td>%s</td><td>%s</td></tr>' % (
            e(c['dn']), e(c['login']), ' checked' if cocher else '', e(c['login']), e(c['nom']), e(c['mail'] or '— (à renseigner dans DSM)'), e(c['boite'] or '—'), ETAT_LIB.get(c['etat'], e(c['etat'])), act)
    nl = [c for c in L if not c['lie']]
    base_url = '/liaison?q=%s&amp;dom=%s' % (e(q), e(dom))
    corps += ('<p class="help">%d compte(s). <a href="%s&amp;cocher=1">Tout cocher</a> · <a href="%s">Tout décocher</a> — puis choisissez l\'action '
              'sous le tableau (par exemple : créer et lier les 120 comptes d\'un coup).</p>') % (len(L), base_url, base_url)
    corps += '<table><tr><th>✓</th><th>Identifiant</th><th>Nom</th><th>Adresse d\'inscription (mail)</th><th>Boîte (%s)</th><th>État</th><th></th></tr>%s</table>' % (B,
        lignes or '<tr><td colspan="7">Aucun compte (vérifiez la base DN et le filtre dans « Annuaire LDAP / AD »).</td></tr>')
    corps += ('<h3>Actions sur les comptes cochés</h3><form id="lot" method="post" action="/liaison" data-confirm="Appliquer cette action à tous les comptes cochés ?">'
              '<input type="hidden" name="csrf" value="%s">%s<div class="row"><div class="f"><label for="action">Action</label><select id="action" name="action">'
              '<option value="lier">Créer la boîte (identifiant@%s) et la lier — comptes non liés</option>'
              '<option value="inviter">Envoyer le lien de première connexion — boîtes en attente</option>'
              '<option value="suspendre">Suspendre les boîtes</option><option value="reactiver">Réactiver les boîtes</option>'
              '<option value="delier">Délier les boîtes</option></select></div></div>%s<button>Appliquer aux comptes cochés</button></form>'
              '<p class="help">Les comptes déjà dans l\'état demandé sont ignorés. En ligne de commande, pour tous les comptes d\'un coup : '
              '<code>sudo mc-email-admin --lier-tous --domaine %s --inviter</code>.</p>') % (
        e(rq.sess['csrf']), cache(do='lot', dom=dom), e(dom), case('inviter', 'Avec « Créer » : envoyer aussi le lien de première connexion (comptes qui ont une adresse d\'inscription)', True), e(dom))
    corps += '</div>'
    # modification d'une boîte
    c0 = next((c for c in L if c['dn'] == edit and c['lie']), None)
    if c0:
        corps += '<div class="card"><h2>Modifier la boîte de %s</h2>%s<p class="help">Changer l\'adresse ne déplace pas le courrier déjà reçu (il reste sous l\'ancienne adresse sur le serveur).</p></div>' % (
            e(c0['login']), form('/liaison', rq.sess, cache(do='lier', dn=c0['dn']) + '<div class="row">' + champ('adresse', 'Adresse de la boîte (%s)' % B, c0['boite'], 'email') + '</div>', 'Enregistrer'))
    return 'Boîtes liées à l\'annuaire (Synology / AD)', corps


def a_liaison(rq):
    cfg = rq.cfg
    do, user = rq.f('do'), rq.sess.get('user', 'admin')
    if do == 'verifier':
        ok, txt = liaison.schema_present(cfg)
        return [(ok, txt)]
    if do == 'schema':
        return liaison.creer_schema(cfg, user)
    if do == 'mode':
        if cfg['annuaire']['type'] not in ('ldap', 'ad'):
            raise Invalide('Mode réservé à l\'annuaire LDAP (Synology) ou à Active Directory.')
        veut = rq.f('liaison') == '1'
        if veut:
            ok, txt = liaison.schema_present(cfg)
            if not ok:
                raise Invalide('Étape 1 non validée : ' + txt)
            liaison.ecriture(cfg)
        cfg['annuaire']['liaison'] = 'mail2' if veut else ''
        if veut and not cfg['annuaire'].get('attr_login'):
            cfg['annuaire']['attr_login'] = 'sAMAccountName' if cfg['annuaire']['type'] == 'ad' else 'uid'
        save_cfg(cfg)
        return [(True, 'Liaison des boîtes %s. Cliquez sur « Appliquer maintenant » en haut de la page.' % ('activée' if veut else 'désactivée'))]
    if not liaison.actif(cfg):
        raise Invalide('Activez d\'abord la liaison des boîtes (étape 2).')
    if do == 'lier':
        return liaison.lier(cfg, rq.f('dn'), rq.f('adresse'), user, inviter=rq.f('inviter') == '1')
    if do == 'lot':
        dns = [d for d in rq.liste('dn') if d]
        if not dns:
            raise Invalide('Cochez au moins un compte.')
        return lot(cfg, dns, rq.f('action'), rq.f('dom'), rq.f('inviter') == '1', user)
    if do == 'lier_tous':
        dom = rq.f('dom')
        if dom not in domaines_noms(cfg):
            raise Invalide('Domaine inconnu.')
        res, n = [], 0
        for c in [c for c in liaison.comptes(cfg, rq.f('q')) if not c['lie']]:
            adr = liaison.proposer(cfg, c, dom)
            if not adr:
                res.append((False, '%s : identifiant inutilisable pour une adresse.' % c['login']))
                continue
            try:
                r = liaison.lier(cfg, c['dn'], adr, user, inviter=rq.f('inviter') == '1' and bool(c['mail']))
                n += 1
                res += [x for x in r if not x[0]]
            except Invalide as ex:
                res.append((False, '%s : %s' % (c['login'], ex)))
        return [(True, '%d boîte(s) créée(s) et liée(s).' % n)] + res
    if do == 'inviter':
        return [liaison.inviter_compte(cfg, rq.f('dn'), user)]
    if do == 'etat':
        return liaison.changer_etat(cfg, rq.f('dn'), rq.f('etat'), user)
    if do == 'delier':
        return liaison.delier(cfg, rq.f('dn'), user)
    raise Invalide('Action inconnue.')


def lot(cfg, dns, action, dom='', inviter=False, user='admin'):
    """Action groupée (cases cochées ou ligne de commande) : lier, inviter, suspendre, réactiver, délier."""
    if action == 'lier' and dom not in domaines_noms(cfg):
        raise Invalide('Domaine inconnu : %s' % dom)
    res, n, ignores = [], 0, 0
    for dn in dns[:5000]:
        try:
            c = liaison._par_dn(cfg, liaison._dn_ok(cfg, dn))
            if action == 'lier':
                if c['lie']:
                    ignores += 1
                    continue
                adr = liaison.proposer(cfg, c, dom)
                if not adr:
                    res.append((False, '%s : identifiant inutilisable pour une adresse.' % c['login']))
                    continue
                r = liaison.lier(cfg, dn, adr, user, inviter=inviter and bool(c['mail']))
                res += [x for x in r if not x[0]]
            elif action == 'inviter':
                if not c['lie'] or c['etat'] != 'attente':
                    ignores += 1
                    continue
                ok, msg = liaison.inviter_compte(cfg, dn, user)
                if not ok:
                    res.append((False, '%s : %s' % (c['login'], msg)))
                    continue
            elif action in ('suspendre', 'reactiver'):
                cible = 'suspendu' if action == 'suspendre' else 'actif'
                if not c['lie'] or c['etat'] == cible or (action == 'reactiver' and c['etat'] != 'suspendu'):
                    ignores += 1
                    continue
                liaison.changer_etat(cfg, dn, cible, user)
            elif action == 'delier':
                if not c['lie']:
                    ignores += 1
                    continue
                liaison.delier(cfg, dn, user)
            else:
                raise Invalide('Action inconnue.')
            n += 1
        except Invalide as ex:
            res.append((False, '%s : %s' % (dn.split(',')[0], ex)))
    lib = {'lier': 'boîte(s) créée(s) et liée(s)', 'inviter': 'lien(s) de première connexion envoyé(s)', 'suspendre': 'boîte(s) suspendue(s)',
           'reactiver': 'boîte(s) réactivée(s)', 'delier': 'boîte(s) déliée(s)'}.get(action, '')
    return [(True, '%d %s%s.' % (n, lib, ' ; %d compte(s) ignoré(s) (déjà dans cet état)' % ignores if ignores else ''))] + res


# ------------------------------------------------------------------ Documentation (guides installés)
DOCS = ('/usr/share/doc/mcie-mail-server', '/opt/mc-email-admin/guides')
GUIDES = [
    ('Guide d\'installation et de mise à jour', 'mcie-mail-annexe-installation-mise-a-jour', 'installer, mettre à jour depuis GitHub, corriger « error 5 »'),
    ('Rapport de projet — MCIE Mail pour Debian 13', 'mcie-mail-rapport-projet', 'contexte, objectifs, architecture, choix, sécurité, tests, livrables, perspectives'),
    ('Guide complet', 'mcie-mail-guide-complet', 'tous les guides 0 à 10 en un seul document'),
    ('Manuel 1 — Installation de l\'ISO', 'mcie-mail-manuel-1-installation-iso', 'ISO MCIE Mail, serveur ou bureau, premier démarrage, SSH, énergie'),
    ('Manuel 2 — MCIE Mail Server', 'mcie-mail-manuel-2-mcie-mail-server', 'configuration, domaines, comptes, DNS, annuaires LDAP / AD, exploitation'),
    ('Manuel 3 — MCIE Webmail', 'mcie-mail-manuel-3-mcie-webmail', 'webmail, première connexion, mot de passe oublié'),
    ('Manuel 4 — Créer l\'ISO', 'mcie-mail-manuel-4-creation-iso', 'méthode complète pour fabriquer l\'ISO Debian 13 MCIE Mail'),
    ('Annexe B — Configuration du routeur physique', 'mcie-mail-annexe-routeur-physique', 'box, Cisco, MikroTik, pfSense, nftables : redirections pour MCIE Mail Server et MCIE Webmail'),
    ('Annexe — Schéma Synology en ligne de commande', 'mcie-mail-annexe-schema-synology', 'SSH, dossiers du NAS, installation du schéma mail2'),
    ('Guide 6 — Exploitation (boîtes liées Synology / AD)', 'mcie-mail-06-exploitation', 'liaison des boîtes, mesures de sécurité, commandes'),
]


def guide(nom):
    import os
    import re
    if not re.match(r'^[a-z0-9][a-z0-9.\-]{0,80}\.(pdf|html)$', nom):
        return None
    for d in DOCS:
        f = os.path.join(d, nom)
        if os.path.isfile(f):
            return f
    return None


def p_documentation(rq):
    lignes = ''
    for titre, base, desc in GUIDES:
        liens = ' · '.join('<a href="/documentation/%s.%s" target="_blank" rel="noopener">%s</a>' % (base, x, x.upper()) for x in ('pdf', 'html') if guide('%s.%s' % (base, x)))
        lignes += '<tr><td><b>%s</b></td><td>%s</td><td>%s</td></tr>' % (e(titre), e(desc), liens or '<span class="help">non installé</span>')
    corps = ('<div class="card"><h2>Le projet MCIE Mail pour Debian 13</h2><p><b>MCIE Mail pour Debian 13</b> réunit : <b>MCIE Mail Server</b> (ce portail : Postfix, Dovecot, rspamd, DKIM, '
             'Let\'s Encrypt, annuaires LDAP Synology et Active Directory — AD pas encore testé), <b>MCIE Webmail</b> (messagerie web, première connexion, mot de passe oublié) et '
             'l\'<b>ISO Debian 13 « MCIE Mail »</b> (installation serveur ou bureau, SSH, serveur qui ne dort jamais). Une <b>version pour Rocky Linux</b> est prévue prochainement.</p></div>'
             '<div class="card"><h2>Guides</h2><table><tr><th>Guide</th><th>Contenu</th><th>Ouvrir</th></tr>%s</table>'
             '<p class="help">Guides installés dans <code>/usr/share/doc/mcie-mail-server</code>. Tous les guides (PDF, HTML), les zips et la méthode de '
             'création de l\'ISO sont aussi dans le dépôt GitHub du projet (dossiers <code>docs/</code>, <code>telechargements/</code>, <code>iso-kit/</code>).</p></div>'
             '<div class="card"><h2>Dépôt GitHub du projet</h2><p><a href="https://github.com/mcie-project/mcie-mail" target="_blank" rel="noopener">https://github.com/mcie-project/mcie-mail</a> (compte <b>mcie-project</b>) : sources, guides PDF / HTML, zips et scripts (<code>telechargements/</code>) ; ISO dans les <a href="https://github.com/mcie-project/mcie-mail/releases" target="_blank" rel="noopener">Releases</a> ; problèmes : <a href="https://github.com/mcie-project/mcie-mail/issues" target="_blank" rel="noopener">Issues</a> (joindre le rapport <code>sudo mcie-rapport</code>).</p></div>'
             '<div class="card"><h2>Commandes utiles</h2><table>'
             '<tr><td><code>sudo mc-email-admin --reparer</code></td><td>vérifie et répare la messagerie</td></tr>'
             '<tr><td><code>sudo mc-email-admin --lier-tous --domaine D --inviter</code></td><td>crée et lie les boîtes de tous les comptes LDAP / AD</td></tr>'
             '<tr><td><code>sudo mcie-configurer-domaine --email-le E</code></td><td>domaine, Let\'s Encrypt, webmail, zone DNS</td></tr>'
             '<tr><td><code>sudo mcie-reparer</code> / <code>sudo mcie-rapport</code></td><td>réparation générale ; rapport complet de la machine (sans mot de passe)</td></tr>'
             '<tr><td><code>sudo mcie-ssh</code> / <code>sudo mcie-energie</code> / <code>sudo mcie-stockage</code></td><td>SSH root ; jamais de veille, capot ignoré, écran allumé ; carte SD ménagée</td></tr>'
             '<tr><td><code>sudo mcie-bureau</code></td><td>menu Applications › MCIE Mail, raccourcis et fond d\'écran</td></tr>'
             '<tr><td><code>sudo mcie-mise-a-jour</code></td><td>mise à jour de MCIE Mail Server et MCIE Webmail depuis GitHub (aussi : Aide › Mise à jour)</td></tr>'
             '<tr><td><code>sudo mcie-certificat-webmail</code></td><td>MCIE Webmail avec le même certificat TLS que la messagerie (--etat pour comparer)</td></tr>'
             '<tr><td><code>sudo mcie-langue</code></td><td>remet tout le bureau en français (menus comme Alimentation affichés dans une autre langue)</td></tr>'
             '<tr><td><code>sudo mcie-routeur</code></td><td>configuration du routeur physique (redirections, Cisco, MikroTik, box)</td></tr>'
             '<tr><td><code>sudo mcie-config</code></td><td>assistant de configuration en console</td></tr></table></div>') % lignes
    return 'Documentation', corps


MAJ_JOURNAL = '/var/log/mcie-mise-a-jour.log'


def _maj_cmd():
    import shutil
    return shutil.which('mcie-mise-a-jour') or '/usr/local/sbin/mcie-mise-a-jour'


def p_mise_a_jour(rq):
    import os
    from .core import VERSION
    journal = ''
    try:
        with open(MAJ_JOURNAL, encoding='utf-8', errors='replace') as f:
            journal = f.read()[-6000:]
    except OSError:
        pass
    corps = ('<div class="card"><h2>Mise à jour depuis GitHub</h2>'
             '<p>Version installée : <b>MCIE Mail Server %s</b>. Les mises à jour et correctifs sont publiés sur '
             '<a href="https://github.com/mcie-project/mcie-mail/releases" target="_blank" rel="noopener">github.com/mcie-project/mcie-mail</a> '
             '(profil <b>mcie-project</b>). La mise à jour télécharge MCIE Mail Server et MCIE Webmail, vérifie leur somme SHA-256, '
             'fait une sauvegarde dans <code>/var/backups/mcie/</code> puis les installe ; la configuration et les boîtes aux lettres sont conservées.</p>'
             '%s %s<p class="help">En console : <code>sudo mcie-mise-a-jour --verifier</code> puis <code>sudo mcie-mise-a-jour</code>. '
             'Sans Internet : <code>sudo mcie-mise-a-jour --depuis /chemin/des/zips</code>.</p></div>'
             '<div class="card"><h2>Journal</h2><pre class="log">%s</pre><p><a href="/mise-a-jour">Actualiser</a></p></div>') % (
        e(VERSION),
        bouton_action('/mise-a-jour', rq.sess, 'Vérifier les mises à jour', cls='', do='verifier'),
        bouton_action('/mise-a-jour', rq.sess, 'Installer la dernière version', confirm='Installer la dernière version depuis GitHub ? Le portail redémarrera.', do='installer'),
        e(journal) or 'Aucune mise à jour effectuée.')
    return 'Mise à jour', corps


def a_mise_a_jour(rq):
    from .core import audit, run
    do, user = rq.f('do'), rq.sess.get('user', 'admin')
    cmd = _maj_cmd()
    if do == 'verifier':
        rc, out = run([cmd, '--verifier'], timeout=120)
        lignes = [l for l in out.splitlines() if l.strip() and not l.startswith('==')][-4:]
        return [(rc in (0, 10), ' — '.join(lignes) or 'Vérification impossible (code %s).' % rc)]
    if do == 'installer':
        import time
        rc, out = run(['systemd-run', '--unit=mcie-mise-a-jour-%d' % int(time.time()), '--setenv=MCIE_MAJ_JOURNAL=', cmd, '--oui'], timeout=30)
        audit(user, 'mise à jour', 'lancée' if rc == 0 else 'échec %s' % rc)
        return [(rc == 0, 'Mise à jour lancée en arrière-plan : suivez le journal ci-dessous (le portail redémarre à la fin).' if rc == 0 else out[:300])]
    raise Invalide('Action inconnue.')


PAGES = {'/liaison': p_liaison, '/documentation': p_documentation, '/mise-a-jour': p_mise_a_jour}
ACTIONS = {'/liaison': a_liaison, '/mise-a-jour': a_mise_a_jour}
