# Kit ISO « MCIE Mail » 2.5.2 — révision 14 (Debian 13 net install + MCIE Mail Server + MCIE Webmail)

> **MCIE Mail pour Debian 13** « trixie ». Une **version pour Rocky Linux** est prévue prochainement (mêmes applications, adaptées à `dnf`, SELinux et `firewalld`).

Dépôt du projet : https://github.com/mcie-project/mcie-mail · ISO : https://github.com/mcie-project/mcie-mail/releases · Issues : https://github.com/mcie-project/mcie-mail/issues

Ce kit transforme l'ISO officielle **Debian 13 netinst amd64** en ISO d'installation de MCIE Mail Server.
Le résultat démarre en BIOS et en UEFI, et s'utilise sur clé USB ou dans une machine virtuelle.

## Fabriquer l'ISO (environ 1 minute)

Sur Debian, Ubuntu ou Windows avec WSL :

    sudo apt-get install xorriso cpio gzip wget
    wget https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/debian-13.8.0-amd64-netinst.iso
    sh construire-iso.sh debian-13.8.0-amd64-netinst.iso             # « serveur » proposé par défaut
    sh construire-iso.sh --bureau debian-13.8.0-amd64-netinst.iso    # « bureau graphique » proposé par défaut

Une seule ISO suffit : l'installateur demande le **type d'installation**, serveur en ligne de commande ou bureau
graphique Xfce (Firefox ouvert sur l'administration). `--bureau` change seulement la réponse proposée.

Le numéro de version (13.8.0) change à chaque mise à jour de Debian : prenez le fichier `*-amd64-netinst.iso` présent sur
https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/ (toute version 13.x convient).

Résultat : `mcie-mail-2.5.2-debian-13-amd64-netinst.iso` et son fichier `.sha256`.

## Contenu du kit

| Fichier | Rôle |
|---|---|
| `construire-iso.sh` | fabrique l'ISO (xorriso, démarrage BIOS + UEFI conservé) |
| `preseed.cfg` | préconfiguration semi-automatique (français, Europe/Paris, serveur sans bureau + SSH) |
| `mcie/questions.sh`, `mcie/mcie.templates` | questions MCIE posées avant le partitionnement (type serveur ou bureau, domaine, nom du serveur, mot de passe admin) |
| `mcie/bureau.sh` | type bureau : autorité locale MCIE, certificat reconnu par Firefox, ouverture automatique, raccourci sur le bureau, réseau confié à NetworkManager |
| `mcie/mcie-webmail-1.0.2/` | le webmail MCIE Webmail, installé au premier démarrage après l'application (port 10445) |
| `mcie/portail.sh` | commande `mcie-portail` : lien vers le portail d'administration, affiché à chaque ouverture de session (console et SSH) |
| `mcie/theme/` | fond « MCIE Mail Server + Debian 13 » des menus de démarrage (BIOS 640x480, UEFI 1024x768) et bandeau de l'installateur graphique |
| `mcie/late.sh` | copie l'application sur le disque à la fin de l'installation |
| `mcie/premier-demarrage.sh`, `mcie/mcie-premier-demarrage.service` | lance `install.sh` une seule fois au premier démarrage (3 essais si pas de réseau) |
| `mcie/mcie-mail-server-2.5.2/` | l'application |
| `reponses.cfg.exemple` | réponses MCIE pour une installation sans questions, préremplies pour inframcie.fr / mail.inframcie.fr, avec `EMAIL_LE` facultatif (copie en clair sur l'ISO : usage interne) |
| `guides/` | guides PDF, copiés sur l'ISO puis dans `/usr/share/doc/mcie-mail-server` |

## Ce qui est demandé pendant l'installation

Nom de la machine, domaine, mot de passe root, utilisateur, **partitionnement** (aucun disque n'est effacé sans votre accord),
puis **type d'installation** (serveur en ligne de commande ou bureau graphique Xfce), domaine de messagerie et nom complet du serveur (par exemple `inframcie.fr` et `mail.inframcie.fr`),
puis, facultatif, l'**e-mail Let's Encrypt** : s'il est donné, le premier démarrage lance `mcie-configurer-domaine`
(nom de la machine, domaine, webmail, certificat Let's Encrypt, zone DNS affichée dans le journal).
Pas de question de mot de passe : le portail s'ouvre avec **`admin` / `admin`** et oblige à changer ce mot de passe à la première connexion.

Après le premier démarrage : `https://IP-DU-SERVEUR:10999` (identifiant `admin`, mot de passe initial `admin`), adresse rappelée à l'écran de connexion et par `mcie-portail`.
À la première ouverture de session, l'assistant `sudo mcie-config` est proposé (IP fixe, DNS, nom, messagerie, annuaire, admin, webmail).
Bureau graphique Xfce : menu **Applications › MCIE Mail** (MCIE Mail Server Administration, MCIE Webmail, Diagnostic, Guides), raccourcis sur le bureau et **fond d'écran MCIE Mail** dans le style du menu de démarrage ; sur un serveur auquel on ajoute un bureau plus tard : `sudo mcie-bureau`.
Au premier démarrage : **SSH actif avec root autorisé** (`mcie-ssh`), comptes utilisateurs dans sudo ; **jamais de veille**, capot fermé ignoré, écran jamais éteint (`mcie-energie`).
Domaine et certificat plus tard, en une commande : `sudo mcie-configurer-domaine --email-le vous@exemple.fr` (mail.inframcie.fr par défaut, `--domaine` / `--hostname` pour un autre).
Webmail des utilisateurs : `https://IP-DU-SERVEUR:10445` (adresse e-mail + mot de passe de la boîte). Suivi : `sudo tail -f /var/log/mcie-installation.log`.

Utilisation de l'ISO : `guides/01-installation.pdf`. Construction, personnalisation (installation entièrement automatique avec `reponses.cfg`), tests BIOS/UEFI et publication GitHub : `guides/07-construction-iso.pdf`. Configuration du serveur en ligne de commande (IP fixe, nom, SSH) : `guides/02-configuration-base.pdf`. Interface page par page : `guides/03-interface.pdf`. Tout en un : `guides/guide-complet.pdf`. Blocages connus : `guides/08-points-critiques.pdf`.
