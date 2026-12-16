---
titre: Guide du webmail MCIE Webmail
sous_titre: La messagerie web des utilisateurs — connexion par la seule adresse e-mail, courrier en trois volets, calendrier, contacts, tâches, règles et absence ; installation et administration
numero: 10
couverture: webmail/lecture-html.png
---

# Guide du webmail MCIE Webmail

**MCIE Webmail 1.0.2** est la messagerie web des utilisateurs de MCIE Mail Server. Elle reprend l'organisation d'**Outlook classique** (dossiers à gauche, liste des messages, volet de lecture à droite ; courrier, calendrier, contacts et tâches) avec la charte graphique MCIE. C'est une **application séparée** : elle s'installe avec l'ISO, ou seule sur un serveur existant, et dispose de son propre dépôt GitHub (`mcie-webmail-1.0.2-debian13.zip`).

![Le webmail : dossiers, liste et volet de lecture](images/webmail/lecture-html.png)

## 1. Ce qu'il faut savoir avant de commencer

| Question | Réponse |
|---|---|
| Adresse | `https://IP-DU-SERVEUR:10445` au bureau ; `https://mail.exemple.fr:10445` depuis Internet (port 10445 redirigé sur la box) |
| Identifiant | l'**adresse e-mail** complète, ou seulement `prenom.nom` (le domaine est ajouté) |
| Mot de passe | celui de la boîte : compte local créé dans le portail, ou mot de passe de l'annuaire (LDAP, Active Directory) |
| Réglages à faire par l'utilisateur | **aucun** : serveurs, ports, chiffrement sont repris de MCIE Mail Server |
| Où sont les messages | sur le serveur (IMAP) : les mêmes que dans Outlook, Thunderbird ou le téléphone |
| Où sont contacts, calendrier, tâches, réglages | sur le serveur, par utilisateur (`/var/lib/mcie-webmail`) |
| Navigateurs | Firefox, Chrome, Edge, Safari récents ; écran d'ordinateur ou de tablette |

## 2. Se connecter

> **Un seul compte pour tout le site.** Sur un serveur relié à l'annuaire (par exemple le site **inframcie.fr**), vous vous connectez au webmail avec **votre compte habituel** : le même identifiant et le même mot de passe que pour l'ensemble des services du site. C'est un **compte unique** : changer votre mot de passe dans le webmail le change partout. Cette explication est rappelée sur la page de connexion, sur les pages *Première connexion* et *Mot de passe oublié*, et dans **Aide et guides**.

![Page de connexion du webmail](images/webmail/connexion.png)

1. Ouvrez l'adresse du webmail. En type « bureau graphique » sur le serveur : favori **Webmail MCIE** de Firefox ou menu **Applications › MCIE Mail › MCIE Webmail**.
2. **Adresse e-mail** : `jean.dupont@exemple.fr` (ou `jean.dupont`).
3. **Mot de passe** : l'œil à droite affiche ce que vous tapez.
4. **Se connecter**.

| Message | Signification |
|---|---|
| « Adresse ou mot de passe incorrect » | boîte inexistante ou mot de passe faux ; 5 essais par 5 minutes |
| « Trop de tentatives » | attendez 5 minutes |
| « Serveur de messagerie injoignable » | Dovecot arrêté : prévenez l'administrateur |

Avec un annuaire **Synology** ou **Active Directory** lié (guide 6, § 2.2 bis), la page affiche **Identifiant ou adresse e-mail** : votre identifiant habituel (`jdupont`), votre adresse d'inscription ou votre adresse de messagerie, au choix, avec votre mot de passe habituel.

> **État des tests — Active Directory** : la prise en charge d'Active Directory est fournie mais **n'a pas encore été testée sur un vrai contrôleur de domaine**. Pour le moment, la liaison des boîtes **n'a été testée qu'avec le LDAP Server du Synology** (OpenLDAP). Les tests Active Directory sont prévus pour une **prochaine version**, avec les mises à jour éventuelles qu'ils rendront nécessaires. Signalez tout résultat dans les [Issues](https://github.com/mcie-project/mcie-mail/issues).

### 2 bis. Première connexion et mot de passe oublié

![Connexion avec « Première connexion » et « Mot de passe oublié ? »](images/webmail/connexion-liens.png)

1. Bouton **Première connexion** (boîte jamais utilisée), sous **Se connecter**, ou lien **Mot de passe oublié ?**. Si le libre-service n'est pas activé sur le serveur, la page l'indique : utilisez alors le mot de passe donné par l'administrateur.
2. Saisissez votre identifiant ou une de vos adresses, puis **Recevoir le lien**. La réponse est toujours la même (« Si un compte correspond… ») : c'est une protection.
3. Ouvrez l'e-mail reçu **à votre adresse d'inscription** et cliquez sur le lien (30 minutes pour un mot de passe oublié, 24 heures pour une première connexion ; il ne sert qu'une fois).
4. Choisissez le mot de passe deux fois : les règles passent au vert à mesure que vous tapez.

![Choix du mot de passe](images/webmail/mot-de-passe.png)

| Règle | |
|---|---|
| Longueur | 12 caractères au moins (128 au plus) |
| Variété | 3 types parmi minuscules, majuscules, chiffres, symboles — ou une phrase de passe de 16 caractères et plus |
| Interdits | mots de passe courants, suites (12345, azert), répétitions (aaaa), votre nom, identifiant ou adresse |

Un e-mail de confirmation arrive ensuite à votre adresse d'inscription. **Changer son mot de passe** plus tard : **Réglages › Mon mot de passe** (mot de passe actuel exigé ; vos autres sessions sont fermées). À chaque connexion, le webmail rappelle la date et l'adresse IP de la connexion précédente : signalez toute connexion que vous ne reconnaissez pas.

La session se ferme après **30 minutes** d'inactivité, ou avec le bouton de **déconnexion** en bas de la barre de gauche. Le mot de passe n'est **jamais enregistré** sur le disque ni dans le navigateur.

## 3. L'écran principal

![Boîte de réception](images/webmail/boite.png)

| Zone | Contenu |
|---|---|
| **Barre d'icônes** (à gauche) | Courrier · Calendrier · Contacts · Tâches · Règles et absence · Réglages · **Aide et guides** · Déconnexion (en bas) ; survol = nom |
| **Volet des dossiers** | votre adresse, **Nouveau message**, Boîte de réception, Brouillons, Envoyés, Indésirables, Corbeille, vos dossiers ; nombre de **non lus** à droite ; « Gérer les dossiers » |
| **Barre d'actions** | nom du dossier, **recherche**, actions sur les messages cochés : Lu, Non lu, Suivi, Déplacer (avec la liste des dossiers), Indésirable, Supprimer ; « Vider la corbeille » dans Corbeille et Indésirables |
| **Liste** | expéditeur (destinataire dans Envoyés), objet, date, taille ; non lus en gras avec un trait cyan ; drapeau de suivi ; trombone si pièce jointe ; 50 messages par page |
| **Volet de lecture** | le message cliqué, à droite de la liste |

**Raccourcis clavier** (hors champ de saisie) : **N** nouveau message, **R** répondre, **F** transférer ; dans un message en cours : **Ctrl+Entrée** envoyer.

## 4. Lire un message

| Élément | Détail |
|---|---|
| En-tête | objet, De, À, Cc, date complète, importance (si haute ou basse) |
| Boutons | **Répondre**, **Répondre à tous**, **Transférer**, Non lu, **Suivi**, Supprimer, Source (message brut), Imprimer |
| Pièces jointes | une étiquette par fichier, avec sa taille : clic = téléchargement |
| Contenu HTML | affiché dans un cadre isolé : scripts, formulaires et liens `javascript:` supprimés ; les liens s'ouvrent dans un nouvel onglet |
| **Images distantes** | **bloquées** par défaut (elles servent souvent à savoir si vous avez ouvert le message) : bandeau « N image(s) distante(s) bloquée(s) » et lien **Afficher les images** ; les images intégrées au message s'affichent toujours |
| **Accusé de lecture** | si l'expéditeur en demande un, un bandeau propose **Envoyer l'accusé de lecture** ; rien n'est envoyé sans votre clic |

Ouvrir un message le marque **lu** ; « Non lu » le remet en gras.

## 5. Écrire, répondre, transférer

![Écrire un message](images/webmail/ecrire.png)

| Champ | Utilisation |
|---|---|
| **À** | une ou plusieurs adresses séparées par des virgules ; la saisie propose les **contacts** |
| **Cc / Cci** | bouton « Cc / Cci » ; Cci = copie cachée |
| **Objet** | « RE: » ou « TR: » ajouté automatiquement en réponse ou en transfert |
| **Texte** | message en texte ; la **signature** est ajoutée ; en réponse, le message d'origine est cité (`> `) sous votre texte (réglable) |
| **Importance** | Normale, Haute, Basse (comme dans Outlook) |
| **Accusé de lecture** | case à cocher (cochée par défaut si vous l'avez choisi dans Réglages) |
| **Pièces jointes** | bouton de choix de fichiers, plusieurs fichiers possibles ; en **transfert**, les pièces jointes d'origine sont reprises automatiquement |
| Boutons | **Envoyer** (ou Ctrl+Entrée), **Enregistrer le brouillon**, Annuler |

Après l'envoi, une copie est rangée dans **Envoyés** et les destinataires sont ajoutés aux **contacts**. Taille maximale : celle du serveur (50 Mo par défaut, encodage compris). Un **brouillon** se reprend en cliquant dessus dans « Brouillons » ; il est remplacé à l'enregistrement suivant et supprimé à l'envoi.

En cas d'erreur d'envoi (destinataire refusé, serveur indisponible), le message **n'est pas perdu** : revenez en arrière avec le navigateur, le texte est conservé.

## 6. Ranger : dossiers, suivi, indésirables, recherche

| Action | Comment |
|---|---|
| Sélection multiple | cases à cocher ; « Tout sélectionner » en haut de la liste |
| **Suivi** (drapeau rouge) | bouton Suivi : bascule marqué / non marqué |
| **Déplacer** | choisissez le dossier dans la liste de la barre, puis **Déplacer** |
| **Indésirable** | déplace vers « Indésirables » (créé si besoin) ; aide le filtre antispam du serveur |
| **Supprimer** | vers la **Corbeille** ; dans la Corbeille : suppression définitive (confirmation) |
| **Vider la corbeille** | bouton dans Corbeille ou Indésirables (confirmation) |
| **Rechercher** | champ en haut : cherche dans l'expéditeur, les destinataires, l'objet et le texte du dossier affiché |

![Gérer les dossiers](images/webmail/dossiers.png)

**Gérer les dossiers** : créer (sous-dossier : `Clients/Dupont`, ou `Clients.Dupont` selon le séparateur affiché), **renommer**, **supprimer** (avec son contenu, confirmation). Les dossiers spéciaux (réception, envoyés, brouillons, indésirables, corbeille) sont protégés.

## 7. Contacts

![Contacts](images/webmail/contacts.png)

- **Nouveau contact** : nom, adresse, téléphone, société, notes ; **Modifier** et **Supprimer** dans la liste.
- Les destinataires de vos messages sont **ajoutés automatiquement** (mention « ajouté automatiquement »), comme la liste de saisie semi-automatique d'Outlook.
- Cliquer sur une adresse ouvre un **nouveau message** pour ce contact.
- **Importer** : fichier **vCard (.vcf)** exporté d'Outlook, de Gmail ou d'un téléphone, ou **CSV** `nom;adresse;téléphone`. Les adresses déjà présentes ne sont pas dupliquées.
- **Exporter (vCard)** : tous les contacts dans `contacts.vcf`.

## 8. Calendrier

![Calendrier](images/webmail/calendrier.png)

- **Vue mensuelle** : flèches ‹ › pour changer de mois, **Aujourd'hui** ; le jour courant est encadré en cyan ; clic sur un jour = nouvel événement à cette date ; clic sur un événement = modification.
- **Événement** : titre, date, « jusqu'au » (plusieurs jours), heure et durée (vide = journée entière), lieu, notes.
- **Participants** : indiquez leurs adresses : chacun reçoit une **invitation par e-mail** avec un fichier **.ics** qui s'ajoute à Outlook, Thunderbird, Google Agenda ou au téléphone.
- **Prochains événements** : liste à droite. **Exporter (iCalendar .ics)** : tout le calendrier, à importer dans un autre agenda.

## 9. Tâches

![Tâches](images/webmail/taches.png)

Titre, **échéance**, **priorité** (haute = point d'exclamation), notes. **✓** marque la tâche terminée (barrée), **↺** la remet à faire. Une échéance dépassée s'affiche en rouge. Les tâches non terminées restent en haut, par échéance.

## 10. Règles de courrier et réponse automatique (absence)

![Règles et réponse automatique](images/webmail/regles.png)

Les règles et la réponse automatique sont enregistrées **sur le serveur** (langage Sieve, dans Dovecot, par ManageSieve port 4190) : elles s'appliquent à l'arrivée de chaque message, **même quand le webmail et l'ordinateur sont fermés** — comme les règles « serveur » d'Outlook avec Exchange.

**Réponse automatique** (« Absent du bureau ») :

1. Cochez **Envoyer des réponses automatiques**.
2. Facultatif : dates **du / au** (rien n'est envoyé en dehors).
3. **Une réponse par expéditeur tous les … jours** (3 par défaut) : un correspondant qui écrit dix fois ne reçoit qu'une réponse.
4. Objet et message, puis **Enregistrer la réponse automatique**. Pour l'arrêter : décochez et enregistrez.

**Règles** : « Si [l'expéditeur | les destinataires | l'objet] [contient | est exactement] « texte », alors [déplacer dans le dossier | marquer comme lu | marquer pour suivi | rediriger une copie vers | supprimer] ». Option **Ne pas appliquer les règles suivantes**. Les règles s'appliquent dans l'ordre de la liste.

| Exemple | Si | Alors |
|---|---|---|
| Factures rangées | l'expéditeur contient `factures@` | déplacer dans `Factures` |
| Lettres d'information lues | l'objet contient `[Newsletter]` | marquer comme lu |
| Copie au remplaçant | les destinataires contiennent `support@` | rediriger une copie vers `collegue@exemple.fr` |
| Chef en priorité | l'expéditeur est `direction@exemple.fr` | marquer pour suivi |

## 11. Réglages

![Réglages](images/webmail/reglages.png)

| Réglage | Effet |
|---|---|
| **Nom affiché** | nom de l'expéditeur dans vos messages (proposé d'après l'adresse) |
| **Signature** | ajoutée aux nouveaux messages, réponses et transferts |
| Messages par page | 25, 50, 100 ou 200 |
| Répondre au-dessus du message cité | comme Outlook (sinon : en dessous) |
| Toujours afficher les images distantes | déconseillé (pistage) |
| Demander un accusé de lecture par défaut | case cochée dans chaque nouveau message |

Le tableau **Ma boîte aux lettres** donne les réglages à recopier dans **Outlook, Thunderbird ou un téléphone** (serveur, ports, chiffrement). Le **mot de passe** de la boîte se change auprès de l'administrateur (portail, Messagerie › Comptes) ou dans l'annuaire.

### 11 ter. Certificat TLS du webmail

Le webmail présente **le même certificat TLS que la messagerie** de MCIE Mail Server (Let's Encrypt de `mail.inframcie.fr` ou vos fichiers) et le suit après chaque renouvellement. Contrôle et réglage : `sudo mcie-certificat-webmail --etat` puis `sudo mcie-certificat-webmail` (annexe C, § 7 bis).

### 11 bis. Aide et guides

L'icône **Aide et guides** (point d'interrogation, dans la barre de gauche) ouvre la page **/aide** : le rappel du **compte unique** du site, ce guide et le Manuel 3 en **HTML** et en **PDF**, plus les réponses aux questions fréquentes (première connexion, mot de passe oublié, absence, réglages smartphone / Thunderbird). La page est aussi accessible **sans être connecté**, par le lien « Aide et guides du webmail » de la page de connexion. Les guides sont installés par `install.sh` dans `/opt/mcie-webmail/guides`. Le webmail se met à jour avec MCIE Mail Server : **Aide › Mise à jour (GitHub)** dans le portail, ou `sudo mcie-mise-a-jour` (annexe C).

## 12. Pour l'administrateur : installation et exploitation

### 12.1 Installation

| Cas | Commande |
|---|---|
| ISO MCIE Mail | **automatique** au premier démarrage, après l'application |
| Debian 13 avec MCIE Mail Server installé par `install.sh` | `unzip mcie-webmail-1.0.2-debian13.zip && cd mcie-webmail-1.0.2 && sudo sh install.sh` |
| Autre port | `sudo sh install.sh --port 8443` |
| Désinstaller (données gardées) | `sudo sh install.sh --desinstaller` |

L'installation copie le code dans `/opt/mcie-webmail`, crée la commande `mcie-webmail`, le service **`mcie-webmail`**, déclare le port **webmail** dans MCIE Mail Server (le pare-feu de MCIE l'ouvre, la page **Messagerie › Webmail** du portail l'affiche) et reprend le **certificat** du portail.

![La page Webmail du portail MCIE](images/captures/webmail.png)

### 12.2 Configuration

Par défaut `/etc/mcie-webmail/config.json` contient `"suivre_mcie": true` : ports IMAP (10993, SSL), SMTP (10587, STARTTLS), Sieve (4190), nom du serveur, domaines, taille maximale et port du webmail sont **lus dans la configuration de MCIE** à chaque requête. Un changement dans le portail (nouveau domaine, port) est donc pris en compte sans rien faire ; seul un changement de **port du webmail** demande `sudo systemctl restart mcie-webmail`.

```bash
mcie-webmail --afficher-config          # configuration effective
sudo systemctl status mcie-webmail      # état
journalctl -u mcie-webmail -e           # journal (connexions, erreurs)
sudo mcie-config                        # menu 7 : adresse, port, arrêt / démarrage
```

### 12.3 Accès depuis Internet

1. Box : rediriger le port **10445** (TCP) vers l'adresse fixe du serveur (guide 4).
2. DNS : `mail.exemple.fr` pointe déjà vers l'IP publique (guide 5).
3. Certificat : avec Let's Encrypt, cochez « Utiliser aussi ce certificat pour l'administration » dans **Réglages et TLS** : le webmail l'utilise aussi (redémarrez `mcie-webmail`).
4. Plus simple : `sudo mcie-configurer-domaine --email-le vous@gmail.com` règle le webmail pour `mail.inframcie.fr` (titre « MCIE Webmail — inframcie.fr », certificat Let's Encrypt, renouvellement) ; les utilisateurs ouvrent **https://mail.inframcie.fr:10445** (guide 9, § 12.1).

### 12.4 Sécurité

HTTPS uniquement (TLS 1.2 minimum) ; sessions en mémoire (le mot de passe n'est jamais écrit) ; cookies `HttpOnly`, `Secure`, `SameSite=Strict` ; jeton anti-falsification (CSRF) et contrôle d'origine ; politique de sécurité du contenu stricte ; messages HTML nettoyés et isolés ; images distantes bloquées ; 5 essais de connexion par 5 minutes ; service systemd durci (système en lecture seule, écriture limitée à `/var/lib/mcie-webmail`).

### 12.5 Sauvegarde et mise à jour

Les messages sont dans les boîtes (sauvegarde de MCIE). Les données propres au webmail (contacts, calendrier, tâches, règles, réglages) sont dans **`/var/lib/mcie-webmail`** : ajoutez ce dossier à vos sauvegardes. Mise à jour : nouvelle version décompressée, puis `sudo sh install.sh` (données et configuration conservées).

### 12.6 Publier sur GitHub

Le webmail fait partie du dépôt **MCIE Mail** (dossier `mcie-webmail/`, guide 7, § 10). Il peut aussi être publié seul : le projet `mcie-webmail-1.0.2` est autonome : `README.md` (présentation, fonctions, installation, configuration), `install.sh`, `mcie-webmail.service`, `mciewebmail/` (code), `docs/captures/` et ce guide en PDF dans `docs/guide/`.

```bash
cd mcie-webmail-1.0.2
git init && git add . && git commit -m "MCIE Webmail 1.0.2"
git branch -M main
git remote add origin https://github.com/mcie-project/mcie-webmail.git
git push -u origin main
git tag v1.0.2 && git push --tags
```

Choisissez et ajoutez un fichier `LICENSE` avant de rendre le dépôt public.

## 13. Dépannage

| Symptôme | Cause | Solution |
|---|---|---|
| La page ne s'ouvre pas | service arrêté, port fermé, mauvaise adresse | `sudo systemctl status mcie-webmail` ; `https://` et `:10445` ; pare-feu : portail › Appliquer |
| Alerte de certificat | certificat auto-signé (type serveur) | accepter l'alerte, importer `mcie-ca.crt` (type bureau) ou certificat Let's Encrypt |
| « Adresse ou mot de passe incorrect » | boîte inexistante, mot de passe, compte d'annuaire non activé | portail › Comptes / Annuaire ; test avec Thunderbird |
| « Serveur de messagerie injoignable » | Dovecot arrêté ou port IMAP changé | `sudo systemctl status dovecot` ; `sudo mc-email-admin --reparer` |
| Envoi impossible : authentification SMTP | port submission fermé ou modifié | `mcie-webmail --afficher-config` ; portail › Diagnostic |
| Envoi impossible : destinataire refusé | adresse erronée, domaine inexistant | corriger l'adresse ; le texte est conservé (retour arrière) |
| Règles non enregistrées : « ManageSieve » | service ManageSieve de Dovecot absent ou arrêté (port 4190) | `ss -ltn` (le port 4190 doit apparaître) ; `sudo mc-email-admin --reparer` |
| Pièce jointe refusée | taille maximale dépassée | portail › Réglages et TLS : taille maximale ; ou lien de partage |
| Images absentes dans un message | images distantes bloquées (protection) | lien « Afficher les images » |
| Déconnecté souvent | 30 minutes d'inactivité, ou adresse IP du navigateur qui change (4G) | reconnectez-vous ; `"session_min"` dans la configuration |
