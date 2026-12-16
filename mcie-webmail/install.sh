#!/bin/sh
# MCIE Webmail — installation ou mise à jour sur Debian 13 (de préférence sur le serveur MCIE Mail Server).
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
#   sudo sh install.sh                 installe / met à jour, configuration automatique depuis MCIE Mail Server
#   sudo sh install.sh --port 10445    port HTTPS du webmail
#   sudo sh install.sh --desinstaller  arrête et supprime le service (les données des utilisateurs sont gardées)
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST=/opt/mcie-webmail
CONF=/etc/mcie-webmail
DATA=/var/lib/mcie-webmail
PORT=""
case "${1:-}" in
	--port) PORT="${2:-}" ;;
	--desinstaller)
		systemctl disable --now mcie-webmail 2>/dev/null || true
		rm -f /etc/systemd/system/mcie-webmail.service /usr/local/bin/mcie-webmail
		rm -rf "$DEST"; systemctl daemon-reload
		echo "MCIE Webmail désinstallé (données conservées dans $DATA, configuration dans $CONF)."; exit 0 ;;
esac
[ "$(id -u)" = 0 ] || { echo "Lancez en administrateur : sudo sh install.sh"; exit 1; }
command -v python3 >/dev/null || apt-get install -y python3
VERSION=$(sed -n "s/^VERSION = '\(.*\)'/\1/p" "$SRC/mciewebmail/__init__.py")
echo "== MCIE Webmail $VERSION"
mkdir -p "$DEST" "$CONF" "$DATA/utilisateurs"
chmod 700 "$DATA" "$DATA/utilisateurs"
rm -rf "$DEST/mciewebmail.new"
cp -r "$SRC/mciewebmail" "$DEST/mciewebmail.new"
find "$DEST/mciewebmail.new" -name __pycache__ -type d -prune -exec rm -rf {} +
rm -rf "$DEST/mciewebmail"; mv "$DEST/mciewebmail.new" "$DEST/mciewebmail"
# Guides du webmail (page Aide et guides, accessible aussi depuis la connexion)
mkdir -p "$DEST/guides"; cp "$SRC"/docs/guide/*.pdf "$SRC"/docs/guide/*.html "$DEST/guides/" 2>/dev/null || true
chmod -R u=rwX,go=rX "$DEST"
printf '#!/bin/sh\nPYTHONPATH=%s exec /usr/bin/python3 -m mciewebmail "$@"\n' "$DEST" > /usr/local/bin/mcie-webmail
chmod 755 /usr/local/bin/mcie-webmail

# Configuration : suit MCIE Mail Server (ports IMAP 10993 / SMTP 10587 / Sieve 4190, nom, domaines, certificat)
if [ ! -f "$CONF/config.json" ]; then
	printf '{\n "suivre_mcie": true,\n "titre": "MCIE Webmail"\n}\n' > "$CONF/config.json"
fi
if [ -n "$PORT" ]; then
	python3 - "$CONF/config.json" "$PORT" <<'PY'
import json, sys
f, p = sys.argv[1], int(sys.argv[2]); c = json.load(open(f)); c['port'] = p; json.dump(c, open(f, 'w'), indent=1)
PY
fi
# Port « webmail » déclaré dans MCIE Mail Server : le pare-feu de MCIE l'ouvre et le portail affiche le lien
if command -v mc-email-admin >/dev/null 2>&1 && [ -f /etc/mc-email-admin/config.json ]; then
	python3 - "${PORT:-}" <<'PY'
import json, sys
f = '/etc/mc-email-admin/config.json'; c = json.load(open(f)); p = c.setdefault('ports', {})
if sys.argv[1]: p['webmail'] = int(sys.argv[1])
p.setdefault('webmail', 10445); json.dump(c, open(f, 'w'), ensure_ascii=False, indent=1)
PY
	echo "Configuration reprise de MCIE Mail Server."
else
	echo "MCIE Mail Server absent : réglez IMAP, SMTP et le certificat dans $CONF/config.json (voir LISEZ-MOI.md)."
fi
# Certificat : celui de l'administration MCIE (même nom de serveur) ; sinon certificat auto-signé du webmail
CRT=$(python3 -c "import sys; sys.path.insert(0,'$DEST'); from mciewebmail import config; c=config.charger(); print(c['cert'])")
if [ ! -f "$CRT" ]; then
	openssl req -x509 -newkey rsa:3072 -nodes -days 825 -subj "/CN=$(hostname -f 2>/dev/null || hostname)" \
		-keyout "$CONF/web.key" -out "$CONF/web.crt" 2>/dev/null
	chmod 600 "$CONF/web.key"
	python3 - "$CONF" <<'PY'
import json, sys
f = sys.argv[1] + '/config.json'; c = json.load(open(f)); c['cert'] = sys.argv[1] + '/web.crt'; c['cle'] = sys.argv[1] + '/web.key'; json.dump(c, open(f, 'w'), indent=1)
PY
	echo "Certificat auto-signé créé : $CONF/web.crt"
fi
cp "$SRC/mcie-webmail.service" /etc/systemd/system/mcie-webmail.service
systemctl daemon-reload
systemctl enable mcie-webmail >/dev/null 2>&1
systemctl restart mcie-webmail
sleep 2
P=$(/usr/local/bin/mcie-webmail --afficher-config | python3 -c "import json,sys; print(json.load(sys.stdin)['port'])")
if systemctl is-active --quiet mcie-webmail; then ETAT="actif"; else ETAT="ARRÊTÉ (journalctl -u mcie-webmail)"; fi
echo
echo "MCIE Webmail $VERSION : service $ETAT"
for ip in $(hostname -I); do case "$ip" in *:*) ;; *) echo "   → https://$ip:$P" ;; esac; done
echo "   Chaque utilisateur se connecte avec son adresse e-mail et le mot de passe de sa boîte."
