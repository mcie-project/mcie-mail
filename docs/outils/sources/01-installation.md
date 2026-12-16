---
titre: Guide d'installation
sous_titre: ISO net install Debian 13 (serveur en ligne de commande ou bureau graphique), install.sh, machines virtuelles et premiers pas
numero: 1
---

# Guide d'installation

> **MCIE Mail pour Debian 13** « trixie ». Une **version pour Rocky Linux** est prévue prochainement (mêmes applications, adaptées à `dnf`, SELinux et `firewalld`).

Ce guide explique comment installer **MCIE Mail Server {{VERSION}}**, de la machine vide jusqu'au premier message envoyé. Deux méthodes existent : l'**ISO net install** (Debian 13 et l'application s'installent ensemble) et le script **install.sh** (sur un Debian 13 déjà installé). Le guide 2 configure ensuite le serveur en ligne de commande (adresse IP, nom, accès SSH), le guide 3 présente l'interface d'administration page par page avec des captures d'écran ; les guides 4, 5 et 6 détaillent le réseau, le DNS et l'exploitation ; le guide 7 explique la fabrication de l'ISO et le guide 8 rassemble les points critiques et leurs solutions.

![Architecture](images/01-architecture.svg)


> **Résumé en une page** (ISO, zips, machine physique, VMware, mise à jour depuis GitHub, correctif « error 5 ») : **annexe C — Guide d'installation et de mise à jour**.

## 1. Ce que vous allez installer

| Composant | Version (Debian 13) | Rôle |
|---|---|---|
| **Postfix** | 3.10 | serveur SMTP : reçoit le courrier d'Internet, envoie celui de vos utilisateurs |
| **Dovecot** | 2.4 | IMAP (lecture des boîtes), authentification, livraison LMTP, filtres Sieve |
| **Rspamd** + Redis | 3.x | antispam, signature et vérification DKIM, SPF, DMARC, listes grises |
| **ClamAV** | 1.x | antivirus (facultatif, demande 4 Go de RAM) |
| **fail2ban** | 1.1 | bannit les adresses qui multiplient les échecs de connexion |
| **nftables** | 1.1 | pare-feu du serveur |
| **MCIE Mail Server** | {{VERSION}} | interface web : installe, configure, surveille et répare l'ensemble |

MCIE Mail Server s'appelait auparavant « MCIE Mail Administration » : la commande `mc-email-admin`, le service et les dossiers techniques gardent leur nom, ce qui permet de mettre à jour une installation existante sans rien changer. L'application est écrite en Python 3 sans aucun paquet supplémentaire (bibliothèque standard uniquement). Elle s'installe dans `/opt/mc-email-admin`, garde sa configuration dans `/etc/mc-email-admin` (lisible par root seul) et ses données dans `/var/lib/mc-email-admin`.

## 2. Configuration requise

| Ressource | Minimum | Conseillé | Remarque |
|---|---|---|---|
| Processeur | 64 bits x86-64, 1 cœur | 2 cœurs | Debian 13 amd64 |
| Mémoire | 2 Go | 4 Go | 4 Go **obligatoires** avec l'antivirus ClamAV |
| Disque | 20 Go | 40 Go et plus | selon le volume des boîtes ; SSD conseillé |
| Réseau | 1 carte, IP fixe sur le réseau local | — | bail DHCP statique ou adresse statique |
| Internet | accès pendant l'installation | fibre ou VDSL | l'ISO net install télécharge Debian |
| Nom de domaine | un domaine dont vous gérez la zone DNS | — | ex. `inframcie.fr` (voir guide 5) |

> **Hébergement à domicile ou en entreprise** : le serveur doit rester allumé en permanence (les autres serveurs réessaient pendant quelques jours, puis renvoient le message). Prévoyez un onduleur, une adresse IP publique **fixe** (ou au minimum un DNS dynamique) et vérifiez la politique de votre fournisseur d'accès sur le port 25 (guide 4, chapitre « FAI »).

![Choix de la méthode](images/12-choix-installation.svg)

## 3. Méthode A — l'ISO « MCIE Mail » (Debian 13 net install)

### 3.1 Contenu de l'ISO

L'ISO est l'ISO officielle **Debian 13 netinst amd64**, à laquelle on a ajouté :

- un fichier de **préconfiguration** (`preseed.cfg`) : langue française, clavier français, fuseau Europe/Paris, miroir `deb.debian.org`, SSH et les prérequis de l'application ;
- des **questions** propres à MCIE (type d'installation, domaine de messagerie, nom du serveur), posées juste avant le partitionnement ;
- un **thème MCIE Mail Server + Debian 13** : fond du menu de démarrage (BIOS et UEFI) et bandeau en haut de l'installateur graphique ;
- un **lien vers le portail d'administration**, sur le bureau ou à la console selon le type choisi ;
- l'assistant de configuration **`mcie-config`** (guide 9) et le webmail **MCIE Webmail** (guide 10), installés au premier démarrage ;
- l'application dans le dossier `/mcie` du support, copiée sur le disque à la fin de l'installation ;
- un **service de premier démarrage** qui lance `install.sh` automatiquement, une seule fois.

Le démarrage **BIOS et UEFI** de l'ISO d'origine est conservé tel quel. L'ISO reste une image « hybride » : elle se copie sur clé USB comme l'ISO officielle.

**Ce qui reste demandé** (installation semi-automatique, aucun disque n'est effacé sans votre accord) : nom de la machine, domaine réseau, mot de passe root, utilisateur, partitionnement, questions MCIE.

### 3.1 bis Une ISO, deux types d'installation

Le **type d'installation** est demandé pendant l'installation (question 1 des questions MCIE, § 3.4) :

| Type | Ce qui est installé | Accès au portail d'administration | Ressources |
|---|---|---|---|
| **Serveur en ligne de commande** | Debian sans interface graphique + SSH | depuis le navigateur d'un autre PC : `https://IP-DU-SERVEUR:10999` ; l'adresse est **affichée à l'écran de connexion** et **à chaque ouverture de session** (console et SSH), commande **`mcie-portail`** | 2 Go de RAM (4 Go avec l'antivirus), 20 Go de disque |
| **Bureau graphique Xfce** | Debian + bureau Xfce + Firefox ESR en français + NetworkManager | **menu Applications › MCIE Mail** (Administration, Webmail, Diagnostic, Guides), raccourcis **Administration** et **Webmail** sur le bureau, **fond d'écran MCIE Mail**, barre de favoris ; **Firefox s'ouvre tout seul** sur `https://localhost:10999`, sans alerte de certificat | 4 Go de RAM, 25 Go de disque, ≈ 1,5 Go de plus à télécharger |

Fabriquée avec `--bureau` (guide 7), l'ISO propose « bureau graphique » par défaut ; sinon « serveur ». La réponse peut aussi être donnée à l'avance (`TYPE=bureau` dans `reponses.cfg`, ou `mcie_type=bureau` ajouté à la ligne de démarrage avec la touche **Tab**).

### 3.2 Préparer le support

| Support | Outil | Réglage important |
|---|---|---|
| Clé USB (Windows) | **Rufus** | à la question « image ISOHybrid », choisir **Écrire en mode Image DD** |
| Clé USB (Windows, macOS, Linux) | **balenaEtcher** | rien de particulier |
| Clé USB multi-ISO | **Ventoy** | copier simplement le fichier .iso sur la clé |
| Clé USB (Linux) | `dd` | `sudo dd if=mcie-…iso of=/dev/sdX bs=4M status=progress oflag=sync` (vérifiez `/dev/sdX` avec `lsblk` !) |
| Machine virtuelle | VMware, VirtualBox, Proxmox, Hyper-V | monter l'ISO comme lecteur CD/DVD |

Vérifiez l'intégrité du fichier avant de l'utiliser : `sha256sum -c mcie-…iso.sha256` (Linux) ou `Get-FileHash .\mcie-…iso` (PowerShell), à comparer avec le fichier `.sha256` fourni.

### 3.3 Créer la machine virtuelle (si besoin)

![Réseau des machines virtuelles](images/18-vm-reseau.svg)

| Hyperviseur | Type de système | Disque | Réseau | Démarrage |
|---|---|---|---|---|
| **VMware Workstation / Player** | Debian 12.x 64 bits (ou « Other Linux 6.x 64-bit ») | 40 Go, SCSI | **Bridged** | BIOS ou UEFI |
| **VirtualBox** | Linux › Debian (64-bit) | 40 Go VDI dynamique | **Accès par pont** | cocher « Activer l'EFI » si souhaité |
| **Proxmox VE** | Linux 6.x – 2.6 Kernel | 40 Go VirtIO SCSI, cache Write back | **vmbr0**, modèle VirtIO | SeaBIOS ou OVMF (UEFI) |
| **Hyper-V** | Génération 2 | 40 Go VHDX | commutateur **externe** | **désactiver le démarrage sécurisé** ou choisir le modèle « Autorité de certification UEFI Microsoft » |

> Le mode **NAT** de l'hyperviseur fonctionne pour un essai, mais impose une redirection supplémentaire et masque l'adresse des clients (fail2ban ne verrait que l'hôte). Préférez toujours le **pont**.

### 3.4 Déroulement de l'installation

![Déroulement de l'ISO](images/11-iso-deroulement.svg)

1. **Démarrez** sur la clé USB ou l'ISO. Le menu de démarrage s'affiche sur le **fond MCIE Mail Server + Debian 13** : en haut l'application et Debian 13, au milieu la liste, en bas les quatre étapes (① Debian 13, ② serveur ou bureau, ③ domaine + admin, ④ portail `https://IP:10999`). Choisissez **Installer (assistant graphique)** (ou **Installer (assistant texte)** si l'écran ne s'affiche pas correctement). « Assistant graphique » ne parle que de l'**installateur** : le choix entre serveur et bureau vient plus loin.

![Menu de démarrage en mode BIOS](images/terminal/i04-menu-bios.png)

![Menu de démarrage en mode UEFI (GRUB)](images/terminal/i05-menu-uefi.png)

L'installateur graphique affiche en haut le **bandeau MCIE Mail Server** à la place du bandeau Debian.

2. **Langue, pays, clavier** : déjà réglés (français, France, azerty). Rien à faire.
3. **Réseau** : configuré par DHCP. Saisissez le **nom de la machine** (proposé : `mail`) puis le **domaine** (ex. `inframcie.fr` ; un domaine interne comme `inframcie.lan` convient aussi).
4. **Comptes** : mot de passe **root**, puis nom et mot de passe de votre **utilisateur** personnel.
5. **Questions MCIE** (juste avant le partitionnement), trois écrans :

![Question 1 : type d'installation (serveur ou bureau graphique)](images/terminal/i06-type.png)

![Question 2 : domaine de messagerie](images/terminal/i01-domaine.png)

![Question 3 : nom complet du serveur](images/terminal/i02-nom.png)

   - **Type d'installation** : **Serveur en ligne de commande** (production, le plus léger) ou **Bureau graphique Xfce** (poste autonome, démonstration, TP). Flèches ↑ ↓ puis **Continuer**. Voir § 3.1 bis.
   - **Domaine de messagerie** : le domaine des adresses (ex. `inframcie.fr`). Vide = plus tard, dans l'interface.
   - **Nom complet du serveur** : proposé `mail.inframcie.fr`. Il devra exister dans le DNS public (guide 5).
   - **E-mail pour Let's Encrypt** (facultatif) : une adresse qui ne dépend pas de ce serveur (Gmail, Free…). Si elle est donnée, le premier démarrage lance **`mcie-configurer-domaine`** et demande le certificat public de `mail.inframcie.fr` ; l'enregistrement A et la redirection 80 → 10080 doivent être prêts (sinon le certificat auto-signé est gardé, et la commande se relance plus tard : guide 9, § 12.1). Vide = plus tard.
   - **Pas de question de mot de passe pour le portail** : le compte est **`admin`** avec le mot de passe initial **`admin`**, que le portail fera changer à la première connexion (§ 6).

> **Identifiants initiaux du portail d'administration**
   >
   > | Identifiant | Mot de passe initial |
   > |---|---|
   > | `admin` | `admin` |
   >
   > L'installation ne demande plus de mot de passe pour le portail. À la **première connexion**, le portail **oblige** à remplacer `admin` par votre propre mot de passe (12 caractères minimum, saisi deux fois) avant de donner accès à quoi que ce soit. Tant que ce n'est pas fait, le port 10999 ne doit pas être ouvert sur Internet (il ne doit de toute façon jamais l'être).
6. **Partitionnement** : pour un serveur dédié, « Assisté – utiliser un disque entier », « Tout dans une seule partition », puis confirmez. Pour un serveur à gros volume, mettez `/var` sur une partition (ou un disque) séparée : les boîtes sont dans `/var/mail/vhosts`.
7. **Téléchargement et installation** de Debian depuis `deb.debian.org` (10 à 20 minutes selon la connexion).
8. **Fin** : retirez la clé USB (ou démontez l'ISO) et redémarrez.

### 3.4 bis SSH et énergie (réglés par l'ISO)

| Réglage | Ce que fait l'ISO au premier démarrage | Commande |
|---|---|---|
| **SSH** | serveur SSH actif ; **connexion root autorisée** (avec le mot de passe root saisi pendant l'installation) ; comptes utilisateurs dans le groupe **sudo** (tous les droits) ; fail2ban bannit après 5 échecs | `sudo mcie-ssh --etat` ; `sudo mcie-ssh --root off` pour interdire root |
| **Jamais de veille** | veille, veille prolongée et veille hybride rendues impossibles (même demandées par un programme) | `sudo mcie-energie --etat` |
| **Capot fermé** | rien ne se passe : un portable continue de fonctionner, capot fermé, sur secteur comme sur batterie | — |
| **Écran** | jamais éteint : console (`consoleblank=0`), bureau Xfce (gestionnaire d'alimentation, économiseur d'écran désactivés), écran de connexion | `sudo mcie-energie --retirer` pour revenir au comportement normal |

Le bouton marche/arrêt garde son rôle : un appui arrête proprement la machine. **Root en SSH avec mot de passe** : réservez-le au réseau local ; n'ouvrez **pas** le port 22 sur la box. Si le mot de passe root a été laissé vide pendant l'installation, root est verrouillé : `sudo passwd root` pour le définir.

### 3.4 ter Machine modeste et carte SD / eMMC

MCIE Mail fonctionne sur une petite machine, par exemple **2 cœurs / 4 threads, 6 Go de RAM, carte SD ou eMMC de 128 Go** :

| Point | Réglage |
|---|---|
| Partitionnement | choisissez le disque `mmcblk0` (carte SD / eMMC) dans l'installateur ; « Assisté — utiliser un disque entier » convient |
| Écritures sur la carte | **`mcie-stockage`** (automatique) : `noatime,commit=60` sur `/`, journal système limité à 200 Mo et écrit toutes les 5 minutes, **zram** (échange compressé en RAM, moitié de la RAM, 4 Go au plus), `swappiness=10`, fstrim hebdomadaire |
| Mémoire | ClamAV désactivé par défaut (≈ 1 Go de RAM) : à n'activer qu'avec 8 Go et plus ; Rspamd + Redis suffisent |
| Carte | classe **A2 / U3** de préférence ; une carte SD s'use : **sauvegardes régulières** (portail › Exploitation › Sauvegardes) vers une autre machine (NAS) |
| Vérifier | `sudo mcie-stockage --etat` ; section « Stockage » de `sudo mcie-rapport` |

### 3.5 Premier démarrage

Au premier démarrage, le service `mcie-premier-demarrage` lance `install.sh` avec vos réponses : installation de Postfix, Dovecot, Rspamd, Redis, ClamAV, fail2ban, application de la configuration, création de `contact@`, `postmaster@` et `abuse@`, vérification de bout en bout, puis installation du **webmail** (port 10445). À la première ouverture de session, l'assistant **`sudo mcie-config`** est proposé : suivez alors le **guide 9**. L'écran de connexion indique l'état :

![Écran de connexion de la console après l'installation](images/terminal/t11-ecran-connexion.png)

Pour suivre l'installation en direct : `sudo tail -f /var/log/mcie-installation.log`.

![Journal du premier démarrage](images/terminal/t10-premier-demarrage.png)

#### Le lien vers le portail d'administration

![Le lien vers le portail selon le type d'installation](images/32-lien-portail.svg)

**Type « Serveur en ligne de commande »** : il n'y a pas de bureau, le « lien » est affiché à trois endroits.

1. **Écran de connexion** de la console (avant même de se connecter), ci-dessus : `https://ADRESSE-IP:10999`.
2. **À chaque ouverture de session**, sur la console comme en SSH, un encadré rappelle les adresses du portail (une par adresse IP du serveur) et l'état du service :

![Le portail rappelé à chaque connexion (commande mcie-portail)](images/terminal/t12-mcie-portail.png)

3. À tout moment, la commande **`mcie-portail`** (ou `mcie-portail --court` pour une seule ligne, pratique à copier). Ouvrez cette adresse dans le navigateur d'un **autre ordinateur** du réseau local.

**Type « Bureau graphique Xfce »** : après le redémarrage, l'écran de connexion graphique (LightDM) s'affiche. Ouvrez la session avec **votre utilisateur** : Firefox s'ouvre sur `https://localhost:10999`, sans alerte de certificat (autorité locale MCIE). Si le premier démarrage n'est pas encore terminé, la page ne répond pas : patientez puis rechargez (**F5**).

![Le bureau Xfce : fond d'écran MCIE Mail, raccourcis et menu Applications › MCIE Mail](images/terminal/g01-bureau-xfce.png)

| Où | Lien vers le portail |
|---|---|
| **Bureau** | icônes **« MCIE Mail Server Administration »**, **« MCIE Webmail »**, **« Diagnostic MCIE Mail Server »**, **« Réparer MCIE Mail »** et **« Rapport MCIE Mail »** (double-clic ; Réparer et Rapport ouvrent un terminal et demandent le mot de passe du compte), sur le **fond d'écran MCIE Mail** (même style que le menu de démarrage de l'ISO), posé sur chaque écran branché, y compris sur une machine physique (portable, HDMI, DisplayPort) ; s'il manque : `/usr/local/lib/mcie/session-bureau.sh --forcer` dans la session. Si Xfce demande « Lanceur d'application non fiable », cliquez **Marquer comme exécutable** : une seule fois |
| **Menu** | **Applications › MCIE Mail** : *MCIE Mail Server Administration*, *MCIE Webmail*, *Diagnostic MCIE Mail Server*, *Guides MCIE Mail* |
| **Menu absent ou bureau ajouté plus tard** | `sudo mcie-bureau` (menu, icônes, raccourcis, fond d'écran) ; `sudo mcie-bureau --retirer` pour tout enlever |
| **Firefox** | page d'accueil = le portail ; barre de favoris **MCIE Mail** : Administration, Diagnostic, MCIE Webmail, Guides (PDF) |
| **Ouverture de session** | Firefox s'ouvre tout seul sur le portail (fichier `/etc/xdg/autostart/mcie-admin.desktop`) |

![Firefox ouvert sur le portail, sans alerte de certificat](images/terminal/g04-firefox-portail.png)

Pour ouvrir l'administration **depuis un autre PC** sans alerte, importez `/usr/local/share/mcie/mcie-ca.crt` sur ce PC (guide 8, § 3). Le terminal Xfce affiche lui aussi l'encadré `mcie-portail` quand vous vous connectez en SSH.

- Le compte **`admin`** est créé avec le mot de passe initial **`admin`** (gardé seulement sous forme hachée). Si `reponses.cfg` fournit `MDP_ADMIN`, c'est ce mot de passe qui est utilisé, puis effacé du disque.
- Sans Internet au premier démarrage, un **nouvel essai** a lieu au démarrage suivant (3 essais au maximum).
- En dernier recours : `cd /opt/mcie-installation/mcie-mail-server-{{VERSION}} && sudo sh install.sh`.

### 3.6 Fabriquer l'ISO vous-même

Le kit de construction (`construire-iso.sh`, `preseed.cfg`, dossier `mcie/`) fabrique l'ISO à partir de n'importe quelle ISO officielle Debian 13 netinst amd64 (13.0 à 13.x) :

```bash
sudo apt-get install xorriso cpio gzip
wget https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/debian-13.8.0-amd64-netinst.iso
sh construire-iso.sh debian-13.8.0-amd64-netinst.iso
# → mcie-mail-{{VERSION}}-debian-13-amd64-netinst.iso et son .sha256
```

Le script ajoute `preseed.cfg` aux deux initrd (texte et graphique) et le bandeau MCIE à l'initrd graphique, copie l'application et les guides PDF dans `/mcie`, pose le fond MCIE des menus de démarrage et les renomme, recalcule `md5sum.txt` puis reconstruit l'image (démarrage BIOS + UEFI identique à l'original ; trois méthodes, guide 7). Il fonctionne sous Debian, Ubuntu et WSL.

## 4. Méthode B — install.sh sur un Debian 13 existant

Utilisez cette méthode sur un serveur déjà installé (physique, VM, VPS chez un hébergeur, conteneur LXC Proxmox **privilégié**) :

```bash
sudo apt-get install unzip
unzip -o mcie-mail-server-{{VERSION}}-debian13.zip && cd mcie-mail-server-{{VERSION}}
sudo sh install.sh
# ou sans aucune question :
sudo MCEMAIL_ADMIN_PASSWORD='Un-mot-de-passe-long' sh install.sh --domaine inframcie.fr --hostname mail.inframcie.fr
```

| Option | Effet |
|---|---|
| *(aucune)* | installe ou met à jour ; à la première installation, crée le compte `admin` avec le mot de passe initial `admin` (à changer à la première connexion) |
| `--domaine D --hostname H` | renseigne le domaine et le nom du serveur sans question |
| `--sans-appliquer` | met à jour le code seulement : n'installe aucun paquet de messagerie et n'applique rien |
| `MCEMAIL_ADMIN_PASSWORD=…` | mot de passe de `admin` choisi d'avance (12 caractères minimum) au lieu du mot de passe initial `admin` |
| `MCEMAIL_FORCER=1` | autorise un système autre que Debian 13 en mode non interactif (non pris en charge) |

Le script vérifie l'architecture, la mémoire et l'espace disque, installe `python3 openssl ca-certificates bind9-dnsutils ldap-utils iputils-arping`, copie le code dans `/opt/mc-email-admin`, crée la commande `mc-email-admin`, un certificat auto-signé pour l'interface, le service systemd `mc-email-admin`, puis — si la configuration est complète — installe les paquets de messagerie, **applique** la configuration et lance « Vérifier et réparer ».

## 5. Mise à jour

La mise à jour se fait avec **la même commande** que l'installation : `sudo sh install.sh` dans le dossier de la nouvelle version.

1. L'ancien code et la configuration sont sauvegardés dans `/var/lib/mc-email-admin/avant-maj-VERSION-DATE.tar.gz`.
2. La configuration est **migrée** (comptes, mots de passe, réglages conservés).
3. La configuration de messagerie est **réappliquée** ; en cas d'erreur, l'ancienne est remise automatiquement.
4. Rechargez la page de l'interface (**Ctrl+F5**) : la version s'affiche en bas à gauche et sur la page de connexion.

Les réglages de **MCIE Mail Admin 1.x** (`/etc/mcie-mailadmin`) sont importés et l'ancien service `mcie-mailadmin` est arrêté.

## 6. Premiers pas dans l'interface

![Page de connexion](images/captures/connexion.png)

Ouvrez `https://ADRESSE-IP-DU-SERVEUR:10999` depuis un PC du réseau local (type serveur), ou le raccourci du bureau (type bureau). Le certificat est auto-signé au départ en type serveur : acceptez l'alerte du navigateur (« Paramètres avancés › Continuer »). Connectez-vous avec l'identifiant **`admin`** et le mot de passe initial **`admin`** ; l'**œil** à droite du champ affiche le mot de passe tapé.

Tant que le mot de passe initial n'a pas été changé, la page de connexion **affiche elle-même** ces identifiants dans un encadré « Premier accès » :

![Page de connexion : identifiants du premier accès](images/captures/connexion-premier-acces.png)

**Première connexion : changement obligatoire.** Le portail affiche aussitôt la page « Première connexion » : tant que le mot de passe `admin` n'est pas remplacé, aucune autre page n'est accessible.

![Première connexion avec le mot de passe initial admin](images/captures/premiere-connexion-defaut.png)

![Les deux saisies identiques, avec le petit œil](images/captures/premiere-connexion-identiques.png)

1. Tapez le **nouveau mot de passe** (12 caractères minimum ; le compteur passe au vert).
2. **Répétez-le** dans le second champ : « ✓ Les deux mots de passe sont identiques » s'affiche.
3. Cliquez sur l'**œil** de chaque champ pour vérifier ce que vous avez tapé, puis **Changer le mot de passe**.
4. Le portail ouvre alors le tableau de bord. Les mots de passe trop simples (`admin`, `password`…) et de moins de 12 caractères sont refusés. Le bouton « Garder le mot de passe actuel » n'apparaît que si le mot de passe a été **choisi** (variable `MCEMAIL_ADMIN_PASSWORD`, `reponses.cfg`), jamais pour le mot de passe initial `admin`.

Mot de passe oublié plus tard : `sudo mc-email-admin --mot-de-passe-defaut` remet `admin` / `admin` (changement à nouveau obligatoire), ou `sudo mc-email-admin --set-password` en choisit un directement.

Détails : guide 3, § 1 bis.

| Menu | Page | À faire au départ |
|---|---|---|
| Pilotage | **Assistant de démarrage** | suivre les 9 étapes jusqu'à ce que tout soit vert |
| Pilotage | Tableau de bord, Diagnostic | état des services, des ports, du certificat |
| Messagerie | **Domaines**, **Comptes**, Alias et redirections, Annuaire LDAP / AD | créer les domaines et les boîtes |
| Protection | Antispam et antivirus, Expéditeurs autorisés / bloqués, fail2ban, Pare-feu | réglages par défaut adaptés |
| Serveur | **Réglages et TLS**, Installation, **DNS**, **Délivrabilité**, **Ports, box, DNS public et local**, Configuration des clients | certificat, zone DNS, box |
| Exploitation | File d'attente, Journaux et suivi, Tests, **Appliquer**, Sauvegardes | surveiller |
| Administration | Comptes admin et 2FA, Journal d'audit | activer la double authentification |

![Assistant de démarrage](images/captures/assistant.png)

**Les 9 étapes de l'assistant** : 1. Système (Debian 13) · 2. Paquets · 3. Nom du serveur · 4. Domaines · 5. Comptes (locaux ou annuaire) · 6. Certificat TLS · 7. Application de la configuration · 8. DNS (MX, SPF, DKIM, DMARC, PTR) · 9. Diagnostic.

Chaque page est détaillée, capture annotée à l'appui, dans le **guide 3**.

> Après chaque changement de réglage, un bouton **« Appliquer maintenant »** apparaît : la configuration est écrite, vérifiée (`postfix check`, `doveconf`, `rspamadm configtest`) et les services sont rechargés. En cas d'erreur, l'ancienne configuration est remise.

## 7. Liste de contrôle de mise en service

| ✔ | Étape | Où | Guide |
|---|---|---|---|
| ☐ | Adresse IP fixe, passerelle, DNS du serveur | serveur (ligne de commande) | 2 |
| ☐ | Nom complet `mail.domaine` (`hostname -f`) et `/etc/hosts` | serveur | 2 |
| ☐ | Heure à jour (NTP), clavier français, mises à jour | serveur | 2 |
| ☐ | Accès SSH depuis le PC d'administration | serveur + PC | 2 |
| ☐ | Bail DHCP réservé ou adresse hors plage DHCP | box / routeur | 2, 4 |
| ☐ | Redirections : 25→10025, 80→10080, 443→10443, 10465, 10587, 10993 | box / routeur / pare-feu | 4 |
| ☐ | Enregistrement A `mail` → IP publique | hébergeur DNS | 5 |
| ☐ | MX `@` → `10 mail.domaine.` | hébergeur DNS | 5 |
| ☐ | Certificat Let's Encrypt obtenu | Réglages et TLS | 5 |
| ☐ | SPF, DKIM, DMARC publiés | hébergeur DNS (valeurs dans Délivrabilité) | 5 |
| ☐ | DNS inverse (PTR) ou relais SMTP configuré | espace abonné FAI / Réglages | 4, 5 |
| ☐ | DNS local `mail.domaine` → IP locale | AD, NAS, Pi-hole, hosts | 5 |
| ☐ | Comptes créés (ou annuaire relié) | Comptes / Annuaire | 6 |
| ☐ | Double authentification « admin » activée | Comptes admin et 2FA | 6 |
| ☐ | `sudo mc-email-admin --reparer` : tout est OK | serveur | 6 |
| ☐ | Test mail-tester.com : 10/10 | navigateur | 5 |
| ☐ | Sauvegarde planifiée et restauration testée | Sauvegardes | 6 |

## 8. Désinstallation

```bash
sudo systemctl disable --now mc-email-admin
sudo rm -rf /opt/mc-email-admin /usr/local/bin/mc-email-admin /etc/systemd/system/mc-email-admin.service
sudo systemctl daemon-reload
# Configuration et données (ATTENTION : irréversible, sauvegardez d'abord) :
# sudo rm -rf /etc/mc-email-admin /var/lib/mc-email-admin
# Paquets de messagerie et boîtes (irréversible) :
# sudo apt-get purge postfix dovecot-core rspamd clamav fail2ban && sudo rm -rf /var/mail/vhosts
```
