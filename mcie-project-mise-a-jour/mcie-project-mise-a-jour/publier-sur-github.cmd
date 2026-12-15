@echo off
REM Ajoute le dossier « outils » (certificat unique + anti-spam) au dépôt mcie-project/mcie-project et publie.
chcp 65001 >nul
cd /d "%~dp0"
if not exist "depot\.git" git clone https://github.com/mcie-project/mcie-project.git depot
cd depot
git pull
xcopy /E /I /Y "..\outils" "outils"
type "..\CHANGELOG-ajout.md" >> CHANGELOG.md
git add -A
git commit -m "outils 1.0.0 : certificat unique (Postfix, Dovecot, portail, webmail) et contrôle anti-spam SPF/DKIM/DMARC/PTR"
git push
pause
