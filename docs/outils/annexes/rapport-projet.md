---
titre: Rapport de projet — MCIE Mail pour Debian 13
sous_titre: Contexte, objectifs, cahier des charges, architecture, choix techniques, sécurité, réalisation, tests, difficultés rencontrées, livrables et perspectives (version Rocky Linux)
numero: R
couverture: 01-architecture.svg
etiquette: Rapport de projet
base: mcie-mail-rapport-projet
---

# Rapport de projet — MCIE Mail pour Debian 13

> **MCIE Mail pour Debian 13** « trixie », version {{VERSION}} (MCIE Mail Server {{VERSION}}, MCIE Webmail 1.0.1, kit ISO révision 13). Auteur et porteur du projet : **Serge Martins** — Martins & Cie — [inframcie.fr](https://inframcie.fr). Dépôt : [github.com/mcie-project/mcie-mail](https://github.com/mcie-project/mcie-mail). Une **version pour Rocky Linux** est prévue prochainement.

## 1. Résumé

MCIE Mail est un **serveur de messagerie complet, auto-hébergé et documenté**, livré sous forme d'**ISO Debian 13** prête à installer, de deux **applications web** (administration et webmail) et d'un ensemble de **guides PDF et HTML**. Il permet à un administrateur systèmes et réseaux — ou à un étudiant de BTS SIO option SISR — de mettre en service, en quelques dizaines de minutes, une messagerie professionnelle conforme aux bonnes pratiques actuelles (TLS, SPF, DKIM, DMARC, MTA-STS, antispam, antivirus, pare-feu, bannissement des attaques), reliée à l'**annuaire existant** de l'organisation (LDAP du NAS Synology ; Active Directory prévu et non encore testé).

Le projet a trois finalités :

1. **Opérationnelle** : fournir la messagerie du domaine *inframcie.fr* (`mail.inframcie.fr`), avec un **compte unique** pour tous les services du site ;
2. **Communautaire** : proposer aux administrateurs Linux un assemblage libre, lisible et reproductible, publié sur GitHub ;
3. **Pédagogique** : servir de support de cours et de travaux pratiques (installation automatisée, services réseau, DNS, PKI, annuaires, sécurité, exploitation).

| Indicateur | Valeur |
|---|---|
| Système cible | Debian 13 « trixie » (amd64) — Rocky Linux : prochainement |
| Applications | MCIE Mail Server {{VERSION}} (portail d'administration), MCIE Webmail 1.0.1 |
| Langage | Python 3, bibliothèque standard uniquement ; scripts POSIX `sh` |
| Services intégrés | Postfix, Dovecot 2.4, Rspamd + Redis, ClamAV (option), Certbot, fail2ban, nftables, client OpenLDAP |
| Annuaires | LDAP Server du Synology (**testé**) ; Active Directory (**pas encore testé**) |
| Documentation | 4 manuels, 11 guides (0 à 10), 1 annexe, 1 guide complet, ce rapport — PDF, HTML, Markdown |
| Distribution | dépôt GitHub `mcie-project/mcie-mail`, zips, scripts autonomes, ISO dans les *Releases* |

## 2. Contexte et besoin

### 2.1 Le contexte

L'infrastructure de Martins & Cie (site *inframcie.fr*) repose sur un **NAS Synology DS216** (2 Go de RAM) qui assure le partage de fichiers, l'hébergement web et un **annuaire LDAP** (paquet *LDAP Server*), et sur des machines de travail et de formation. Les utilisateurs disposent déjà d'un compte dans cet annuaire, utilisé pour l'ensemble des services du site.

Le besoin : une **messagerie au nom du domaine**, hébergée en interne, administrable sans être expert, et dont les comptes **ne doublonnent pas** l'annuaire existant.

### 2.2 Les contraintes

| Contrainte | Conséquence sur le projet |
|---|---|
| Le NAS DS216 n'a que 2 Go de RAM et ne prend pas en charge Virtual Machine Manager | le serveur de messagerie tourne sur **une machine séparée** ; le NAS reste l'annuaire |
| Matériel modeste et recyclé (exemple : 2 cœurs / 4 threads, 6 Go de RAM, carte SD de 128 Go) | optimisation des écritures (zram, `noatime`, journald limité), aucune dépendance lourde |
| Machine pouvant être un portable | veille, veille prolongée et fermeture du capot **neutralisées** |
| Administration en salle de TP et à distance | SSH avec root autorisé (sur le réseau local ou par VPN uniquement), bureau graphique optionnel |
| Public non spécialiste de Postfix / Dovecot | portail web, assistants, documentation pas à pas |
| Projet partagé avec la communauté | code lisible, sans binaire, sans dépendance externe ; guides libres |

### 2.3 Les utilisateurs

- **Administrateur** : installe, configure, lie les comptes, surveille, répare (portail MCIE Mail Server, commandes `mcie-*`).
- **Utilisateur final** : lit et envoie son courrier, gère calendrier, contacts, tâches et absence (MCIE Webmail, ou client IMAP / SMTP), active sa boîte et réinitialise son mot de passe lui-même.
- **Formateur / étudiant** : suit les guides comme des TP.

## 3. Objectifs et cahier des charges

### 3.1 Objectifs fonctionnels

| N° | Exigence | Réalisation |
|---|---|---|
| F1 | Installer le serveur complet sans intervention | ISO Debian 13 avec preseed, questions au démarrage, premier démarrage automatisé |
| F2 | Choisir entre serveur sans interface et bureau graphique | type « serveur » ou « bureau Xfce » à l'installation |
| F3 | Gérer domaines, comptes, alias, redirections | portail › Messagerie |
| F4 | Générer et vérifier la zone DNS | portail › DNS ; `mcie-configurer-domaine` |
| F5 | Certificat valide automatiquement | Let's Encrypt (Certbot, webroot) + renouvellement |
| F6 | Relier les boîtes à l'annuaire existant | Boîtes liées (Synology / AD), attributs `mail` / `mail2` |
| F7 | Lier en masse (exemple : 120 comptes) | cases à cocher, « Tout cocher », actions groupées ; `--lier-tous` |
| F8 | Première connexion et mot de passe oublié en libre-service | liens envoyés à l'adresse d'inscription, page de mot de passe sécurisée |
| F9 | Webmail complet | courrier, calendrier, contacts, tâches, règles, absence, réglages, aide |
| F10 | Compte unique expliqué à l'utilisateur | encart « Un seul compte pour tout le site » sur la connexion, les pages publiques et l'aide |
| F11 | Accès rapide sur le poste | menu Applications › MCIE Mail, raccourcis sur le bureau, fond d'écran MCIE |
| F12 | Réparer et diagnostiquer | `mcie-reparer`, `mc-email-admin --diagnostic`, raccourcis bureau |
| F13 | Rapport de la machine physique | `mcie-rapport` (secrets masqués) |
| F14 | Documentation complète | manuels, guides, annexe, rapport ; PDF, HTML, Markdown ; intégrés aux applications |

### 3.2 Objectifs non fonctionnels

| Domaine | Exigence |
|---|---|
| Sécurité | chiffrement partout, mots de passe jamais stockés par MCIE, anti-énumération, limitation des demandes, journalisation |
| Fiabilité | configuration vérifiée avant application, sauvegarde des fichiers système modifiés, retour arrière possible |
| Disponibilité | le serveur ne se met jamais en veille, redémarrage automatique des services |
| Maintenabilité | Python standard, scripts `sh` commentés, une configuration JSON unique |
| Portabilité | Debian 13 aujourd'hui ; architecture pensée pour une version Rocky Linux |
| Documentation | chaque écran et chaque commande expliqués, captures et schémas |

## 4. Architecture

![Architecture générale](images/01-architecture.svg)

### 4.1 Vue d'ensemble

Le serveur Debian 13 héberge l'ensemble des services de messagerie et les deux applications web. Le NAS Synology fournit l'annuaire. La box (ou un pare-feu) redirige les ports publics.

| Composant | Rôle | Écoute |
|---|---|---|
| nftables | pare-feu, redirection 25→10025, 80→10080, 443→10443 | — |
| Postfix | réception et envoi SMTP, contrôles, file d'attente | 10025, 10465, 10587 |
| Rspamd + Redis | antispam, signature DKIM, ARC, greylisting | local |
| ClamAV (option) | antivirus | local |
| Dovecot 2.4 | IMAP, LMTP, authentification SASL, ManageSieve, quotas | 10993, 4190 |
| MCIE Mail Server | portail d'administration, génération de configuration, API interne | 10999, 127.0.0.1:10998 |
| MCIE Webmail | messagerie web des utilisateurs | 10445 |
| Certbot | certificats Let's Encrypt | via 10080 |
| fail2ban | bannissement des attaques (SMTP, IMAP, portail, webmail, SSH) | — |
| LDAP Server (Synology) | comptes des utilisateurs, adresses `mail` / `mail2` | 389 / 636 sur le NAS |

### 4.2 Flux de messages

![Flux entrant](images/02-flux-entrant.svg)

**Entrant** : Internet → port 25 → Postfix → Rspamd (score, SPF, DKIM, DMARC) → ClamAV → recherche du destinataire (fichier local ou LDAP) → LMTP → Dovecot → filtres Sieve → boîte Maildir.

![Flux sortant](images/03-flux-sortant.svg)

**Sortant** : client → 10587 / 10465 → authentification → contrôle de l'expéditeur → signature DKIM → remise directe ou relais.

### 4.3 Architecture logicielle des applications

- **MCIE Mail Server** (`mcemail/`) : serveur HTTPS intégré (bibliothèque standard), pages générées côté serveur, module `gen.py` qui produit les fichiers Postfix / Dovecot / Rspamd / nftables / fail2ban à partir de `config.json`, module `liaison.py` (annuaires, jetons, politique de mot de passe, envoi des liens), `pages_liaison.py` (interface de liaison et documentation), API interne pour le webmail.
- **MCIE Webmail** (`mciewebmail/`) : client IMAP / SMTP / ManageSieve, rendu sûr des messages HTML, calendrier (iCalendar), contacts (vCard), tâches, règles, pages publiques de première connexion et de mot de passe oublié, page d'aide avec guides intégrés.
- **Séparation des privilèges** : le webmail, exposé à Internet, **ne détient aucun droit d'écriture** sur l'annuaire ; il délègue à MCIE Mail Server par l'API locale `127.0.0.1:10998`, protégée par une clé (`/etc/mc-email-admin/interne.cle`).

### 4.4 Réseau

![Ports](images/04-ports.svg)

Le portail d'administration (10999) et SSH (22) ne sont **jamais** exposés à Internet. Seuls 25, 80, 443 (et, si besoin, 10465 / 10587 / 10993 / 10445) sont redirigés. Les schémas des guides 4 et 5 et l'**annexe B — Routeur physique** (avec la commande `mcie-routeur`) détaillent les cas *box seule*, *box + routeur* et *pare-feu avec DMZ*, ainsi que le DNS partagé (*split DNS*).

## 5. Choix techniques et justifications

| Choix | Alternatives écartées | Justification |
|---|---|---|
| Debian 13 | Ubuntu, conteneurs | stabilité, paquets officiels à jour (Dovecot 2.4), large usage en formation |
| Postfix + Dovecot | Exim, Courier, solutions tout-en-un | standards de fait, documentation abondante, compétences transférables |
| Rspamd | SpamAssassin + OpenDKIM | performances, DKIM / ARC intégrés, interface web |
| Python 3 sans dépendance | Django, Flask, PHP | rien à installer hors Debian, code auditable, pas de chaîne de mise à jour tierce |
| Configuration générée | édition manuelle | cohérence entre services, vérification systématique, retour arrière |
| Ports hauts + redirection nftables | écoute directe sur 25 / 443 | cohabitation avec un serveur web existant, services sans privilèges |
| Attribut `mail2` (Synology) | réécrire `mail` | l'adresse d'inscription reste intacte ; schéma auxiliaire réversible |
| `msDS-cloudExtensionAttribute1/2` (AD) | extension de schéma AD | aucune modification irréversible du schéma de la forêt |
| Liens par e-mail à l'adresse d'inscription | SMS | pas de fournisseur SMS, pas de coût, adresse déjà présente dans l'annuaire |
| ISO avec preseed | installation manuelle + script | reproductibilité, installation en salle de TP |
| Xfce | GNOME, KDE | léger, adapté au matériel modeste |

## 6. Réalisation

### 6.1 MCIE Mail Server

Le portail couvre : tableau de bord, assistant de première configuration, domaines, comptes, alias et redirections, annuaire LDAP / AD, **boîtes liées**, webmail, antispam, antivirus, DKIM, DNS et délivrabilité, certificats, pare-feu, fail2ban, relais, sauvegardes, journal d'audit, clients (autoconfiguration Thunderbird / Outlook / smartphones), documentation.

La commande `mcie-configurer-domaine` (script `configurer-mail-inframcie.sh`) configure en une fois le nom du serveur, le domaine, les contacts, le certificat Let's Encrypt, le webmail et affiche la zone DNS à publier :

```sh
sudo mcie-configurer-domaine --domaine inframcie.fr --hostname mail.inframcie.fr --email-le admin@inframcie.fr
```

### 6.2 Liaison des boîtes à l'annuaire

| Rôle | LDAP Synology | Active Directory |
|---|---|---|
| Adresse d'inscription | `mail` | `mail` |
| Adresse de la boîte MCIE | `mail2` | `msDS-cloudExtensionAttribute1` |
| État (attente, active, suspendue) | `mcieMailEtat` | `msDS-cloudExtensionAttribute2` |
| Identifiant | `uid` | `sAMAccountName`, `userPrincipalName` |
| Mot de passe | *Password Modify* (RFC 3062) | `unicodePwd` sur LDAPS / StartTLS |
| État des tests | **testé** | **pas encore testé** (prochaine version) |

Le **schéma MCIE pour Synology** (OID privés sous `2.25`, classe auxiliaire `mcieMailCompte`) s'installe par un script exécuté sur le NAS en SSH ou par le Planificateur de tâches ; il fonctionne avec `slapd.conf` comme avec `cn=config`, en ligne ou hors ligne, vérifie la configuration (`slaptest`), attend le redémarrage et restaure l'état d'origine en cas d'échec. Voir l'annexe *Installer le schéma MCIE Mail Server sur le Synology*.

L'administrateur active la liaison, coche les comptes (ou « Tout cocher ») et choisit l'action : **créer et lier**, **envoyer le lien de première connexion**, **suspendre**, **réactiver**, **délier**. En ligne de commande : `mc-email-admin --lier-tous --domaine inframcie.fr --inviter`.

### 6.3 MCIE Webmail

Interface inspirée d'Outlook classique : barre d'icônes (Courrier, Calendrier, Contacts, Tâches, Règles et absence, Réglages, **Aide et guides**), volet des dossiers, liste, lecture. Fonctions : écriture avec pièces jointes, réponses, transferts, suivi, recherche, dossiers, indésirables, impression, source du message, calendrier avec invitations, contacts importés / exportés en vCard, tâches, règles Sieve et réponse automatique.

La page de connexion explique le **compte unique** : l'utilisateur se connecte avec son compte habituel, le même pour l'ensemble du site *inframcie.fr* ; un bouton **Première connexion** et un lien **Mot de passe oublié** mènent au libre-service.

![Connexion du webmail avec le compte unique](images/webmail/connexion-liens.png)

### 6.4 Libre-service des mots de passe

1. l'utilisateur saisit son identifiant ou une de ses adresses ;
2. la réponse est **toujours identique** et prend **1,5 s**, que le compte existe ou non ;
3. si le compte existe et est lié, un lien est envoyé à l'**adresse d'inscription** ; le jeton (256 bits) n'est conservé que sous forme d'**empreinte SHA-256** ;
4. le lien, à **usage unique**, est valable 30 min (oubli), 24 h (première connexion) ou 72 h (invitation) ;
5. le nouveau mot de passe doit respecter la politique (12 caractères minimum, 3 classes ou 16 caractères, pas de mot courant, de suite ni de répétition, pas le nom de l'utilisateur) ;
6. il est écrit dans l'annuaire, la boîte passe à l'état *active*, un e-mail de confirmation est envoyé et les autres sessions sont fermées.

### 6.5 ISO Debian 13

Le kit (révision 13) transforme la *netinst* officielle : ajout du preseed et des applications, menu de démarrage aux couleurs MCIE, questions debconf (nom, domaine, IP, e-mail Let's Encrypt, type d'installation), puis service de **premier démarrage** qui installe et configure tout (`mcie-ssh`, `mcie-energie`, `mcie-stockage`, `mcie-configurer-domaine`, `mcie-bureau`). Le script autonome `fabriquer-iso-sur-mail.sh` contient le kit encodé et produit l'ISO en une commande ; le workflow GitHub `iso.yml` peut la construire automatiquement.

### 6.6 Poste dédié

- **Bureau** : menu Applications › MCIE Mail, raccourcis *MCIE Mail Server Administration*, *MCIE Webmail*, *Diagnostic*, *Réparer MCIE Mail*, *Rapport MCIE Mail*, *Guides* ; fond d'écran appliqué à chaque écran et espace de travail, et sur l'écran de connexion.
- **Énergie** : cibles de veille masquées, `HandleLidSwitch=ignore`, écran jamais éteint (console, DPMS, Xfce).
- **SSH** : root autorisé avec `MaxAuthTries 3` et fail2ban ; `mcie-ssh --root off` pour durcir.
- **Stockage** : `noatime,commit=60`, zram, journald 200 Mo, `fstrim`, `sysctl` — pour les cartes SD et eMMC.

### 6.7 Exploitation et dépannage

| Commande | Rôle |
|---|---|
| `sudo mcie-reparer` | réparation en 10 étapes, puis rapport |
| `mc-email-admin --diagnostic` | contrôle des services, ports, DNS, certificats |
| `sudo mcie-rapport` | rapport complet de la machine, sans secret, copié sur le Bureau |
| `mcie-energie --etat`, `mcie-ssh --etat` | état des réglages système |
| `mcie-stockage` | optimisation du stockage |
| `mcie-langue` | remet tout le bureau en français |
| `mcie-certificat-webmail` | même certificat TLS pour le webmail que pour la messagerie |
| `mcie-mise-a-jour` | mise à jour depuis GitHub |
| `mcie-routeur` | configuration du routeur physique : redirections, Cisco IOS, MikroTik, nftables, pfSense / OPNsense, box |

### 6.8 Documentation

Les guides sont écrits en Markdown et convertis en **HTML** autonome et en **PDF** (même charte graphique, couvertures, sommaires, liens entre guides). Ils sont intégrés au portail (Aide › Documentation), au webmail (Aide et guides), au bureau (raccourci Guides), au dépôt GitHub et à un zip dédié.

| Document | Public |
|---|---|
| Manuel 1 — Installer et configurer l'ISO | administrateur |
| Manuel 2 — MCIE Mail Server | administrateur |
| Manuel 3 — MCIE Webmail | utilisateurs et administrateur |
| Manuel 4 — Créer l'ISO | administrateur, contributeur |
| Guides 0 à 10 | parcours détaillé, du PC vide au webmail |
| Annexe A — Schéma Synology | administrateur du NAS |
| Annexe B — Routeur physique | administrateur réseau |
| Annexe C — Installation et mise à jour | tous |
| Rapport de projet (ce document) | décideurs, formateurs, communauté |

## 7. Sécurité

| Menace | Mesure |
|---|---|
| Interception | TLS obligatoire (SMTP soumis, IMAP, portail, webmail), MTA-STS, TLS-RPT |
| Usurpation du domaine | SPF, DKIM (Rspamd), DMARC |
| Force brute | fail2ban sur SMTP, IMAP, portail, webmail, SSH ; limitation des tentatives dans les applications |
| Énumération des comptes | réponses identiques et temps constant sur les pages publiques |
| Vol de lien | jeton aléatoire de 256 bits, empreinte seule stockée, usage unique, courte durée |
| Compromission du webmail | aucun droit d'écriture sur l'annuaire ; API locale à clé |
| Fuite de mot de passe | jamais stocké ; transmis à l'annuaire par fichier temporaire (`ldappasswd -T`), jamais en argument |
| Exposition de l'administration | portail et SSH jamais publiés ; VPN recommandé |
| Diffusion d'un rapport | `mcie-rapport` masque mots de passe, clés et jetons |

Point d'attention assumé : l'accès **root par mot de passe en SSH** répond à un besoin de formation ; il n'est acceptable que sur le réseau local ou derrière un VPN.

## 8. Tests réalisés

| Domaine | Test | Résultat |
|---|---|---|
| Annuaire LDAP (comportement du LDAP Server Synology, OpenLDAP) | installation du schéma (`slapd.conf` et `cn=config`, en ligne et hors ligne), lier, délier, rechercher, définir et changer le mot de passe, vérification par `ldapwhoami` | **réussi** |
| Liaison en masse | 120 comptes liés en 4,6 s, 240 e-mails (bienvenue + invitation) ; suspension groupée de 9 comptes depuis l'interface | **réussi** |
| Active Directory | émulation sur OpenLDAP (lier, rechercher par `sAMAccountName` / UPN, état, délier) | partiel — **pas encore testé sur un vrai contrôleur de domaine** |
| Webmail | première connexion, mot de passe oublié, refus de la politique, succès, changement dans Réglages, page Aide, refus d'un chemin `../` | **réussi** |
| Bureau | création des propriétés de fond d'écran par écran et espace de travail (Xvfb + xfconf), gestion d'énergie et économiseur | **réussi** |
| Fichiers | `sh -n` de tous les scripts, compilation Python, validité XML et `.desktop`, intégrité des zips, `SHA256SUMS`, kit embarqué identique au zip | **réussi** |
| Rapport | absence de secrets dans `mcie-rapport` | **réussi** |
| ISO | construction et démarrage réels, installation sur machine physique (SD 128 Go) et sous VMware Workstation Pro | **à réaliser** (recette prévue) |

## 9. Difficultés rencontrées et solutions

| Difficulté | Cause | Solution |
|---|---|---|
| Certificat du webmail différent de celui de la messagerie | le webmail utilisait le certificat du portail | 2.5.2 : le webmail suit le certificat de la messagerie ; `mcie-certificat-webmail` |
| Menus du bureau (Alimentation…) en langue régionale | langue de session différente du français | `mcie-langue` (2.5.1), automatique à l'installation |
| Message « error 5 » dans l'assistant de démarrage (2.5.0) | code 5 de `systemctl` (service introuvable : paquet absent) ou erreur d'entrée/sortie du disque (errno 5, carte SD) | 2.5.1 : installation automatique du paquet du service manquant, second essai de redémarrage, extrait du journal et message explicatif pour les erreurs disque |
| Le Synology refuse le zip du schéma (« fichier corrompu ou non valide ») | un zip n'est pas un paquet DSM `.spk` | installation par SSH ou par le Planificateur de tâches ; guide en ligne de commande |
| `ldapadd: command not found` sur le NAS | outils clients LDAP absents de DSM | script v2 : installation **hors ligne** avec `slapadd -n0` |
| « slapd ne démarre pas » | délai de redémarrage du service sur le NAS | script v3 : `slaptest`, attente jusqu'à 90 s, diagnostic précis, restauration automatique |
| Paquet Synology pour héberger MCIE Mail | DS216 : 2 Go de RAM, VMM non pris en charge | serveur sur une machine séparée ; le NAS reste l'annuaire |
| Fond d'écran absent sur machine physique | les propriétés Xfce n'existaient pas pour l'écran réel | création des propriétés pour chaque écran détecté (`xrandr`) et chaque espace de travail |
| Veille au rabat du capot | réglages par défaut de logind et de Xfce | `mcie-energie` : cibles masquées, `HandleLidSwitch=ignore`, DPMS désactivé |
| Usure de la carte SD | écritures fréquentes (journal, atime) | `mcie-stockage` : zram, `noatime`, journald limité, `fstrim` |

## 10. Livrables

| Catégorie | Fichiers |
|---|---|
| **ZIP** | `mcie-mail-2.5.1-debian13-applications-server-et-webmail.zip`, `mcie-mail-server-2.5.1-debian13.zip`, `mcie-webmail-1.0.1-debian13.zip`, `mcie-mail-iso-kit-2.5.1-debian13.zip`, `mcie-schema-synology.zip`, `mcie-mail-2.5.1-debian13-documentation-pdf-html.zip`, dépôt GitHub complet |
| **SH** | `fabriquer-iso-sur-mail.sh`, `configurer-mail-inframcie.sh`, `install.sh` (serveur et webmail), `mcie-reparer.sh`, `mcie-rapport.sh`, `mcie-ssh.sh`, `mcie-energie.sh`, `mcie-stockage.sh`, `mcie-terminal.sh`, `mcie-routeur.sh`, `mcie-bureau.sh`, `construire-iso.sh`, scripts du kit ISO, `mcie-schema-synology.sh` |
| **PDF / HTML / TXT** | manuels 1 à 4, guides 0 à 10, guide complet, annexes A (Synology) et B (routeur physique), ce rapport, index HTML ; versions texte `.txt` |
| **Autres** | `README.md` / `README.txt`, `PROJET.md` / `PROJET.txt`, `CHANGELOG.md`, `CONTRIBUTING.md`, `ISO-RELEASES.md`, `preseed.cfg`, `reponses.cfg.exemple`, `iso.yml`, `SHA256SUMS` |
| **ISO** | `mcie-mail-2.5.1-debian-13-amd64-netinst.iso`, publiée ultérieurement dans les *Releases* GitHub |

## 11. Planning et versions

| Étape | Contenu |
|---|---|
| Versions 1.x à 2.4 | portail d'administration, génération de configuration, DNS, sécurité, sauvegardes, guides |
| 2.5.0 / webmail 1.0.0 / kit révision 12 | webmail, boîtes liées Synology / AD, libre-service des mots de passe, compte unique, bureau et énergie, SSH, réparation, rapport, stockage, dépôt GitHub, rapport de projet |
| **2.5.1 / webmail 1.0.1 / kit révision 13** (correctif) | message « error 5 » de l'assistant de démarrage expliqué et corrigé (service manquant installé automatiquement, erreurs disque signalées clairement), mise à jour depuis GitHub (`mcie-mise-a-jour`), guide d'installation et de mise à jour |
| **2.5.2 / webmail 1.0.2 / kit révision 14** | même certificat TLS pour le webmail et la messagerie (`mcie-certificat-webmail`), scripts de publication GitHub (Windows / Linux) |
| Prochaine étape | recette sur VMware Workstation Pro et sur machine physique, publication de l'ISO |
| Version suivante | tests Active Directory sur contrôleur réel, corrections issues de la recette |
| Plus tard | **MCIE Mail pour Rocky Linux** |

## 12. Perspectives

- **Rocky Linux** : adaptation à `dnf`, SELinux (contextes et booléens pour Postfix, Dovecot et les applications), `firewalld`, chemins et unités propres à RHEL ; même portail, même webmail, mêmes guides.
- **Active Directory** : validation sur Windows Server (LDAPS, `unicodePwd`, délégation sur l'OU), puis Samba AD.
- **ISO** : publication dans les *Releases*, construction automatique par GitHub Actions.
- **Supervision** : export de métriques, alertes par e-mail.
- **Communauté** : retours via les *Issues* (avec le fichier de `mcie-rapport`), contributions selon `CONTRIBUTING.md`, choix de la licence.

## 13. Conclusion

MCIE Mail pour Debian 13 réunit dans un ensemble cohérent tout ce qu'exige une messagerie auto-hébergée moderne : services éprouvés, configuration générée et vérifiée, sécurité par défaut, liaison à l'annuaire existant avec un compte unique pour tout le site, libre-service des mots de passe, outils d'exploitation et documentation exhaustive. Il est prêt pour la **recette sur machine virtuelle et sur machine physique** ; les étapes suivantes sont la validation Active Directory et la version Rocky Linux.

## 14. Glossaire

| Terme | Définition |
|---|---|
| MTA | *Mail Transfer Agent* : serveur qui transporte le courrier (Postfix) |
| MDA / LMTP | remise du courrier dans la boîte (Dovecot, protocole LMTP) |
| IMAP | protocole de lecture du courrier sur le serveur |
| SPF | liste DNS des serveurs autorisés à envoyer pour le domaine |
| DKIM | signature cryptographique des messages, clé publique dans le DNS |
| DMARC | politique appliquée quand SPF / DKIM échouent, et rapports |
| MTA-STS | impose TLS aux serveurs qui écrivent au domaine |
| Preseed | fichier de réponses de l'installateur Debian |
| LDAP | protocole d'annuaire (comptes, groupes, attributs) |
| OID | identifiant unique d'un attribut ou d'une classe de schéma |
| Jeton | secret aléatoire placé dans un lien, valable une fois |
| zram | mémoire compressée utilisée comme swap, sans écriture sur le disque |
