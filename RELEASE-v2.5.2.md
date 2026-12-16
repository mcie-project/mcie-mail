# MCIE Mail 2.5.2 pour Debian 13

**MCIE Mail Server 2.5.2 · MCIE Webmail 1.0.2 · kit ISO révision 14** — github.com/mcie-project/mcie-mail

## Changement
- **MCIE Webmail utilise le même certificat TLS que la messagerie** (Let's Encrypt de `mail.inframcie.fr` ou vos fichiers) ; il le suit automatiquement, y compris après chaque renouvellement.
- Nouvelle commande `sudo mcie-certificat-webmail` (`--etat` pour comparer les certificats servis, `--portail-aussi` pour le portail).
- Scripts de publication GitHub (`publier/`) pour Windows (double-clic) et Linux, avec Git seulement.

## Mettre à jour
- serveur en 2.5.1 : `sudo mcie-mise-a-jour` (ou **Aide › Mise à jour (GitHub)**), puis `sudo mcie-certificat-webmail --etat` ;
- serveur en 2.5.0 : décompressez `mcie-mail-2.5.2-debian13-applications-server-et-webmail.zip`, `sudo sh install.sh` dans `mcie-mail-server-2.5.2` puis dans `mcie-webmail-1.0.2` ;
- correctif seul, sans tout mettre à jour : `sudo sh mcie-certificat-webmail.sh` (fonctionne avec la 2.5.1).

Contient aussi les correctifs de la 2.5.1 (« error 5 », menus en français, mise à jour depuis GitHub). Active Directory : pas encore testé. Version Rocky Linux prévue prochainement.
