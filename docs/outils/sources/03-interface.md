---
titre: Guide de l'interface d'administration
sous_titre: MCIE Mail Server page par page — captures d'écran annotées, rôle de chaque zone, ordre des réglages et pièges à éviter
numero: 3
couverture: captures/tableau-de-bord.png
---

# Guide de l'interface d'administration (page par page)

Ce guide présente **chaque page** de l'interface web de MCIE Mail Server, avec une capture d'écran annotée : les numéros orange sur l'image renvoient aux explications sous la capture. Les captures ont été faites sur un **serveur de démonstration** (domaine `exemple.fr`, cinq comptes d'exemple) ; sur votre serveur, les valeurs seront les vôtres.

> **Adresse de l'interface** : `https://ADRESSE-IP-DU-SERVEUR:10999` depuis un PC du réseau local, ou `https://localhost:10999` sur le serveur lui-même (type bureau graphique : raccourci sur le bureau, et Firefox l'ouvre tout seul). Type serveur : l'adresse s'affiche à l'écran de connexion de la console et avec la commande `mcie-portail`. Le port 10999 ne doit **jamais** être ouvert sur Internet.

## 1. Se connecter

![Page de connexion](images/captures/connexion-annotee.png)

1. **Identifiant** : `admin` (créé à l'installation), ou un autre administrateur créé dans « Comptes admin et 2FA ».
2. **Mot de passe** : au tout premier accès, le mot de passe initial **`admin`** ; ensuite le vôtre (12 caractères minimum). Le **petit œil** à droite du champ affiche ou masque ce que vous tapez. Oublié ? Sur le serveur : `sudo mc-email-admin --set-password` (l'interface proposera ensuite de le changer, § 1 bis).
3. **Code à 6 chiffres** : seulement si la double authentification est activée (§ 20) ; laissez vide sinon.
4. **Se connecter** : après plusieurs échecs, l'adresse est temporairement bloquée (protection contre les essais de mots de passe).
5. **Version** de l'application : à vérifier après chaque mise à jour (recharger avec **Ctrl+F5**).

**Alerte de certificat** à la première connexion (type serveur) : le certificat de l'interface est auto-signé. Cliquez « Paramètres avancés » puis « Continuer vers le site ». Pour la supprimer : certificat de l'autorité locale (type bureau, guide 7 § 4 ter) ou votre certificat (§ 10, case « Utiliser aussi ce certificat pour l'administration »).

![L'œil affiche le mot de passe tapé](images/captures/connexion-oeil.png)

**Premier accès** : tant que le compte `admin` a encore le mot de passe initial, la page de connexion affiche un encadré « Premier accès » avec l'identifiant `admin` et le mot de passe `admin`. Il disparaît dès que le mot de passe est changé.

![Encadré « Premier accès » sur la page de connexion](images/captures/connexion-premier-acces.png)

## 1 bis. Première connexion : choisir votre mot de passe

À la **première connexion** d'un administrateur (compte `admin` avec le mot de passe initial `admin`, administrateur ajouté dans « Comptes admin et 2FA », ou mot de passe remis par `sudo mc-email-admin --set-password`), l'interface n'affiche pas tout de suite le tableau de bord : elle propose de choisir un mot de passe personnel.

![Première connexion : la page vide](images/captures/premiere-connexion.png)

| Élément | Rôle |
|---|---|
| **Nouveau mot de passe** | 12 caractères minimum ; sous le champ, un compteur : « ✗ 8 caractères sur 12 minimum » en rouge, puis « ✓ 17 caractères » en vert |
| **Répétez le nouveau mot de passe** | la même saisie ; sous le champ : « ✓ Les deux mots de passe sont identiques » ou « ✗ Les deux mots de passe sont différents » (le bouton refuse alors d'envoyer) |
| **Œil** (à droite de chaque champ) | clic : le mot de passe s'affiche en clair, l'œil est barré ; nouveau clic : il est masqué. Avant l'envoi, les champs repassent toujours en mode masqué |
| **Changer le mot de passe** | enregistre le nouveau mot de passe (haché, jamais en clair) et ouvre le tableau de bord |
| **Garder le mot de passe actuel** | proposé seulement si le mot de passe a été **choisi** par vous (installation avec `MCEMAIL_ADMIN_PASSWORD` ou `reponses.cfg`, ajout d'un administrateur) ; **absent** avec le mot de passe initial `admin`, qui doit être changé |

![Avec le mot de passe initial admin : changement obligatoire](images/captures/premiere-connexion-defaut.png)

![Les deux saisies diffèrent : message en rouge](images/captures/premiere-connexion-differents.png)

![Les deux saisies sont identiques : message en vert, mots de passe affichés avec l'œil](images/captures/premiere-connexion-identiques.png)

Contrôles faits par le serveur (même si le navigateur est contourné) : 12 caractères minimum, deux saisies identiques, pas de mot de passe trop simple (`admin`, `password`…), et un mot de passe **différent** de l'actuel (sinon : « Ce mot de passe est celui que vous utilisez déjà »). Tant qu'aucun des deux boutons n'est cliqué, toutes les autres pages ramènent à cet écran. Chaque choix est inscrit dans le **Journal d'audit** (« première connexion : mot de passe changé » ou « … conservé »).

> L'œil existe sur **tous** les champs de mot de passe de l'interface : connexion, « Mon mot de passe », ajout d'un administrateur, relais SMTP, annuaire LDAP, tests IMAP/SMTP.

## 2. Le menu : six rubriques

![Menu latéral](images/captures/menu-lateral.png)

| Rubrique | Pages | À quoi elle sert |
|---|---|---|
| **Pilotage** | Tableau de bord, Assistant de démarrage, Diagnostic | voir l'état, suivre la mise en service, tout vérifier |
| **Messagerie** | Domaines, Comptes, Alias et redirections, Annuaire LDAP / AD, Webmail | qui reçoit quoi, avec quel mot de passe, et l'accès web des utilisateurs |
| **Protection** | Antispam et antivirus, Expéditeurs autorisés / bloqués, fail2ban, Pare-feu | filtrer le courrier et les attaques |
| **Serveur** | Réglages et TLS, Installation, DNS, Délivrabilité, Ports, box, DNS public et local, Configuration des clients | ce qui se règle une fois : nom, certificat, DNS, box |
| **Exploitation** | File d'attente, Journaux et suivi, Tests, Appliquer, Sauvegardes | la vie quotidienne |
| **Administration** | Comptes admin et 2FA, Journal d'audit | sécuriser l'accès à l'interface |

**Ordre conseillé la première fois** : Assistant de démarrage → Réglages et TLS → Domaines → Comptes → Appliquer → DNS → Ports, box… → Délivrabilité → Diagnostic.

## 3. Tableau de bord

![Tableau de bord](images/captures/tableau-de-bord-annotee.png)

1. **Services** : Postfix (SMTP), Dovecot (IMAP), Rspamd, Redis, fail2ban (et ClamAV s'il est activé). Tous doivent être « **active** » en vert. Un service rouge : page « Appliquer », puis « Journaux et suivi ».
2. **Ports** : 10025 (réception), 10465 et 10587 (envoi), 10993 (IMAPS), 4190 (Sieve). « **ouvert** » signifie que le service écoute **sur le serveur** ; cela ne dit rien de la box (voir § 14).
3. **Ressources** : charge, mémoire, disque. Au-delà de 85 % de disque, prévoir de l'espace : les boîtes sont dans `/var/mail/vhosts`.
4. **24 dernières heures** : messages délivrés, reportés (nouvel essai plus tard), rebonds, refusés à l'entrée (spam, inconnus), connexions IMAP, échecs d'authentification, courriers indésirables. Beaucoup d'**échecs d'authentification** = quelqu'un essaie des mots de passe (fail2ban le bannira).

Un bandeau orange en haut (« La configuration n'a jamais été appliquée » ou « Un réglage attend ») propose le bouton **Appliquer maintenant**.

## 4. Assistant de démarrage

![Assistant de démarrage](images/captures/assistant-annotee.png)

Les neuf étapes de la mise en service, avec un état (OK, À surveiller, Problème) et un bouton vers la page qui corrige.

1. **Système** : Debian 13 attendu (« Debian GNU/Linux 13 (trixie) »).
2. **Paquets** : tous les paquets de messagerie installés ; sinon bouton « Installer ».
3. **Certificat TLS** : « Let's Encrypt » ou « vos fichiers » = OK ; « auto-signé » = essais seulement.
4. **Application** : date de la dernière application de la configuration.
5. **DNS** : toujours « À surveiller » tant que vous n'avez pas publié MX, SPF, DKIM, DMARC et le DNS inverse.
6. **Voir les enregistrements** : ouvre la page DNS avec les valeurs exactes à recopier.

## 5. Domaines

![Domaines](images/captures/domaines-annotee.png)

1. **Domaines de messagerie** : un domaine par ligne, avec son état, l'adresse de contact créée automatiquement (`contact@`), la clé **DKIM** (« clé présente ») et le nombre de comptes.
2. **Nouveau mot de passe** : régénère le mot de passe de `contact@domaine` (affiché une seule fois).
3. **Régénérer DKIM** : crée une nouvelle clé de signature ; il faut alors **republier** l'enregistrement `mail._domainkey` dans le DNS (sinon vos messages échouent au contrôle DKIM).
4. **Ajouter un domaine** : nom du domaine et sélecteur DKIM (laisser `mail`). La boîte `contact@` est créée, `postmaster@` et `abuse@` y sont redirigés.

Le **fourre-tout** (« catch-all ») reçoit tout ce qui est adressé à une adresse inconnue du domaine : pratique, mais il attire beaucoup de spam.

## 6. Comptes

![Comptes](images/captures/comptes-annotee.png)

1. **Comptes locaux** : adresse, nom, quota, règles (filtres), état. Ici cinq comptes d'exemple.
2. **Modifier** : nom, mot de passe, quota, redirection, réponse d'absence. **Désactiver** bloque la connexion sans rien effacer ; **Supprimer** retire le compte (les messages restent dans `/var/mail/vhosts` jusqu'à nettoyage).
3. **Ajouter un compte** : adresse complète (`prenom.nom@exemple.fr`), nom affiché, mot de passe (12 caractères minimum), quota (vide = valeur par défaut).
4. **Conserver une copie dans la boîte** : avec une redirection vers une autre adresse, garde aussi le message ici.
5. **Réponse automatique d'absence** : objet, texte et délai entre deux réponses au même expéditeur.

Les comptes et mots de passe sont **en service immédiatement**, sans « Appliquer ». En mode annuaire (§ 8), les comptes viennent du NAS ou de l'Active Directory.

## 7. Alias et redirections

![Alias](images/captures/alias-annotee.png)

1. **Alias** existants : `postmaster@` et `abuse@` (obligatoires), `info@` → plusieurs personnes, `factures@` → la comptabilité.
2. **Nouvel alias ou liste de diffusion** : une adresse qui n'est pas une boîte ; `@exemple.fr` seul = fourre-tout.
3. **Destinataires** : une adresse par ligne (internes ou externes).

## 8. Annuaire LDAP / Active Directory

> **État des tests — Active Directory** : la prise en charge d'Active Directory est fournie mais **n'a pas encore été testée sur un vrai contrôleur de domaine**. Pour le moment, la liaison des boîtes **n'a été testée qu'avec le LDAP Server du Synology** (OpenLDAP). Les tests Active Directory sont prévus pour une **prochaine version**, avec les mises à jour éventuelles qu'ils rendront nécessaires. Signalez tout résultat dans les [Issues](https://github.com/mcie-project/mcie-mail/issues).

![Annuaire](images/captures/annuaire-annotee.png)

1. **Source des comptes** : comptes locaux, LDAP (Synology LDAP Server, OpenLDAP) ou Active Directory.
2. **Type d'annuaire** et **Serveur** : `ldap://IP:389` (avec StartTLS) ou `ldaps://IP:636`.
3. **Base DN** : par exemple `dc=inframcie,dc=fr` (Synology : DSM › LDAP Server › Paramètres).
4. **Compte de lecture** : un compte de service sans droits particuliers suffit.
5. **StartTLS** : chiffre la connexion ; importez le **certificat d'autorité** du NAS ou de l'AD plus bas (« Parcourir… ») plutôt que de cocher « Ne pas vérifier ».

Ensuite : les deux boutons de test (liaison, puis un utilisateur et son mot de passe), puis « 3. Adresses de messagerie des comptes » (guide 6, § 2).

## 9. Antispam et antivirus

![Antispam](images/captures/antispam-annotee.png)

1. **Antispam Rspamd** (recommandé) : filtre, signe en DKIM, vérifie SPF/DKIM/DMARC.
2. **Greylisting** : retarde les expéditeurs inconnus de quelques minutes (beaucoup moins de spam ; un premier message peut arriver en retard).
3. **Antivirus ClamAV** : environ 1 Go de mémoire en plus.
4. **Seuils** : au-dessus du seuil « indésirable », le message va dans le dossier **Junk** ; au-dessus du seuil de rejet, il est refusé à l'entrée. Valeurs par défaut adaptées ; en cas de faux positifs, ajoutez l'expéditeur dans « Expéditeurs autorisés ».

Pages voisines : **Expéditeurs autorisés / bloqués** (listes blanches et noires), **fail2ban** (adresses bannies, bouton « Débannir » ; le réseau local n'est jamais banni), **Pare-feu** (nftables, table dédiée qui ne touche pas aux règles de fail2ban : port SSH, **réseaux autorisés pour SSH et l'administration** ; après une modification, une **confirmation** est demandée dans un délai donné, sinon les règles sont retirées automatiquement — protection contre le verrouillage).

![fail2ban](images/captures/fail2ban.png)

![Pare-feu](images/captures/parefeu.png)

## 10. Réglages et TLS

![Réglages et TLS](images/captures/reglages-tls-annotee.png)

1. **Rappel du port 25** : les autres serveurs envoient toujours sur le port 25 ; la box doit le rediriger vers **10025** (guide 4).
2. **Nom complet du serveur** : `mail.exemple.fr` ; il doit exister dans le DNS (enregistrement A) et correspondre à `hostname -f` (guide 2, § 7).
3. **Source du certificat** : auto-signé (essais), **Let's Encrypt** (port 80 → 10080 nécessaire) ou **vos fichiers** (boutons « Parcourir… » pour certificat, clé et chaîne).
4. **Utiliser aussi ce certificat pour l'administration** : supprime l'alerte du navigateur quand vous ouvrez l'interface **par le nom** du serveur.

Plus bas : taille maximale d'un message, quota par défaut, réseaux de confiance, **relais SMTP** (si le FAI bloque le port 25 sortant : serveur, port 465, identifiant, mot de passe) et **ports** de chaque service. Tout changement ici demande « Appliquer ».

## 11. Installation

![Installation](images/captures/installation.png)

Liste des paquets nécessaires et de leur état ; bouton pour installer ceux qui manquent (équivalent de `sudo mc-email-admin --installer-paquets`).

## 12. DNS

![DNS](images/captures/dns-annotee.png)

1. **Serveur** : l'enregistrement **A** `mail.exemple.fr` → votre IP publique, et le **DNS inverse (PTR)** à demander au fournisseur d'accès.
2. **DKIM** (`mail._domainkey`) : la clé publique à copier **en entier** dans un enregistrement TXT.
3. **DMARC** (`_dmarc`) : la politique ; commencez par `p=none`, passez à `p=quarantine` quand tout est correct.

Le bouton **Vérifier le DNS public** (en bas) compare ce qui est publié à ce qui est attendu. Méthode chez chaque hébergeur : guide 5, § 3.

## 13. Délivrabilité

![Délivrabilité](images/captures/delivrabilite-annotee.png)

1. **Pourquoi mes messages arrivent-ils en indésirables ?** : les quatre contrôles des grands fournisseurs (SPF, DKIM, DMARC, DNS inverse et listes noires).
2. **Analyser** : vérifie chaque point pour le domaine et donne la **correction exacte** et la zone DNS à recopier.
3. **Envoyer le test** : envoie un message à votre adresse Gmail/iCloud ou à l'adresse de **mail-tester.com** (note sur 10).

## 14. Ports, box, DNS public et local

![Ports et box](images/captures/ports-annotee.png)

1. **Redirections à créer** sur la box, calculées d'après **vos** ports.
2. **SMTP (réception)** : port public **25** → port **10025** du serveur. C'est la seule traduction obligatoire (avec 80 → 10080 pour Let's Encrypt).
3. **Administration (facultatif, déconseillé depuis Internet)** : ne redirigez **pas** le port 10999.
4. **Box FAI** : le chemin exact du menu de redirection pour chaque box et routeur connus (Freebox, Livebox, Bbox, SFR, TP-Link, pfSense…), puis les hébergeurs DNS et le DNS local.

## 15. Configuration des clients

![Clients](images/captures/clients-annotee.png)

1. **Paramètres à donner aux utilisateurs** : les valeurs exactes de votre serveur.
2. **Réception IMAP** : `mail.exemple.fr`, port **10993**, SSL/TLS, identifiant = adresse complète.
3. **Envoi SMTP** : port **10465** (SSL/TLS) ou **10587** (STARTTLS).
4. **Depuis le réseau local** : toujours le **nom**, jamais l'IP (Outlook : erreur 0x800CCC0E) ; DNS local ou fichier hosts.

## 16. Diagnostic et « Vérifier et réparer »

![Diagnostic](images/captures/diagnostic-annotee.png)

1. **Lancer le diagnostic** : système, services, ports, certificat, relais ouvert, port 25 sortant, DKIM, disque, file d'attente.
2. **Vérifier et réparer** : test de bout en bout comme le ferait Outlook (connexion IMAP, envoi, réception) ; répare ce qui peut l'être et liste les redirections à créer sur la box.
3. **Listes noires** : l'IP publique est-elle listée (Spamhaus, Barracuda…) ?

Même chose en ligne de commande :

![Diagnostic en ligne de commande](images/terminal/t09-diagnostic.png)

Lecture : **OK** en vert, **ATT** (à surveiller) en jaune. Sur cette capture (serveur de démonstration sans accès Internet), le diagnostic signale par exemple que le **port 25 sortant** est bloqué et indique la solution chez Free ou le relais SMTP.

## 17. Appliquer

![Appliquer](images/captures/appliquer-annotee.png)

1. **Appliquer la configuration** : écrit les fichiers de Postfix, Dovecot, Rspamd, fail2ban et nftables, les **vérifie** (`postfix check`, `doveconf`, `rspamadm configtest`), recharge les services ; en cas d'erreur, l'ancienne configuration est **remise automatiquement**.
2. **Aperçu** : montre les fichiers qui seront écrits, avant de les écrire.

À faire après tout changement dans Réglages et TLS, Antispam, Annuaire, Pare-feu ou Ports.

## 18. Exploitation : file d'attente, journaux, tests

![File d'attente](images/captures/file-attente.png)

**File d'attente** : messages en attente de livraison (destinataire injoignable, relais refusé) ; relancer ou supprimer.

![Journaux](images/captures/journaux-annotee.png)

1. **Source** : Postfix, Dovecot, Rspamd, fail2ban… 2. **Filtrer** : une adresse, un identifiant de message, une IP. 3. **Afficher** : les dernières lignes correspondantes, pour suivre un message de bout en bout.

![Tests](images/captures/tests.png)

**Tests** : envoyer un message de test, tester une connexion IMAP ou SMTP avec un compte.

## 19. Sauvegardes

![Sauvegardes](images/captures/sauvegardes-annotee.png)

1. **Instantanés** : pris automatiquement avant chaque « Appliquer » (les 30 derniers) ; bouton « Restaurer les fichiers ».
2. **Télécharger la sauvegarde** : archive de la configuration, des clés DKIM et des fichiers générés (elle contient des **secrets** : à garder en lieu sûr).
3. **Restaurer une sauvegarde** : sur un serveur neuf, après l'installation ; puis « Appliquer ». Les boîtes (`/var/mail/vhosts`) se sauvegardent à part (guide 6, § 6).

## 19 bis. Webmail

![La page Webmail du portail](images/captures/webmail.png)

**Messagerie › Webmail** indique si **MCIE Webmail** est installé et actif, donne son adresse au **réseau local** (`https://IP:10445`) et depuis **Internet** (`https://mail.exemple.fr:10445`, après redirection du port sur la box), et un bouton **Ouvrir le webmail**. Les utilisateurs se connectent avec leur **adresse e-mail** et le mot de passe de leur boîte : rien d'autre à configurer. Le port se change dans **Réglages et TLS** (ligne « Webmail MCIE (HTTPS) ») ; le pare-feu de MCIE l'ouvre automatiquement. Utilisation complète : **guide 10**.

## 20. Comptes admin et double authentification

![Sécurité](images/captures/securite-2fa-annotee.png)

1. **Mon mot de passe** : changer le mot de passe de l'administrateur connecté (mot de passe actuel, nouveau, puis le nouveau **répété** ; l'œil affiche chaque saisie, et les messages verts/rouges indiquent la longueur et si les deux saisies sont identiques). Un administrateur ajouté ici devra, à sa première connexion, choisir son propre mot de passe (§ 1 bis).
2. **Double authentification (TOTP)** : un code à 6 chiffres en plus du mot de passe.
3. **Préparer l'activation** : affiche une **clé** (et un lien `otpauth://`) à ajouter dans une application d'authentification (FreeOTP, Aegis, Google ou Microsoft Authenticator, Bitwarden…), puis demande un premier code à 6 chiffres pour confirmer (« Valider et activer »). Notez la clé en lieu sûr : sans elle et sans le téléphone, seule la commande `sudo mc-email-admin --set-password` sur le serveur permet de reprendre la main.
4. **Administrateurs** : un compte par personne ; plus bas, **adresses autorisées** à se connecter (ex. `192.168.1.0/24`) et durée d'inactivité avant déconnexion.

![Journal d'audit](images/captures/audit.png)

**Journal d'audit** : qui a fait quoi, quand, depuis quelle adresse (connexions, modifications, restaurations).
