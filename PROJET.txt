# MCIE Mail pour Debian 13 — explication complète du projet

> **MCIE Mail pour Debian 13** « trixie ». Une **version pour Rocky Linux** est prévue prochainement (mêmes applications, adaptées à `dnf`, SELinux et `firewalld`).

> Document de présentation destiné à la communauté informatique, systèmes et réseaux, et en premier lieu aux **administrateurs Linux**.
> Il explique **pourquoi** le projet existe, **comment** il est construit, **ce qu'il modifie** sur le système et **comment l'exploiter**.
> Rapport de projet détaillé : [PDF](docs/pdf/mcie-mail-rapport-projet.pdf) · [HTML](docs/html/mcie-mail-rapport-projet.html).
> Le mode d'emploi pas à pas est dans les guides ([HTML](docs/html/index.html) · [PDF](docs/pdf/)) ; le résumé est dans le [README](README.md).

## Sommaire

1. [Pourquoi MCIE Mail](#1-pourquoi-mcie-mail)
2. [Ce que contient le dépôt](#2-ce-que-contient-le-dépôt)
3. [Architecture](#3-architecture)
4. [Le trajet d'un message](#4-le-trajet-dun-message)
5. [Fichiers et répertoires sur le serveur](#5-fichiers-et-répertoires-sur-le-serveur)
6. [Annuaires : LDAP Synology et Active Directory](#6-annuaires--ldap-synology-et-active-directory)
7. [Sécurité : les choix faits et pourquoi](#7-sécurité--les-choix-faits-et-pourquoi)
8. [L'ISO Debian 13 et son installation](#8-liso-debian-13-et-son-installation)
9. [Poste dédié : bureau, énergie, carte SD](#9-poste-dédié--bureau-énergie-carte-sd)
10. [Exploitation au quotidien](#10-exploitation-au-quotidien)
11. [Dépannage : réparer, diagnostiquer, rapporter](#11-dépannage--réparer-diagnostiquer-rapporter)
12. [Usage pédagogique (BTS SIO / SISR)](#12-usage-pédagogique-bts-sio--sisr)
13. [Limites connues et feuille de route](#13-limites-connues-et-feuille-de-route)
14. [Tous les fichiers livrés](#14-tous-les-fichiers-livrés)

---

## 1. Pourquoi MCIE Mail

Héberger sa messagerie reste l'un des exercices les plus exigeants de l'administration Linux : Postfix, Dovecot, un antispam, DKIM / SPF / DMARC, des certificats, un pare-feu, fail2ban, un annuaire… Chaque brique est bien documentée séparément, mais leur **assemblage cohérent** demande des jours de travail et laisse souvent des erreurs de délivrabilité ou de sécurité.

MCIE Mail fournit cet assemblage **reproductible et expliqué** :

- une **ISO Debian 13 « trixie »** qui installe le système et les applications sans intervention, sur un PC, un mini-PC, un portable ou une VM ;
- un **portail d'administration web** (MCIE Mail Server) qui **génère** les fichiers de configuration de chaque service à partir d'une seule configuration JSON, les vérifie et les applique ;
- un **webmail** (MCIE Webmail) pour les utilisateurs, avec activation et réinitialisation du mot de passe **en libre-service** ;
- la **liaison à l'annuaire existant** (LDAP du NAS Synology ou Active Directory) : pas de seconde base de comptes ;
- des **outils d'exploitation** en ligne de commande : réparation, diagnostic, rapport anonymisé, énergie, SSH, optimisation du stockage ;
- une **documentation complète** (PDF, HTML, Markdown), utilisable aussi comme support de cours.

Principes de conception :

| Principe | Conséquence concrète |
|---|---|
| **Debian d'abord** | uniquement des paquets Debian officiels ; pas de conteneur, pas de dépôt tiers |
| **Python 3 sans dépendance** | les deux applications n'utilisent que la bibliothèque standard : rien à `pip install` |
| **Configuration générée, pas éditée à la main** | `config.json` → fichiers Postfix / Dovecot / Rspamd / nftables / fail2ban ; chaque génération est vérifiée (`postfix check`, `doveconf`, `nft -c`) avant application |
| **Réversible** | les fichiers système modifiés sont sauvegardés (`.avant-mcie`, copies de `fstab`), et chaque outil a son option `--retirer` ou `--etat` |
| **Lisible** | scripts POSIX `sh` commentés, en français ; aucun binaire opaque |

## 2. Ce que contient le dépôt

| Dossier | Contenu |
|---|---|
| [`mcie-mail-server/`](mcie-mail-server/) | application d'administration (`mcemail/`, Python), `install.sh`, `configurer-mail-inframcie.sh`, `bureau/` (menu, icônes, fonds d'écran), `systeme/` (scripts d'exploitation) |
| [`mcie-webmail/`](mcie-webmail/) | webmail (`mciewebmail/`, Python), `install.sh`, service systemd, guides intégrés (`docs/guide/`) |
| [`iso/`](iso/) | kit de construction de l'ISO : `construire-iso.sh`, `preseed.cfg`, `reponses.cfg.exemple`, scripts d'installation `mcie/`, [ISO-RELEASES.md](iso/ISO-RELEASES.md) |
| [`docs/`](docs/) | sources Markdown, **HTML** ([index](docs/html/index.html)), **PDF**, images et outils de génération |
| [`telechargements/`](telechargements/) | les **zips** prêts à l'emploi, les scripts **.sh** autonomes, la documentation complète zippée, `SHA256SUMS` |
| `.github/workflows/iso.yml` | construction automatique de l'ISO par GitHub Actions |

## 3. Architecture

```text
                          Internet
                             │
                 box / routeur (NAT, redirections)
                             │
 ┌───────────────────────────┴───────────────────────────────────────────┐
 │  Serveur Debian 13 — mail.domaine.fr                                    │
 │                                                                         │
 │  nftables ── redirige 25→10025, 80→10080, 443→10443                     │
 │                                                                         │
 │  Postfix (SMTP 10025 / 10465 / 10587) ──milter──► Rspamd + Redis        │
 │      │                                          (antispam, DKIM, ARC)   │
 │      │ LMTP                                     ClamAV (option)         │
 │      ▼                                                                  │
 │  Dovecot (IMAPS 10993, LMTP, ManageSieve 4190) ──► /var/mail/vhosts     │
 │      │                                                                  │
 │      └──── comptes : fichiers locaux  OU  LDAP Synology / Active Dir.   │
 │                                                                         │
 │  MCIE Mail Server  (portail HTTPS 10999)  ── génère et applique la conf │
 │        │  API interne 127.0.0.1:10998 (clé partagée)                     │
 │  MCIE Webmail      (HTTPS 10445)  ── IMAP / SMTP / Sieve locaux          │
 │                                                                         │
 │  fail2ban · Certbot (Let's Encrypt) · systemd · journald                │
 └─────────────────────────────────────────────────────────────────────────┘
```

Points à retenir pour un administrateur :

- les services écoutent sur des **ports hauts** (10025, 10993…) ; nftables redirige les ports standard. On peut ainsi tout faire tourner sans conflit sur une machine qui a déjà un serveur web ;
- **un seul certificat TLS** : depuis la 2.5.2, MCIE Webmail sert le même certificat que Postfix et Dovecot (Let's Encrypt ou vos fichiers), et le suit à chaque renouvellement ;
- **le webmail n'a aucun droit sur l'annuaire** : pour une première connexion ou un mot de passe oublié, il appelle l'API interne de MCIE Mail Server (en local uniquement, avec une clé dans `/etc/mc-email-admin/interne.cle`), qui seule détient le compte de service LDAP ;
- côté **routeur physique**, `sudo mcie-routeur` donne le tableau des redirections et les configurations Cisco IOS, MikroTik, nftables, pfSense / OPNsense et box (annexe B) ;
- les deux applications tournent comme **services systemd** (`mc-email-admin.service`, `mcie-webmail.service`).

## 4. Le trajet d'un message

**Réception** : serveur expéditeur → port 25 → nftables → Postfix 10025 → contrôles (RBL, SPF, HELO) → Rspamd (score, DKIM, DMARC) → ClamAV si activé → recherche du destinataire (fichier `vmailbox` ou LDAP) → LMTP vers Dovecot → règles Sieve → boîte Maildir dans `/var/mail/vhosts/domaine/utilisateur`.

**Envoi** : client (webmail, Thunderbird, smartphone) → 10587 (STARTTLS) ou 10465 (TLS) → authentification SASL par Dovecot → contrôle que l'expéditeur correspond bien au compte (`sender_logins`) → signature **DKIM** par Rspamd → envoi direct ou par relais (`sasl_passwd`).

**Délivrabilité** : le portail calcule la zone DNS complète à publier (MX, A, SPF, DKIM, DMARC, MTA-STS, TLS-RPT, autoconfiguration), puis vérifie ce qui est réellement publié.

## 5. Fichiers et répertoires sur le serveur

| Chemin | Rôle |
|---|---|
| `/etc/mc-email-admin/config.json` | **la** configuration de référence (domaines, comptes, annuaire, ports, options) |
| `/etc/mc-email-admin/web.crt`, `web.key`, `interne.cle` | certificat du portail, clé de l'API interne |
| `/var/lib/mc-email-admin/` | données : journal des actions, jetons (empreintes SHA-256 seulement), sauvegardes, défi ACME |
| `/etc/postfix/` (`virtual`, `vmailbox`, `ldap-users.cf`, `ldap-aliases.cf`, `sender_logins`, `sasl_passwd`) | fichiers générés pour Postfix |
| `/etc/dovecot/dovecot.conf`, `/etc/dovecot/users` | configuration Dovecot 2.4 générée, comptes locaux |
| `/etc/rspamd/local.d/`, `/var/lib/rspamd/dkim/` | réglages Rspamd, clés DKIM |
| `/etc/nftables.conf`, `/etc/fail2ban/jail.d/mc-email.local` | pare-feu et bannissements |
| `/etc/ssl/mc-email/`, `/etc/letsencrypt/` | certificats |
| `/var/mail/vhosts/` | boîtes aux lettres (Maildir), utilisateur système `vmail` |
| `/var/lib/mc-email/sieve/` | filtres Sieve |
| `/opt/mc-email-admin/`, `/opt/mcie-webmail/` | code des applications (et `guides/`) |
| `/etc/mcie-webmail/config.json`, `/var/lib/mcie-webmail/` | configuration et données du webmail (contacts, agenda, tâches par utilisateur) |
| `/usr/share/doc/mcie-mail-server/` | guides PDF et HTML installés |

Commandes installées dans `/usr/local/bin` : `mc-email-admin`, `mcie-webmail`, `mcie-config`, `mcie-configurer-domaine`, `mcie-portail`, `mcie-bureau`, `mcie-ssh`, `mcie-energie`, `mcie-reparer`, `mcie-rapport`, `mcie-stockage`, `mcie-terminal`, `mcie-routeur`, `mcie-mise-a-jour`, `mcie-langue`, `mcie-certificat-webmail`.

## 6. Annuaires : LDAP Synology et Active Directory

> **État des tests — Active Directory** : la prise en charge d'Active Directory est fournie mais **n'a pas encore été testée sur un vrai contrôleur de domaine**. Pour le moment, la liaison des boîtes **n'a été testée qu'avec le LDAP Server du Synology** (OpenLDAP). Les tests Active Directory sont prévus pour une **prochaine version**, avec les mises à jour éventuelles qu'ils rendront nécessaires. Signalez tout résultat dans les [Issues](https://github.com/mcie-project/mcie-mail/issues).

Objectif : **réutiliser les comptes existants** (identifiants des élèves, des salariés) au lieu d'en créer de nouveaux.

| | LDAP Server du Synology | Active Directory |
|---|---|---|
| Adresse d'inscription (personnelle, pour recevoir les liens) | `mail` | `mail` |
| Adresse de la boîte créée par MCIE (`prenom.nom@domaine`) | `mail2` (schéma MCIE) | `msDS-cloudExtensionAttribute1` |
| État de la boîte (en attente, active, suspendue) | `mcieMailEtat` (schéma MCIE) | `msDS-cloudExtensionAttribute2` |
| Identifiant de connexion | `uid` | `sAMAccountName` ou `userPrincipalName` |
| Changement de mot de passe | extension *Password Modify* (RFC 3062) | `unicodePwd` sur LDAPS ou StartTLS |
| Comptes désactivés | — | exclus automatiquement (`userAccountControl`) |
| Préparation | installer le **schéma MCIE** sur le NAS (script fourni, [annexe](docs/html/mcie-mail-annexe-schema-synology.html)) | rien : attributs natifs depuis Windows Server 2012 |

Le schéma Synology utilise des OID privés sous l'arc `2.25` (UUID), une classe **auxiliaire** `mcieMailCompte` : il n'altère aucun compte existant. Le script NAS sait l'installer avec `slapd.conf` comme avec `cn=config`, en ligne ou hors ligne, et restaure la configuration d'origine en cas d'échec.

Dans le portail, **Messagerie › Boîtes liées (Synology / AD)** : vérification du schéma, activation, puis un tableau de tous les comptes avec **cases à cocher** (« Tout cocher ») pour lier, inviter, suspendre, réactiver ou délier en une fois — 120 comptes sont liés en quelques secondes. En ligne de commande : `mc-email-admin --lier-tous --domaine D --inviter`.

**Compte unique** : l'utilisateur se connecte au webmail avec son **compte habituel**, celui qu'il utilise sur l'ensemble du site (par exemple *inframcie.fr*) ; la page de connexion, les pages Première connexion / Mot de passe oublié et l'Aide du webmail l'expliquent, et un changement de mot de passe s'applique partout puisqu'il est fait dans l'annuaire.

Chaque utilisateur reçoit ensuite, à son adresse d'inscription, un lien **Première connexion** pour choisir son mot de passe ; le lien **Mot de passe oublié** fonctionne de la même façon.

## 7. Sécurité : les choix faits et pourquoi

| Domaine | Mesure |
|---|---|
| Portail d'administration | HTTPS seulement, port 10999 **jamais ouvert sur Internet**, sessions courtes, CSRF, journal des actions |
| Liens de mot de passe | jeton aléatoire de 256 bits, stocké en **empreinte SHA-256**, usage unique ; 30 min (oubli), 24 h (première connexion), 72 h (invitation) ; un nouveau lien annule le précédent |
| Anti-énumération | même réponse que le compte existe ou non, temps de réponse constant (1,5 s) |
| Limitation | 3 demandes / heure / compte, 10 / heure / adresse IP, 5 changements / heure |
| Politique de mot de passe | 12 caractères minimum, 3 classes de caractères (ou 16 caractères), refus des mots courants, suites, répétitions et du nom de l'utilisateur |
| Mots de passe | jamais conservés par MCIE ni par le webmail ; transmis à l'annuaire par un fichier temporaire (`ldappasswd -T`), jamais en argument de commande |
| Webmail | aucun accès en écriture à l'annuaire ; rappel de la dernière connexion (date, IP) ; autres sessions fermées après un changement de mot de passe |
| Messagerie | TLS obligatoire pour l'authentification, DKIM, SPF, DMARC, MTA-STS, fail2ban sur SMTP / IMAP / portail / webmail |
| SSH | `mcie-ssh` autorise **root par mot de passe** (demande explicite du projet, pour l'administration en salle de TP) avec `MaxAuthTries 3` et fail2ban ; **le port 22 ne doit jamais être redirigé depuis la box** — utilisez un VPN. `mcie-ssh --root off` revient à une configuration stricte |
| Rapports | `mcie-rapport` masque mots de passe, clés et jetons avant d'écrire le fichier |

## 8. L'ISO Debian 13 et son installation

Le kit (`iso/`, révision 14) part de l'ISO officielle *netinst* Debian 13 et ajoute un **preseed** :

1. **Questions** au démarrage (debconf) : nom du serveur, domaine, adresse IP, e-mail Let's Encrypt, type d'installation (**serveur** sans interface ou **bureau graphique Xfce**), comptes ;
2. **Installation** Debian automatique, puis `late.sh` copie les applications dans le système cible ;
3. **Premier démarrage** (service systemd unique) : installation de MCIE Mail Server et du webmail, `mcie-ssh`, `mcie-energie`, `mcie-stockage`, `mcie-configurer-domaine`, puis le bureau (`mcie-bureau`) si choisi.

Construire l'ISO :

```sh
# sur une Debian/Ubuntu : 
sh fabriquer-iso-sur-mail.sh            # script autonome : contient le kit, télécharge la netinst, produit l'ISO
# ou depuis le dépôt :
cd iso && sudo sh construire-iso.sh
```

Les ISO construites sont publiées dans les **Releases** GitHub (voir [iso/ISO-RELEASES.md](iso/ISO-RELEASES.md)) ; le workflow `.github/workflows/iso.yml` peut les produire automatiquement.

## 9. Poste dédié : bureau, énergie, carte SD

Le projet vise aussi un **petit matériel recyclé** (exemple testé en cible : 2 cœurs / 4 threads, 6 Go de RAM, stockage sur carte SD de 128 Go).

- **Bureau Xfce** (`mcie-bureau`) : menu **Applications › MCIE Mail**, raccourcis sur le bureau *MCIE Mail Server Administration*, *MCIE Webmail*, *Diagnostic*, *Réparer MCIE Mail*, *Rapport MCIE Mail*, *Guides* ; fond d'écran MCIE Mail appliqué à **chaque écran et chaque espace de travail**, aussi sur l'écran de connexion LightDM.
- **Énergie** (`mcie-energie`) : veille, veille prolongée et hybride **masquées** dans systemd, fermeture du capot **sans effet** (logind), écran jamais éteint (console, X11 DPMS, gestionnaire d'alimentation Xfce, économiseur d'écran). Un serveur de messagerie doit rester joignable.
- **Stockage** (`mcie-stockage`) : `noatime,commit=60` (avec sauvegarde de `fstab` et vérification `findmnt --verify`), journald limité à 200 Mo, **zram** pour le swap, `fstrim` hebdomadaire, réglages `sysctl` réduisant les écritures. Objectif : prolonger la vie d'une carte SD ou d'une eMMC.

## 10. Exploitation au quotidien

| Tâche | Où |
|---|---|
| Ajouter un domaine, un compte, un alias | portail › Messagerie |
| Lier les comptes de l'annuaire | portail › Messagerie › Boîtes liées (Synology / AD) |
| Publier / vérifier le DNS | portail › DNS ; `mcie-configurer-domaine` affiche la zone |
| Certificat Let's Encrypt | `sudo mcie-configurer-domaine --email-le adresse` (renouvellement automatique) |
| Sauvegarder / restaurer | portail › Sauvegardes |
| Surveiller | portail › Tableau de bord ; `mc-email-admin --status` ; `journalctl -u postfix@- -u dovecot` |
| Utilisateurs | webmail `https://serveur:10445` (page **Aide et guides** intégrée) |

## 11. Dépannage : réparer, diagnostiquer, rapporter

- `sudo mcie-mise-a-jour` (ou **Aide › Mise à jour** dans le portail) : installe la dernière version publiée sur GitHub, avec contrôle SHA-256 et sauvegarde ; historique des problèmes et correctifs : [CORRECTIFS.md](CORRECTIFS.md).

- `sudo mcie-reparer` : réparation en 10 étapes (paquets, disque, configuration de messagerie régénérée, services, portail, webmail, certificat, réseau, SSH, énergie, bureau) puis rapport ; options `--messagerie`, `--bureau`, `--liste`.
- `mc-email-admin --diagnostic` : contrôle de chaque service, port, DNS et certificat.
- `sudo mcie-rapport` : produit `/root/mcie-rapport-HOTE-DATE.txt` (copié sur le Bureau) — matériel, système, services, ports, journaux récents, configuration **sans aucun secret**. C'est le fichier à joindre à une [Issue](https://github.com/mcie-project/mcie-mail/issues).

## 12. Usage pédagogique (BTS SIO / SISR)

Le projet couvre une grande partie du référentiel *administration systèmes et réseaux* : installation automatisée (preseed), services réseau, DNS, PKI et certificats, annuaire LDAP / AD, pare-feu, durcissement SSH, supervision, documentation d'exploitation. Chaque guide peut servir de **TP** ; l'annexe Synology montre l'extension d'un schéma LDAP, les guides 4 et 5 détaillent le réseau et la délivrabilité.

## 13. Limites connues et feuille de route

- **Active Directory non encore testé** : la liaison n'a été testée qu'avec le **LDAP Server du Synology** ; les tests sur un vrai contrôleur de domaine (liaison, `unicodePwd` sur LDAPS) sont prévus pour une **prochaine version**, avec les mises à jour nécessaires ;
- le Synology DS216 (2 Go) ne peut pas faire tourner Virtual Machine Manager : le serveur MCIE doit être une machine séparée ;
- l'ISO doit être construite sur une machine ayant accès aux miroirs Debian ;
- **version Rocky Linux prévue prochainement** (paquets `dnf`, SELinux, `firewalld` à la place de nftables brut, chemins Postfix / Dovecot propres à RHEL) ; la version actuelle est **MCIE Mail pour Debian 13** ;
- à venir : ISO publiées dans les Releases, retours de tests sur matériel réel, licence à fixer (`LICENSE`).

Les contributions sont bienvenues : voir [CONTRIBUTING.md](CONTRIBUTING.md).

## 14. Tous les fichiers livrés

| Type | Fichiers |
|---|---|
| **ZIP** | [`telechargements/`](telechargements/) : `mcie-mail-2.5.2-debian13-applications-server-et-webmail.zip` (**MCIE Mail Server + MCIE Webmail** ensemble), `mcie-mail-server-2.5.2-debian13.zip`, `mcie-webmail-1.0.2-debian13.zip`, `mcie-mail-iso-kit-2.5.2-debian13.zip`, `mcie-schema-synology.zip`, `mcie-mail-2.5.2-debian13-documentation-pdf-html.zip` |
| **SH** | `telechargements/fabriquer-iso-sur-mail.sh`, `telechargements/configurer-mail-inframcie.sh`, `mcie-mail-server/install.sh`, `mcie-mail-server/systeme/*.sh`, `mcie-mail-server/bureau/mcie-bureau.sh`, `mcie-webmail/install.sh`, `iso/construire-iso.sh`, `iso/mcie/*.sh` |
| **PDF** | [`docs/pdf/`](docs/pdf/) : 4 manuels, guides 0 à 10, annexe Synology, guide complet |
| **HTML** | [`docs/html/`](docs/html/) — commencez par [index.html](docs/html/index.html) |
| **Markdown** | [`docs/`](docs/) (versions lisibles directement sur GitHub) |
| **Intégrité** | `telechargements/SHA256SUMS` — vérifier : `cd telechargements && sha256sum -c SHA256SUMS` |
