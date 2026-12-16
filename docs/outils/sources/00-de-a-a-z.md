---
titre: De A à Z
sous_titre: Du PC vide au premier e-mail envoyé — le parcours complet en 10 étapes, avec renvoi vers le guide détaillé de chaque étape
numero: 0
couverture: 30-iso-bureau.svg
---

# De A à Z : le parcours complet

> **MCIE Mail pour Debian 13** « trixie ». Une **version pour Rocky Linux** est prévue prochainement (mêmes applications, adaptées à `dnf`, SELinux et `firewalld`).

Cette partie résume **tout le parcours**, dans l'ordre, sur une seule vue. Chaque étape renvoie au guide qui la détaille. Si une étape bloque, le **guide 8 (points critiques)** donne la solution des problèmes déjà rencontrés.

![Le parcours complet](images/31-parcours-a-z.svg)

## Les dépôts GitHub du projet

Compte GitHub du projet : **[mcie-project](https://github.com/mcie-project)**.

| Dépôt | Contenu |
|---|---|
| **[mcie-project/mcie-mail](https://github.com/mcie-project/mcie-mail)** | dépôt principal : MCIE Mail Server, MCIE Webmail, kit ISO, documentation (PDF, HTML, Markdown), téléchargements (zips, scripts `.sh`) |
| [Releases](https://github.com/mcie-project/mcie-mail/releases) | **ISO MCIE Mail** prête à l'emploi (`mcie-mail-2.5.2-debian-13-amd64-netinst.iso` + `.sha256`) et zips de chaque version |
| [Issues](https://github.com/mcie-project/mcie-mail/issues) | signaler un problème (joindre le fichier de `sudo mcie-rapport`, sans mot de passe) |
| [Actions](https://github.com/mcie-project/mcie-mail/actions) | construction automatique de l'ISO (workflow « ISO ») |

Récupérer le projet : `git clone https://github.com/mcie-project/mcie-mail.git` — ou télécharger le dossier `telechargements/` (zips et scripts prêts à installer).

## Étape 1 — Une seule ISO, deux types d'installation

Il n'y a plus qu'**une ISO** : `mcie-mail-2.5.2-debian-13-amd64-netinst.iso`. Le choix se fait **pendant l'installation**, à l'écran « Type d'installation de Debian 13 » :

| Type | Pour qui | Lien vers le portail d'administration |
|---|---|---|
| **Serveur en ligne de commande** (sans interface graphique) | serveur de production, VPS, VM légère (2 Go de RAM suffisent, 4 Go avec l'antivirus) | adresse affichée sur l'**écran de connexion** de la console et à **chaque ouverture de session** (console et SSH), commande `mcie-portail` ; on ouvre le portail depuis le navigateur d'un autre PC |
| **Bureau graphique Xfce** (Firefox) | poste autonome, démonstration, TP, maquette (4 Go de RAM, 25 Go de disque) | **raccourci sur le bureau**, dans le menu Applications › Internet et dans la barre de favoris ; Firefox s'ouvre **tout seul** sur le portail, sans alerte de certificat |

Les deux s'installent par Internet (net install) et posent les mêmes autres questions.

## Étape 2 — Fabriquer l'ISO (une seule commande)

Sur une machine Debian ou Ubuntu reliée à Internet (par exemple une VM existante), avec le fichier autonome `fabriquer-iso-sur-mail.sh` :

```bash
bash fabriquer-iso-sur-mail.sh             # « serveur » proposé par défaut à l'installation
bash fabriquer-iso-sur-mail.sh --bureau    # « bureau graphique » proposé par défaut
```

![Fabrication de l'ISO en une commande](images/terminal/t07-fabriquer.png)

La première ligne affiche la **révision du kit** (8 ou plus). Détails, Windows/WSL, GitHub Actions : **guide 7**.

## Étape 3 — Préparer le support

Clé USB : **Rufus en mode « Image DD »** ou balenaEtcher. Machine virtuelle : monter l'ISO, carte réseau en **Pont (Bridged)**, 4 Go de RAM, 40 Go de disque. Détails : **guide 1, § 3.2 et § 3.3**.

## Étape 4 — Installer

Démarrer sur l'ISO : le menu aux couleurs de **MCIE Mail Server + Debian 13** s'affiche. Choisir « Installer (assistant graphique) ».

![Menu de démarrage de l'ISO](images/terminal/i04-menu-bios.png)

Répondre aux questions : nom de la machine (`mail`), domaine, mot de passe root et utilisateur, **type d'installation (serveur en ligne de commande ou bureau graphique), domaine de messagerie, nom du serveur (`mail.exemple.fr`)**, puis le disque. Aucun mot de passe n'est demandé pour le portail : identifiant **`admin`**, mot de passe initial **`admin`**, à changer à la première connexion. Debian se télécharge et s'installe (10 à 30 minutes). Détails : **guide 1, § 3.4**.

## Étape 5 — Premier démarrage

L'application et la messagerie s'installent seules (5 à 15 minutes ; suivi : `sudo tail -f /var/log/mcie-installation.log`).

- **Serveur en ligne de commande** : l'écran de connexion affiche `https://ADRESSE-IP:10999` ; après connexion, l'encadré « portail d'administration » le rappelle (commande `mcie-portail`).
- **Bureau graphique** : ouvrez la session ; Firefox s'ouvre sur `https://localhost:10999` (raccourci aussi sur le bureau et dans le menu Internet).
- **Assistant de configuration** : à la première ouverture de session, le serveur propose `sudo mcie-config` (adresse IP fixe, DNS, nom, messagerie, annuaire LDAP/AD, administrateur, webmail) — **guide 9**.
- **Webmail des utilisateurs** : installé aussi, `https://ADRESSE-IP:10445` ; connexion avec l'adresse e-mail et le mot de passe de la boîte — **guide 10**.
- **Identifiants du portail** : `admin` / `admin` ; le portail impose aussitôt de choisir votre propre mot de passe.
- **Première connexion au portail** : l'interface propose de choisir un **nouveau mot de passe** (deux champs, avec un petit œil pour voir ce que vous tapez) ou de garder celui de l'installation (guide 3, § 1 bis).

![Tableau de bord après le premier démarrage](images/captures/tableau-de-bord.png)

Détails : **guide 1, § 3.5**.

## Étape 6 — Configurer la base du serveur

Avec l'assistant **`sudo mcie-config`** (guide 9) ou à la main : adresse IP **fixe** (en ligne de commande, ou à la souris avec le bureau graphique), passerelle, DNS, nom complet (`hostname -f` = `mail.exemple.fr`), heure, mises à jour, accès SSH, vérifications. **Guide 2** (indispensable : sans adresse fixe, la box ne peut pas rediriger les ports).

## Étape 7 — Ouvrir les ports sur la box

25 → 10025, 80 → 10080, 443 → 10443, 10465, 10587, 10993 vers l'adresse fixe du serveur ; **une seule traduction**, sur le dernier appareil ; jamais le port 10999. Port 25 sortant et DNS inverse selon le FAI. **Guide 4**.

## Étape 8 — Publier le DNS

A `mail`, MX, SPF, DKIM, DMARC chez l'hébergeur du domaine ; DNS inverse chez le FAI ; DNS local `mail.exemple.fr` → adresse locale ; certificat Let's Encrypt. **Guide 5**.

## Étape 9 — Créer les comptes et configurer les clients

Dans l'interface (présentée page par page, captures à l'appui, dans le **guide 3**) : comptes locaux ou annuaire (Synology, Active Directory), double authentification de l'administrateur ; puis le **webmail** (guide 10) ou Outlook / Thunderbird / téléphones avec **le nom** du serveur. **Guides 3, 6, 9 et 10**.

> **État des tests — Active Directory** : la prise en charge d'Active Directory est fournie mais **n'a pas encore été testée sur un vrai contrôleur de domaine**. Pour le moment, la liaison des boîtes **n'a été testée qu'avec le LDAP Server du Synology** (OpenLDAP). Les tests Active Directory sont prévus pour une **prochaine version**, avec les mises à jour éventuelles qu'ils rendront nécessaires. Signalez tout résultat dans les [Issues](https://github.com/mcie-project/mcie-mail/issues).

![Comptes dans l'interface](images/captures/comptes.png)

## Étape 10 — Vérifier

```bash
sudo mc-email-admin --reparer
```

Puis un message vers **mail-tester.com** (objectif 10/10), et une sauvegarde testée. **Guide 6, § 6 à § 8** et **guide 8**.

## Les règles qui évitent 90 % des problèmes

| Règle | Pourquoi |
|---|---|
| Un seul kit, dans un dossier vide, révision 14 ou plus | les anciens scripts ne savent pas construire l'ISO (guide 8, § 2) |
| Une adresse IP fixe, hors plage DHCP, utilisée par une seule machine | redirections et DNS local en dépendent (guide 2) |
| Toujours le **nom** du serveur, jamais l'IP, dans les clients | le certificat porte le nom (guide 6, § 3) |
| Une seule traduction de port, le port 10999 jamais ouvert sur Internet | sécurité et simplicité (guide 4) |
| `sudo mc-email-admin --reparer` après chaque changement | il teste tout comme un vrai client et répare (guide 6, § 8) |
