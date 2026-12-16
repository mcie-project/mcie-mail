# Où publier l'ISO MCIE Mail

L'ISO (`mcie-mail-2.5.1-debian-13-amd64-netinst.iso`, environ 1 Go) **ne va pas dans le dépôt** : GitHub refuse les fichiers de plus de 100 Mo
et le fichier `.gitignore` l'exclut. Publiez-la dans une **Release** :

1. Créez l'ISO (voir le README, § 4, ou le [Manuel 4](../docs/pdf/mcie-mail-manuel-4-creation-iso.pdf)) :
   `sh iso/construire-iso.sh debian-13.X.0-amd64-netinst.iso` → ISO + `.sha256`.
2. GitHub › **Releases › Draft a new release** › étiquette `v2.5.1` › titre « MCIE Mail 2.5.1 ».
3. Déposez l'ISO et son fichier `.sha256` dans « Attach binaries » (jusqu'à 2 Go par fichier), puis **Publish release**.
4. Lien permanent à mettre dans le README :
   `https://github.com/mcie-project/mcie-mail/releases/download/v2.5.1/mcie-mail-2.5.1-debian-13-amd64-netinst.iso`

Automatique : le workflow `.github/workflows/iso.yml` construit l'ISO et la joint à la Release quand vous poussez une étiquette `v*`
(`git tag v2.5.1 && git push origin v2.5.1`).

Vérifier une ISO téléchargée : `sha256sum -c mcie-mail-2.5.1-debian-13-amd64-netinst.iso.sha256`.


## Release v2.5.1 (correctif)

Joindre à la release `v2.5.1` : `mcie-mail-server-2.5.1-debian13.zip`, `mcie-webmail-1.0.1-debian13.zip`, `SHA256SUMS` (dossier `telechargements/`) et, quand elle est prête, l'ISO `mcie-mail-2.5.1-debian-13-amd64-netinst.iso`. Les serveurs installés la détectent avec `sudo mcie-mise-a-jour --verifier` ou **Aide › Mise à jour (GitHub)**. Les noms des zips doivent rester `mcie-mail-server-X.Y.Z-debian13.zip` et `mcie-webmail-X.Y.Z-debian13.zip`.
