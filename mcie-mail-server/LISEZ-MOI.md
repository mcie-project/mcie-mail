# MCIE Mail Server 2.5.2 (Debian 13 « trixie »)

> **MCIE Mail pour Debian 13** « trixie ». Une **version pour Rocky Linux** est prévue prochainement (mêmes applications, adaptées à `dnf`, SELinux et `firewalld`).

Dépôt du projet : https://github.com/mcie-project/mcie-mail · ISO : https://github.com/mcie-project/mcie-mail/releases · Issues : https://github.com/mcie-project/mcie-mail/issues

Interface web pour installer, configurer et surveiller un serveur de messagerie complet :
Postfix 3.10, Dovecot 2.4, Rspamd (+ Redis, ClamAV), fail2ban, nftables. Aucun paquet Python à installer.

## Installation ou mise à jour (même commande)
    unzip -o mcie-mail-server-2.5.2-debian13.zip && cd mcie-mail-server-2.5.2
    sudo sh install.sh

- Si une version est déjà installée, elle est **toujours remplacée** : l'ancien code et la configuration sont
  sauvegardés dans `/var/lib/mc-email-admin/avant-maj-*.tar.gz`, la configuration est migrée (comptes, mots de passe
  et réglages conservés), puis la configuration de messagerie est **réappliquée automatiquement** (retour arrière en cas d'erreur).
  Dès que la configuration est complète (nom du serveur + domaine), le script installe aussi les paquets de messagerie
  manquants et **applique** la configuration (ports compris), même si elle ne l'avait jamais été.
  Option `--sans-appliquer` pour ne rien installer ni appliquer côté messagerie.
- **En cas de problème : `sudo mc-email-admin --reparer`** (ou « Diagnostic › Vérifier et réparer ») : teste tout comme Outlook,
  répare ce qui peut l'être et liste les redirections à créer sur la box.
- Contrôle en ligne de commande : `sudo mc-email-admin --diagnostic` (chaque port fermé est expliqué : paquet absent,
  service arrêté, configuration non appliquée, port déjà pris).
- Première installation : le mot de passe de « admin » est demandé (ou variable `MCEMAIL_ADMIN_PASSWORD`),
  ainsi que le domaine de messagerie (ou `--domaine inframcie.fr --hostname mail.inframcie.fr`).
- Les réglages de MCIE Mail Admin 1.x (/etc/mcie-mailadmin) sont importés ; l'ancien service est arrêté.

## Configurer mail.inframcie.fr (ou un autre domaine) en une commande
Le script `configurer-mail-inframcie.sh`, installé sous le nom **`mcie-configurer-domaine`**, termine la configuration
d'un serveur déjà installé :

    sudo mcie-configurer-domaine --email-le vous@gmail.com                          # mail.inframcie.fr
    sudo mcie-configurer-domaine --domaine exemple.fr --hostname mail.exemple.fr --email-le vous@gmail.com

1. nom de la machine (`hostname`, `/etc/hosts`) ; 2. nom du serveur et domaine principal dans MCIE (sélecteur DKIM « mail »),
adresses contact@ / postmaster@ / abuse@ ; 3. paquets et « Appliquer » ; 4. certificat **Let's Encrypt** (port 80 → 10080),
utilisé par Postfix, Dovecot et MCIE Webmail, renouvellement automatique ; 5. MCIE Webmail (titre, certificat public) ;
6. résumé : ports à rediriger, réglages des clients, **zone DNS à publier** (avec la clé DKIM réelle).
Options : `--ip` (IP locale pour /etc/hosts), `--sans-letsencrypt` (essais en local), `--sans-appliquer`.
Une sauvegarde est faite avant tout changement dans `/var/lib/mc-email-admin/avant-inframcie-*.tar.gz`.
Avant Let's Encrypt : enregistrement A du nom vers l'IP publique et redirection 80 → 10080 sur la box.

## Bureau graphique : menu « MCIE Mail » et fond d'écran
Sur un Debian avec bureau (Xfce de l'ISO, ou bureau ajouté plus tard), **`sudo mcie-bureau`** (lancé aussi par `install.sh`
quand un bureau est présent) ajoute :
- le sous-menu **Applications › MCIE Mail** : *MCIE Mail Server Administration*, *MCIE Webmail*, *Diagnostic MCIE Mail Server*,
  *Guides MCIE Mail*, avec les icônes MCIE (adresses en `https://NOM-COMPLET:port`, nom du certificat) ;
- les raccourcis *Administration* et *Webmail* sur le bureau de chaque utilisateur ;
- le **fond d'écran MCIE Mail** (même style que le menu de démarrage de l'ISO), pour tous les comptes et l'écran de connexion.

`sudo mcie-bureau --retirer` enlève tout. Fichiers : `bureau/` (script, icônes, fonds 1920x1080 et 1600x1200).

## Réparer, rapport, comptes en nombre
- **`sudo mcie-reparer`** (icône « Réparer MCIE Mail » sur le bureau) : paquets, disque, messagerie, services, portail, webmail,
  certificat, réseau, SSH, énergie, bureau, puis rapport. `--messagerie`, `--bureau`, `--liste`.
- **`sudo mcie-rapport`** (icône « Rapport MCIE Mail ») : rapport complet de la machine, sans aucun mot de passe, copié sur le bureau.
- **Boîtes liées** : cases à cocher, « Tout cocher », actions groupées (créer/lier, lien de 1re connexion, suspendre, réactiver, délier) ;
  en console : `sudo mc-email-admin --lier-tous --domaine inframcie.fr --inviter`.
- Portail : **Aide › Documentation et guides** (guides PDF/HTML installés, commandes utiles).

## Énergie et SSH
- **`sudo mcie-energie`** (lancé par `install.sh`) : jamais de veille ni de veille prolongée, **capot fermé ignoré**
  (le portable continue de fonctionner), **écran jamais éteint** (console, Xfce, écran de connexion). `--etat`, `--retirer`.
- **`sudo mcie-stockage`** (lancé par `install.sh`) : carte SD / eMMC ménagée (noatime, journal limité à 200 Mo, zram, fstrim). `--etat`, `--retirer`.
- **`sudo mcie-ssh`** (lancé par l'ISO) : SSH actif, **root autorisé** en SSH, comptes utilisateurs dans **sudo**.
  `--root off` pour interdire root, `--etat`. À n'utiliser que sur le réseau local (ne pas ouvrir le port 22 sur la box).

## Ports par défaut (modifiables dans « Réglages et TLS »)
| Port  | Rôle |
|-------|------|
| 10999 | Administration (HTTPS) : https://IP-DU-SERVEUR:10999 — à réserver au réseau local |
| 10443 | HTTPS public : configuration automatique des clients, MTA-STS (aucune page d'administration) |
| 10080 | HTTP public : validation Let's Encrypt, renvoi vers 10443 |
| 10025 | SMTP réception |
| 10465 | SMTP SSL/TLS (envoi) |
| 10587 | SMTP STARTTLS (envoi) |
| 10993 | IMAPS |
| 4190  | ManageSieve |

**Important :** les autres serveurs de messagerie livrent toujours sur le port 25 et Let's Encrypt valide toujours sur le port 80.
Sur la box ou le routeur, redirigez : 25 → 10025, 80 → 10080, et si besoin 443 → 10443 (autoconfiguration, MTA-STS).

## Adresse contact@
Chaque domaine de l'application reçoit une boîte **contact@domaine** (compte local, aussi en mode annuaire),
et postmaster@ / abuse@ y sont redirigés. Le mot de passe initial s'affiche une fois et reste dans
`/etc/mc-email-admin/contacts.txt` (root seul). Bouton « Nouveau mot de passe » dans « Domaines ».

## Annuaire LDAP (Synology) / Active Directory

> **État des tests — Active Directory** : la prise en charge d'Active Directory est fournie mais **n'a pas encore été testée sur un vrai contrôleur de domaine**. Pour le moment, la liaison des boîtes **n'a été testée qu'avec le LDAP Server du Synology** (OpenLDAP). Les tests Active Directory sont prévus pour une **prochaine version**, avec les mises à jour éventuelles qu'ils rendront nécessaires. Signalez tout résultat dans les [Issues](https://github.com/mcie-project/mcie-mail/issues).

**Lier les comptes à des adresses du domaine** : Annuaire › 3. Adresses de messagerie des comptes › choisir le domaine ›
Prévisualiser › décocher les comptes à garder › « Remplacer les adresses cochées dans l'annuaire ».
Page « Annuaire » : serveur, Base DN, compte de lecture, StartTLS ou ldaps, certificat d'autorité du NAS
(bouton « Parcourir… »), identifiant court (uid) facultatif. Deux tests : liaison, puis un utilisateur avec son mot de passe.
Les utilisateurs doivent avoir une adresse e-mail (attribut `mail`) dans l'annuaire.

## Boîtes liées à l'annuaire Synology ou Active Directory (mail2)
Page **Messagerie › Boîtes liées (Synology / AD)** : `mail` reste l'adresse d'inscription, MCIE écrit l'adresse de la boîte dans **`mail2`**
et son état dans `mcieMailEtat` (*attente*, *actif*, *suspendu* ; classe auxiliaire `mcieMailCompte`). Créer, modifier, suspendre, délier,
envoyer le lien de première connexion, ou créer toutes les boîtes d'un coup. Schéma : bouton « Créer les attributs » (cn=config) ou,
sur le Synology, **paquet schéma** à lancer en SSH (`sudo sh mcie-schema-synology.sh`). Les utilisateurs activent leur boîte par
**Première connexion** et retrouvent l'accès par **Mot de passe oublié** dans MCIE Webmail : lien envoyé à l'adresse d'inscription,
mot de passe de 12 caractères minimum écrit dans l'annuaire (Password Modify, RFC 3062). API interne pour le webmail : `127.0.0.1:10998`
(clé `/etc/mc-email-admin/interne.cle`). Mesures de sécurité détaillées : guide 6, § 2.2 bis.
**Active Directory** : même page ; boîte dans `msDS-cloudExtensionAttribute1`, état dans `msDS-cloudExtensionAttribute2`
(attributs standard, aucune extension de schéma), mots de passe par `unicodePwd` en `ldaps://` ou StartTLS.

## Certificats
« Réglages et TLS » : boutons « Parcourir… » pour le certificat, la clé privée et la chaîne intermédiaire
(PEM ou DER). Ils sont vérifiés (la clé doit correspondre) puis installés dans /etc/ssl/mc-email.
Option pour les utiliser aussi sur l'interface d'administration. Let's Encrypt passe par le port HTTP public (10080).

## Sécurité
N'exposez pas le port d'administration à Internet : limitez-le à votre réseau (pare-feu ou liste d'IP dans « Sécurité »).

## Limites
Non testé sur un vrai Debian 13 : « Appliquer » valide tout (postfix check, doveconf, rspamadm) et revient en arrière en cas d'erreur.
Simulation locale : `MCEMAIL_ROOT=/tmp/x MCEMAIL_DRY=1 python3 -m mcemail --no-tls --port 8099`.

## Box + routeur (ex. Freebox + TP-Link)
La box envoie chaque port public vers le **même** port du routeur (25 → 25), et le routeur l'envoie vers le serveur
avec le port interne (25 → IP-DU-SERVEUR:10025, 10993 → 10993…). Une seule traduction de port, sur le dernier appareil.

## Clients sur le réseau local
Utilisez toujours le **nom** du serveur (mail.exemple.fr), jamais son adresse IP : le certificat porte le nom, et avec l'IP
Outlook coupe la connexion sans message (erreur 0x800CCC0E). Si le nom ne joint pas le serveur depuis chez vous, ajoutez
`IP-DU-SERVEUR mail.exemple.fr` dans votre DNS local ou dans le fichier hosts du PC (en administrateur).

## Historique des corrections
- **2.5.2** : commandes **`mcie-energie`** (jamais de veille, capot ignoré, écran allumé) et **`mcie-ssh`** (SSH root) ; fond d'écran posé sur chaque écran (machines physiques) ; boîtes liées à l'annuaire Synology (**mail2**, première connexion, mot de passe oublié, changement de mot de passe dans le webmail) ; commande **`mcie-bureau`** (menu Applications › MCIE Mail, icônes, raccourcis, fond d'écran MCIE Mail) ; commande **`mcie-configurer-domaine`** (script `configurer-mail-inframcie.sh`) : mail.inframcie.fr ou tout autre domaine en une commande, Let's Encrypt compris, aussi lancée par l'ISO au premier démarrage ; le projet s'appelle désormais **MCIE Mail Server** (commande, dossiers et service inchangés : `mc-email-admin`) ; ISO Debian 13 net install et guides PDF/HTML ; page « Délivrabilité » (pourquoi les messages arrivent en indésirables : SPF, DKIM, DMARC, PTR, listes noires, avec la correction exacte et la zone DNS à recopier, message de test) ; vos domaines signés DKIM et vos utilisateurs connectés ne sont plus classés en indésirables ; page « Ports, box et hébergeurs DNS » ; contrôle de la configuration requise (64 bits, 2 Go RAM, 20 Go disque). **Identifiants initiaux : `admin` / `admin`** (affichés sur la page de connexion tant qu'ils n'ont pas été changés) ; à la première connexion avec ce mot de passe, le portail **oblige** à en choisir un autre (`sudo mc-email-admin --mot-de-passe-defaut` les remet si le mot de passe est perdu). Première connexion avec un mot de passe choisi : l'interface propose de choisir un nouveau mot de passe (saisi deux fois, avec un petit œil pour l'afficher) ou de garder celui de l'installation ; tous les champs de mot de passe ont l'œil « afficher / masquer ». Nouvelle charte graphique (fond nuit, accents cyan, emblème MCIE, comme le menu de démarrage de l'ISO). Assistant de configuration du serveur en console **`sudo mcie-config`** (adresse IP fixe, DNS, nom, messagerie, annuaire LDAP/AD avec test, administrateur, webmail, application et vérification), proposé à la première ouverture de session. Page « Messagerie › Webmail » et port « webmail » (10445) pour **MCIE Webmail**, ouvert par le pare-feu.
- **2.4.0** : « Annuaire › 3. Adresses de messagerie des comptes » : une adresse identifiant@domaine est créée pour chaque compte
  de l'annuaire, remplace l'adresse enregistrée dans l'annuaire (sauvegarde + restauration), et sa boîte est créée ;
  compte d'écriture LDAP facultatif, liste des comptes jamais modifiés.
- **2.3.1** : relais SMTP corrigé (port 465 SSL/TLS, module d'identification SASL installé, refus d'un relais Free/Orange… sans identifiant) ; « Vérifier et réparer » teste l'envoi vers Internet (relais ou port 25 sortant).
- **2.3.0** : l'application s'appelle désormais **MCIE Mail Administration** (commande, dossiers et service inchangés : `mc-email-admin`).
- **2.2.0** : contrôle des conflits d'adresse IP (arping) ; consignes box + routeur ; consignes « nom, pas IP » pour Outlook.
- **2.1.5** : fail2ban ne bloque plus jamais le réseau local ; « Vérifier et réparer » débloque les adresses locales.
- **2.1.4** : dossier d'archive numéroté ; install.sh vérifie la version copiée, ne s'arrête plus sur une erreur d'apt ; version sur la page de connexion.
- **2.1.3** : mots de passe, comptes et alias en service immédiatement ; bouton « Appliquer maintenant » quand un réglage attend.
- **2.1.2** : « Vérifier et réparer » (`mc-email-admin --reparer`) : test de bout en bout comme Outlook, réparation automatique.
- **2.1.1** : install.sh installe les paquets et applique la configuration ; diagnostic qui explique chaque port fermé ; aide Free (PTR, port 25).
- **2.1.0** : LDAP corrigé (livraison aux comptes de l'annuaire, CA du NAS, identifiant uid, tests) ; contact@ + postmaster@/abuse@ ;
  boutons « Parcourir… » pour certificats ; ports 10999/10443/10080/10025/10465/10587/10993 ; droits DKIM ; nettoyage master.cf ;
  mise à jour forcée avec sauvegarde.
