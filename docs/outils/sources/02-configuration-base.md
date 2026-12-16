---
titre: Guide de configuration de base
sous_titre: Le serveur Debian 13, en ligne de commande ou en mode graphique — adresse IP fixe, nom, DNS, heure, sudo, SSH, mises à jour et mise en réseau local
numero: 2
couverture: 26-config-base-etapes.svg
---

# Guide de configuration de base (ligne de commande et mode graphique)

Avec le type d'installation **« Serveur en ligne de commande »**, le serveur n'a **pas d'interface graphique** : tout se fait en ligne de commande, sur la console (écran et clavier du serveur, ou fenêtre de la machine virtuelle), puis à distance en SSH. Ce guide donne, dans l'ordre, **toutes** les commandes pour mettre le serveur sur le réseau local avec une adresse fixe, lui donner son nom définitif et le rendre administrable depuis votre PC. Sans ces réglages, les redirections de la box, le DNS et les clients de messagerie ne peuvent pas fonctionner.

Avec le type **« Bureau graphique Xfce »**, tout ce guide reste valable dans un terminal (menu **Applications › Système › Terminal Xfce**), et l'adresse IP peut en plus se régler **à la souris** (§ 6.1).

![Les étapes de la configuration de base](images/26-config-base-etapes.svg)

> **Le plus simple : l'assistant `sudo mcie-config`** règle en menus l'adresse IP fixe, les DNS, le nom, la messagerie, l'annuaire et l'administrateur (guide 9). Ce guide-ci explique ce que l'assistant fait et comment le faire **à la main**, en ligne de commande ou en mode graphique.

## 1. Avant de commencer : le plan d'adressage

Remplissez ce tableau **avant** de toucher au serveur. Toutes les commandes de ce guide utilisent les valeurs d'exemple de la colonne de droite : remplacez-les par les vôtres.

| Information | Où la trouver | Exemple utilisé dans ce guide |
|---|---|---|
| Réseau local et masque | interface de la box (« Réseau local », « LAN ») | `192.168.1.0/24` (masque `255.255.255.0`) |
| Passerelle (adresse de la box ou du routeur) | idem, ou `ip route` sur un PC Linux, `ipconfig` sous Windows (« Passerelle par défaut ») | `192.168.1.254` (Freebox) — `192.168.1.1` (Livebox, SFR), `192.168.1.254` (Bbox), `192.168.0.1` (TP-Link) |
| Plage DHCP de la box | réglages DHCP de la box | `192.168.1.100` à `192.168.1.200` |
| **Adresse fixe du serveur** | à choisir **hors** de la plage DHCP, non utilisée (`ping` sans réponse) | `192.168.1.20` |
| Serveurs DNS | la box, puis un DNS public de secours | `192.168.1.254` et `1.1.1.1` |
| Nom court du serveur | votre choix | `mail` |
| Domaine | votre domaine de messagerie | `exemple.fr` → nom complet `mail.exemple.fr` |
| Utilisateur d'administration | créé pendant l'installation | `serge` |

![Plan d'adressage du réseau local](images/28-plan-adressage.svg)

> **Une adresse = une seule machine.** Si une autre machine (une VM de test démarrée sur la même ISO, un NAS, une imprimante) utilise déjà l'adresse choisie, les deux machines deviennent injoignables par intermittence. Vérifiez avant : `ping -c 3 192.168.1.20` doit **échouer** depuis un PC du réseau, et arrêtez les VM de test qui reprendraient la même adresse.

## 2. Se connecter et devenir administrateur

### 2.1 Sur la console

**Version bureau (Xfce)** : ouvrez un terminal par **Ctrl+Alt+T** ou **Applications › Système › Émulateur de terminal** ; l'adresse IP se règle aussi à la souris, si l'icône réseau est présente en haut à droite : clic droit › **Modifier les connexions** › votre connexion › onglet **Paramètres IPv4** › Méthode **Manuelle** (§ 6).

Connectez-vous avec **votre utilisateur** (pas root). L'invite ressemble à `serge@mail:~$`. Le `$` signifie « utilisateur normal », `#` signifie « root ».

| Action | Clavier |
|---|---|
| Copier / coller dans un terminal graphique | **Ctrl+Maj+C** / **Ctrl+Maj+V** |
| Coller dans la console texte d'une VM VMware | impossible sans les VMware Tools : passez en **SSH** dès que possible (§ 9) |
| Rappeler une commande | flèche ↑ |
| Compléter un nom de fichier | **Tab** |
| Interrompre une commande | **Ctrl+C** |

### 2.2 `sudo`

```bash
sudo -v          # demande votre mot de passe ; aucun message = vous êtes administrateur
```

Si la réponse est « *serge n'apparaît pas dans le fichier sudoers* » (cas où un mot de passe root a été défini pendant l'installation) :

```bash
su -                         # mot de passe de root
apt-get install -y sudo
usermod -aG sudo serge       # remplacez serge par votre utilisateur
exit                         # puis déconnectez-vous et reconnectez-vous (le groupe est pris en compte à la connexion)
```

### 2.3 Éditer un fichier avec `nano`

```bash
sudo nano /etc/hosts
```

| Action dans nano | Touche |
|---|---|
| Enregistrer | **Ctrl+O** puis **Entrée** |
| Quitter | **Ctrl+X** |
| Rechercher | **Ctrl+W** |
| Couper / coller une ligne | **Ctrl+K** / **Ctrl+U** |

## 3. Clavier, langue et fuseau horaire

L'ISO MCIE règle tout en français. Sur une installation faite autrement :

```bash
sudo dpkg-reconfigure keyboard-configuration    # Français, AZERTY ; puis :
sudo setupcon                                     # applique le clavier à la console
sudo dpkg-reconfigure locales                     # cocher fr_FR.UTF-8, langue par défaut fr_FR.UTF-8
sudo timedatectl set-timezone Europe/Paris
timedatectl                                       # « System clock synchronized: yes » et « NTP service: active »
```

Si `NTP service` n'est pas actif : `sudo apt-get install -y systemd-timesyncd && sudo timedatectl set-ntp true`. **L'heure doit être juste** : certificats TLS, double authentification (codes TOTP) et signatures DKIM en dépendent.

## 4. Identifier la carte réseau et l'outil qui la gère

```bash
ip -br link        # noms des cartes : ens33 / ens160 (VMware), ens18 (Proxmox), enp0s3 (VirtualBox), eth0 (Hyper-V)
ip -br addr        # adresses actuelles
ip route           # « default via … » = la passerelle
systemctl is-active NetworkManager    # active = NetworkManager ; inactive = ifupdown (/etc/network/interfaces)
```

![Quel outil configure l'adresse IP ?](images/27-ip-fixe-choix.svg)

| Résultat | Cas | Méthode |
|---|---|---|
| `inactive` | type « Serveur en ligne de commande » (cas normal) | **§ 5 — ifupdown**, fichier `/etc/network/interfaces` |
| `active` | type « Bureau graphique Xfce » (ou Debian avec GNOME, KDE…) | **§ 6 — NetworkManager** : à la souris (6.1), en menus texte (6.2) ou en commandes (6.3) |

![Identifier la carte réseau](images/terminal/t01-carte-reseau.png)

![Qui gère la carte réseau : ifupdown ou NetworkManager ?](images/terminal/t14-ip-sans-bureau.png)

> N'utilisez **qu'une seule** méthode : une carte déclarée dans `/etc/network/interfaces` est ignorée par NetworkManager, et inversement.

## 5. Adresse IP fixe avec ifupdown (serveur sans bureau)

**Faites ce paragraphe sur la console**, pas en SSH : la connexion SSH est coupée au changement d'adresse.

1. Sauvegardez puis ouvrez le fichier :

```bash
sudo cp /etc/network/interfaces /etc/network/interfaces.avant-ip-fixe
sudo nano /etc/network/interfaces
```

2. Remplacez le bloc de votre carte (souvent `allow-hotplug ens33` et `iface ens33 inet dhcp`) par :

```text
# Carte principale : adresse fixe
auto ens33
iface ens33 inet static
    address 192.168.1.20/24
    gateway 192.168.1.254
```

Laissez intactes les lignes `source /etc/network/interfaces.d/*` et le bloc `lo`. Gardez le **nom exact** de votre carte (§ 4).

3. Serveurs DNS : sans le paquet `resolvconf`, la ligne `dns-nameservers` est **ignorée**. Écrivez directement le fichier :

```bash
sudo nano /etc/resolv.conf
```

```text
search exemple.fr
nameserver 192.168.1.254
nameserver 1.1.1.1
```

4. Appliquez et vérifiez :

```bash
sudo systemctl restart networking
ip -br addr show ens33         # doit afficher 192.168.1.20/24
ip route                       # default via 192.168.1.254
```

![Adresse fixe avec ifupdown : résultat](images/terminal/t02-interfaces.png)

En cas d'erreur (`Job for networking.service failed`) : `journalctl -u networking -e` montre la ligne fautive ; corrigez ou remettez la sauvegarde (`sudo cp /etc/network/interfaces.avant-ip-fixe /etc/network/interfaces`).

## 6. Adresse IP fixe avec NetworkManager (Debian avec bureau graphique)

Sur une installation « Bureau graphique Xfce », la carte réseau est gérée par **NetworkManager**. Trois façons d'arriver au même résultat ; choisissez-en **une**.

| Méthode | Outil | Pour qui |
|---|---|---|
| **6.1 À la souris** | icône réseau › « Modifier les connexions… » (`nm-connection-editor`) | devant l'écran du serveur, sans commande |
| **6.2 Menus texte** | `sudo nmtui` | console ou SSH, au clavier |
| **6.3 Commandes** | `nmcli` | scripts, documentation, SSH |

> **Avant tout** : si vous travaillez en SSH, faites plutôt le changement sur l'écran du serveur. La connexion SSH est coupée quand l'adresse change ; reconnectez-vous ensuite à la **nouvelle** adresse.

### 6.1 En mode graphique (Xfce)

![Le menu réseau du tableau de bord Xfce](images/terminal/g02-menu-reseau.png)

1. Ouvrez la session sur le bureau, puis cliquez sur l'**icône réseau** en haut à droite du tableau de bord (deux flèches ou un câble).
2. Choisissez **« Modifier les connexions… »**. La fenêtre **Connexions réseau** s'ouvre (on peut aussi taper `nm-connection-editor` dans un terminal, ou passer par **Applications › Paramètres › Configuration réseau avancée**).
3. Double-cliquez sur **« Connexion filaire 1 »** (le nom peut être « Wired connection 1 »).
4. Réglez l'onglet **Paramètres IPv4** comme sur l'illustration ci-dessous, puis cliquez sur **Enregistrer**.

![Paramètres IPv4 : adresse fixe en mode graphique](images/terminal/g03-ipv4-manuel.png)

| Repère | Champ | Valeur (exemple, à adapter au plan d'adressage du § 1) |
|---|---|---|
| 1 | onglet | **Paramètres IPv4** |
| 2 | **Méthode** | **Manuel** (au lieu de « Automatique (DHCP) ») |
| 3 | **Ajouter**, puis Adresse / Masque / Passerelle | `192.168.1.20` / `24` (ou `255.255.255.0`) / `192.168.1.254` |
| 4 | **Serveurs DNS** | `192.168.1.254, 1.1.1.1` (séparés par une virgule) ; Domaines de recherche : `exemple.fr` |
| 5 | **Enregistrer** | ferme la fenêtre ; saisissez votre mot de passe si demandé |

5. Appliquez : icône réseau › **Déconnecter**, puis cliquez à nouveau sur **Connexion filaire 1** (ou redémarrez le serveur).
6. Vérifiez dans un terminal :

```bash
ip -br addr        # la carte doit afficher 192.168.1.20/24
ip route           # default via 192.168.1.254
ping -c 3 deb.debian.org
```

**« Appareil non géré »** (*unmanaged*) dans le menu réseau : la carte est encore déclarée dans `/etc/network/interfaces`, donc NetworkManager n'y touche pas. L'ISO MCIE corrige cela automatiquement au premier démarrage (copie de sauvegarde : `/etc/network/interfaces.avant-mcie`). À la main :

```bash
sudo cp /etc/network/interfaces /etc/network/interfaces.sauve
sudo nano /etc/network/interfaces      # mettez un « # » devant « allow-hotplug ens33 » et « iface ens33 inet dhcp »
sudo systemctl restart NetworkManager
nmcli device status                    # ens33 doit être « connecté »
```

> Quand NetworkManager reprend la carte, la box peut lui donner une **autre adresse DHCP** au démarrage suivant : c'est une raison de plus pour fixer l'adresse tout de suite.

### 6.2 En menus texte : `nmtui`

```bash
sudo nmtui
```

1. **Modifier une connexion** › choisissez **Connexion filaire 1** › **Modifier…**
2. **CONFIGURATION IPv4** : passez de `<Automatique>` à **`<Manuel>`**, puis **`<Afficher>`**.
3. **Adresses** : `192.168.1.20/24` · **Passerelle** : `192.168.1.254` · **Serveurs DNS** : `192.168.1.254` puis `<Ajouter...>` `1.1.1.1` · **Domaines de recherche** : `exemple.fr`.
4. Descendez jusqu'à **`<Valider>`** (touche **Tab** pour passer d'un champ à l'autre, **Entrée** pour valider).
5. Retour au menu : **Activer une connexion** › sélectionnez la connexion › **Désactiver** puis **Activer** › **Quitter**.

![nmtui : adresse fixe en menus texte](images/terminal/t13-nmtui.png)

### 6.3 En commandes : `nmcli`

```bash
nmcli -t -f NAME,DEVICE connection show          # nom de la connexion, ex. « Connexion filaire 1 » ou « Wired connection 1 »
C="Connexion filaire 1"                          # adaptez
sudo nmcli connection modify "$C" ipv4.method manual \
     ipv4.addresses 192.168.1.20/24 ipv4.gateway 192.168.1.254 \
     ipv4.dns "192.168.1.254 1.1.1.1" ipv4.dns-search exemple.fr
sudo nmcli connection up "$C"
nmcli device show | grep -E 'IP4.(ADDRESS|GATEWAY|DNS)'
```

![Adresse fixe avec NetworkManager](images/terminal/t03-nmcli.png)

Revenir au DHCP : `sudo nmcli connection modify "$C" ipv4.method auto ipv4.addresses "" ipv4.gateway "" ipv4.dns "" && sudo nmcli connection up "$C"`.

### 6.4 Récapitulatif : les trois cas

| | Serveur en ligne de commande | Bureau graphique Xfce |
|---|---|---|
| Outil qui gère la carte | ifupdown (`networking`) | NetworkManager |
| Fichier ou outil à utiliser | `/etc/network/interfaces` + `/etc/resolv.conf` | fenêtre **Connexions réseau**, `nmtui` ou `nmcli` |
| Appliquer | `sudo systemctl restart networking` | Déconnecter / reconnecter, ou `nmcli connection up` |
| Vérifier | `ip -br addr`, `ip route`, `ping` | les mêmes commandes |

> Variante sans toucher au serveur : laissez-le en DHCP et créez un **bail statique** dans la box (guide 4, § 2) : la box lui donne toujours la même adresse. Pratique en TP ; pour un serveur de production, l'adresse fixe sur le serveur reste plus sûre (elle ne dépend pas de la box).

## 7. Nom du serveur : `hostname` et `/etc/hosts`

Postfix se présente aux autres serveurs avec ce nom : il doit être le **nom complet** publié dans le DNS (`mail.exemple.fr`).

```bash
sudo hostnamectl set-hostname mail
sudo nano /etc/hosts
```

```text
127.0.0.1       localhost
192.168.1.20    mail.exemple.fr mail

# Lignes IPv6 d'origine (à garder)
::1     localhost ip6-localhost ip6-loopback
ff02::1 ip6-allnodes
ff02::2 ip6-allrouters
```

Supprimez (ou remplacez) l'ancienne ligne `127.0.1.1 …`. Vérifiez :

![Nom complet du serveur](images/terminal/t04-nom.png)


```bash
hostname        # mail
hostname -f     # mail.exemple.fr   ← indispensable
```

## 8. Dépôts Debian et mises à jour

```bash
cat /etc/apt/sources.list /etc/apt/sources.list.d/*.sources 2>/dev/null
```

Il faut au moins `trixie`, `trixie-updates` et `trixie-security`, et **aucune** ligne `deb cdrom:` active (mettez un `#` devant si elle existe : sinon `apt` réclame le CD). Avec APT 3 (Debian 13), `sudo apt modernize-sources` convertit l'ancien format au nouveau (facultatif).

```bash
sudo apt-get update
sudo apt-get full-upgrade -y
sudo apt-get install -y curl wget unzip nano htop ca-certificates bind9-dnsutils
```

Mises à jour de sécurité automatiques (recommandé) :

```bash
sudo apt-get install -y unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades     # répondre Oui
```

## 9. Accès à distance en SSH

```bash
sudo apt-get install -y openssh-server
systemctl status ssh --no-pager            # active (running)
```

Depuis le PC d'administration (Windows 10/11 : **PowerShell** ou **Terminal** ; macOS / Linux : Terminal) :

```powershell
ssh serge@192.168.1.20          # la première fois, répondre « yes » à l'empreinte
```

**Clé SSH (plus sûr et plus pratique que le mot de passe)** — sur le PC Windows :

```powershell
ssh-keygen -t ed25519            # Entrée trois fois (ou une phrase de passe)
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh serge@192.168.1.20 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
ssh serge@192.168.1.20           # ne demande plus de mot de passe
```

![Connexion SSH depuis Windows](images/terminal/t06-ssh-windows.png)

Une fois la clé testée, vous pouvez interdire les mots de passe : `sudo nano /etc/ssh/sshd_config.d/90-mcie.conf` avec `PasswordAuthentication no`, puis `sudo systemctl reload ssh`. La connexion directe de **root** en SSH est déjà refusée par défaut (`PermitRootLogin prohibit-password`).

**Copier des fichiers** du PC vers le serveur :

| Outil | Commande / usage |
|---|---|
| `scp` (PowerShell) | `scp .\mcie-mail-server-2.5.2-debian13.zip serge@192.168.1.20:~/` |
| WinSCP / FileZilla (SFTP) | hôte `192.168.1.20`, port 22, votre utilisateur |
| Dossier du NAS | monté sur le serveur ou ouvert dans Fichiers (Debian avec bureau) |

> Le port **22 n'est jamais redirigé** sur la box : l'administration SSH se fait depuis le réseau local (ou par VPN).

## 10. Machines virtuelles : réglages indispensables

| Point | Réglage |
|---|---|
| Carte réseau | **Pont / Bridged** (guide 1, § 3.3) : la VM est sur le réseau de la box |
| Outils invités | `sudo apt-get install -y open-vm-tools` (VMware ; `open-vm-tools-desktop` avec bureau), `qemu-guest-agent` (Proxmox, cocher aussi « QEMU Guest Agent » dans les options de la VM) ; VirtualBox : Additions invitées depuis le menu Périphériques (facultatif) |
| Adresse MAC | ne copiez pas une VM sans régénérer sa MAC (VMware : Paramètres › Carte réseau › Avancé › Générer) |
| Clonage | après un clone : nouvelle IP (§ 5/6), nouveau nom (§ 7) et `sudo rm /etc/ssh/ssh_host_* && sudo dpkg-reconfigure openssh-server` |
| VM de test | ne démarrez pas une VM de test avec la **même IP** que le serveur réel (arrêtez l'une des deux) |
| Console VMware | le copier-coller vers la console texte ne fonctionne pas : utilisez SSH (§ 9) |

## 11. Pare-feu : laisser faire MCIE Mail Server

N'installez **ni ufw ni firewalld** : l'application gère elle-même `nftables` (sa propre table) et `fail2ban`. Avant l'installation de l'application, aucun port n'est filtré ; après, seuls les ports configurés sont ouverts. Pour voir les ports en écoute : `sudo ss -ltnp`.

## 12. Vérifications finales (à faire dans l'ordre)

| # | Commande | Résultat attendu | Si ça échoue |
|---|---|---|---|
| 1 | `ip -br addr` | `192.168.1.20/24` sur la carte | § 5 ou § 6 |
| 2 | `ip route` | `default via 192.168.1.254` | passerelle mal saisie |
| 3 | `ping -c 3 192.168.1.254` | 0 % de perte | câble, mode Pont de la VM, mauvais réseau |
| 4 | `ping -c 3 1.1.1.1` | 0 % de perte | passerelle, box sans Internet |
| 5 | `ping -c 3 deb.debian.org` | réponses | **DNS** : `/etc/resolv.conf` (§ 5, étape 3) ou `ipv4.dns` (§ 6) |
| 6 | `hostname -f` | `mail.exemple.fr` | § 7 |
| 7 | `timedatectl` | synchronisée, Europe/Paris | § 3 |
| 8 | `sudo apt-get update` | aucune erreur | § 8 (ligne cdrom, DNS) |
| 9 | `curl -4 -s ifconfig.me` | votre IP publique (à noter pour le DNS) | accès Internet |
| 10 | depuis le PC : `ssh serge@192.168.1.20` | connexion | § 9, pare-feu Windows sortant, mauvaise IP |
| 11 | depuis le PC : `ping 192.168.1.20` (après un redémarrage du serveur) | réponses | l'adresse n'est pas permanente : § 5/6 |

![Vérifications réseau, heure et dépôts](images/terminal/t05-verifications.png)

Redémarrez une fois (`sudo reboot`) et refaites les tests 1, 6 et 10 : les réglages doivent survivre au redémarrage.

## 13. Installer MCIE Mail Server ensuite

Si le serveur a été installé avec l'ISO MCIE, l'application est déjà en place (guide 1, § 3.5) : après un changement d'adresse, relancez simplement `sudo mc-email-admin --reparer`. Sinon :

```bash
cd ~ && unzip -o mcie-mail-server-{{VERSION}}-debian13.zip && cd mcie-mail-server-{{VERSION}}
sudo sh install.sh --domaine exemple.fr --hostname mail.exemple.fr
```

Pour **mail.inframcie.fr**, la commande `sudo mcie-configurer-domaine --email-le vous@gmail.com` fait d'un coup le nom de la machine (`hostname`, `/etc/hosts`, § 7), le domaine, « Appliquer », le certificat Let's Encrypt et le webmail (guide 9, § 12.1).

Puis, depuis le PC : `https://192.168.1.20:10999` (identifiant `admin`). La suite : redirections de la box (guide 4), DNS public et local (guide 5).

## 14. Aide-mémoire des commandes

| Besoin | Commande |
|---|---|
| Adresse, passerelle, DNS | `ip -br a` · `ip r` · `cat /etc/resolv.conf` |
| Tester un port d'une autre machine | `nc -vz 192.168.1.254 80` (paquet `netcat-openbsd`) |
| Ports ouverts sur le serveur | `sudo ss -ltnp` |
| Journal du système | `journalctl -e` · `journalctl -u networking -e` |
| Espace disque, mémoire | `df -h` · `free -h` |
| Services | `systemctl status NOM` · `sudo systemctl restart NOM` |
| Redémarrer / éteindre | `sudo reboot` · `sudo poweroff` |
| Version de Debian | `cat /etc/debian_version` · `cat /etc/os-release` |
| Qui est connecté | `who` · `last -n 10` |
| Diagnostic MCIE | `sudo mc-email-admin --diagnostic` · `sudo mc-email-admin --reparer` |
