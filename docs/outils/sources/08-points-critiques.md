---
titre: Guide des points critiques
sous_titre: Les blocages réellement rencontrés, du kit ISO à la délivrabilité — symptôme, cause, solution
numero: 8
couverture: 29-points-critiques.svg
---

# Guide des points critiques

Ce guide rassemble les **blocages réellement rencontrés** pendant la mise au point de MCIE Mail Server et de son ISO, avec pour chacun le symptôme exact, la cause et la solution. Commencez ici quand « ça ne marche pas » : la plupart des problèmes viennent d'un des points ci-dessous.

![Carte des points critiques](images/29-points-critiques.svg)

## 1. Les trois réflexes

1. **Vérifier ce qui tourne vraiment** : la version du kit ou de l'application (`head -40 construire-iso.sh | grep révision`, `mc-email-admin --version`, version en bas à gauche de l'interface après **Ctrl+F5**). Un ancien fichier dans un ancien dossier est la première cause d'échec.
2. **Travailler dans un dossier vide** : décompressez chaque nouvelle version dans un nouveau dossier, supprimez les anciens kits.
3. **Lire le journal complet**, pas seulement la dernière ligne : `…iso.log` pour l'ISO, `/var/log/mcie-installation.log` au premier démarrage, `sudo mc-email-admin --reparer` pour la messagerie.

## 2. Fabrication de l'ISO

| Symptôme | Cause | Solution |
|---|---|---|
| `libisofs: FAILURE : Cannot refer by isohybrid MBR to data outside of ISO 9660 filesystem` puis `-return_with SORRY 32` et « ISO non créée » | **ancien script** : il remplaçait toute l'arborescence de l'ISO, y compris `isolinux.bin` et `efi.img` désignés par le MBR hybride et la GPT | kit **révision 8** (3 méthodes de construction), décompressé dans un **dossier vide** ; la 1ʳᵉ ligne affichée doit contenir « révision 5 » ; ou `fabriquer-iso-sur-mail.sh` (autonome) |
| Le même message après « mise à jour » du kit | l'ancien `construire-iso.sh` est encore lancé (autre dossier, autre kit — par exemple `CREER-ISO.cmd` / `mc-email-iso-debian13`, ou `mcie-iso-kit-2.5.2`) | supprimer les anciens kits ; vérifier `sha256sum construire-iso.sh` ; un seul kit : `mcie-mail-server-iso-kit-2.5.2` |
| `ERREUR : …mcie-mail-server-iso-kit-2.5.2.zip introuvable` | le script séparé attend le zip à côté de lui | utiliser `fabriquer-iso-sur-mail.sh` **autonome** (kit inclus, ~2,3 Mo) |
| `gpg : Impossible de vérifier la signature : Pas de clef publique` | clé de signature des CD Debian non importée | `sudo apt-get install debian-keyring` puis `gpgv --keyring /usr/share/keyrings/debian-role-keys.pgp SHA256SUMS.sign SHA256SUMS` (guide 7, § 4.3) |
| Téléchargement de l'ISO Debian impossible (403, proxy, pas d'Internet) | réseau filtré | télécharger l'ISO ailleurs et la copier ; dans une VM : le script copie le lecteur CD s'il contient la bonne ISO (contrôle SHA256) |
| Sous Windows : `$'\r': command not found`, `bad interpreter` | fins de ligne Windows (CRLF) dans les scripts | `sed -i 's/\r$//' *.sh` ou `dos2unix` ; ne pas éditer les scripts avec le Bloc-notes |
| WSL très lent, droits bizarres | travail dans `/mnt/c/...` | copier le kit dans `~` (système de fichiers Linux) |
| L'ISO ne démarre pas en UEFI depuis la clé | clé faite en « mode ISO » par Rufus, ou Ventoy | Rufus en **mode Image DD**, ou balenaEtcher |
| Installation : toutes les questions en anglais, clavier QWERTY | ISO officielle utilisée au lieu de l'ISO MCIE, ou initrd non modifié | vérifier le titre du menu (« MCIE Mail - Debian 13 ») |

## 3. Installation et premier démarrage

| Symptôme | Cause | Solution |
|---|---|---|
| Quel mot de passe pour le portail ? | l'installateur n'en demande plus | identifiant `admin`, mot de passe initial `admin` ; à changer à la première connexion |
| Le portail refuse le nouveau mot de passe | moins de 12 caractères, saisies différentes, ou trop simple (`admin`…) | 12 caractères minimum, deux fois le même |
| Mot de passe admin perdu | — | `sudo mc-email-admin --mot-de-passe-defaut` puis connexion `admin` / `admin` |
| Écran : « installation non terminée (essai 1/3) » | pas d'Internet au premier démarrage (DNS, câble, VM en NAT mal réglé) | corriger le réseau (guide 2, § 12) puis `sudo reboot` ; ou `sudo sh /opt/mcie-installation/mcie-mail-server-*/install.sh` |
| Disque effacé sans question | ISO de **test** entièrement automatique (`reponses.cfg` + partitionnement automatique) démarrée sur la mauvaise machine | réserver ces ISO aux VM, les nommer « AUTO-EFFACE-DISQUE » |
| Deux machines « se battent » pour la même adresse, coupures aléatoires | VM de test avec la même IP fixe que le serveur réel | arrêter l'une des deux ; contrôle `arping` de l'application |
| Impossible de coller une commande dans la console de la VM | console VMware sans outils invités | `sudo apt-get install open-vm-tools`, ou passer en **SSH** (guide 2, § 9) |
| Type bureau : Firefox affiche « La connexion a échoué » à l'ouverture de session | le premier démarrage installe encore l'application | patienter (5 à 15 min), **F5** ; suivi : `sudo tail -f /var/log/mcie-installation.log` |
| Navigateur : `MOZILLA_PKIX_ERROR_CA_CERT_USED_AS_END_ENTITY` ou alerte de sécurité | certificat auto-signé de type « autorité » (type serveur), ou autorité locale non importée sur ce PC | version bureau : déjà réglé ; autre PC : importer `mcie-ca.crt` (Windows : `certlm.msc` › Autorités de certification racines de confiance › Importer ; Firefox : Paramètres › Vie privée et sécurité › Certificats › Afficher les certificats › Autorités › Importer) ; ou certificat Let's Encrypt (guide 5, § 8) |
| Type bureau très lente, installation interminable | 2 Go de RAM, disque trop petit, connexion lente (≈ 1,5 Go téléchargés) | 4 Go de RAM, 25 Go de disque ; ou type serveur |
| On voulait un bureau graphique et l'on obtient une console (ou l'inverse) | réponse à la question « Type d'installation » ; `TYPE=` de `reponses.cfg` ou `mcie_type=` prioritaires | réinstaller en choisissant l'autre type ; ou, sur le système installé : `sudo apt-get install task-xfce-desktop firefox-esr-l10n-fr` puis `sudo sh /opt/mcie-installation/bureau.sh bureau` |
| Pas de fond MCIE au menu de démarrage, menu Debian d'origine | ISO fabriquée avec un kit antérieur à la révision 8, ou dossier `mcie/theme` absent | refaire l'ISO avec le kit révision 8 (guide 7, § 4 quater) |
| Journal du premier démarrage : « Mot de passe admin absent : installation sans appliquer », portail et webmail absents (`Unit mcie-webmail.service could not be found`) | ISO fabriquée avec le kit **révision 8** (défaut corrigé en révision 9) | `cd /opt/mcie-installation/mcie-mail-server-2.5.2 && sudo sh install.sh` puis `sudo sh /opt/mcie-installation/mcie-webmail-1.0.2/install.sh` (compte `admin` / `admin`) ; refaire l'ISO avec la révision 9 |
| Xfce : « Lanceur d'application non fiable » au double-clic sur l'icône du bureau | protection d'Xfce pour les raccourcis posés par un script | cliquer **Marquer comme exécutable** (une fois) ; le raccourci est normalement marqué de confiance à l'ouverture de session |
| Serveur en ligne de commande : où est l'adresse du portail ? | pas de bureau, donc pas d'icône | écran de connexion de la console, encadré à chaque connexion, commande **`mcie-portail`** (guide 1, § 3.5) |
| Première connexion : la page « Première connexion » revient à chaque clic | aucun des deux boutons n'a été validé | **Changer le mot de passe** (12 caractères, deux saisies identiques) ou **Garder le mot de passe actuel** |
| « Ce mot de passe est celui que vous utilisez déjà » | nouveau mot de passe identique à celui de l'installation | en choisir un autre, ou **Garder le mot de passe actuel** |

## 3 bis. Assistant mcie-config et webmail

| Symptôme | Cause | Solution |
|---|---|---|
| `mcie-config : commande introuvable` | application installée avant cette version | `cd /opt/mcie-installation/mcie-mail-server-* && sudo sh install.sh` (crée la commande) |
| L'assistant ne se propose plus à la connexion | déjà lancé une fois (marqueur `/var/lib/mc-email-admin/.assistant-console`) | `sudo mcie-config` à tout moment |
| Webmail : la page ne s'ouvre pas | service `mcie-webmail` arrêté, port 10445 fermé | `sudo systemctl status mcie-webmail` ; portail › Appliquer (pare-feu) ; guide 10, § 13 |
| Webmail : « Adresse ou mot de passe incorrect » alors que Thunderbird fonctionne | identifiant sans domaine pour un autre domaine que le premier | saisir l'adresse complète |
| Webmail : règles ou absence refusées | ManageSieve (port 4190) indisponible | `sudo mc-email-admin --reparer` |

## 4. Réseau du serveur (ligne de commande et mode graphique)

| Symptôme | Cause | Solution |
|---|---|---|
| `ping 1.1.1.1` répond mais pas `ping deb.debian.org` | DNS absent : `dns-nameservers` ignoré sans le paquet `resolvconf` | écrire `/etc/resolv.conf` (guide 2, § 5) |
| L'adresse fixe disparaît au redémarrage | carte gérée par NetworkManager alors qu'on a modifié `/etc/network/interfaces` (ou l'inverse) | une seule méthode : guide 2, § 4 |
| Bureau graphique : la carte est « non gérée » (*unmanaged*) dans le menu réseau | carte encore déclarée dans `/etc/network/interfaces` | commenter ses lignes, `sudo systemctl restart NetworkManager` (guide 2, § 6.1) ; l'ISO le fait au premier démarrage |
| Bureau graphique : l'adresse a changé après le premier redémarrage | NetworkManager a repris la carte et demandé une nouvelle adresse DHCP | fixer l'adresse (guide 2, § 6) ou réserver un bail statique dans la box |
| `hostname -f` répond `mail` ou `localhost` | `/etc/hosts` sans le nom complet | `192.168.1.20 mail.exemple.fr mail` (guide 2, § 7) |
| La VM n'obtient aucune adresse de la box | carte VMware en **NAT** ou « Host-only » | mode **Pont (Bridged)** |
| `sudo` : « n'apparaît pas dans le fichier sudoers » | mot de passe root défini à l'installation | `su -` puis `usermod -aG sudo utilisateur`, se reconnecter |

## 5. Box, FAI et accès depuis Internet

| Symptôme | Cause | Solution |
|---|---|---|
| Rien n'arrive de l'extérieur | MX ou A absent, port 25 non redirigé, double traduction | guide 4 ; règle d'or : **une seule** traduction, sur le dernier appareil |
| Free : redirection du port 25 impossible | **IPv4 partagée** (plage de ports limitée) | demander l'**IPv4 full-stack** dans l'espace abonné |
| Envoi : « Connection timed out » vers le port 25 | port 25 **sortant** bloqué par le FAI (Orange, SFR, Bouygues…) | relais SMTP authentifié (guide 4, § 7) |
| Messages en indésirables chez Outlook.com / Gmail | pas de PTR, IP résidentielle listée (PBL), SPF/DKIM/DMARC incomplets | page Délivrabilité, relais, mail-tester.com (guide 5) |
| Let's Encrypt échoue | port 80 non redirigé vers 10080, A absent, nuage **orange** Cloudflare | guide 5, § 3.2 et § 8 |

## 6. Clients et réseau local

| Symptôme | Cause | Solution |
|---|---|---|
| Outlook : **0x800CCC0E** sans explication | adresse IP au lieu du nom, ou nom qui ne joint pas le serveur depuis le réseau local | toujours le **nom** ; DNS local ou fichier hosts (guide 5, § 7) |
| Depuis le réseau local, le nom pointe vers l'IP publique et rien ne répond | la box ne fait pas de NAT loopback | DNS local : zone `mail.exemple.fr` → IP locale |
| Outlook : 0x800CCC0F | chiffrement inversé (SSL/TLS ↔ STARTTLS) | 10993 et 10465 = SSL/TLS ; 10587 = STARTTLS |
| Interface : version ancienne affichée après mise à jour | cache du navigateur | **Ctrl+F5** |

## 7. Pour obtenir de l'aide efficacement

Transmettez toujours : la **sortie complète** de la commande (pas une capture partielle), le **fichier journal** (`…iso.log`, `/var/log/mcie-installation.log`), la sortie de `sudo mc-email-admin --diagnostic`, la version (`mc-email-admin --version`, `xorriso -version | head -1`, `cat /etc/debian_version`) et **le nom du dossier** depuis lequel le script a été lancé.
