# Téléchargements MCIE Mail 2.5.1

> **MCIE Mail pour Debian 13** « trixie ». Une **version pour Rocky Linux** est prévue prochainement (mêmes applications, adaptées à `dnf`, SELinux et `firewalld`).

| Fichier | Contenu | Installation |
|---|---|---|
| `mcie-mail-server-2.5.2-debian13.zip` | MCIE Mail Server : portail, bureau, commandes système (réparer, rapport, SSH, énergie, stockage), guides | `unzip … && cd mcie-mail-server-2.5.2 && sudo sh install.sh` |
| `mcie-webmail-1.0.2-debian13.zip` | MCIE Webmail | `unzip … && cd mcie-webmail-1.0.2 && sudo sh install.sh` |
| `mcie-mail-iso-kit-2.5.2-debian13.zip` | kit de création de l'ISO (révision 12) | `unzip … && sh mcie-mail-iso-kit-2.5.1/construire-iso.sh debian-13.X.0-amd64-netinst.iso` |
| `fabriquer-iso-sur-mail.sh` | création de l'ISO en une commande (kit inclus) | `sh fabriquer-iso-sur-mail.sh` |
| `configurer-mail-inframcie.sh` | domaine, Let's Encrypt, webmail, zone DNS | `sudo sh configurer-mail-inframcie.sh --email-le vous@gmail.com` |
| `mcie-schema-synology.zip` | schéma mail2 pour le Synology (script NAS v3) | voir l'annexe Synology (SSH) |
| `mcie-mail-2.5.2-debian13-documentation-pdf-html.zip` | toute la documentation | ouvrir `html/index.html` ou les PDF |

Vérifier : `sha256sum -c SHA256SUMS`. L'ISO elle-même est publiée dans les **Releases** du dépôt (voir `../iso/ISO-RELEASES.md`).

- `mcie-mail-2.5.2-debian13-applications-server-et-webmail.zip` : MCIE Mail Server 2.5.1 **et** MCIE Webmail 1.0.1 dans un seul zip (décompresser, puis `sudo sh install.sh` dans chaque dossier, serveur d'abord).

- `mcie-mail-2.5.2-debian13-guide-installation-mise-a-jour.zip` : guide d'installation et de mise à jour (PDF, HTML, Markdown).
- `RELEASE-v2.5.2.md` : notes de version 2.5.2 à coller dans la Release GitHub (fait automatiquement par `publier/publier-github`).
