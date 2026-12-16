# MCIE Webmail 1.0.2

> **MCIE Mail pour Debian 13** « trixie ». Une **version pour Rocky Linux** est prévue prochainement (mêmes applications, adaptées à `dnf`, SELinux et `firewalld`).

Dépôt du projet : https://github.com/mcie-project/mcie-mail · ISO : https://github.com/mcie-project/mcie-mail/releases · Issues : https://github.com/mcie-project/mcie-mail/issues

Messagerie web de **MCIE Mail Server** (Debian 13) : courrier, calendrier, contacts, tâches, règles et réponse automatique,
dans une interface en trois volets inspirée d'Outlook classique, avec la charte graphique MCIE (fond nuit, accents cyan).

![Boîte de réception](docs/captures/lecture-html.png)

- **Aucune configuration pour l'utilisateur** : il se connecte avec son **adresse e-mail** (ou seulement `prenom.nom`) et le mot de passe de sa boîte.
  Serveurs, ports, chiffrement et domaine sont repris automatiquement de MCIE Mail Server.
- **Python 3 seul** (bibliothèque standard), aucune base de données, aucun paquet supplémentaire.
- Fonctionne aussi avec un autre serveur IMAP/SMTP (Dovecot, Postfix…) : voir « Configuration ».

## Fonctions

| Module | Fonctions |
|---|---|
| **Courrier** | dossiers avec nombre de non lus, liste paginée, volet de lecture, recherche, sélection multiple ; lu / non lu, **suivi (drapeau)**, déplacer, **indésirable**, supprimer (corbeille), vider la corbeille ; répondre, répondre à tous, **transférer avec les pièces jointes** ; **importance** haute/basse, **accusé de lecture** (demande et envoi) ; pièces jointes (envoi multiple, téléchargement) ; **brouillons** ; source du message, impression ; raccourcis clavier (N nouveau, R répondre, F transférer, Ctrl+Entrée envoyer) |
| **Sécurité des messages** | HTML nettoyé (scripts, formulaires, `javascript:`, attributs `on…` supprimés), affiché dans un cadre isolé (*sandbox* + CSP) ; **images distantes bloquées** (pistage) avec bouton « Afficher les images » ; images intégrées (cid) affichées |
| **Dossiers** | créer, renommer, supprimer, sous-dossiers ; dossiers spéciaux reconnus (SPECIAL-USE ou nom) |
| **Contacts** | carnet d'adresses, saisie semi-automatique, **collecte automatique** des destinataires, import vCard / CSV, export vCard |
| **Calendrier** | vue mensuelle, événements (journée ou horaire, sur plusieurs jours, lieu, notes), **invitations par e-mail avec fichier .ics**, export iCalendar |
| **Tâches** | échéance, priorité, terminée / à refaire, retard signalé |
| **Règles et absence** | règles serveur (expéditeur, destinataires ou objet → déplacer, marquer lu, suivi, rediriger une copie, supprimer) et **réponse automatique** avec dates, publiées dans Dovecot par **ManageSieve** : elles fonctionnent même webmail fermé |
| **Réglages** | nom affiché (déduit de l'adresse à la première connexion), signature, messages par page, réponse au-dessus, images, accusé par défaut |

Sécurité de l'application : HTTPS (TLS 1.2+), sessions en mémoire uniquement (le mot de passe n'est jamais écrit sur disque),
cookies `HttpOnly` + `SameSite=Strict` + `Secure`, jeton CSRF, contrôle d'origine, CSP stricte, 5 essais de connexion par 5 minutes et par adresse IP,
déconnexion après 30 minutes d'inactivité, service systemd durci.

## Installation (sur le serveur MCIE Mail Server)

```bash
unzip mcie-webmail-1.0.2-debian13.zip && cd mcie-webmail-1.0.2
sudo sh install.sh                # puis : https://IP-DU-SERVEUR:10445
```

L'ISO **MCIE Mail Server** installe le webmail automatiquement au premier démarrage.

| Élément | Emplacement |
|---|---|
| Code | `/opt/mcie-webmail` · commande `mcie-webmail` |
| Service | `mcie-webmail.service` (`systemctl status mcie-webmail`, `journalctl -u mcie-webmail`) |
| Configuration | `/etc/mcie-webmail/config.json` |
| Données des utilisateurs | `/var/lib/mcie-webmail/utilisateurs/<empreinte>/` (réglages, contacts, calendrier, tâches, règles ; droits 600) |
| Port | **10445** (HTTPS) ; à rediriger sur la box pour un accès depuis Internet |

## Configuration

Avec MCIE Mail Server sur la même machine (`"suivre_mcie": true`, par défaut), rien à régler. Sinon, `/etc/mcie-webmail/config.json` :

```json
{
 "suivre_mcie": false,
 "port": 10445,
 "domaines": ["exemple.fr"],
 "imap":  {"hote": "127.0.0.1", "port": 993, "securite": "ssl", "verifier_cert": false},
 "smtp":  {"hote": "127.0.0.1", "port": 587, "securite": "starttls", "verifier_cert": false},
 "sieve": {"hote": "127.0.0.1", "port": 4190},
 "cert": "/etc/ssl/certs/mon-certificat.pem",
 "cle": "/etc/ssl/private/ma-cle.pem",
 "session_min": 30,
 "taille_max_mo": 25
}
```

`securite` : `ssl`, `starttls` ou `aucune`. Puis `sudo systemctl restart mcie-webmail`. Vérification : `mcie-webmail --afficher-config`.

## Première connexion, mot de passe oublié, changement de mot de passe

Quand MCIE Mail Server lie les boîtes à l'annuaire Synology (`mail2`), la page de connexion accepte l'**identifiant**, l'**adresse
d'inscription** ou l'**adresse de la boîte**, et propose **Première connexion** et **Mot de passe oublié ?** : un lien à usage unique est
envoyé à l'adresse d'inscription, puis l'utilisateur choisit un mot de passe (12 caractères minimum, règles affichées en direct,
contrôlées par le serveur). **Réglages › Mon mot de passe** permet de le changer (ancien mot de passe exigé, autres sessions fermées).
La date et l'adresse IP de la connexion précédente sont rappelées à chaque connexion. Le webmail ne détient ni les jetons ni le compte
d'écriture de l'annuaire : il passe par l'API interne de MCIE Mail Server (127.0.0.1).

## Avec mail.inframcie.fr (commande `mcie-configurer-domaine`)

Sur un serveur MCIE Mail Server, `sudo mcie-configurer-domaine --email-le vous@gmail.com` configure aussi le webmail :
titre « MCIE Webmail — inframcie.fr », domaine et nom de serveur `mail.inframcie.fr`, et **certificat Let's Encrypt**
du serveur (plus d'alerte dans le navigateur), rechargé automatiquement à chaque renouvellement. Les utilisateurs se connectent sur
**https://mail.inframcie.fr:10445** avec leur adresse `prenom.nom@inframcie.fr` (ou seulement `prenom.nom`).

Résultat dans `/etc/mcie-webmail/config.json` :

```json
{
 "suivre_mcie": true,
 "titre": "MCIE Webmail — inframcie.fr",
 "nom_serveur": "mail.inframcie.fr",
 "domaines": ["inframcie.fr"],
 "cert": "/etc/letsencrypt/live/mail.inframcie.fr/fullchain.pem",
 "cle": "/etc/letsencrypt/live/mail.inframcie.fr/privkey.pem"
}
```

## Essais sans serveur de messagerie

```bash
pip install pymap aiosmtpd
pymap --port 10143 --cert c.pem --key k.pem dict --demo-data --demo-user jean@exemple.fr --demo-password Essai-2026
MCIEWM_ROOT=/tmp/essai python3 -m mciewebmail --no-tls --port 18445   # config dans /tmp/essai/etc/mcie-webmail/config.json
```

## Documentation

Guide complet (installation, captures de chaque écran, dépannage) : **guide 10** de MCIE Mail Server.

Projet MARTINS CIE — Debian 13 « trixie ».


## Aide et guides

Icône **Aide et guides** dans la barre de gauche, ou lien sur la page de connexion : page `/aide` avec le Manuel 3 et le Guide 10 en HTML et PDF (installés dans `/opt/mcie-webmail/guides`) et les questions fréquentes.
