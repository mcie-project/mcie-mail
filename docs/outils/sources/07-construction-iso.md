---
titre: Guide de construction de l'ISO
sous_titre: Kit ISO {{VERSION}} révision 14 — fabriquer (choix serveur ou bureau à l'installation, thème MCIE, menu MCIE Mail et fond d'écran du bureau), personnaliser, tester et publier l'ISO MCIE Mail (Debian 13 net install)
numero: 7
couverture: 23-kit-chaine.svg
---

# Guide de construction de l'ISO

Ce guide s'adresse à celui qui **fabrique** l'ISO : formateur, administrateur ou mainteneur du projet. Il explique le kit `mcie-mail-iso-kit-{{VERSION}}`, la construction pas à pas sous Linux ou Windows (WSL), la personnalisation de la préconfiguration, les tests en machine virtuelle (BIOS et UEFI) et la publication automatique sur GitHub. Pour **utiliser** l'ISO, voir le guide 1.

![Chaîne de construction](images/23-kit-chaine.svg)

## 1. Principe

Le kit ne recompile rien : il part de l'ISO **officielle** Debian 13 netinst amd64 et y ajoute quelques fichiers.

- Les **options d'amorçage** de l'ISO d'origine (MBR hybride isolinux, GPT, partition EFI — à l'intérieur de l'ISO ou ajoutée à la fin —, catalogue El Torito BIOS + UEFI) sont **relues** par `xorriso -report_el_torito as_mkisofs`, puis réutilisées telles quelles par `xorriso -as mkisofs` : c'est la méthode documentée par Debian (wiki *RepackBootableISO*). Le script essaie ensuite, si besoin, deux autres méthodes (voir § 4.6). Il vérifie enfin que l'ISO produite contient bien **deux** images d'amorçage (BIOS et UEFI). L'ISO démarre donc exactement comme l'officielle, y compris avec **Secure Boot**.
- La préconfiguration (`preseed.cfg`) est **ajoutée aux initrd** sous forme d'une seconde archive cpio concaténée : le noyau fusionne les deux au démarrage, et l'installateur lit `/preseed.cfg` automatiquement, avant même le choix de la langue.
- L'application et les scripts sont placés dans le dossier **`/mcie`** du support, accessible pendant l'installation sous `/cdrom/mcie`.
- Le **thème MCIE** remplace le fond des menus de démarrage (`isolinux/splash.png` en BIOS, `boot/grub/mcie-fond.png` en UEFI) et le bandeau de l'installateur graphique (troisième archive cpio, ajoutée à l'initrd `gtk` seulement).

Avantages : une nouvelle version de Debian 13 (13.9, 13.10…) ne demande **aucune** modification du kit ; il suffit de télécharger la nouvelle ISO officielle et de relancer le script.

## 2. Contenu du kit

| Fichier | Rôle |
|---|---|
| `construire-iso.sh` | script de construction (POSIX sh) |
| `preseed.cfg` | préconfiguration de l'installateur Debian |
| `mcie/questions.sh` | questions MCIE (type serveur ou bureau, domaine, nom du serveur ; pas de mot de passe : `admin` / `admin` à changer à la première connexion), posées juste avant le partitionnement ; pour « bureau », ajuste `tasksel/first` et `pkgsel/include` |
| `mcie/mcie.templates` | textes et types des questions (format debconf) |
| `mcie/late.sh` | copie l'application et les réponses sur le disque installé |
| `mcie/premier-demarrage.sh` | lance `install.sh` au premier démarrage (3 essais au maximum) |
| `mcie/bureau.sh` | type bureau : autorité locale + certificat d'administration, politique Firefox, démarrage automatique, raccourci sur le bureau, réseau confié à NetworkManager (§ 4 ter) |
| `mcie/mcie-webmail-1.0.1/` | le webmail **MCIE Webmail** (projet séparé), installé au premier démarrage après l'application (guide 10) ; dans le dépôt GitHub « MCIE Mail » : le dossier `mcie-webmail/` |
| `mcie/portail.sh` | devient `/usr/local/bin/mcie-portail` : adresses du portail d'administration, affichées à chaque ouverture de session (`/etc/update-motd.d/60-mcie`) |
| `mcie/theme/` | `fond-640x480.png` (menu BIOS), `fond-1024x768.png` (menu UEFI), `bandeau-installateur.png` (800×75, installateur graphique) ; régénérés par `docs/outils/theme_iso.py` |
| `mcie/mcie-premier-demarrage.service` | service systemd à usage unique |
| `mcie/mcie-mail-server-{{VERSION}}/` | l'application (dans le dépôt GitHub « MCIE Mail » : le dossier `mcie-mail-server/`) |
| `guides/*.pdf` | guides copiés sur l'ISO puis dans `/usr/share/doc/mcie-mail-server` |
| `reponses.cfg.exemple` | modèle de réponses MCIE pour une installation sans questions (§ 7.2) |
| `LISEZ-MOI.md` | résumé |

![Contenu ajouté à l'ISO](images/24-iso-contenu.svg)

> **Un seul kit à la fois.** Plusieurs générations de kits ont circulé (`mcie-iso-kit-2.5.1`, `mc-email-iso-debian13` avec `CREER-ISO.cmd`, `mcie-mail-iso-kit-2.5.1`). Supprimez les anciens dossiers : la seule référence est **`mcie-mail-iso-kit-2.5.1`, révision 8 ou plus** (la première ligne affichée par le script le dit). Voir aussi le guide 8, § 2.

## 3. Prérequis

| Élément | Détail |
|---|---|
| Système | Debian 12/13, Ubuntu 22.04 ou plus récent, ou **Windows 10/11 avec WSL** (Debian ou Ubuntu) |
| Paquets | `xorriso`, `cpio`, `gzip`, `wget` (ou `curl`) |
| Espace disque | 3 Go libres (ISO d'origine + copie extraite + ISO finale) |
| Droits | aucun droit administrateur pour construire (seulement pour installer les paquets) |
| Réseau | pour télécharger l'ISO officielle (environ 800 Mo) |

> Le script refuse de continuer s'il manque une commande, si l'ISO n'est pas une ISO Debian amd64 (dossier `install.amd` absent) ou si l'application est introuvable. Il prévient si l'ISO n'est pas une Debian 13.

## 4. Construction pas à pas sous Linux

### 4.1 Installer les outils

```bash
sudo apt-get update
sudo apt-get install -y xorriso cpio gzip wget gnupg unzip debian-keyring
```

### 4.2 Récupérer le kit

```bash
unzip mcie-mail-iso-kit-{{VERSION}}-debian13.zip
cd mcie-mail-iso-kit-{{VERSION}}
# ou, depuis le dépôt GitHub :  git clone https://github.com/mcie-project/mcie-mail.git && cd mcie-mail/iso
```

### 4.3 Télécharger et vérifier l'ISO officielle

L'adresse `current` désigne toujours la dernière version de Debian stable. Le nom exact du fichier (`debian-13.8.0-amd64-netinst.iso` en décembre 2026) change à chaque version intermédiaire : lisez-le dans `SHA256SUMS`.

```bash
BASE=https://cdimage.debian.org/debian-cd/current/amd64/iso-cd
wget -q $BASE/SHA256SUMS $BASE/SHA256SUMS.sign
ISO=$(awk '/-amd64-netinst\.iso$/ && !/debian-edu|debian-mac/ {print $2; exit}' SHA256SUMS)
echo "$ISO"
wget $BASE/$ISO
grep " $ISO\$" SHA256SUMS | sha256sum -c -          # doit afficher : OK
```

![Vérification de la signature et de l'empreinte](images/terminal/t08-signature.png)

Vérification de la **signature** (recommandée pour une ISO distribuée à d'autres). Sans la clé publique Debian, `gpg` répond « Impossible de vérifier la signature : Pas de clef publique » : il faut d'abord se procurer la clé de signature des CD Debian (empreintes publiées sur `https://www.debian.org/CD/verify`).

| Empreinte | Clé |
|---|---|
| `DF9B 9C49 EAA9 2984 3258  9D76 DA87 E80D 6294 BE9B` | Debian CD signing key (rsa4096, 2011) — signe habituellement les ISO officielles |
| `F41D 3034 2F35 4669 5F65  C669 4246 8F40 09EA 8AC3` | Debian CD signing key (rsa4096, 2014) |

**Méthode 1 — paquet `debian-keyring`** (Debian, WSL Debian ; aucun serveur de clés) :

```bash
sudo apt-get install debian-keyring
ls /usr/share/keyrings/debian-role-keys.*            # .pgp (Debian 13) ou .gpg (plus ancien)
gpgv --keyring /usr/share/keyrings/debian-role-keys.pgp SHA256SUMS.sign SHA256SUMS
```

**Méthode 2 — serveur de clés Debian** (Ubuntu, autres systèmes) :

```bash
gpg --keyserver keyring.debian.org --recv-keys DF9B9C49EAA9298432589D76DA87E80D6294BE9B
gpg --verify SHA256SUMS.sign SHA256SUMS
```

Si `--recv-keys` reste bloqué, le port 11371 est probablement filtré : utilisez la méthode 1.

**Lecture du résultat** : la ligne qui compte est « **Bonne signature de "Debian CD signing key"** », avec une empreinte du tableau. L'avertissement « Cette clef n'est pas certifiée par une signature de confiance » est normal (vous n'avez pas signé vous-même la clé Debian). La signature prouve que `SHA256SUMS` vient de Debian ; la commande `sha256sum -c` prouve que l'ISO correspond à `SHA256SUMS` : il faut **les deux**.

### 4.4 Construire

```bash
sh construire-iso.sh "$ISO"
# ou avec un nom de sortie choisi :
sh construire-iso.sh "$ISO" /chemin/mcie-mail.iso
```

Sortie attendue (abrégée) :

```text
== MCIE Mail — kit ISO 2.5.1 (révision 14 : correctif 2.5.1 « error 5 », mcie-mise-a-jour depuis GitHub, mcie-routeur, ISO « MCIE Mail », choix serveur / bureau, portail, mcie-config, webmail, mcie-configurer-domaine, menu Applications › MCIE Mail et fond d'écran)
== Extraction de debian-13.8.0-amd64-netinst.iso
== preseed.cfg ajouté aux initrd
   /install.amd/initrd.gz
   /install.amd/gtk/initrd.gz
   bandeau MCIE ajouté à l'installateur graphique
== Application 2.5.1 copiée dans /mcie
   webmail MCIE Webmail 1.0.1
   guides PDF : 16
== Menus de démarrage
   fond du menu BIOS (isolinux/splash.png)
   fond du menu UEFI (boot/grub/mcie-fond.png)
== Sommes de contrôle (md5sum.txt)
== Construction de mcie-mail-2.5.1-debian-13-amd64-netinst.iso (BIOS + UEFI, image hybride USB)
   méthode 1 réussie : xorriso -as mkisofs, options relues dans l'ISO d'origine
   images d'amorçage : 2 (attendu : 2, BIOS + UEFI)
ISO prête : mcie-mail-2.5.1-debian-13-amd64-netinst.iso (803M)
# + empreinte SHA256 de l'ISO
```

Un fichier `.sha256` est créé à côté de l'ISO : distribuez-le avec elle.

### 4.5 Vérifier le résultat

```bash
xorriso -indev mcie-mail-*.iso -report_el_torito plain 2>/dev/null | grep -E 'El Torito boot img|platform'
# deux images d'amorçage : BIOS (isolinux) et UEFI (efi.img)
xorriso -indev mcie-mail-*.iso -ls /mcie 2>/dev/null
xorriso -osirrox on -indev mcie-mail-*.iso -extract /install.amd/initrd.gz /tmp/i.gz 2>/dev/null
zcat /tmp/i.gz | strings | grep -m1 'late_command'      # la ligne du preseed doit apparaître
```

### 4.6 Les trois méthodes de construction

| Méthode | Principe | Quand elle sert |
|---|---|---|
| **1** | `xorriso -as mkisofs` avec les options relues par `-report_el_torito as_mkisofs` (MBR, GPT, partition EFI ajoutée, El Torito) | cas normal, xorriso récent |
| **2** | recette « classique » : les 432 premiers octets de l'ISO d'origine servent de MBR isohybrid ; l'image EFI est prise dans l'arborescence ou **extraite** de la partition EFI ajoutée ; `-b isolinux/isolinux.bin -e boot/grub/efi.img -isohybrid-gpt-basdat` | xorriso plus ancien (WSL, Ubuntu 20.04/22.04) ou options non reconnues |
| **3** | `-indev ORIG -outdev SORTIE -boot_image any replay`, seuls les fichiers modifiés sont remplacés | dernier recours |

Le script essaie 1, puis 2, puis 3, et s'arrête à la première ISO qui contient **2 images d'amorçage**. Pour chaque échec, il affiche la cause (dernière ligne FAILURE/SORRY de xorriso). Pour forcer une méthode : `MCIE_METHODE=2 sh construire-iso.sh debian-…iso`. Si aucune ne réussit, le journal complet est enregistré dans `SORTIE.log`, avec la version de xorriso et les options d'amorçage de l'ISO d'origine : c'est ce fichier qu'il faut transmettre pour obtenir de l'aide.

## 4 bis. La méthode la plus simple : une commande sur une machine Debian

Le fichier **`fabriquer-iso-sur-mail.sh`** (≈ 2,3 Mo, livré à côté du kit) est **autonome** : il contient le kit révision 14. Copiez-le seul sur n'importe quelle machine Debian 12/13 ou Ubuntu reliée à Internet — par exemple la VM **MAIL** — puis :

```bash
cd ~/Téléchargements            # le dossier où se trouve le script
bash fabriquer-iso-sur-mail.sh            # « serveur » proposé par défaut ; le mot de passe sudo est demandé pour installer xorriso
bash fabriquer-iso-sur-mail.sh --bureau   # « bureau graphique Xfce » proposé par défaut
```

![Fabrication de l'ISO bureau sur la VM MAIL](images/terminal/t07-fabriquer.png)

| Étape affichée | Ce que fait le script |
|---|---|
| 1/5 Outils | installe `xorriso cpio gzip wget unzip` si besoin |
| 2/5 Kit | extrait le kit inclus dans un dossier de travail neuf (`~/mcie-iso-DATE`) et vérifie « révision 14 » (ou plus) |
| 3/5 ISO officielle | lit `SHA256SUMS` sur cdimage.debian.org ; copie le **lecteur CD** de la VM s'il contient exactement cette ISO, sinon la télécharge ; contrôle l'empreinte |
| 4/5 Construction | lance `construire-iso.sh` (3 méthodes, contrôle BIOS + UEFI) |
| 5/5 Copie | dépose `mcie-mail-2.5.1-debian-13-amd64-netinst.iso` (ou `…-bureau.iso`) et son `.sha256` **à côté du script** (dossier du NAS, Téléchargements…) |

## 4 ter. Serveur ou bureau : le choix se fait pendant l'installation

![Type bureau](images/30-iso-bureau.svg)

Depuis la révision 8, **une seule ISO** sert aux deux usages : `questions.sh` pose d'abord la question **« Type d'installation de Debian 13 »** (modèle `mcie/type`, choix `serveur` ou `bureau`). L'option `--bureau` du kit ne fait que changer la réponse **proposée par défaut** (fichier marqueur `/mcie/bureau` sur l'ISO).

```bash
sh construire-iso.sh --bureau debian-13.8.0-amd64-netinst.iso
# → mcie-mail-2.5.1-debian-13-amd64-netinst-bureau.iso (« bureau » présélectionné)
```

Ordre de priorité de la réponse : `mcie_type=serveur|bureau` sur la ligne du noyau (touche **Tab** au menu BIOS, **e** au menu UEFI) › `TYPE=` dans `reponses.cfg` (§ 7.2) › question à l'écran.

| Élément | Type « serveur en ligne de commande » | Type « bureau graphique Xfce » |
|---|---|---|
| Logiciels (`tasksel`) | standard, ssh-server | standard, ssh-server, **desktop, xfce-desktop** + `firefox-esr`, `firefox-esr-l10n-fr`, `lightdm`, `network-manager-gnome` (fixés par `questions.sh` avec `db_set tasksel/first` et `pkgsel/include`) |
| Réseau du système installé | ifupdown (`/etc/network/interfaces`) | **NetworkManager** : la carte DHCP lui est confiée au premier démarrage (sauvegarde `/etc/network/interfaces.avant-mcie`) ; réglage à la souris, `nmtui` ou `nmcli` (guide 2, § 6) |
| Certificat de l'administration | auto-signé (alerte dans le navigateur) | signé par l'**autorité locale MCIE** (`/usr/local/share/mcie/mcie-ca.crt`), reconnu par Firefox et par le système |
| **Lien vers le portail** | écran de connexion (`/etc/issue.d/mcie.issue`, adresse IP réelle grâce à `\4`), encadré à chaque ouverture de session (`/etc/update-motd.d/60-mcie`), commande `mcie-portail` | **les mêmes**, plus : icône sur le bureau (posée à chaque ouverture de session par `/usr/local/lib/mcie/raccourci-bureau.sh`, marquée « de confiance » pour Xfce), menu **Internet**, page d'accueil et favoris Firefox, ouverture automatique |
| Ressources conseillées | 2 Go (4 Go avec ClamAV), 20 Go | **4 Go**, **25 Go** ; ≈ 1,5 Go de paquets téléchargés pendant l'installation |

Fonctionnement : `late.sh` dépose le marqueur `/opt/mcie-installation/bureau` si le type choisi est « bureau » (et, dans tous les cas, `mcie-portail` et le message de session) ; au premier démarrage, `bureau.sh certificat` crée l'autorité locale et le certificat **avant** `install.sh` (qui le conserve), puis `bureau.sh bureau` écrit la politique Firefox (`/etc/firefox/policies/policies.json` et `/usr/lib/firefox-esr/distribution/policies.json`) et le démarrage automatique (`/etc/xdg/autostart/mcie-admin.desktop`).

> Firefox refuse un certificat auto-signé de type « autorité » utilisé directement par un site (`MOZILLA_PKIX_ERROR_CA_CERT_USED_AS_END_ENTITY`) : c'est pourquoi la variante bureau sépare **autorité** (CA:TRUE) et **certificat du site** (CA:FALSE, `localhost`, `127.0.0.1`, nom et adresses du serveur).

## 4 quater. Le thème MCIE : menu de démarrage et bandeau de l'installateur

![Menu de démarrage BIOS avec le thème MCIE](images/terminal/i04-menu-bios.png)

| Image | Où elle s'affiche | Fichier du kit | Remplace sur l'ISO |
|---|---|---|---|
| Fond 640 × 480 | menu de démarrage **BIOS** (isolinux, vesamenu) | `mcie/theme/fond-640x480.png` | `isolinux/splash.png` |
| Fond 1024 × 768 | menu de démarrage **UEFI** (GRUB) | `mcie/theme/fond-1024x768.png` | copié en `boot/grub/mcie-fond.png` ; les lignes `desktop-image` des thèmes GRUB et `background_image` de `grub.cfg` pointent dessus |
| Bandeau 800 × 75 | en haut de l'**installateur graphique** (toutes les étapes) | `mcie/theme/bandeau-installateur.png` | `/usr/share/graphics/logo_debian.png`, `logo_installer.png` (et variantes `_dark`) dans `install.amd/gtk/initrd.gz` |

Le fond présente l'application d'un coup d'œil : en haut **MCIE Mail Server 2.5.1** et **Debian 13 « trixie »**, les composants (Postfix, Dovecot, Rspamd, ClamAV, fail2ban, nftables) ; au centre une zone sombre où le chargeur affiche son menu ; en bas les quatre étapes ① Debian 13 › ② serveur ou bureau › ③ domaine + admin › ④ portail `https://IP:10999`.

![Menu de démarrage UEFI avec le thème MCIE](images/terminal/i05-menu-uefi.png)

![Bandeau MCIE dans l'installateur graphique](images/terminal/i06-type.png)

**Personnaliser** (logo d'école, couleurs) : remplacez les trois PNG en gardant **exactement** les mêmes dimensions, ou modifiez puis relancez le générateur :

```bash
python3 docs/outils/theme_iso.py iso/mcie/theme     # dans le dépôt GitHub (Pillow + police Inter)
```

Gardez le centre du fond sombre et peu chargé (de y = 130 à y = 400 en 640 × 480) : le texte du menu y est écrit en blanc. Sans dossier `mcie/theme`, le kit garde le fond Debian d'origine.

## 5. Construction sous Windows (WSL)

1. **PowerShell en administrateur** : `wsl --install -d Debian`, redémarrez, puis créez l'utilisateur Linux demandé.
2. Dans le terminal **Debian** : `sudo apt-get update && sudo apt-get install -y xorriso cpio gzip wget unzip`.
3. Travaillez **dans le système de fichiers Linux** (`~`), pas dans `/mnt/c` : c'est beaucoup plus rapide et les droits des fichiers sont conservés.

```bash
cd ~
cp /mnt/c/Users/VOUS/Downloads/mcie-mail-iso-kit-{{VERSION}}-debian13.zip .
unzip mcie-mail-iso-kit-{{VERSION}}-debian13.zip && cd mcie-mail-iso-kit-{{VERSION}}
# puis § 4.3 et § 4.4
cp mcie-mail-*.iso* /mnt/c/Users/VOUS/Downloads/    # récupérer l'ISO sous Windows
```

Sous **macOS**, utilisez une VM Debian (UTM, Parallels, VMware Fusion) ou un conteneur : `docker run --rm -it -v "$PWD":/w -w /w debian:trixie sh -c "apt-get update && apt-get install -y xorriso cpio gzip && sh construire-iso.sh debian-13.*-netinst.iso"`.

## 6. Ce qui se passe pendant l'installation

![Chronologie des scripts](images/25-chronologie-scripts.svg)

| Moment | Fichier | Détail |
|---|---|---|
| Démarrage | `preseed.cfg` (dans l'initrd) | langue, pays, clavier, réseau DHCP, miroir, fuseau, logiciels sont préréglés ; nom de machine et domaine sont **proposés** mais demandés (`seen false`) |
| Avant le partitionnement | `questions.sh` | charge `mcie.templates` (`db_x_loadtemplatefile`), pose les questions en priorité « critical », vérifie le format du domaine et la longueur du mot de passe (12 caractères), écrit les réponses dans `/var/lib/mcie` (mémoire de l'installateur), puis **vide** le mot de passe de la base debconf |
| Fin d'installation | `late.sh` | copie l'application dans `/target/opt/mcie-installation`, les réponses dans `/target/root/.mcie` (droits 600), les guides, le service ; l'active par un lien dans `multi-user.target.wants` |
| Premier démarrage | `premier-demarrage.sh` | attend le réseau (3 min max.), lance `install.sh --domaine … --hostname …` avec `MCEMAIL_ADMIN_PASSWORD` (qui pose aussi le menu Applications › MCIE Mail et le fond d'écran si un bureau est installé : `mcie-bureau`), installe le webmail, lance `mcie-configurer-domaine` (Let's Encrypt si un e-mail a été donné), efface les réponses, désactive le service, met à jour `/etc/issue.d/mcie.issue` |

Pourquoi ne pas lancer `install.sh` directement à la fin de l'installation ? Dans l'environnement chroot de l'installateur, `systemctl` ne peut ni démarrer ni redémarrer de services, et Postfix, Dovecot ou Rspamd ne pourraient pas être appliqués et vérifiés. Le premier démarrage se fait dans un système complet, avec le réseau définitif.

## 7. Personnaliser la préconfiguration

Modifiez `preseed.cfg` **avant** de lancer `construire-iso.sh`. Toutes les clés sont documentées dans l'annexe B du manuel d'installation Debian et dans le fichier d'exemple officiel `example-preseed.txt`.

### 7.1 Réglages courants

| Besoin | Ligne(s) à ajouter ou modifier |
|---|---|
| Clavier belge / suisse romand | `d-i keyboard-configuration/xkb-keymap select be` / `ch(fr)` |
| Langue et pays (Belgique) | `d-i debian-installer/country string BE` ; `d-i time/zone string Europe/Brussels` |
| Proxy HTTP d'entreprise | `d-i mirror/http/proxy string http://proxy.exemple.lan:3128/` |
| Miroir local (apt-cacher-ng) | `d-i mirror/http/hostname string 192.168.1.10:3142` |
| Nom de machine imposé | supprimer la ligne `netcfg/get_hostname seen false` et mettre la valeur voulue |
| Adresse IP fixe dès l'installation | `d-i netcfg/disable_autoconfig boolean true` puis `netcfg/get_ipaddress`, `get_netmask`, `get_gateway`, `get_nameservers` et `netcfg/confirm_static boolean true` |
| Paquets supplémentaires | compléter `d-i pkgsel/include string …` (ex. `qemu-guest-agent`, `open-vm-tools`, `htop`) |
| Pas de serveur SSH | `tasksel tasksel/first multiselect standard` |
| Mot de passe root désactivé (sudo seul) | `d-i passwd/root-login boolean false` |

### 7.2 Installation entièrement automatique (à utiliser avec prudence)

> **Attention : avec ces lignes, le premier disque est effacé sans aucune question.** Une telle ISO ne doit jamais traîner sur une clé USB ou démarrer sur un poste qui n'est pas destiné à devenir le serveur. Nommez-la clairement (par exemple `…-AUTO-EFFACE-DISQUE.iso`).

```text
# Partitionnement automatique du premier disque, tout dans une partition
d-i partman-auto/method string regular
d-i partman-auto/choose_recipe select atomic
d-i partman-partitioning/confirm_write_new_label boolean true
d-i partman/choose_partition select finish
d-i partman/confirm boolean true
d-i partman/confirm_nooverwrite boolean true
d-i partman-lvm/device_remove_lvm boolean true
d-i partman-md/device_remove_md boolean true
# Disque de démarrage
d-i grub-installer/bootdev string default
# Comptes (hachés : mkpasswd -m sha-512, paquet whois)
d-i passwd/root-password-crypted password $6$...
d-i passwd/user-fullname string Administrateur
d-i passwd/username string admin-local
d-i passwd/user-password-crypted password $6$...
# Fin sans question
d-i finish-install/reboot_in_progress note
```

**Questions MCIE sans intervention** : copiez `reponses.cfg.exemple` en `reponses.cfg` (à côté de `construire-iso.sh`) et renseignez-le :

```text
TYPE=serveur          # ou : bureau
DOMAINE=inframcie.fr
HOTE=mail.inframcie.fr
MDP_ADMIN=Un-mot-de-passe-de-12-caracteres-minimum   # facultatif : sans cette ligne, admin / admin
EMAIL_LE=vous@gmail.com   # facultatif : certificat Let's Encrypt demandé au premier démarrage
```

`construire-iso.sh` le copie dans `/mcie/reponses.cfg` et `questions.sh` l'utilise au lieu de poser les questions (il faut au moins `DOMAINE` et `HOTE`). `MDP_ADMIN` est facultatif : s'il fait 12 caractères ou plus, il remplace le mot de passe initial `admin` (et le bouton « garder » est alors proposé à la première connexion) ; sinon le compte reste `admin` / `admin`. `EMAIL_LE` est facultatif : s'il est présent, le premier démarrage lance `mcie-configurer-domaine --email-le …` (certificat Let's Encrypt, webmail, zone DNS) ; sans lui, la commande est lancée avec `--sans-letsencrypt`.

### 7.3 Changer de version de l'application

1. Remplacez le dossier `mcie/mcie-mail-server-X.Y.Z/` par la nouvelle version (ou mettez à jour le dépôt).
2. Régénérez les guides si besoin (`python3 docs/outils/construire.py`) et copiez les PDF dans `guides/`.
3. Relancez `construire-iso.sh` : le numéro de version de l'ISO est lu dans `mcemail/core.py` (`VERSION = '…'`).

## 8. Tester l'ISO en machine virtuelle

Testez **les deux modes de démarrage** et **les deux installateurs** (graphique et texte) avant toute diffusion.

### 8.1 QEMU / KVM (Linux)

```bash
sudo apt-get install -y qemu-system-x86 qemu-utils ovmf
qemu-img create -f qcow2 disque.qcow2 40G
# BIOS
qemu-system-x86_64 -enable-kvm -m 4096 -smp 2 -cdrom mcie-mail-*.iso -drive file=disque.qcow2,if=virtio \
  -nic user,model=virtio-net-pci,hostfwd=tcp::10999-:10999 -boot d
# UEFI
cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
qemu-system-x86_64 -enable-kvm -m 4096 -smp 2 -machine q35 \
  -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file=vars.fd \
  -cdrom mcie-mail-*.iso -drive file=disque.qcow2,if=virtio -nic user,model=virtio-net-pci,hostfwd=tcp::10999-:10999
```

Après l'installation et le premier démarrage : `https://localhost:10999` sur la machine hôte.

### 8.1 ter Révision 11 : bureau graphique

La révision 11 ajoute, avec le type « bureau graphique » : le sous-menu **Applications › MCIE Mail** (MCIE Mail Server Administration, MCIE Webmail, Diagnostic, Guides), les icônes MCIE, les raccourcis *Administration* et *Webmail* sur le bureau et le **fond d'écran MCIE Mail** (dessiné par `docs/outils/theme_iso.py`, comme le menu de démarrage), aussi sur l'écran de connexion LightDM. Le tout est posé par la commande `mcie-bureau` (dossier `bureau/` de MCIE Mail Server), lancée par `install.sh` dès qu'un bureau est présent, puis par `bureau.sh` avec le nom définitif du serveur. À vérifier lors de la recette : menu Applications › MCIE Mail, double-clic sur les deux raccourcis (sans alerte de certificat), fond d'écran après la première ouverture de session.

### 8.1 bis Recette réelle de la révision 9 (13/12/2026)

L'ISO a été installée **sans aucune intervention** dans une machine virtuelle QEMU (Debian 13.x, 2 processeurs, 3 Go, disque 20 Go, type « serveur », domaine `exemple.fr`, serveur `mail.exemple.fr`). Résultats :

| Étape | Résultat |
|---|---|
| Installation Debian (partitionnement, système de base, GRUB) | OK, arrêt automatique en fin d'installation |
| Premier démarrage | écran de connexion « installation automatique en cours » puis « MCIE Mail Server est installé » avec les adresses du portail et du webmail |
| Services | `mc-email-admin`, `mcie-webmail`, `postfix`, `dovecot`, `rspamd`, `fail2ban` actifs ; pare-feu nftables désactivé par défaut (à activer dans « Pare-feu ») |
| Portail `:10999` | encadré « Premier accès » (admin / admin) ; après connexion, toute page renvoie vers « Première connexion » ; pas de bouton « garder » ; « admin » refusé ; nouveau mot de passe accepté → tableau de bord |
| Comptes | `alice@exemple.fr` et `bob@exemple.fr` créés depuis « Comptes » |
| Webmail `:10445` | connexion par adresse e-mail ; message d'Alice à Bob envoyé (« Message envoyé à bob@exemple.fr ») et reçu dans la Réception de Bob (Postfix → Dovecot LMTP, `status=sent`) |
| `--reparer` | 2 ERR attendus en machine de test : port 25 sortant bloqué, certificat auto-signé |

**Défaut corrigé par cette recette** (révision 9) : en révision 8, le service de premier démarrage refusait d'installer l'application quand aucun mot de passe admin n'était fourni (« Mot de passe admin absent : installation sans appliquer »), alors que l'ISO ne pose plus cette question. Il installe désormais toujours l'application et le webmail, avec le compte `admin` / `admin` à changer à la première connexion. Si votre serveur affiche encore ce message, terminez à la main : `cd /opt/mcie-installation/mcie-mail-server-2.5.1 && sudo sh install.sh` puis `sudo sh /opt/mcie-installation/mcie-webmail-1.0.1/install.sh`.

### 8.2 VirtualBox, VMware, Proxmox, Hyper-V

Voir le guide 1 § 3.3 (type de système, disque, réseau en **pont**). Pour tester l'UEFI : VirtualBox « Activer l'EFI » ; VMware « Firmware type : UEFI » ; Proxmox « BIOS : OVMF » avec un disque EFI ; Hyper-V génération 2 (modèle de démarrage sécurisé « Autorité de certification UEFI Microsoft »).

### 8.3 Grille de recette

![Menu attendu en BIOS](images/terminal/i04-menu-bios.png)

![Menu attendu en UEFI](images/terminal/i05-menu-uefi.png)


| ✔ | Test | Résultat attendu |
|---|---|---|
| ☐ | Démarrage BIOS | fond MCIE + Debian 13, menu « MCIE Mail {{VERSION}} - Debian 13 » (isolinux, illustration ci-dessus) |
| ☐ | Démarrage UEFI (Secure Boot actif) | même fond et même titre dans le menu GRUB |
| ☐ | Installateur graphique | bandeau MCIE Mail Server en haut de chaque écran |
| ☐ | Langue, clavier, fuseau | français, azerty, Europe/Paris sans question |
| ☐ | Questions MCIE | type (serveur / bureau), domaine, nom du serveur ; **aucune** question de mot de passe |
| ☐ | Partitionnement | demandé (version semi-automatique) |
| ☐ | Fin d'installation | aucun message d'erreur de `late_command` |
| ☐ | Premier démarrage | `/var/log/mcie-installation.log` se termine par « Installation terminée » |
| ☐ | Écran de connexion | adresse `https://IP:10999` affichée ; après connexion (console ou SSH), encadré `mcie-portail` |
| ☐ | Type bureau | Firefox s'ouvre sur le portail sans alerte ; icône « MCIE Mail Server Administration » sur le bureau ; `nmcli device status` : carte « connecté » |
| ☐ | Sécurité | `/root/.mcie` n'existe plus ; `grep -r mcie/password /var/log/installer` ne montre aucun mot de passe |
| ☐ | Interface | connexion `admin` / `admin` ; la page « Première connexion » oblige à changer le mot de passe (deux champs, œil, pas de bouton « garder ») ; « admin » refusé comme nouveau mot de passe |
| ☐ | Guides | présents dans `/usr/share/doc/mcie-mail-server` |
| ☐ | Webmail | `https://IP:10445` : connexion avec l'**adresse e-mail complète** et le mot de passe de la boîte |
| ☐ | Envoi entre deux boîtes | créez deux comptes (« Comptes ») ; un message envoyé depuis le webmail arrive dans la Réception de l'autre (`journalctl | grep "stored mail into mailbox"`) |
| ☐ | `sudo mc-email-admin --reparer` | tout est vert (hors DNS public et box en environnement de test) |

## 9. Graver ou copier l'ISO

| Outil | Système | Réglage |
|---|---|---|
| **Rufus** | Windows | « Écrire en mode Image DD » à la question ISOHybrid |
| **balenaEtcher** | Windows, macOS, Linux | aucun |
| **Ventoy** | Windows, Linux | copier le fichier .iso sur la clé ; si l'installateur ne retrouve pas le support, utilisez Rufus (DD) |
| **dd** | Linux, macOS | `sudo dd if=mcie-…iso of=/dev/sdX bs=4M status=progress oflag=sync` (vérifiez `/dev/sdX` avec `lsblk` : la clé est entièrement effacée) |
| **GNOME Disques** | Linux | « Restaurer l'image disque » |

## 10. Publier sur GitHub

Dépôt du projet : **[https://github.com/mcie-project/mcie-mail](https://github.com/mcie-project/mcie-mail)** (compte **mcie-project**) ; ISO dans les [Releases](https://github.com/mcie-project/mcie-mail/releases).


### 10.1 Organisation du dépôt « MCIE Mail »

Un seul dépôt réunit les deux applications, le kit ISO et la documentation :

```text
mcie-mail/
├── README.md                    présentation du projet MCIE Mail
├── mcie-mail-server/            application d'administration (mcemail/, install.sh, service, LISEZ-MOI.md)
├── mcie-webmail/                webmail des utilisateurs (mciewebmail/, install.sh, service, README.md)
├── iso/                         kit ISO : construire-iso.sh, preseed.cfg, mcie/*.sh, *.templates, theme/
├── docs/                        manuels et guides (md, html, pdf), images, outils de génération
├── .github/workflows/iso.yml    construction automatique de l'ISO MCIE Mail
└── .gitignore                   exclut les .iso et reponses.cfg
```

Depuis le dépôt, `sh iso/construire-iso.sh debian-13…iso` prend l'application dans `mcie-mail-server/`, le webmail dans `mcie-webmail/` et les guides dans `docs/pdf`, et produit **`mcie-mail-2.5.1-debian-13-amd64-netinst.iso`**. Le fichier `.gitignore` exclut les `.iso` : une ISO (800 Mo) ne se met **jamais** dans l'historique Git (limite GitHub : 100 Mo par fichier).

Première publication :

```bash
cd mcie-mail
git init && git add . && git commit -m "MCIE Mail 2.5.1 : MCIE Mail Server, MCIE Webmail, ISO Debian 13"
git branch -M main
git remote add origin https://github.com/mcie-project/mcie-mail.git
git push -u origin main
git tag v2.5.1 && git push --tags        # déclenche la construction de l'ISO et la Release
```

### 10.2 Construction automatique (GitHub Actions)

Le fichier `.github/workflows/iso.yml` fourni construit l'ISO à la demande (onglet **Actions › ISO › Run workflow**) et à chaque **étiquette** `v*` (ex. `git tag v2.5.1 && git push --tags`) :

```yaml
name: ISO
on:
  workflow_dispatch:
  push:
    tags: ['v*']
permissions:
  contents: write
jobs:
  iso:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - name: Outils
        run: sudo apt-get update && sudo apt-get install -y xorriso cpio gzip
      - name: ISO officielle Debian 13 (vérifiée)
        run: |
          BASE=https://cdimage.debian.org/debian-cd/current/amd64/iso-cd
          curl -fsSLO $BASE/SHA256SUMS
          ISO=$(awk '/-amd64-netinst\.iso$/ && !/debian-edu|debian-mac/ {print $2; exit}' SHA256SUMS)
          curl -fsSLO $BASE/$ISO
          grep " $ISO\$" SHA256SUMS | sha256sum -c -
          echo "ISO=$ISO" >> "$GITHUB_ENV"
      - name: Construction
        run: sh iso/construire-iso.sh "$ISO"
      - name: Artefact (30 jours)
        uses: actions/upload-artifact@v4
        with:
          name: mcie-mail-iso
          path: mcie-mail-*.iso*
          compression-level: 0
      - name: Version publiée (étiquette v*)
        if: startsWith(github.ref, 'refs/tags/v')
        uses: softprops/action-gh-release@v2
        with:
          files: mcie-mail-*.iso*
```

Les fichiers d'une **Release** GitHub peuvent dépasser 100 Mo (jusqu'à 2 Go chacun) : c'est le bon endroit pour distribuer l'ISO et son `.sha256`.

### 10.3 Publier une version

1. Mettez à jour `VERSION` dans `mcie-mail-server/mcemail/core.py` (et `mcie-webmail/mciewebmail/__init__.py`) et les historiques.
2. Régénérez les guides : `python3 docs/outils/schemas.py && python3 docs/outils/construire.py`.
3. `git commit -am "Version 2.5.1" && git tag v2.5.1 && git push && git push --tags`.
4. GitHub Actions construit l'ISO et l'attache à la Release `v2.5.1`. Ajoutez les notes de version et les PDF.

## 11. Dépannage de la construction

| Message ou symptôme | Cause | Solution |
|---|---|---|
| `Commande manquante : xorriso` | outil absent | `sudo apt-get install xorriso cpio gzip` |
| `xorriso : NOTE : -return_with SORRY 32 triggered by problem severity FAILURE` avec « Cannot refer by isohybrid MBR to data outside of ISO 9660 filesystem » | ancienne révision du kit (toute l'arborescence était remplacée, y compris `isolinux.bin` et `efi.img`) | décompresser le kit à jour dans un **dossier vide** : la première ligne doit afficher « révision 8 » ; les méthodes 2 et 3 prennent le relais (§ 4.6) ; sinon, transmettre le fichier `SORTIE.log` |
| `gpg` : « Pas de clef publique » | clé de signature Debian non importée | § 4.3, méthode 1 (`debian-keyring` + `gpgv`) ou méthode 2 (`--recv-keys`) |
| `Ce n'est pas une ISO Debian amd64` | mauvaise ISO (live, arm64, DVD d'une autre distribution) | prendre `debian-13.x.y-amd64-netinst.iso` |
| `Application introuvable` | dossier `mcie/mcie-mail-server-*` absent et pas de `../mcie-mail-server` | décompresser le kit complet, ou lancer depuis `iso/` dans le dépôt |
| L'installateur pose toutes les questions (anglais, qwerty) | preseed non lu : initrd non modifié ou ISO d'origine utilisée | vérifier § 4.5 ; reconstruire |
| Les questions MCIE n'apparaissent pas | `partman/early_command` remplacé par une personnalisation | garder `sh /cdrom/mcie/questions.sh` dans `preseed.cfg` |
| « Impossible de monter le CD » avec Ventoy | mode de démarrage de Ventoy | copier l'ISO avec Rufus (mode DD) ou balenaEtcher |
| Ne démarre pas en UEFI | ISO copiée sur la clé comme un simple fichier, ou image EFI non rejouée | utiliser une ISO construite par le script (pas de `genisoimage` maison), outil de copie en mode image |
| Refus Secure Boot sur Hyper-V | modèle « Microsoft Windows » | choisir « Autorité de certification UEFI Microsoft » |
| Premier démarrage : installation non terminée | pas d'accès Internet (miroir, DNS) | vérifier le réseau ; nouvel essai au redémarrage, ou `sudo sh /opt/mcie-installation/mcie-mail-server-*/install.sh` |
| « Vérifier l'intégrité du CD » échoue dans l'installateur | support mal copié ou clé défectueuse | contrôler le `.sha256` de l'ISO, recopier la clé (les fichiers isolinux, modifiés, sont volontairement exclus de `md5sum.txt`) |

## 12. Référence de `construire-iso.sh`

```text
sh construire-iso.sh [--bureau] ISO-OFFICIELLE [ISO-DE-SORTIE]

  --bureau         « bureau graphique Xfce » proposé par défaut à la question « Type d'installation » (§ 4 ter)

  ISO-OFFICIELLE   debian-13.x.y-amd64-netinst.iso (obligatoire)
  ISO-DE-SORTIE    par défaut : mcie-mail-VERSION-debian-13-amd64-netinst.iso
                   (+ fichier .sha256 à côté)

Étapes : extraction (xorriso -osirrox) · preseed.cfg concaténé à chaque initrd.gz de /install.amd ·
bandeau MCIE dans l'initrd gtk · copie de l'application, des scripts et des guides dans /mcie ·
fonds MCIE et titres des menus isolinux et GRUB ·
md5sum.txt · reconstruction en 3 méthodes (§ 4.6 ; MCIE_METHODE=1|2|3 pour en forcer une) ;
contrôle des 2 images d'amorçage ; en cas d'échec : journal complet dans SORTIE.log ;
nom de volume MCIE_MAIL_DEB13.
```

Le dossier de travail temporaire (`mktemp -d`) est supprimé automatiquement, même en cas d'erreur.
