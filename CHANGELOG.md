# Journal des modifications

> Historique des **problèmes rencontrés et de leurs correctifs**, pour suivre l'évolution du projet : [CORRECTIFS.md](CORRECTIFS.md).

## 2.5.2 — 16 décembre 2026 (MCIE Webmail 1.0.2 ; kit ISO révision 14)

### Changement
- **MCIE Webmail utilise le même certificat TLS que la messagerie** (Postfix / Dovecot) : Let's Encrypt de `mail.inframcie.fr` ou vos propres fichiers, choisi automatiquement à partir de la configuration de MCIE Mail Server (réglage `"certificat": "mcie"`, par défaut ; `"fichiers"` pour garder `cert` / `cle`). Le renouvellement Let's Encrypt redémarre aussi le webmail.
- Nouvelle commande **`mcie-certificat-webmail`** : applique ce certificat au webmail (vérifie que la clé correspond, sauvegarde la configuration, met à jour le hook de renouvellement, contrôle le certificat réellement servi) ; `--etat` compare les certificats servis (SMTP, IMAPS, webmail, portail) ; `--portail-aussi` l'installe aussi sur le portail d'administration.

### Dépôt GitHub
- Scripts de **publication** dans `publier/`, **Git seulement** : `publier-github.sh` (Linux, macOS, Git Bash) et `publier-github.bat` (Windows, double-clic, lance le script avec le Git Bash de Git pour Windows) : clonage léger, remplacement des fichiers dans un nouveau commit (historique conservé), étiquette `vX.Y.Z`, envoi ; lien direct vers la création de la Release. La première version (PowerShell + GitHub CLI) ne fonctionnait pas chez l'utilisateur : remplacée.
- `SHA256SUMS` n'est plus ignoré par `.gitignore` (nécessaire à `mcie-mise-a-jour --branche main`).

## 2.5.1 — 15 décembre 2026 (correctif ; MCIE Webmail 1.0.1 ; kit ISO révision 13)

### Problème corrigé
- **« error 5 » dans l'assistant de démarrage** (signalé sur machine physique) : le code 5 venait de `systemctl` quand un service à redémarrer n'existait pas (paquet rspamd, redis, clamav ou fail2ban absent), ou d'une erreur d'entrée/sortie du disque (errno 5, carte SD).
  - Le paquet d'un service manquant est maintenant **installé automatiquement**, puis le redémarrage est retenté une seconde fois.
  - En cas d'échec, l'assistant affiche **l'extrait du journal du service** et la marche à suivre.
  - Les erreurs système connues (errno 5, 13, 28, 30) sont **expliquées en français** dans le portail au lieu d'un message brut.

- **Menus du bureau dans une langue régionale** (ex. Paramètres › Alimentation) : nouvelle commande **`mcie-langue`** qui remet tout en français (`fr_FR.UTF-8`, `LANGUAGE=fr_FR:fr`, session LightDM / AccountsService, `~/.dmrc`, paquets `task-french`, plus de choix de langue sur l'écran de connexion) ; lancée automatiquement par `install.sh`, l'ISO et `mcie-reparer` ; entrée **Applications › MCIE Mail › Remettre le bureau en français**.

### Nouveautés
- **Mise à jour depuis GitHub** (profil `mcie-project`) : commande `mcie-mise-a-jour` (`--verifier`, `--oui`, `--depuis DOSSIER`, `--branche main`, `--sans-webmail`), page **Aide › Mise à jour (GitHub)** dans le portail, entrée **Applications › MCIE Mail › Mise à jour MCIE Mail** ; contrôle SHA-256, sauvegarde automatique dans `/var/backups/mcie/`, journal `/var/log/mcie-mise-a-jour.log`.
- **Annexe C — Guide d'installation et de mise à jour** (PDF, HTML, TXT), intégrée au portail, au webmail, à l'ISO et au dépôt.
- MCIE Webmail **1.0.1** : version alignée, guides de mise à jour.
- Kit ISO **révision 13** : embarque MCIE Mail Server 2.5.1 et MCIE Webmail 1.0.1 ; `fabriquer-iso-sur-mail.sh` refuse les kits plus anciens.


## 2.5.0 — décembre 2026 (kit ISO révision 12)

- Webmail : bouton **Première connexion**, explication du **compte unique** du site (connexion, première connexion, mot de passe oublié, choix du mot de passe, Aide) ; page **Aide et guides** (`/aide`, guides HTML et PDF intégrés).
- Nom du projet : **MCIE Mail pour Debian 13** ; zips renommés avec `-debian13` ; **version Rocky Linux annoncée** (prochainement).
- Nouveau zip `mcie-mail-2.5.0-debian13-applications-server-et-webmail.zip` : MCIE Mail Server et MCIE Webmail ensemble.
- **Routeur physique** : commande `mcie-routeur` (redirections et configurations Cisco IOS, MikroTik, nftables, pfSense / OPNsense, box, réservation DHCP) et **annexe B** ; entrée de menu « Configuration du routeur MCIE Mail ».
- Guides : menu des chapitres à gauche (HTML, aussi sur petit écran) et signets affichés à l'ouverture des PDF ; versions **TXT**.
- **Rapport de projet** détaillé (PDF, HTML, Markdown), intégré aux guides, au portail et au dépôt.
- Dépôt : **PROJET.md**, explication complète du projet pour les administrateurs Linux.
- Libellés « Boîtes liées (Synology / AD) » harmonisés partout.
- **Active Directory : pas encore testé** sur un vrai contrôleur de domaine — liaison testée uniquement avec le LDAP Server Synology ; tests AD prévus dans une prochaine version.

### MCIE Mail Server
- **Boîtes liées à l'annuaire** : LDAP Synology (`mail2`, `mcieMailEtat`, schéma MCIE) et **Active Directory** (`msDS-cloudExtensionAttribute1/2`, sans extension de schéma) ; `mail` reste l'adresse d'inscription.
- Cases à cocher, « Tout cocher », **actions groupées** (créer et lier, lien de première connexion, suspendre, réactiver, délier) ; `mc-email-admin --lier-tous --domaine D --inviter`.
- **Paquet schéma Synology** (script NAS version 3) : fonctionne sans `ldapadd`, teste la configuration, attend le redémarrage (90 s), remet la configuration d'origine en cas d'échec avec la cause exacte.
- API interne pour le webmail (127.0.0.1:10998, clé partagée).
- Page **Aide › Documentation et guides**.
- `mcie-configurer-domaine` : domaine, Let's Encrypt, webmail et zone DNS en une commande.
- Nouvelles commandes système : `mcie-reparer`, `mcie-rapport`, `mcie-energie`, `mcie-stockage`, `mcie-ssh`, `mcie-bureau`.

### MCIE Webmail 1.0.0
- Connexion par identifiant, adresse d'inscription ou adresse de la boîte.
- **Première connexion** et **Mot de passe oublié** (lien par e-mail à l'adresse d'inscription), politique de mot de passe (12 caractères minimum), indicateur de robustesse.
- Changement de mot de passe dans les Réglages ; rappel de la dernière connexion.

### ISO MCIE Mail
- Bureau Xfce : menu **Applications › MCIE Mail**, raccourcis (MCIE Mail Server Administration, MCIE Webmail, Diagnostic, Réparer, Rapport), **fond d'écran posé sur chaque écran** (corrige l'absence de fond sur machine physique), écran de connexion.
- **SSH** actif avec root autorisé, comptes utilisateurs dans sudo.
- **Jamais de veille** ni de veille prolongée, **capot fermé ignoré**, écran jamais éteint.
- **Carte SD / eMMC** : `mcie-stockage` (noatime, journal limité, zram, fstrim).
- E-mail Let's Encrypt facultatif pendant l'installation ; `reponses.cfg` prérempli pour inframcie.fr.

### Documentation
- Guides 0 à 10, 4 manuels, guide complet et **annexe Synology en ligne de commande** (SSH, dossiers du NAS) en PDF, HTML et Markdown.
