# Outils MCIE Mail

## `mcie-certificat-unique.sh` — un seul certificat et des e-mails qui n'arrivent plus en indésirables

À installer **sur le serveur mail** (Debian 13) :

```sh
wget https://raw.githubusercontent.com/mcie-project/mcie-project/main/outils/mcie-certificat-unique.sh
sudo sh mcie-certificat-unique.sh             # applique et contrôle
sudo sh mcie-certificat-unique.sh --verifier  # contrôle seul, ne modifie rien
```

### 1. Certificat unique
Le certificat Let's Encrypt du serveur (`/etc/letsencrypt/live/mail.<domaine>/`), ou à défaut celui de Postfix, devient le certificat de :

| Service | Port | Réglage |
|---|---|---|
| Postfix (SMTP) | 25, 465, 587 / 10025, 10465, 10587 | `smtpd_tls_cert_file`, `smtpd_tls_key_file` |
| Dovecot (IMAP) | 993 / 10993 | `/etc/dovecot/conf.d/99-mcie-certificat.conf` |
| Portail MCIE Mail Server (mc-email-admin) | 10999 | fichiers de certificat déjà utilisés par le portail (copie, droits conservés) |
| MCIE Webmail | 10445 | fichiers de certificat déjà utilisés par le webmail (copie, droits conservés) |

Les anciens fichiers sont sauvegardés dans `/var/backups/mcie-certificats/<date>/`. Les services sont relancés.
Un *deploy hook* Certbot (`/etc/letsencrypt/renewal-hooks/deploy/mcie-certificat-unique.sh`) recopie le certificat partout à chaque renouvellement. Commande installée : `mcie-certificat-unique`.

### 2. Délivrabilité (anti-spam)
Le script vérifie : enregistrement A du serveur, MX, DNS inverse (PTR) de l'adresse publique, nom annoncé par Postfix, SPF, DKIM (clé Rspamd ↔ DNS), DMARC. Il affiche les enregistrements exacts à créer chez le registraire.

Pour que les e-mails **du site WordPress** et **du NAS Synology** n'arrivent plus en indésirables, ils doivent partir par ce serveur (signés DKIM) :

* **WordPress (inframcie.fr)** — extension MCIE Webmail 1.4.5 ou plus, dans `wp-config.php` :
  ```php
  define( 'MWM_SITE_SMTP_USER', 'contact@inframcie.fr' );
  define( 'MWM_SITE_SMTP_PASS', 'mot de passe de la boîte contact@' );
  ```
* **Synology** — DSM › Panneau de configuration › Notification › E-mail › fournisseur SMTP personnalisé : serveur `mail.inframcie.fr`, port 587, STARTTLS, compte et expéditeur `contact@inframcie.fr`.

Journal : `/var/log/mcie-certificat-unique.log`.
