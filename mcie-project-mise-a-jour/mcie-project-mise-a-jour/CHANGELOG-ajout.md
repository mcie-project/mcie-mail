## 2026-12-15 — outils 1.0.0
- `outils/mcie-certificat-unique.sh` : un seul certificat pour Postfix, Dovecot, le portail MCIE Mail Server (10999) et MCIE Webmail (10445), recopié automatiquement à chaque renouvellement Let's Encrypt.
- Contrôle de délivrabilité : A, MX, PTR, HELO, SPF, DKIM (Rspamd), DMARC, avec les enregistrements DNS à créer.
- Envoi des e-mails du site WordPress et du NAS Synology par le serveur MCIE Mail (signés DKIM).
