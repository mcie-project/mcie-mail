# Problèmes rencontrés et correctifs — évolution du projet MCIE Mail pour Debian 13

> Ce document retrace, dans l'ordre, les problèmes réellement rencontrés pendant le développement et les essais (machine virtuelle, machine physique, NAS Synology), leur cause et la correction apportée. Il complète le [CHANGELOG](CHANGELOG.md) et le [rapport de projet](docs/pdf/mcie-mail-rapport-projet.pdf). Signaler un nouveau problème : [Issues](https://github.com/mcie-project/mcie-mail/issues) avec le fichier produit par `sudo mcie-rapport`.

| # | Version | Problème constaté | Cause | Correctif |
|---|---|---|---|---|
| 1 | kit rév. 8 | Après installation par l'ISO, portail et webmail absents (« Mot de passe admin absent », `Unit mcie-webmail.service could not be found`) | le premier démarrage s'arrêtait sans mot de passe administrateur | kit **rév. 9** : mot de passe par défaut, installation complète au premier démarrage |
| 2 | 2.5.0 rév. 11 | Aucune trace de MCIE Mail Server ni de MCIE Webmail dans le menu Applications | pas d'entrées XDG installées | `mcie-bureau` : sous-menu **Applications › MCIE Mail**, raccourcis bureau, icônes |
| 3 | 2.5.0 | Le Synology refuse `mcie-schema-synology.zip` (« fichier corrompu ou non valide ») | un zip n'est pas un paquet DSM `.spk` | installation du schéma par **SSH** ou **Planificateur de tâches** ; annexe A en ligne de commande |
| 4 | 2.5.0 | `ldapadd: command not found` (ligne 21) sur le NAS | DSM ne fournit pas les outils clients LDAP | script NAS **v2** : ajout **hors ligne** avec `slapadd -n0` |
| 5 | 2.5.0 | « ERREUR : slapd ne démarre pas : remise de la configuration d'origine » | redémarrage lent du LDAP Server, configuration non vérifiée | script NAS **v3** : `slaptest`, attente jusqu'à 90 s, diagnostic précis, restauration |
| 6 | 2.5.0 | Demande de paquet Synology pour héberger MCIE Mail | DS216 : 2 Go de RAM, Virtual Machine Manager non pris en charge | serveur sur une machine séparée, le NAS reste l'annuaire |
| 7 | 2.5.0 | Pas de fond d'écran sur la machine physique | les propriétés Xfce n'existaient que pour l'écran virtuel | fond posé sur **chaque écran détecté** (`xrandr`) et chaque espace de travail, aussi sur l'écran de connexion |
| 8 | 2.5.0 | Le portable se met en veille, capot fermé ou écran éteint | réglages par défaut de logind, Xfce et DPMS | `mcie-energie` : veilles masquées, `HandleLidSwitch=ignore`, écran toujours allumé |
| 9 | 2.5.0 | Besoin d'un accès SSH complet (root) | SSH root refusé par défaut | `mcie-ssh` : root autorisé, `MaxAuthTries 3`, fail2ban ; à n'utiliser qu'en local ou par VPN |
| 10 | 2.5.0 | Usure de la carte SD de 128 Go | écritures fréquentes (journal, atime, swap) | `mcie-stockage` : `noatime`, zram, journald 200 Mo, `fstrim` |
| 11 | 2.5.0 | Liaison de nombreux comptes (ex. 120) trop longue à la main | une boîte à la fois | cases à cocher, « Tout cocher », actions groupées, `--lier-tous` |
| 12 | 2.5.0 | Utilisateurs ne sachant pas quel compte utiliser au webmail | compte unique du site non expliqué | encart « Un seul compte pour tout le site » et bouton **Première connexion** |
| 13 | 2.5.0 | Redirections de ports du routeur difficiles à établir | ports internes MCIE différents des ports standard | `mcie-routeur` et annexe B (Cisco IOS, MikroTik, nftables, pfSense, box) |
| 14 | **2.5.0 → 2.5.1** | **« error 5 » dans l'assistant de démarrage** (machine physique) | code 5 de `systemctl` (service introuvable, paquet absent) ou erreur d'entrée/sortie du disque (errno 5) | **2.5.1** : installation automatique du paquet manquant, second essai, extrait du journal, messages expliqués pour errno 5 / 13 / 28 / 30 |
| 15 | **2.5.1** | Mettre à jour un serveur demandait de tout réinstaller | pas de mécanisme de mise à jour | `mcie-mise-a-jour` et **Aide › Mise à jour (GitHub)** : téléchargement depuis github.com/mcie-project, SHA-256, sauvegarde, journal |
| 16 | **2.5.1** | Certains menus du bureau (ex. **Alimentation**) affichés en texte incompréhensible, dans une langue régionale | langue de session différente du français (variable `LANGUAGE`, choix de langue de l'écran de connexion, AccountsService) ou traductions françaises absentes | `mcie-langue` : français forcé à tous les niveaux, `task-french`, choix de langue retiré de l'écran de connexion ; automatique à l'installation et dans `mcie-reparer` |
| 17 | **2.5.2** | Le webmail présentait un autre certificat que la messagerie (alerte du navigateur) | le webmail utilisait le certificat du portail (`/etc/mc-email-admin/web.crt`), pas celui de Postfix / Dovecot | le webmail suit le certificat de la messagerie (Let's Encrypt ou fichiers) ; `mcie-certificat-webmail` ; renouvellement : webmail redémarré |
| 18 | **2.5.2** | `SHA256SUMS` absent du dépôt GitHub | ligne `SHA256SUMS*` dans `.gitignore` | ligne retirée |
| 19 | **2.5.2** | Les premiers scripts de dépôt GitHub ne fonctionnaient pas sous Windows | script PowerShell (erreurs de Git traitées comme fatales) et dépendance à GitHub CLI | nouveaux scripts **Git seulement** : `publier-github.bat` (Windows, via Git Bash) et `publier-github.sh` |

## Points ouverts

- **Active Directory** : non encore testé sur un vrai contrôleur de domaine (prochaine version).
- **ISO 2.5.2 (kit révision 14)** : recette prévue sur machine physique et sous VMware Workstation Pro.
- **Rocky Linux** : version prévue prochainement.
