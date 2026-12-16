# MCIE Mail 2.5.2 pour Debian 13

**Serveur de messagerie complet pour Debian 13 « trixie », avec portail d'administration web, webmail, liaison aux annuaires LDAP Synology (testé) et Active Directory (pas encore testé), et ISO d'installation prête à l'emploi.**
Projet communautaire pour les administrateurs systèmes et réseaux — Serge Martins · Martins & Cie · [inframcie.fr](https://inframcie.fr)

> **MCIE Mail pour Debian 13** « trixie ». Une **version pour Rocky Linux** est prévue prochainement (mêmes applications, adaptées à `dnf`, SELinux et `firewalld`).

**Dépôt** : [https://github.com/mcie-project/mcie-mail](https://github.com/mcie-project/mcie-mail) · **ISO** : [Releases](https://github.com/mcie-project/mcie-mail/releases) · **Problèmes** : [Issues](https://github.com/mcie-project/mcie-mail/issues) · compte GitHub [mcie-project](https://github.com/mcie-project)

![Menu de démarrage de l'ISO MCIE Mail](docs/images/terminal/i05-menu-uefi.png)

## Sommaire

1. [Les sous-projets](#1-les-sous-projets)
2. [Fonctions](#2-fonctions)
3. [Démarrage rapide](#3-démarrage-rapide)
4. [Créer l'ISO](#4-créer-liso)
5. [Annuaires : LDAP Synology et Active Directory](#5-annuaires--ldap-synology-et-active-directory)
6. [Bureau graphique, SSH, énergie, réparation](#6-bureau-graphique-ssh-énergie-réparation)
7. [Documentation (PDF, HTML, Markdown)](#7-documentation-pdf-html-markdown)
8. [Téléchargements](#8-téléchargements)
9. [Arborescence du dépôt](#9-arborescence-du-dépôt)
10. [Ports et sécurité](#10-ports-et-sécurité)
11. [Commandes](#11-commandes)
12. [Contribuer, licence](#12-contribuer-licence)

## Le but du projet

> **Nouveau en 2.5.2** : MCIE Webmail utilise **le même certificat TLS que la messagerie** (Let's Encrypt de `mail.inframcie.fr`) — automatique, ou `sudo mcie-certificat-webmail` ; scripts de **publication sur GitHub** pour Windows et Linux (`publier/`).
>
> **En 2.5.1** : correctif du message « error 5 » de l'assistant de démarrage, menus en langue régionale corrigés (`mcie-langue`), **mise à jour depuis GitHub** (`sudo mcie-mise-a-jour` ou **Aide › Mise à jour** dans le portail), [guide d'installation et de mise à jour](docs/pdf/mcie-mail-annexe-installation-mise-a-jour.pdf). Historique des problèmes et correctifs : [CORRECTIFS.md](CORRECTIFS.md).

> Explication complète du projet pour les administrateurs Linux : **[PROJET.md](PROJET.md)** · rapport de projet détaillé : [PDF](docs/pdf/mcie-mail-rapport-projet.pdf) / [HTML](docs/html/mcie-mail-rapport-projet.html) (architecture, trajet d'un message, fichiers modifiés, annuaires, sécurité, ISO, exploitation, dépannage).

Monter, sur **Debian 13**, un **serveur de messagerie professionnel complet**, auto-hébergé, sans être expert de Postfix ou Dovecot : une ISO Debian 13 s'installe sur un PC, un mini-PC, un portable ou une machine virtuelle ; un **portail web** pilote tout (domaines, comptes, DNS, sécurité, certificats, sauvegardes) ; un **webmail** sert les utilisateurs ; les comptes viennent de l'**annuaire existant** de l'entreprise ou de l'école (LDAP Synology ou Active Directory), avec activation et réinitialisation de mot de passe en libre-service. Le projet sert aussi de **support pédagogique** (BTS SIO / SISR, administration systèmes et réseaux) : chaque étape est documentée, du câblage de la box à la délivrabilité.

## 1. Les sous-projets

| Sous-projet | Rôle | Dossier | Adresse |
|---|---|---|---|
| **MCIE Mail Server** 2.5.2 | serveur de messagerie (Postfix, Dovecot, Rspamd, ClamAV, fail2ban, nftables, DKIM, Let's Encrypt) et son **portail d'administration** web (`mc-email-admin`) | [`mcie-mail-server/`](mcie-mail-server/) | `https://IP:10999` |
| **MCIE Webmail** 1.0.2 | **messagerie web** des utilisateurs : courrier, calendrier, contacts, tâches, règles, absence, **première connexion**, **mot de passe oublié** | [`mcie-webmail/`](mcie-webmail/) | `https://IP:10445` |
| **ISO MCIE Mail** (kit révision 14) | Debian 13 net install + les deux applications ; choix **serveur** ou **bureau graphique Xfce** ; SSH root ; jamais de veille | [`iso/`](iso/) | `mcie-mail-2.5.2-debian-13-amd64-netinst.iso` |
| **Schéma Synology** | attributs `mail2` / `mcieMailEtat` pour le paquet LDAP Server du Synology (script NAS) | `mcie-mail-server/mcemail/liaison.py`, [`telechargements/`](telechargements/) | — |
| **Documentation** | 4 manuels, 11 guides, 1 annexe, un guide complet : PDF, HTML, Markdown | [`docs/`](docs/) | portail › Aide › Documentation |

Composants Debian : Postfix, Dovecot (IMAP, LMTP, Sieve), Rspamd + Redis, ClamAV (option), OpenDKIM via Rspamd, Certbot, fail2ban, nftables, OpenLDAP client (`ldap-utils`). Les applications sont en **Python 3 sans dépendance externe**.

## 2. Fonctions

- **Portail d'administration** : domaines, comptes, alias, quotas, DKIM / SPF / DMARC / MTA-STS, Let's Encrypt, antispam / antivirus, listes blanches et noires, fail2ban, pare-feu, file d'attente, journaux, tests, sauvegardes / restauration, comptes administrateurs avec **2FA**, journal d'audit, **diagnostic et réparation** de bout en bout, **Aide › Documentation**.
- **Annuaires** : comptes locaux, **LDAP** (Synology, OpenLDAP) ou **Active Directory** ; **boîtes liées** (mail = adresse d'inscription, « mail 2 » = boîte créée par MCIE), cases à cocher et actions groupées (120 comptes d'un coup), ligne de commande `--lier-tous`.
- **Webmail** : **compte unique** — chaque utilisateur se connecte avec son compte habituel, le même pour l'ensemble du site (par ex. inframcie.fr), expliqué sur la page de connexion ; bouton **Première connexion** ; connexion par identifiant, adresse d'inscription ou adresse de la boîte ; **Première connexion** et **Mot de passe oublié** (lien à usage unique envoyé à l'adresse d'inscription, mot de passe de 12 caractères minimum) ; changement de mot de passe ; rappel de la dernière connexion ; page **Aide et guides** (guides HTML et PDF intégrés, accessible aussi depuis la page de connexion).
- **ISO** : menu de démarrage MCIE (BIOS et UEFI), installation sans question technique, premier démarrage automatique (applications, domaine, Let's Encrypt facultatif, SSH, énergie, bureau).
- **Bureau Xfce** : menu **Applications › MCIE Mail**, raccourcis **MCIE Mail Server Administration**, **MCIE Webmail**, **Diagnostic**, **Réparer MCIE Mail**, **Rapport MCIE Mail**, fond d'écran MCIE Mail sur chaque écran.
- **Exploitation** : `mcie-reparer` (réparation générale), `mcie-rapport` (rapport complet sans mot de passe), `mcie-energie` (jamais de veille, capot ignoré, écran allumé), `mcie-ssh` (SSH, root compris).

**Matériel** : PC, mini-PC, portable ou machine virtuelle x86-64 ; minimum 2 cœurs, 4 Go de RAM (6 Go et plus recommandés), 25 Go de stockage. Fonctionne sur **carte SD / eMMC** (réglages automatiques `mcie-stockage`) ; un portable peut rester **capot fermé** (`mcie-energie`).

## 3. Démarrage rapide

**Avec l'ISO** (recommandé) :

1. Démarrez sur l'ISO, choisissez **serveur** ou **bureau graphique**, répondez aux questions MCIE (domaine `inframcie.fr`, serveur `mail.inframcie.fr`, e-mail Let's Encrypt facultatif).
2. Au premier démarrage tout s'installe seul (journal : `sudo tail -f /var/log/mcie-installation.log`).
3. Portail : `https://IP:10999`, compte **`admin` / `admin`**, nouveau mot de passe exigé à la première connexion.
4. Domaine et certificat en une commande : `sudo mcie-configurer-domaine --email-le vous@gmail.com`.
5. Utilisateurs : `https://mail.inframcie.fr:10445`.

**Sur un Debian 13 existant** :

```bash
unzip mcie-mail-server-2.5.2-debian13.zip && cd mcie-mail-server-2.5.2 && sudo sh install.sh     # serveur + portail
unzip mcie-webmail-1.0.2-debian13.zip && cd mcie-webmail-1.0.2 && sudo sh install.sh              # webmail
sudo mcie-configurer-domaine --domaine inframcie.fr --email-le vous@gmail.com           # domaine + Let's Encrypt
```

## 4. Créer l'ISO

Sur une machine Debian / Ubuntu / WSL (méthode complète : [Manuel 4 — Créer l'ISO](docs/pdf/mcie-mail-manuel-4-creation-iso.pdf) · [HTML](docs/html/mcie-mail-manuel-4-creation-iso.html)) :

```bash
sudo apt-get install xorriso cpio gzip wget
wget https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/debian-13.X.0-amd64-netinst.iso   # dernière 13.x
sh iso/construire-iso.sh debian-13.X.0-amd64-netinst.iso
# → mcie-mail-2.5.2-debian-13-amd64-netinst.iso + .sha256 (démarrage BIOS et UEFI)
```

- **Sans cloner le dépôt** : `sh telechargements/fabriquer-iso-sur-mail.sh` (le kit est inclus dans le script).
- **GitHub Actions** : *Actions › ISO › Run workflow*, ou une étiquette `v*` : l'ISO est jointe à la **Release**.
- **Où mettre l'ISO** : une ISO dépasse la limite de 100 Mo par fichier de GitHub : publiez-la dans les **Releases** ([https://github.com/mcie-project/mcie-mail/releases](https://github.com/mcie-project/mcie-mail/releases), voir [`iso/ISO-RELEASES.md`](iso/ISO-RELEASES.md)), pas dans le dépôt.

## 5. Annuaires : LDAP Synology et Active Directory

> **État des tests — Active Directory** : la prise en charge d'Active Directory est fournie mais **n'a pas encore été testée sur un vrai contrôleur de domaine**. Pour le moment, la liaison des boîtes **n'a été testée qu'avec le LDAP Server du Synology** (OpenLDAP). Les tests Active Directory sont prévus pour une **prochaine version**, avec les mises à jour éventuelles qu'ils rendront nécessaires. Signalez tout résultat dans les [Issues](https://github.com/mcie-project/mcie-mail/issues).

Page **Messagerie › Boîtes liées (Synology / AD)** du portail :

| Rôle | LDAP Synology | Active Directory |
|---|---|---|
| Adresse d'inscription (« mail 1 ») | `mail` | `mail` |
| Boîte créée par MCIE (« mail 2 ») | `mail2` (schéma MCIE) | `msDS-cloudExtensionAttribute1` (attribut standard, aucune extension de schéma) |
| État (attente, actif, suspendu) | `mcieMailEtat` | `msDS-cloudExtensionAttribute2` |
| Connexion | `uid`, `mail`, `mail2` | `sAMAccountName`, `userPrincipalName`, `mail`, boîte |
| Mot de passe | Password Modify (RFC 3062) | `unicodePwd` (ldaps:// ou StartTLS) |

- **Schéma Synology** : bouton « Créer les attributs », ou paquet schéma à lancer sur le NAS en SSH (pas par le Centre de paquets) : [Annexe — schéma Synology en ligne de commande](docs/pdf/mcie-mail-annexe-schema-synology.pdf).
- **Tous les comptes d'un coup** : « Tout cocher » puis « Créer la boîte et la lier », ou `sudo mc-email-admin --lier-tous --domaine inframcie.fr --inviter`.
- **Sécurité des liens** (première connexion, mot de passe oublié) : jeton 256 bits stocké haché, usage unique, 30 min / 24 h / 3 jours, envoyé seulement à l'adresse d'inscription, réponses identiques (pas d'énumération), limites par compte et par IP, e-mail de confirmation, sessions fermées. Détails : guide 6, § 2.2 bis.

## 6. Bureau graphique, SSH, énergie, réparation

| Commande | Rôle |
|---|---|
| `sudo mcie-bureau` | menu Applications › MCIE Mail, raccourcis, fond d'écran (`--retirer`) |
| `sudo mcie-ssh` | SSH actif, root autorisé, comptes dans sudo (`--root off`, `--etat`) — réseau local seulement |
| `sudo mcie-energie` | jamais de veille ni de veille prolongée, capot fermé ignoré, écran jamais éteint (`--etat`, `--retirer`) |
| `sudo mcie-reparer` | réparation générale : paquets, disque, messagerie, services, portail, webmail, certificat, réseau, SSH, énergie, bureau, puis rapport |
| `sudo mcie-rapport` | rapport complet de la machine (sans mot de passe), copié sur le bureau |
| `sudo mcie-stockage` | carte SD / eMMC ménagée : noatime, journal limité, zram, fstrim (`--etat`, `--retirer`) |

## 7. Documentation (PDF, HTML, Markdown)

| Document | Pour | PDF | HTML |
|---|---|---|---|
| **Manuel 1 — Installer et configurer l'ISO** | tous | [PDF](docs/pdf/mcie-mail-manuel-1-installation-iso.pdf) | [HTML](docs/html/mcie-mail-manuel-1-installation-iso.html) |
| **Manuel 2 — MCIE Mail Server** | administrateur | [PDF](docs/pdf/mcie-mail-manuel-2-mcie-mail-server.pdf) | [HTML](docs/html/mcie-mail-manuel-2-mcie-mail-server.html) |
| **Manuel 3 — MCIE Webmail** | utilisateurs, administrateur | [PDF](docs/pdf/mcie-mail-manuel-3-mcie-webmail.pdf) | [HTML](docs/html/mcie-mail-manuel-3-mcie-webmail.html) |
| **Manuel 4 — Créer l'ISO** | mainteneur | [PDF](docs/pdf/mcie-mail-manuel-4-creation-iso.pdf) | [HTML](docs/html/mcie-mail-manuel-4-creation-iso.html) |
| **Rapport de projet — MCIE Mail pour Debian 13** (contexte, objectifs, architecture, choix, sécurité, tests, difficultés, livrables, perspectives) | décideurs, formateurs, communauté | [PDF](docs/pdf/mcie-mail-rapport-projet.pdf) | [HTML](docs/html/mcie-mail-rapport-projet.html) |
| **Annexe C — Guide d'installation et de mise à jour** (ISO, zips, machine physique, VMware, mise à jour GitHub, correctif « error 5 ») | tous | [PDF](docs/pdf/mcie-mail-annexe-installation-mise-a-jour.pdf) | [HTML](docs/html/mcie-mail-annexe-installation-mise-a-jour.html) |
| **Annexe B — Configuration du routeur physique** (box, Cisco IOS, MikroTik, nftables, pfSense / OPNsense, double NAT, split DNS) | administrateur réseau | [PDF](docs/pdf/mcie-mail-annexe-routeur-physique.pdf) | [HTML](docs/html/mcie-mail-annexe-routeur-physique.html) |
| **Annexe — Schéma Synology en ligne de commande** (SSH, dossiers du NAS) | administrateur | [PDF](docs/pdf/mcie-mail-annexe-schema-synology.pdf) | [HTML](docs/html/mcie-mail-annexe-schema-synology.html) |
| **Guide complet** (guides 0 à 10) | — | [PDF](docs/pdf/mcie-mail-guide-complet.pdf) | [HTML](docs/html/mcie-mail-guide-complet.html) |

Guides séparés (Markdown, PDF et HTML dans `docs/`) : [0 De A à Z](docs/mcie-mail-00-de-a-a-z.md) · [1 Installation](docs/mcie-mail-01-installation.md) · [2 Configuration de base](docs/mcie-mail-02-configuration-base.md) · [3 Interface](docs/mcie-mail-03-interface.md) · [4 Réseau](docs/mcie-mail-04-reseau.md) · [5 DNS](docs/mcie-mail-05-dns.md) · [6 Exploitation, annuaires, boîtes liées](docs/mcie-mail-06-exploitation.md) · [7 Construction de l'ISO](docs/mcie-mail-07-construction-iso.md) · [8 Points critiques](docs/mcie-mail-08-points-critiques.md) · [9 Mise en service, réparation](docs/mcie-mail-09-mise-en-service.md) · [10 Webmail](docs/mcie-mail-10-webmail.md) · [Annexe Synology](docs/mcie-mail-annexe-schema-synology.md) · [Annexe routeur physique](docs/mcie-mail-annexe-routeur-physique.md) · [Rapport de projet](docs/mcie-mail-rapport-projet.md)

Toute la documentation en un fichier : [`telechargements/mcie-mail-2.5.2-debian13-documentation-pdf-html.zip`](telechargements/).
Régénérer : `pip install markdown weasyprint pypdf pillow` puis `python3 docs/outils/construire.py mcie-mail-server && python3 docs/outils/annexe.py mcie-mail-server`.

## 8. Téléchargements

Dossier [`telechargements/`](telechargements/) : zips prêts à installer.

| Fichier | Contenu |
|---|---|
| `mcie-mail-2.5.2-debian13-applications-server-et-webmail.zip` | **les deux applications ensemble** : MCIE Mail Server 2.5.2 + MCIE Webmail 1.0.2 (dossiers prêts à installer) |
| `mcie-mail-server-2.5.2-debian13.zip` | MCIE Mail Server (avec guides, bureau, commandes système) |
| `mcie-webmail-1.0.2-debian13.zip` | MCIE Webmail |
| `mcie-mail-iso-kit-2.5.2-debian13.zip` | kit de création de l'ISO (révision 14) |
| `fabriquer-iso-sur-mail.sh` | script autonome de création de l'ISO (kit inclus) |
| `configurer-mail-inframcie.sh` | domaine + Let's Encrypt + webmail en une commande (`mcie-configurer-domaine`) |
| `mcie-schema-synology.zip` | schéma mail2 pour le Synology (script NAS, version 3) |
| `mcie-mail-2.5.2-debian13-documentation-pdf-html.zip` | toute la documentation PDF et HTML |
| `SHA256SUMS` | empreintes de tous les fichiers |

## 9. Arborescence du dépôt

```text
mcie-mail/
├── README.md · PROJET.md · CHANGELOG.md · CORRECTIFS.md · CONTRIBUTING.md
├── mcie-mail-server/      mcemail/ (Python 3), install.sh, bureau/ (menu, icônes, fonds), systeme/ (énergie, SSH, réparer, rapport),
│                          guides/, configurer-mail-inframcie.sh, service systemd
├── mcie-webmail/          mciewebmail/ (Python 3), install.sh, service systemd, docs/
├── iso/                   construire-iso.sh, preseed.cfg, reponses.cfg.exemple, mcie/ (questions, premier démarrage, bureau, thème),
│                          ISO-RELEASES.md
├── docs/                  guides .md, html/, pdf/, images/, outils/ (génération : construire.py, annexe.py, theme_iso.py…)
├── telechargements/       zips, scripts .sh, documentation complète, SHA256SUMS
└── .github/workflows/     iso.yml (construction automatique de l'ISO)
```

## 10. Ports et sécurité

| Port | Service | Ouvert sur Internet |
|---|---|---|
| 25 → 10025 | SMTP (réception) | oui |
| 80 → 10080, 443 → 10443 | Let's Encrypt, autoconfiguration, MTA-STS | oui |
| 10465, 10587 | SMTP authentifié (envoi) | si utilisateurs nomades |
| 10993 | IMAPS | si utilisateurs nomades |
| **10445** | **MCIE Webmail** | si webmail depuis l'extérieur |
| 4190 | ManageSieve | non nécessaire |
| **10999** | **portail d'administration** | **jamais** |
| 22 | SSH (root autorisé) | **jamais** : réseau local ou VPN |
| 10998 | API interne webmail ↔ serveur | **127.0.0.1 seulement** |

## 11. Commandes

```text
mc-email-admin --reparer | --diagnostic | --status | --apply | --ports | --pret | --contacts --domaine D --hostname H
mc-email-admin --lier-tous --domaine D [--inviter]           # boîtes liées Synology / AD
mcie-config            mcie-configurer-domaine    mcie-portail    mcie-bureau
mcie-ssh               mcie-energie               mcie-reparer    mcie-rapport    mcie-stockage
mcie-mise-a-jour       # mise à jour depuis GitHub (--verifier, --depuis DOSSIER)
mcie-certificat-webmail # le webmail prend le même certificat TLS que la messagerie (--etat pour comparer)
mcie-langue            # remet le bureau en français (menus en langue régionale)
mcie-routeur           # redirections et configurations Cisco / MikroTik / pfSense / box pour ce serveur
```

## 12. Contribuer, licence

Dépôt : [https://github.com/mcie-project/mcie-mail](https://github.com/mcie-project/mcie-mail) — signaler un problème : [Issues](https://github.com/mcie-project/mcie-mail/issues).

Voir [CONTRIBUTING.md](CONTRIBUTING.md) et [CHANGELOG.md](CHANGELOG.md). Signalez un problème avec le fichier de `sudo mcie-rapport` (il ne contient aucun mot de passe).

**Licence** : à choisir par l'auteur avant la publication (par exemple GPL-3.0 ou MIT) ; ajoutez alors le fichier `LICENSE` à la racine.


## Publier sur GitHub (mainteneur)

Le dossier [`publier/`](publier/) dépose une nouvelle version dans le profil **mcie-project** avec **Git seulement** (aucun autre outil) :

| Système | Commande |
|---|---|
| Windows | mettre `publier-github.bat`, `publier-github.sh` et `MCIE-Mail-2.5.2-Debian13-depot-github-final.zip` dans un même dossier, puis **double-cliquer** sur `publier-github.bat` (il utilise le Git Bash installé avec Git pour Windows) |
| Linux / macOS | `sh publier-github.sh MCIE-Mail-2.5.2-Debian13-depot-github-final.zip` |

Le dépôt doit exister (https://github.com/new : propriétaire `mcie-project`, nom `mcie-mail`, Public, **sans** README). Le script clone le dépôt, remplace les fichiers par ceux du zip dans un **nouveau commit** (historique conservé), pose l'étiquette `v2.5.2` et pousse. La connexion à GitHub s'ouvre dans le navigateur sous Windows ; sous Linux, git demande l'utilisateur et un jeton d'accès. La Release (facultative) se crée ensuite sur la page indiquée par le script ; sans Release, `mcie-mise-a-jour` prend les fichiers du dossier `telechargements/`.
