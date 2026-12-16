#!/bin/sh
# mcie-mise-a-jour : met à jour MCIE Mail Server et MCIE Webmail depuis GitHub (profil mcie-project)
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
#
#   sudo mcie-mise-a-jour                 vérifie, télécharge, contrôle (SHA-256), sauvegarde et installe la dernière version
#   sudo mcie-mise-a-jour --verifier      indique seulement si une mise à jour existe
#   sudo mcie-mise-a-jour --oui           sans confirmation (utilisé par le portail)
#   sudo mcie-mise-a-jour --sans-webmail  ne met à jour que MCIE Mail Server
#   sudo mcie-mise-a-jour --depuis DOSSIER  installe depuis des zips déjà téléchargés (sans Internet)
#   sudo mcie-mise-a-jour --branche main  prend les fichiers du dossier telechargements/ de la branche (sans « Release »)
#
# Source : la dernière « Release » de github.com/mcie-project/mcie-mail (fichiers mcie-mail-server-*-debian13.zip,
# mcie-webmail-*-debian13.zip et SHA256SUMS) ; à défaut, le dossier telechargements/ de la branche main.
# La configuration (/etc/mc-email-admin, /etc/mcie-webmail) et les boîtes aux lettres ne sont jamais touchées.
set -u
DEPOT=mcie-project/mcie-mail
API=https://api.github.com/repos/$DEPOT/releases/latest
BRUT=https://raw.githubusercontent.com/$DEPOT
JOURNAL=/var/log/mcie-mise-a-jour.log
VERIFIER=0; OUI=0; WEBMAIL=1; DEPUIS=""; BRANCHE=""
case "${1:-}" in -h|--help) ;; *)
	# journal : on se relance une fois (avec tous les arguments) en copiant la sortie dans $JOURNAL
	if [ -z "${MCIE_MAJ_JOURNAL:-}" ] && [ "$(id -u)" = 0 ]; then
		R=$(mktemp); ( MCIE_MAJ_JOURNAL=1 sh "$0" "$@"; echo $? > "$R" ) 2>&1 | tee -a "$JOURNAL"
		c=$(cat "$R"); rm -f "$R"; exit "${c:-1}"
	fi ;;
esac
while [ $# -gt 0 ]; do
	case "$1" in
		--verifier) VERIFIER=1 ;;
		--oui|-y) OUI=1 ;;
		--sans-webmail) WEBMAIL=0 ;;
		--depuis) shift; DEPUIS="${1:-}" ;;
		--branche) shift; BRANCHE="${1:-main}" ;;
		-h|--help) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
		*) echo "Option inconnue : $1 (mcie-mise-a-jour --help)"; exit 1 ;;
	esac
	shift
done
[ "$(id -u)" = 0 ] || { echo "Lancez : sudo mcie-mise-a-jour"; exit 1; }
echo "== $(date '+%d/%m/%Y %H:%M') — MCIE Mail : mise à jour"

version_de() { sed -n "s/^VERSION = '\(.*\)'/\1/p" "$1" 2>/dev/null | head -n 1; }
plus_recente() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -n 1)" = "$1" ]; }
ACTUELLE=$(version_de /opt/mc-email-admin/mcemail/core.py); ACTUELLE=${ACTUELLE:-aucune}
W_ACTUELLE=$(version_de /opt/mcie-webmail/mciewebmail/__init__.py); W_ACTUELLE=${W_ACTUELLE:-aucune}
echo "Installé : MCIE Mail Server $ACTUELLE · MCIE Webmail $W_ACTUELLE"

TMP=$(mktemp -d /tmp/mcie-maj.XXXXXX); trap 'rm -rf "$TMP"' EXIT
telecharger() { # url fichier
	if command -v curl >/dev/null 2>&1; then curl -fsSL --retry 3 --connect-timeout 20 -o "$2" "$1"
	else wget -q --tries=3 --timeout=20 -O "$2" "$1"; fi
}

if [ -n "$DEPUIS" ]; then
	cp "$DEPUIS"/mcie-mail-server-*-debian13.zip "$DEPUIS"/SHA256SUMS "$TMP"/ 2>/dev/null
	cp "$DEPUIS"/mcie-webmail-*-debian13.zip "$TMP"/ 2>/dev/null
	TAG="(fichiers locaux)"
else
	SERVEUR=""; WEB=""; SOMMES=""; TAG=""
	if [ -z "$BRANCHE" ] && telecharger "$API" "$TMP/release.json"; then
		eval "$(python3 - "$TMP/release.json" <<'EOF'
import json, sys, shlex
r = json.load(open(sys.argv[1]))
print('TAG=%s' % shlex.quote(r.get('tag_name', '')))
for a in r.get('assets', []):
    n, u = a.get('name', ''), a.get('browser_download_url', '')
    if n.startswith('mcie-mail-server-') and n.endswith('-debian13.zip'): print('SERVEUR=%s' % shlex.quote(u))
    elif n.startswith('mcie-webmail-') and n.endswith('-debian13.zip'): print('WEB=%s' % shlex.quote(u))
    elif n == 'SHA256SUMS': print('SOMMES=%s' % shlex.quote(u))
EOF
)"
	fi
	if [ -z "$SERVEUR" ]; then
		B=${BRANCHE:-main}; TAG="branche $B"
		echo "Pas de Release avec les zips : utilisation de telechargements/ (branche $B)."
		telecharger "$BRUT/$B/telechargements/SHA256SUMS" "$TMP/SHA256SUMS" || { echo "ERREUR : GitHub injoignable (réseau, DNS ou proxy)."; exit 2; }
		ZS=$(awk '{print $2}' "$TMP/SHA256SUMS" | grep -E '^mcie-mail-server-.*-debian13\.zip$' | head -n 1)
		ZW=$(awk '{print $2}' "$TMP/SHA256SUMS" | grep -E '^mcie-webmail-.*-debian13\.zip$' | head -n 1)
		[ -n "$ZS" ] && SERVEUR="$BRUT/$B/telechargements/$ZS"
		[ -n "$ZW" ] && WEB="$BRUT/$B/telechargements/$ZW"
	else
		[ -n "$SOMMES" ] && telecharger "$SOMMES" "$TMP/SHA256SUMS"
	fi
	[ -n "$SERVEUR" ] || { echo "ERREUR : aucun zip MCIE Mail Server trouvé sur github.com/$DEPOT."; exit 2; }
	NOM_S=$(basename "$SERVEUR")
	DISPO=$(echo "$NOM_S" | sed -n 's/^mcie-mail-server-\(.*\)-debian13\.zip$/\1/p')
	echo "Disponible sur GitHub ($TAG) : MCIE Mail Server $DISPO"
	if ! plus_recente "$DISPO" "$ACTUELLE" && [ "$ACTUELLE" != aucune ]; then
		echo "MCIE Mail Server est à jour."
		[ "$VERIFIER" = 1 ] && exit 0
		WEBMAIL_SEUL=1
	fi
	[ "$VERIFIER" = 1 ] && { echo "Mise à jour disponible : $ACTUELLE -> $DISPO. Lancez : sudo mcie-mise-a-jour"; exit 10; }
	if [ "${WEBMAIL_SEUL:-0}" = 0 ]; then
		echo "Téléchargement de $NOM_S…"; telecharger "$SERVEUR" "$TMP/$NOM_S" || { echo "ERREUR de téléchargement."; exit 2; }
	fi
	if [ "$WEBMAIL" = 1 ] && [ -n "$WEB" ]; then
		echo "Téléchargement de $(basename "$WEB")…"; telecharger "$WEB" "$TMP/$(basename "$WEB")" || echo "Avertissement : webmail non téléchargé."
	fi
fi

# --- contrôle d'intégrité
if [ -s "$TMP/SHA256SUMS" ]; then
	( cd "$TMP" && for z in *.zip; do [ -f "$z" ] || continue; grep " $z\$" SHA256SUMS | sha256sum -c - || exit 3; done ) || { echo "ERREUR : somme SHA-256 incorrecte, installation annulée."; exit 3; }
	echo "Intégrité vérifiée (SHA-256)."
else
	echo "Avertissement : SHA256SUMS absent, intégrité non vérifiée."
fi
ls "$TMP"/*.zip >/dev/null 2>&1 || { echo "Rien à installer."; exit 0; }

if [ "$OUI" = 0 ]; then
	printf "Installer maintenant (sauvegarde automatique avant) ? [o/N] "; read -r r
	case "$r" in o|O|oui|OUI) ;; *) echo "Annulé."; exit 0 ;; esac
fi

# --- sauvegarde
mkdir -p /var/backups/mcie
SAUV=/var/backups/mcie/avant-maj-$(date +%Y%m%d-%H%M%S).tar.gz
tar -czf "$SAUV" /opt/mc-email-admin /opt/mcie-webmail /etc/mc-email-admin /etc/mcie-webmail 2>/dev/null
echo "Sauvegarde : $SAUV"

# --- installation (les install.sh conservent la configuration et font leur propre sauvegarde)
RC=0
for z in "$TMP"/mcie-mail-server-*-debian13.zip; do
	[ -f "$z" ] || continue
	(cd "$TMP" && unzip -q -o "$z")
	d=$(ls -d "$TMP"/mcie-mail-server-*/ | head -n 1)
	echo "== Installation de $(basename "$d")"
	(cd "$d" && sh install.sh) || RC=1
done
for z in "$TMP"/mcie-webmail-*-debian13.zip; do
	[ -f "$z" ] || continue
	(cd "$TMP" && unzip -q -o "$z")
	d=$(ls -d "$TMP"/mcie-webmail-*/ | head -n 1)
	echo "== Installation de $(basename "$d")"
	(cd "$d" && sh install.sh) || RC=1
done
echo
echo "Après : MCIE Mail Server $(version_de /opt/mc-email-admin/mcemail/core.py) · MCIE Webmail $(version_de /opt/mcie-webmail/mciewebmail/__init__.py)"
if [ "$RC" != 0 ]; then
	echo "ATTENTION : une installation a signalé une erreur. Retour arrière : sudo tar -xzf $SAUV -C / && sudo systemctl restart mc-email-admin mcie-webmail"
	echo "Puis : sudo mcie-reparer ; sudo mcie-rapport"
fi
exit $RC
