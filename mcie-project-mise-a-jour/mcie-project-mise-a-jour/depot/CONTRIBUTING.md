# Contribuer à MCIE Mail

> **MCIE Mail pour Debian 13** « trixie ». Une **version pour Rocky Linux** est prévue prochainement (mêmes applications, adaptées à `dnf`, SELinux et `firewalld`).

Merci de votre intérêt ! MCIE Mail est un projet pour la communauté des administrateurs systèmes et réseaux.

Dépôt : https://github.com/mcie-project/mcie-mail · Issues : https://github.com/mcie-project/mcie-mail/issues

## Signaler un problème

1. Sur la machine concernée : `sudo mcie-reparer` (réparation générale), puis `sudo mcie-rapport`.
2. Ouvrez une *issue* en joignant le fichier `mcie-rapport-NOM-DATE.txt` (il ne contient **aucun mot de passe**, clé ni jeton) et décrivez :
   - ce que vous avez fait (ISO serveur / bureau, machine physique ou virtuelle, modèle) ;
   - ce que vous attendiez, ce qui s'est passé ;
   - l'annuaire utilisé (local, LDAP Synology, Active Directory).

## Proposer une modification

- Une branche par sujet ; des commits courts, en français.
- **Python 3 sans dépendance externe** pour `mcie-mail-server/mcemail` et `mcie-webmail/mciewebmail`.
- Scripts **sh POSIX** (`sh -n` doit passer) ; pas de bash spécifique dans les scripts lancés par l'ISO.
- Vérifications avant une demande de fusion :

```bash
python3 -m py_compile mcie-mail-server/mcemail/*.py mcie-webmail/mciewebmail/*.py
for f in mcie-mail-server/install.sh mcie-mail-server/systeme/*.sh mcie-mail-server/bureau/*.sh iso/*.sh iso/mcie/*.sh; do sh -n "$f"; done
```

- Documentation : modifiez les sources `docs/outils/sources/*.md` (et `docs/outils/annexes/*.md`), puis régénérez :
  `python3 docs/outils/construire.py mcie-mail-server && python3 docs/outils/annexe.py mcie-mail-server`.
- Sécurité : ne jamais écrire un mot de passe en clair dans un fichier, un journal ou un rapport ; toute saisie publique (webmail)
  passe par l'API interne de MCIE Mail Server (127.0.0.1).

## Version

Numérotation `MAJEUR.MINEUR.CORRECTIF` ; le kit ISO a son propre numéro de **révision** (`construire-iso.sh`).
