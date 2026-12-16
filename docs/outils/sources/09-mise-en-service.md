---
titre: Guide d'utilisation et de mise en service
sous_titre: Du premier démarrage au serveur complet — l'assistant mcie-config (adresse IP, DNS, nom, messagerie, annuaire LDAP/AD, administrateur, webmail), puis le portail, pas à pas
numero: 9
couverture: terminal/t15-mcie-config-menu.png
---

# Guide d'utilisation et de mise en service

Ce guide accompagne **la première mise en route** d'un serveur installé avec l'ISO MCIE Mail, **dans l'ordre exact où on la fait**. Tout ce qui se règle sur le serveur lui-même (adresse IP fixe, DNS, nom, domaine de messagerie, annuaire LDAP ou Active Directory, administrateur, webmail) se fait avec un seul outil : l'assistant **`mcie-config`**, en menus, sur la console ou en SSH. La suite (comptes, DNS public, box, webmail des utilisateurs) se fait dans le **portail d'administration**.

![Les étapes de la mise en service](images/33-mise-en-service.svg)

> **Durée** : environ 30 minutes pour un réseau local, plus le temps de propagation du DNS public pour Internet. **Prérequis** : l'ISO est installée (guide 1) et vous connaissez le **plan d'adressage** de votre réseau (guide 2, § 1) : adresse de la box, plage DHCP, adresse fixe choisie pour le serveur.

## 1. Le premier démarrage

Après l'installation de Debian, le serveur redémarre et installe seul MCIE Mail Server puis **MCIE Webmail** (5 à 15 minutes, Internet nécessaire). Suivi en direct : `sudo tail -f /var/log/mcie-installation.log`.

![Journal du premier démarrage](images/terminal/t10-premier-demarrage.png)

Quand c'est fini, l'écran de connexion de la console affiche les deux adresses utiles et rappelle l'assistant :

![Écran de connexion après l'installation](images/terminal/t11-ecran-connexion.png)

| Adresse | Pour qui | Port |
|---|---|---|
| `https://IP:10999` | **l'administrateur** (portail MCIE Mail Server) | 10999 — jamais ouvert sur Internet |
| `https://IP:10445` | **les utilisateurs** (webmail : courrier, calendrier, contacts, tâches) | 10445 — à ouvrir sur la box pour un accès depuis Internet |

## 2. Lancer l'assistant `mcie-config`

À la **première ouverture de session** d'un administrateur (root ou membre du groupe `sudo`), sur la console ou en SSH, le serveur propose de lancer l'assistant :

![Première ouverture de session : l'assistant est proposé](images/terminal/t19-premiere-session.png)

Répondez **O** (ou Entrée). Plus tard, à tout moment :

```bash
sudo mcie-config
```

![Le menu principal de mcie-config](images/terminal/t15-mcie-config-menu.png)

| Touche | Effet |
|---|---|
| **↑ ↓** | choisir une ligne |
| **Entrée** | valider (« Choisir », « Ok », « Oui ») |
| **Tab** | passer aux boutons (« Retour », « Annuler », « Non ») |
| **Échap** | revenir au menu / quitter |

En haut du menu, un **résumé** montre en permanence la situation : carte réseau et adresse, passerelle, nom du serveur, domaines, type d'annuaire, administrateurs. Après chaque étape, le curseur se place sur la **suivante** : faites **1 → 6** dans l'ordre, puis 7 et 8.

| N° | Étape | Ce qu'elle règle | Fichiers ou réglages modifiés |
|---|---|---|---|
| 1 | Réseau | adresse IP fixe, passerelle, DNS, domaine de recherche | `/etc/network/interfaces` + `/etc/resolv.conf` (serveur) ou connexion NetworkManager (bureau) |
| 2 | Nom du serveur | `hostname`, `/etc/hosts`, nom du serveur dans MCIE | `/etc/hostname`, `/etc/hosts`, configuration MCIE |
| 3 | Messagerie | domaine, nom public, adresse d'alerte, `contact@` | configuration MCIE |
| 4 | Annuaire | comptes locaux, LDAP (Synology, OpenLDAP) ou Active Directory, test | configuration MCIE |
| 5 | Administration MCIE | mot de passe d'un administrateur, réseaux autorisés, durée de session | configuration MCIE |
| 6 | Appliquer | écrit Postfix, Dovecot, Rspamd… redémarre, puis « Vérifier et réparer » | `/etc/postfix`, `/etc/dovecot`, … (sauvegarde automatique) |
| 7 | Webmail | adresse, état du service, port, arrêt / démarrage | service `mcie-webmail` |
| 8 | Portail | rappelle les adresses du portail d'administration | — |

Chaque fichier système modifié est d'abord **sauvegardé** (`….avant-mcie-config`) ; rien n'est appliqué sans un écran de **confirmation** récapitulatif.

## 3. Étape 1 — Réseau : adresse IP fixe et DNS

> **Faites cette étape sur la console du serveur** (écran ou fenêtre de la VM). En SSH, la connexion est coupée au changement d'adresse : reconnectez-vous ensuite à la **nouvelle** adresse.

L'assistant affiche d'abord la situation actuelle (carte, adresse, passerelle, DNS et **outil qui gère la carte** : ifupdown pour un serveur en ligne de commande, NetworkManager pour un bureau graphique), puis pose cinq questions :

![Saisie de l'adresse IP fixe](images/terminal/t16-mcie-config-ip.png)

| Question | Exemple | Règle |
|---|---|---|
| Nom de la carte réseau | `ens33` (VMware), `ens18` (Proxmox), `enp0s3` (VirtualBox), `eth0` | proposé automatiquement (carte de la route par défaut) |
| Adresse IP fixe **avec le masque** | `192.168.1.20/24` | **en dehors** de la plage DHCP de la box, utilisée par aucune autre machine |
| Passerelle | `192.168.1.254` (Freebox, Livebox…), `192.168.1.1` | doit être dans le même réseau que l'adresse ; refusée sinon |
| Serveurs DNS | `192.168.1.254 1.1.1.1` | séparés par un espace ; la box d'abord, un DNS public ensuite |
| Domaine de recherche | `exemple.fr` | facultatif ; permet `ping mail` au lieu de `ping mail.exemple.fr` |

![Confirmation avant application](images/terminal/t18-mcie-config-confirmer.png)

Après **Oui** :

- **serveur en ligne de commande** : le bloc de la carte est remplacé dans `/etc/network/interfaces` par `auto ens33` / `iface ens33 inet static` / `address …` / `gateway …`, `/etc/resolv.conf` est réécrit, puis `systemctl restart networking` ;
- **bureau graphique** : `nmcli connection modify … ipv4.method manual …` puis `nmcli connection up …`.

Vérifiez :

```bash
ip -br addr            # la carte affiche 192.168.1.20/24
ip route               # default via 192.168.1.254
ping -c 3 deb.debian.org
```

En cas de problème : la sauvegarde est dans `/etc/network/interfaces.avant-mcie-config` (`sudo cp` puis `sudo systemctl restart networking`). Les méthodes manuelles (fichier, `nmtui`, `nmcli`, fenêtre graphique) sont détaillées au **guide 2, § 5 et § 6**.

## 4. Étape 2 — Nom du serveur

Une seule question : le **nom complet** (FQDN), par exemple `mail.exemple.fr`. C'est le nom qui figurera dans l'enregistrement **MX**, dans le certificat et dans les réglages des clients de messagerie.

| Ce qui est fait | Résultat |
|---|---|
| `hostnamectl set-hostname mail` | nom court de la machine |
| `/etc/hosts` : ligne `192.168.1.20  mail.exemple.fr mail` (remplace `127.0.1.1 …`) | `hostname -f` répond `mail.exemple.fr` |
| nom du serveur dans MCIE | utilisé par Postfix (bannière, HELO), Dovecot, le certificat et la page DNS |

Contrôle : `hostname -f` doit afficher le nom complet.

## 5. Étape 3 — Messagerie

| Question | Exemple | Rôle |
|---|---|---|
| Domaine de messagerie | `exemple.fr` | les adresses seront `prenom.nom@exemple.fr` ; d'autres domaines s'ajoutent dans le portail (Messagerie › Domaines) |
| Nom public du serveur | `mail.exemple.fr` | enregistrements A et MX (guide 5) |
| Adresse qui reçoit les alertes | `contact@exemple.fr` | alertes du serveur (service arrêté, disque plein…) |

La boîte **`contact@domaine`** est créée si elle n'existe pas, avec un mot de passe affiché **une seule fois** (notez-le ; il est aussi dans `/etc/mc-email-admin/contacts.txt`, lisible par root seulement). `postmaster@` et `abuse@` y sont redirigés.

## 6. Étape 4 — Annuaire : comptes locaux, LDAP ou Active Directory

> **État des tests — Active Directory** : la prise en charge d'Active Directory est fournie mais **n'a pas encore été testée sur un vrai contrôleur de domaine**. Pour le moment, la liaison des boîtes **n'a été testée qu'avec le LDAP Server du Synology** (OpenLDAP). Les tests Active Directory sont prévus pour une **prochaine version**, avec les mises à jour éventuelles qu'ils rendront nécessaires. Signalez tout résultat dans les [Issues](https://github.com/mcie-project/mcie-mail/issues).

![Choix de l'origine des comptes](images/terminal/t17-mcie-config-annuaire.png)

| Choix | Quand | Ce que fait MCIE |
|---|---|---|
| **Comptes locaux** | petite structure, TP, pas d'annuaire | les boîtes sont créées dans le portail (Messagerie › Comptes) avec leur mot de passe |
| **Annuaire LDAP** | Synology Directory Server, OpenLDAP, FreeIPA | les utilisateurs se connectent avec **le mot de passe de l'annuaire** ; les adresses viennent de l'attribut `mail` |
| **Active Directory** | Windows Server, Samba AD | idem, avec `sAMAccountName` comme identifiant et les comptes désactivés exclus |

Valeurs à saisir (exemples à adapter) :

| Champ | Synology Directory Server | OpenLDAP | Active Directory |
|---|---|---|---|
| Adresse du serveur | `ldap://192.168.1.10:389` | `ldap://192.168.1.10:389` | `ldaps://dc01.exemple.local:636` |
| Base DN | `dc=exemple,dc=fr` | `dc=exemple,dc=fr` | `DC=exemple,DC=local` |
| Compte de lecture | `uid=root,cn=users,dc=exemple,dc=fr` | `cn=lecteur,dc=exemple,dc=fr` | `CN=svc-mail,CN=Users,DC=exemple,DC=local` |
| Attribut de l'adresse | `mail` | `mail` | `mail` |
| Attribut de l'identifiant | `uid` | `uid` | `sAMAccountName` |
| STARTTLS (si `ldap://`) | oui si activé sur le NAS | oui si configuré | — (`ldaps://`) |
| Certificat auto-signé accepté | oui | selon le cas | oui sans autorité publique |

Le mot de passe du compte de lecture est saisi **masqué**. L'assistant propose ensuite un **test de liaison** : « Liaison réussie : N adresse(s) trouvée(s) » liste les premières adresses. En cas d'échec, le message de l'annuaire est affiché avec une aide (code 49 = identifiant ou mot de passe du compte de lecture faux ; « Can't contact LDAP server » = adresse, port ou pare-feu ; erreur de certificat = cocher l'acceptation du certificat auto-signé).

Après l'étape 6 (Appliquer), le portail permet de choisir les comptes de l'annuaire à activer et de leur attribuer une adresse : **Messagerie › Annuaire LDAP / AD** (guide 3, § 7 ; guide 6, § 2).

## 7. Étape 5 — Administration MCIE

| Choix | Effet |
|---|---|
| **Mot de passe d'un administrateur** | nouveau mot de passe saisi **deux fois** (12 caractères minimum) ; crée l'administrateur s'il n'existe pas. À sa prochaine connexion, le portail proposera de le personnaliser (page « Première connexion ») |
| **Adresses autorisées** | réseaux qui peuvent ouvrir le portail, par exemple `192.168.1.0/24` (proposé d'après l'adresse du serveur) ; vide = toutes |
| **Déconnexion après inactivité** | 5 à 480 minutes (60 par défaut) |

> Le mot de passe « admin » oublié se remet ici, par `sudo mc-email-admin --set-password`, ou revient à `admin` / `admin` avec `sudo mc-email-admin --mot-de-passe-defaut` (changement à nouveau obligatoire à la connexion).

## 8. Étape 6 — Appliquer et vérifier

1. **Appliquer** : MCIE écrit la configuration de Postfix, Dovecot, Rspamd, Redis, fail2ban et du pare-feu, la **vérifie** (`postfix check`, `doveconf`, `rspamadm configtest`) puis recharge les services. En cas d'erreur, l'ancienne configuration est remise. Le résultat s'affiche ligne par ligne (`OK` / `ERR`).
2. **Vérifier et réparer** : contrôle de bout en bout (services, ports, certificat, DNS, envoi d'un message de test, listes noires) avec correction automatique de ce qui peut l'être.

Sur un réseau local sans DNS public ni box configurée, les lignes **DNS public** et **accès depuis Internet** restent en attention : c'est normal à ce stade (guides 4 et 5).

## 9. Étape 7 — Webmail

L'assistant affiche l'état du service `mcie-webmail`, son **port** (10445) et ses adresses (une par adresse IP du serveur). Choix : **Redémarrer**, **Changer le port** (le pare-feu est mis à jour à l'étape 6), **Arrêter et désactiver**, **Activer et démarrer**. Si le webmail n'est pas installé (installation `install.sh` d'un Debian existant), l'assistant propose de l'installer.

## 10. Étape 8 — Le portail d'administration

![Le portail : première connexion avec admin / admin](images/captures/premiere-connexion-defaut.png)

1. Sur un PC du réseau : `https://192.168.1.20:10999` (type bureau graphique : icône **MCIE Mail Server Administration**).
2. Identifiant **`admin`**, mot de passe initial **`admin`** : la page de connexion les rappelle dans l'encadré « Premier accès » (l'**œil** affiche ce que vous tapez).
3. **Première connexion** : le portail **oblige** à choisir votre propre mot de passe (12 caractères minimum, deux fois) avant tout le reste (guide 3, § 1 bis).
4. **Pilotage › Assistant de démarrage** : les 9 étapes doivent passer au vert ; ce que `mcie-config` a déjà réglé (nom, domaine, annuaire) est coché.

![Assistant de démarrage du portail](images/captures/assistant.png)

## 11. Créer les comptes et donner l'accès au webmail

### 11.1 Comptes

| Origine des comptes | Où | Ce qu'il faut faire |
|---|---|---|
| Locaux | **Messagerie › Comptes** | adresse `prenom.nom@exemple.fr`, mot de passe (12 caractères), quota ; **Appliquer** |
| LDAP / AD | **Messagerie › Annuaire LDAP / AD** | cocher les utilisateurs, choisir le domaine, **Attribuer les adresses** (message de bienvenue possible) |

![Comptes](images/captures/comptes.png)

### 11.2 Le webmail, configuré par la seule adresse e-mail

Le webmail est **déjà configuré** pour ce serveur : ports IMAP (10993, SSL) et SMTP (10587, STARTTLS), nom du serveur, domaines et certificat sont repris automatiquement de MCIE Mail Server. L'utilisateur n'a **que deux choses à saisir** :

![Connexion au webmail](images/webmail/connexion.png)

1. son **adresse e-mail** — ou seulement `prenom.nom` : le domaine est ajouté automatiquement ;
2. le **mot de passe de sa boîte** (compte local, ou mot de passe de l'annuaire LDAP / AD).

À la première connexion, son **nom affiché** est déduit de l'adresse (`jean.dupont@` → « Jean Dupont ») ; il peut le corriger et ajouter une signature dans **Réglages**.

**Fiche à donner aux utilisateurs** (à adapter) :

```text
Votre messagerie                        MCIE Webmail
  Adresse du webmail (au bureau)  : https://192.168.1.20:10445
  Adresse du webmail (Internet)   : https://mail.exemple.fr:10445
  Identifiant                     : votre adresse, ex. jean.dupont@exemple.fr
  Mot de passe                    : celui de votre boîte (ou de votre session Windows si annuaire)
Outlook / Thunderbird / téléphone : IMAP mail.exemple.fr port 10993 SSL/TLS,
                                    SMTP mail.exemple.fr port 10587 STARTTLS, authentification
```

Toutes les fonctions du webmail (courrier, calendrier, contacts, tâches, règles, absence) sont décrites au **guide 10**.

## 12. Mettre en ligne (Internet)

> **Routeur physique** : lancez d'abord `sudo mcie-routeur --fichier` (ou menu **Applications › MCIE Mail › Configuration du routeur MCIE Mail**). Vous obtenez l'adresse MAC et l'IP du serveur, le tableau des redirections pour **MCIE Mail Server** et **MCIE Webmail**, et les configurations prêtes à copier pour Cisco IOS, MikroTik, nftables, pfSense / OPNsense et les box ; le fichier est aussi copié sur le Bureau. Détails : **annexe B — Configuration du routeur physique**.

| Étape | Où | Guide |
|---|---|---|
| Redirections sur la box : 25 → 10025, 80 → 10080, 443 → 10443, 10465, 10587, 10993, **10445 (webmail)** vers `192.168.1.20` ; jamais 10999 | box / routeur | 4 |
| Enregistrements A `mail`, MX, SPF, DKIM, DMARC ; DNS inverse (PTR) chez le FAI | hébergeur DNS, FAI | 5 |
| Certificat Let's Encrypt (le webmail utilise le même certificat que le portail si la case « administration » est cochée) | portail › Serveur › Réglages et TLS | 5, § 8 |
| DNS local `mail.exemple.fr` → `192.168.1.20` | box ou serveur DNS interne | 5, § 7 |

### 12.1 mail.inframcie.fr en une commande : `mcie-configurer-domaine`

La commande **`mcie-configurer-domaine`** (script `configurer-mail-inframcie.sh`, installé par `install.sh`) termine en une fois la configuration d'un serveur déjà installé. Par défaut, elle règle **`inframcie.fr`** et **`mail.inframcie.fr`** ; `--domaine` et `--hostname` choisissent un autre domaine.

Avant de la lancer avec Let's Encrypt :

1. chez l'hébergeur DNS : enregistrement **A** `mail.inframcie.fr` → IP publique (guide 5) ;
2. sur la box : redirection **80 → 192.168.1.20:10080** (et 25 → 10025, guide 4).

```bash
sudo mcie-configurer-domaine --email-le vous@gmail.com        # mail.inframcie.fr
sudo mcie-configurer-domaine --domaine exemple.fr --hostname mail.exemple.fr --email-le vous@gmail.com
sudo mcie-configurer-domaine --sans-letsencrypt               # essais en réseau local
```

L'adresse Let's Encrypt doit être une boîte qui **ne dépend pas** de ce serveur (avis d'expiration).

| Étape | Ce qui est fait |
|---|---|
| Sauvegarde | `/var/lib/mc-email-admin/avant-inframcie-AAAAMMJJ-HHMMSS.tar.gz` (configuration MCIE et webmail, `/etc/hostname`, `/etc/hosts`) |
| 1. Nom de la machine | `hostnamectl set-hostname mail` ; une seule ligne `IP  mail.inframcie.fr mail` dans `/etc/hosts` (IP : `--ip`, sinon la première de `hostname -I`) |
| 2. MCIE Mail Server | nom du serveur `mail.inframcie.fr`, domaine principal `inframcie.fr` (sélecteur DKIM `mail`), alertes vers `contact@inframcie.fr`, boîtes contact@ / postmaster@ / abuse@ |
| 3. Application | paquets manquants, puis « Appliquer » (retour arrière automatique en cas d'erreur) |
| 4. Let's Encrypt | `certbot --webroot` sur le port 10080, bascule de Postfix et Dovecot, script de renouvellement (recharge Postfix, Dovecot, le portail et le webmail) |
| 5. MCIE Webmail | titre « MCIE Webmail — inframcie.fr », nom et domaine, **certificat Let's Encrypt** (plus d'alerte dans le navigateur) |
| 6. Résumé | adresses du portail et du webmail, réglages des clients, redirections de la box, **zone DNS à publier** avec la clé DKIM réelle |

Zone DNS affichée à la fin (à recopier chez l'hébergeur) :

```text
mail                 A      <IP publique>
@                    MX 10  mail.inframcie.fr.
@                    TXT    "v=spf1 mx -all"
_dmarc               TXT    "v=DMARC1; p=quarantine; rua=mailto:postmaster@inframcie.fr"
autoconfig           CNAME  mail.inframcie.fr.
autodiscover         CNAME  mail.inframcie.fr.
mail._domainkey      TXT    "v=DKIM1; k=rsa; p=…"      (clé réelle du serveur)
PTR (chez le FAI)    <IP publique> -> mail.inframcie.fr
```

Réglages des clients : IMAP `mail.inframcie.fr` port **10993** SSL/TLS ; SMTP `mail.inframcie.fr` port **10465** SSL/TLS (ou 10587 STARTTLS) ; identifiant = adresse complète. Webmail : `https://mail.inframcie.fr:10445`.

Si Let's Encrypt échoue (A absent, port 80 non redirigé, port 80 bloqué par le FAI), la commande garde le certificat actuel et l'explique : corrigez puis relancez-la, elle peut être lancée autant de fois que nécessaire. Avec l'ISO, elle est lancée seule au premier démarrage (guide 1, § 3 ; guide 7, § 7.2).

## 13. Liste de contrôle finale

| ✔ | Contrôle | Commande ou écran | Attendu |
|---|---|---|---|
| ☐ | Adresse fixe | `ip -br addr` | `192.168.1.20/24` |
| ☐ | Internet et DNS | `ping -c 2 deb.debian.org` | réponses |
| ☐ | Nom complet | `hostname -f` | `mail.exemple.fr` |
| ☐ | Services | `sudo mc-email-admin --status` | tout « active » |
| ☐ | Vérification complète | `sudo mc-email-admin --reparer` | vert (DNS public et box exceptés en local) |
| ☐ | Portail | `https://IP:10999` | connexion admin, mot de passe personnel |
| ☐ | Annuaire | portail › Annuaire › Tester | « Liaison réussie » |
| ☐ | Webmail | `https://IP:10445`, connexion d'un utilisateur | boîte de réception |
| ☐ | Envoi / réception | webmail : message à une adresse externe et réponse | reçu dans les deux sens |
| ☐ | Délivrabilité | message vers mail-tester.com | 10/10 visé |
| ☐ | Sauvegarde | portail › Sauvegardes › Télécharger | archive conservée hors du serveur |

## 14. Sans l'assistant : les commandes équivalentes

| Étape | Commandes |
|---|---|
| Réseau (serveur) | `sudo nano /etc/network/interfaces` puis `sudo systemctl restart networking` ; `sudo nano /etc/resolv.conf` (guide 2, § 5) |
| Réseau (bureau) | fenêtre « Connexions réseau », `sudo nmtui` ou `sudo nmcli connection modify …` (guide 2, § 6) |
| Nom | `sudo hostnamectl set-hostname mail` ; `/etc/hosts` (guide 2, § 7) |
| Messagerie | `sudo mc-email-admin --contacts --domaine exemple.fr --hostname mail.exemple.fr` |
| Tout le domaine d'un coup (nom, messagerie, Let's Encrypt, webmail) | `sudo mcie-configurer-domaine --email-le vous@gmail.com` (§ 12.1) |
| Administrateur | `sudo mc-email-admin --set-password --user admin` |
| Appliquer / vérifier | `sudo mc-email-admin --apply` puis `sudo mc-email-admin --reparer` |
| Webmail | `sudo systemctl status mcie-webmail` ; `mcie-webmail --afficher-config` |
| Portail | `mcie-portail` |
| Bureau graphique (menu MCIE Mail, fond d'écran) | `sudo mcie-bureau` |

## 15. Réparer et faire un rapport

| Outil | Où | Ce qu'il fait |
|---|---|---|
| **Réparer MCIE Mail** | icône du bureau, menu Applications › MCIE Mail, ou `sudo mcie-reparer` | 1. paquets interrompus ou manquants ; 2. place sur le disque ; 3. messagerie (`mc-email-admin --reparer` : Postfix, Dovecot, rspamd, DKIM, droits, files) ; 4. services arrêtés redémarrés ; 5. portail, webmail et API interne ; 6. certificat Let's Encrypt renouvelé si besoin ; 7. nom complet et DNS ; 8. SSH et énergie ; 9. bureau (menu, raccourcis, fond d'écran reposé dans les sessions ouvertes) ; 10. rapport. Bilan : nombre de points corrects et de problèmes restants |
| **Rapport MCIE Mail** | icône du bureau, menu, ou `sudo mcie-rapport` | rapport complet de la machine (matériel, portable/capot, réseau, journal d'installation, services, ports, configuration **sans mot de passe**, liaison Synology / AD, certificats, DNS public, bureau et fond d'écran par compte, écrans branchés, SSH, énergie, fail2ban) dans `/root/mcie-rapport-NOM-DATE.txt`, copié sur le bureau de chaque compte : à envoyer tel quel pour analyse |
| Réparation ciblée | `sudo mcie-reparer --messagerie` · `--bureau` · `--liste` | seulement la messagerie, seulement le bureau, liste des réparations |
| Diagnostic web | portail › Pilotage › Diagnostic, ou `sudo mc-email-admin --diagnostic` | vérification de bout en bout, avec explications |

Problème non résolu : ouvrez une *issue* sur **[https://github.com/mcie-project/mcie-mail/issues](https://github.com/mcie-project/mcie-mail/issues)** avec le rapport.

Sur une **machine physique** de test : après l'installation, double-cliquez **Rapport MCIE Mail** sur le bureau (ou `sudo mcie-rapport` en SSH) et envoyez le fichier obtenu ; en cas de problème, **Réparer MCIE Mail** d'abord, puis un nouveau rapport.

## 16. Dépannage de la mise en service

| Symptôme | Cause | Solution |
|---|---|---|
| Le navigateur affiche une alerte de certificat sur le **webmail** alors que la messagerie a un certificat Let's Encrypt | webmail ≤ 1.0.1 : certificat du portail | `sudo mcie-certificat-webmail` (ou mise à jour 2.5.2) |
| Menus du bureau (ex. **Paramètres › Alimentation**) en langue régionale ou incompréhensible | langue de session différente du français | `sudo mcie-langue` puis fermer la session (ou **Applications › MCIE Mail › Remettre le bureau en français**) |
| Assistant de démarrage : message **« error 5 »** (« code 5 », « Unit … not found » ou « [Errno 5] Input/output error ») | 2.5.0 : un service (rspamd, redis, clamav, fail2ban) n'est pas installé, ou erreur d'entrée/sortie du disque (carte SD) | passez en **2.5.1** (`sudo mcie-mise-a-jour` ou nouvelle ISO révision 13) : le paquet manquant est installé automatiquement ; pour une erreur disque : `sudo dmesg \| grep -i error`, `sudo mcie-reparer`, changer la carte SD si besoin (annexe C, § 7) |
| L'assistant n'est pas proposé à la connexion | déjà lancé une fois, ou utilisateur hors du groupe `sudo` | `sudo mcie-config` ; `su -` puis `usermod -aG sudo utilisateur` |
| Les menus s'affichent en texte simple | pas de terminal interactif ou `whiptail` absent | `sudo apt-get install whiptail` ; le mode texte fonctionne aussi |
| SSH coupé après l'étape 1 | l'adresse a changé (normal) | `ssh utilisateur@NOUVELLE-IP` |
| « La passerelle doit être une adresse du même réseau » | masque ou passerelle erronés | `/24` pour 255.255.255.0 ; passerelle = adresse de la box |
| Plus de réseau après l'étape 1 | nom de carte ou passerelle faux | console : `sudo cp /etc/network/interfaces.avant-mcie-config /etc/network/interfaces && sudo systemctl restart networking` |
| Test LDAP : code 49 | compte de lecture ou mot de passe faux | DN complet, mot de passe ; sur Synology : `uid=root,cn=users,…` |
| Test LDAP : « Can't contact LDAP server » | adresse, port, pare-feu du NAS / DC | `nc -vz 192.168.1.10 389` ; ldaps : 636 |
| Appliquer : configuration incomplète | nom du serveur ou domaine manquant | étapes 2 et 3 |
| Webmail : « Serveur de messagerie injoignable » | Dovecot arrêté ou port IMAP modifié | `sudo systemctl status dovecot` ; étape 6 ; `sudo systemctl restart mcie-webmail` |
| Webmail : « Adresse ou mot de passe incorrect » | boîte inexistante, mot de passe, compte LDAP non activé | portail › Comptes ou Annuaire ; essai avec Thunderbird |
| `mcie-configurer-domaine` : « certbot a échoué » | enregistrement A absent ou pas encore propagé, port 80 non redirigé vers 10080 | `dig +short A mail.inframcie.fr @1.1.1.1` ; box : 80 → 10080 ; puis relancer la commande |
| « Adresse ou mot de passe incorrect » pour un compte du Synology | boîte encore *en attente* (mot de passe jamais choisi) ou suspendue | l'utilisateur fait **Première connexion** ; ou « Envoyer le lien de 1re connexion » (Boîtes liées) |
| Pas de fond d'écran MCIE Mail (machine physique) | version antérieure : le fond n'était posé que si Xfce avait déjà créé ses réglages d'écran | `sudo mcie-bureau`, puis dans la session : `/usr/local/lib/mcie/session-bureau.sh --forcer` |
| `ssh root@…` refusé | mot de passe root vide (root verrouillé) ou réglage SSH absent | `sudo passwd root` ; `sudo mcie-ssh` |
| Le portable se met en veille capot fermé | version antérieure | `sudo mcie-energie` (effet immédiat) |
| Rien dans le menu Applications (pas de MCIE Mail Server ni de MCIE Webmail) | bureau ajouté après l'installation, ou version antérieure | `sudo mcie-bureau`, puis fermer et rouvrir la session |
| Le navigateur alerte encore sur le webmail | webmail lancé avant le certificat | `sudo systemctl restart mcie-webmail` ; vérifier `cert` dans `/etc/mcie-webmail/config.json` |
