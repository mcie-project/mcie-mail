---
titre: Guide d'installation et de mise à jour
sous_titre: Installer MCIE Mail Server et MCIE Webmail sur Debian 13 (ISO, zips ou machine physique), mettre à jour depuis GitHub (profil mcie-project), appliquer le correctif 2.5.1 « error 5 », revenir en arrière
numero: C
couverture: 01-architecture.svg
etiquette: Annexe — Installation et mise à jour
base: mcie-mail-annexe-installation-mise-a-jour
---

# Guide d'installation et de mise à jour

> **MCIE Mail pour Debian 13** « trixie » — MCIE Mail Server **{{VERSION}}**, MCIE Webmail **1.0.2**, kit ISO **révision 14**. Une version pour Rocky Linux est prévue prochainement. Dépôt et téléchargements : [github.com/mcie-project/mcie-mail](https://github.com/mcie-project/mcie-mail).

## 1. Ce qu'il faut

| Élément | Minimum | Conseillé |
|---|---|---|
| Processeur | 64 bits x86-64, 2 cœurs | 2 cœurs / 4 threads |
| Mémoire | 2 Go (4 Go avec ClamAV) | 6 Go |
| Stockage | 20 Go | SSD ; carte SD acceptée avec `mcie-stockage` |
| Réseau | adresse IP fixe ou bail DHCP réservé | câble Ethernet |
| Domaine | un nom (ex. `inframcie.fr`) et l'accès à sa zone DNS | IP publique fixe, port 25 ouvert chez l'opérateur |

## 2. Trois façons d'installer

| Méthode | Pour qui | Fichiers |
|---|---|---|
| **A. ISO MCIE Mail** (recommandé, machine physique ou VMware) | installation complète automatique | `fabriquer-iso-sur-mail.sh` ou `mcie-mail-iso-kit-{{VERSION}}-debian13.zip` → ISO |
| **B. Zips sur une Debian 13 existante** | serveur déjà installé | `mcie-mail-{{VERSION}}-debian13-applications-server-et-webmail.zip` |
| **C. Depuis le dépôt GitHub** | contributeurs | `git clone https://github.com/mcie-project/mcie-mail` |

## 3. Méthode A — ISO sur machine physique ou VMware

### 3.1 Fabriquer l'ISO

Sur une machine Debian / Ubuntu (ou la VM « MAIL ») reliée à Internet :

```sh
sudo sh fabriquer-iso-sur-mail.sh            # serveur sans interface graphique par défaut
sudo sh fabriquer-iso-sur-mail.sh --bureau   # bureau Xfce proposé par défaut
```

Le script contient le kit **révision 14** ; il télécharge la *netinst* officielle Debian 13 et produit `mcie-mail-{{VERSION}}-debian-13-amd64-netinst.iso` (`…-bureau.iso` avec `--bureau`). Détails : guide 7 et Manuel 4.

### 3.2 Copier l'ISO

- **Machine physique** : clé USB avec Rufus (mode *DD*) ou Balena Etcher sous Windows, `sudo dd if=… of=/dev/sdX bs=4M status=progress` sous Linux.
- **VMware Workstation Pro** : nouvelle VM « Debian 12/13 64 bits », 2 processeurs, 4 à 6 Go de RAM, disque 40 Go, carte réseau en **pont** (*bridged*), ISO dans le lecteur CD.

### 3.3 Installer

1. démarrer sur l'ISO, choisir **Installer (assistant graphique) - MCIE Mail** ;
2. répondre aux questions : nom du serveur (`mail`), domaine (`inframcie.fr`), adresse IP, e-mail Let's Encrypt, type **serveur** ou **bureau**, mots de passe ;
3. laisser l'installation se terminer ; au **premier démarrage**, MCIE Mail Server, MCIE Webmail, SSH, énergie, stockage et domaine se configurent seuls (5 à 15 minutes) ;
4. ouvrir `https://IP-du-serveur:10999` (ou le raccourci **MCIE Mail Server Administration** du bureau) et suivre l'**assistant de démarrage**.

## 4. Méthode B — zips sur une Debian 13 existante

```sh
sudo apt-get install -y unzip
unzip mcie-mail-{{VERSION}}-debian13-applications-server-et-webmail.zip
cd mcie-mail-server-{{VERSION}} && sudo sh install.sh --domaine inframcie.fr --hostname mail.inframcie.fr
cd ../mcie-webmail-1.0.2 && sudo sh install.sh
sudo mcie-configurer-domaine --email-le admin@inframcie.fr
```

`install.sh` installe les paquets Debian, les applications, les commandes `mcie-*`, les guides et, si un bureau est présent, le menu **Applications › MCIE Mail**.

## 5. Après l'installation

| Étape | Commande ou écran |
|---|---|
| Assistant de démarrage | portail `https://IP:10999` › assistant |
| Routeur physique | `sudo mcie-routeur --fichier` (annexe B) |
| Zone DNS | portail › DNS, ou la sortie de `mcie-configurer-domaine` (guide 5) |
| Annuaire Synology | portail › Messagerie › Boîtes liées (annexe A) |
| Contrôle | `mc-email-admin --diagnostic` |

## 6. Mettre à jour depuis GitHub

Les nouvelles versions et correctifs sont publiés sur **github.com/mcie-project/mcie-mail** : dans les **Releases** (fichiers `mcie-mail-server-X.Y.Z-debian13.zip`, `mcie-webmail-X.Y.Z-debian13.zip`, `SHA256SUMS`) et dans le dossier `telechargements/` de la branche `main`.

### 6.1 Depuis le portail

**Aide › Mise à jour (GitHub)** : bouton **Vérifier les mises à jour**, puis **Installer la dernière version**. Le journal s'affiche sur la même page ; le portail redémarre à la fin (rechargez la page).

### 6.2 En console ou depuis le bureau

```sh
sudo mcie-mise-a-jour --verifier      # y a-t-il une nouvelle version ?
sudo mcie-mise-a-jour                 # télécharger, vérifier (SHA-256), sauvegarder, installer
sudo mcie-mise-a-jour --oui           # sans question
sudo mcie-mise-a-jour --sans-webmail  # seulement MCIE Mail Server
sudo mcie-mise-a-jour --branche main  # prendre telechargements/ de la branche main
```

Sur le bureau : **Applications › MCIE Mail › Mise à jour MCIE Mail**.

### 6.3 Sans Internet

Copiez les zips et `SHA256SUMS` dans un dossier (clé USB), puis :

```sh
sudo mcie-mise-a-jour --depuis /media/usb/mcie
```

### 6.4 Ce que fait la mise à jour

1. lit la version installée et la dernière version publiée ;
2. télécharge les zips et **vérifie leur somme SHA-256** (arrêt si elle ne correspond pas) ;
3. sauvegarde `/opt/mc-email-admin`, `/opt/mcie-webmail`, `/etc/mc-email-admin`, `/etc/mcie-webmail` dans `/var/backups/mcie/avant-maj-DATE.tar.gz` ;
4. lance les `install.sh`, qui **conservent la configuration** et les boîtes aux lettres ;
5. écrit tout dans `/var/log/mcie-mise-a-jour.log`.

### 6.5 Revenir en arrière

```sh
sudo tar -xzf /var/backups/mcie/avant-maj-AAAAMMJJ-HHMMSS.tar.gz -C /
sudo systemctl restart mc-email-admin mcie-webmail
sudo mcie-reparer
```

## 7. Correctif 2.5.1 : message « error 5 » dans l'assistant de démarrage

| Message complet | Cause | Ce que fait la 2.5.1 | Ce que vous faites |
|---|---|---|---|
| `Redémarrage rspamd : … code 5` ou `Unit … not found` | le service n'existe pas : paquet absent (rspamd, redis, clamav, fail2ban…) | installe automatiquement le paquet manquant, refait un essai, affiche l'extrait du journal du service | rien ; sinon `sudo mcie-reparer` |
| `[Errno 5] Input/output error` | le disque ou la **carte SD** renvoie des erreurs de lecture / écriture | affiche la marche à suivre au lieu d'une erreur brute | `sudo dmesg \| grep -i error`, `findmnt /` ; `sudo mcie-reparer` ; changer la carte SD si les erreurs continuent |
| `[Errno 30] Read-only file system` | le système s'est mis en lecture seule après des erreurs disque | idem | redémarrer ; vérifier la carte SD |
| `[Errno 28] No space left on device` | disque plein | idem | `df -h`, `sudo journalctl --vacuum-size=100M` |

Pour passer en 2.5.1 sur un serveur déjà installé : `sudo mcie-mise-a-jour` (une fois la version publiée sur GitHub), ou `sudo mcie-mise-a-jour --depuis DOSSIER` avec les zips, ou réinstallez avec la nouvelle ISO (kit révision 13 ou plus).

## 7 bis. Même certificat TLS pour le webmail (2.5.2)

Depuis la **2.5.2**, MCIE Webmail présente **le même certificat que la messagerie** (Postfix / Dovecot) : celui de Let's Encrypt pour `mail.inframcie.fr`, ou vos propres fichiers. Plus d'alerte du navigateur sur `https://mail.inframcie.fr:10445` dès que la messagerie a un certificat public.

```sh
sudo mcie-certificat-webmail --etat         # compare les certificats servis : SMTP, IMAPS, webmail, portail
sudo mcie-certificat-webmail                # applique (contrôle clé / certificat, sauvegarde, redémarrage, vérification)
sudo mcie-certificat-webmail --portail-aussi  # et aussi pour le portail d'administration
```

Sur un serveur 2.5.1, le script seul suffit : copiez `mcie-certificat-webmail.sh` sur le serveur et lancez `sudo sh mcie-certificat-webmail.sh`. Le réglage `"certificat": "mcie"` de `/etc/mcie-webmail/config.json` (par défaut) fait suivre le certificat automatiquement ; `"certificat": "fichiers"` garde les chemins `cert` / `cle` indiqués.

## 8. Menus dans une autre langue (ex. Alimentation)

Si des menus du bureau, par exemple **Paramètres › Alimentation**, s'affichent dans une langue régionale ou incompréhensible :

```sh
sudo mcie-langue --etat   # voir la langue de chaque niveau (système, session, utilisateurs, écran de connexion)
sudo mcie-langue          # tout remettre en français (fr_FR.UTF-8), puis fermer la session
```

ou **Applications › MCIE Mail › Remettre le bureau en français**. La commande est lancée automatiquement par `install.sh`, l'ISO révision 13 et `mcie-reparer`.

## 9. Si quelque chose ne va pas

1. `sudo mcie-reparer` — réparation en 10 étapes ;
2. `mc-email-admin --diagnostic` — services, ports, DNS, certificats ;
3. `sudo mcie-rapport` — rapport complet sans aucun mot de passe, copié sur le Bureau ; joignez-le à une *Issue* sur [github.com/mcie-project/mcie-mail/issues](https://github.com/mcie-project/mcie-mail/issues).

## 10. Publier une nouvelle version (mainteneur)

1. changer `VERSION` dans `mcemail/core.py` (et `mciewebmail/__init__.py`) ;
2. reconstruire les zips, la documentation et `SHA256SUMS` ;
3. publier avec le script fourni dans `publier/` du dépôt, **avec Git seulement** : **Windows** : `publier-github.bat`, `publier-github.sh` et le zip `…depot-github-final.zip` dans un même dossier, puis double-clic sur `publier-github.bat` ; **Linux** : `sh publier-github.sh …depot-github-final.zip`. Le script pousse le dépôt vers **github.com/mcie-project/mcie-mail** (nouveau commit, historique conservé) avec l'étiquette `v{{VERSION}}`, puis affiche le lien pour créer la Release (facultative : joindre le contenu de `telechargements/` et l'ISO) ;
4. les serveurs la voient aussitôt dans **Aide › Mise à jour** et avec `mcie-mise-a-jour --verifier`.
