# MCIE Mail 2.5.1 pour Debian 13 — correctif

**MCIE Mail Server 2.5.1 · MCIE Webmail 1.0.1 · kit ISO révision 13** — github.com/mcie-project/mcie-mail

## Correctif
- **« error 5 » dans l'assistant de démarrage** : le paquet d'un service manquant (rspamd, redis, clamav, fail2ban) est installé automatiquement, le redémarrage est retenté, l'extrait du journal est affiché ; les erreurs disque (errno 5, carte SD) sont expliquées avec la marche à suivre.
- **Menus en langue régionale** (ex. Alimentation) : `sudo mcie-langue` remet tout le bureau en français (automatique à l'installation et dans `mcie-reparer`).

## Nouveautés
- **Mise à jour depuis GitHub** : `sudo mcie-mise-a-jour` ou **Aide › Mise à jour (GitHub)** dans le portail (SHA-256, sauvegarde, journal).
- **Guide d'installation et de mise à jour** (annexe C) en PDF, HTML, TXT.
- Historique des problèmes et correctifs : `CORRECTIFS.md`.

## Fichiers à joindre à la release
- `mcie-mail-server-2.5.1-debian13.zip`, `mcie-webmail-1.0.1-debian13.zip`, `SHA256SUMS` (obligatoires pour `mcie-mise-a-jour`)
- `mcie-mail-2.5.1-debian13-applications-server-et-webmail.zip`, `mcie-mail-iso-kit-2.5.1-debian13.zip`, `fabriquer-iso-sur-mail.sh`
- `mcie-mail-2.5.1-debian13-guide-installation-mise-a-jour.zip`, `mcie-mail-2.5.1-debian13-documentation-pdf-html.zip`
- plus tard : `mcie-mail-2.5.1-debian-13-amd64-netinst.iso`

## Mettre à jour un serveur 2.5.0
Les serveurs 2.5.0 n'ont pas encore `mcie-mise-a-jour` : décompressez `mcie-mail-2.5.1-debian13-applications-server-et-webmail.zip` puis `sudo sh install.sh` dans `mcie-mail-server-2.5.1`, puis dans `mcie-webmail-1.0.1`. Ensuite, les mises à jour suivantes se font avec `sudo mcie-mise-a-jour`.

Active Directory : pas encore testé (liaison testée avec le LDAP Server Synology). Version Rocky Linux prévue prochainement.
