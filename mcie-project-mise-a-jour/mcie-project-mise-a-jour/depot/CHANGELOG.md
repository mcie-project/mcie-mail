# Journal des modifications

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
## 2026-12-15 — outils 1.0.0
- `outils/mcie-certificat-unique.sh` : un seul certificat pour Postfix, Dovecot, le portail MCIE Mail Server (10999) et MCIE Webmail (10445), recopié automatiquement à chaque renouvellement Let's Encrypt.
- Contrôle de délivrabilité : A, MX, PTR, HELO, SPF, DKIM (Rspamd), DMARC, avec les enregistrements DNS à créer.
- Envoi des e-mails du site WordPress et du NAS Synology par le serveur MCIE Mail (signés DKIM).
