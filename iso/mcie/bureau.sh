#!/bin/sh
# MCIE Mail Server — variante « bureau » de l'ISO (Xfce + Firefox ESR).
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
#   sh bureau.sh certificat [NOM-COMPLET]   avant install.sh : autorité locale MCIE + certificat de l'administration
#   sh bureau.sh bureau                     après install.sh : Firefox ouvre l'administration, sans alerte de certificat
set -u

CONF=/etc/mc-email-admin
PARTAGE=/usr/local/share/mcie
CA_CRT="$PARTAGE/mcie-ca.crt"

certificat() {
	HOTE="${1:-}"
	[ -f "$CONF/web.crt" ] && [ -f "$CONF/web.key" ] && { echo "Certificat d'administration déjà présent : conservé."; return 0; }
	mkdir -p "$CONF/ca" "$PARTAGE"
	chmod 700 "$CONF" "$CONF/ca"
	NOM=$(hostname -f 2>/dev/null || hostname)
	COURT=$(hostname -s 2>/dev/null || hostname)
	SAN="DNS:localhost,IP:127.0.0.1"
	for n in "$COURT" "$NOM" "$HOTE"; do
		[ -n "$n" ] && case ",$SAN," in *",DNS:$n,"*) ;; *) SAN="$SAN,DNS:$n" ;; esac
	done
	for ip in $(hostname -I 2>/dev/null); do
		case "$ip" in *:*) ;; *) SAN="$SAN,IP:$ip" ;; esac
	done
	T=$(mktemp -d)
	# 1. Autorité locale MCIE (10 ans), clé privée gardée par root
	openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -sha256 \
		-subj "/CN=Autorite locale MCIE Mail Server ($COURT)" \
		-addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
		-addext "keyUsage=critical,keyCertSign,cRLSign" \
		-keyout "$CONF/ca/mcie-ca.key" -out "$CONF/ca/mcie-ca.crt" 2>/dev/null || { rm -rf "$T"; return 1; }
	chmod 600 "$CONF/ca/mcie-ca.key"
	# 2. Certificat de l'administration (serveur, CA:FALSE) signé par l'autorité locale
	openssl req -new -newkey rsa:3072 -nodes -subj "/CN=$NOM" -keyout "$T/web.key" -out "$T/web.csr" 2>/dev/null || { rm -rf "$T"; return 1; }
	printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectAltName=%s\n' "$SAN" > "$T/ext.cnf"
	openssl x509 -req -in "$T/web.csr" -CA "$CONF/ca/mcie-ca.crt" -CAkey "$CONF/ca/mcie-ca.key" -CAcreateserial \
		-days 825 -sha256 -extfile "$T/ext.cnf" -out "$T/web.crt" 2>/dev/null || { rm -rf "$T"; return 1; }
	install -m 644 "$T/web.crt" "$CONF/web.crt"
	install -m 600 "$T/web.key" "$CONF/web.key"
	install -m 644 "$CONF/ca/mcie-ca.crt" "$CA_CRT"
	# Autorité reconnue aussi par le système (curl, wget…)
	if [ -d /usr/local/share/ca-certificates ]; then
		install -m 644 "$CA_CRT" /usr/local/share/ca-certificates/mcie-ca.crt
		update-ca-certificates >/dev/null 2>&1 || true
	fi
	rm -rf "$T"
	echo "Autorité locale MCIE créée ($CA_CRT) ; certificat d'administration pour : $SAN"
}

bureau() {
	PORT=$(mc-email-admin --ports 2>/dev/null | awk 'NR==1{print $1}')
	PORT=${PORT:-10999}
	# Nom complet (celui du certificat), sinon localhost
	NOM=$(hostname -f 2>/dev/null || true)
	case "$NOM" in *.*) ;; *) NOM=localhost ;; esac
	URL="https://$NOM:$PORT"
	WPORT=$(mc-email-admin --ports 2>/dev/null | awk '/Webmail/{print $1}')
	WURL="https://$NOM:${WPORT:-10445}"
	CERTS=""
	[ -f "$CA_CRT" ] && CERTS="\"Certificates\": { \"Install\": [\"$CA_CRT\"] },"
	POL=$(cat <<EOF
{
  "policies": {
    $CERTS
    "Homepage": { "URL": "$URL", "StartPage": "homepage", "Locked": false },
    "OverrideFirstRunPage": "",
    "OverridePostUpdatePage": "",
    "DisableTelemetry": true,
    "DisableFirefoxStudies": true,
    "NoDefaultBookmarks": true,
    "DisplayBookmarksToolbar": "always",
    "ManagedBookmarks": [
      { "toplevel_name": "MCIE Mail" },
      { "url": "$URL", "name": "MCIE Mail Server Administration" },
      { "url": "$URL/diagnostic", "name": "Diagnostic" },
      { "url": "$WURL", "name": "MCIE Webmail" },
      { "url": "file:///usr/share/doc/mcie-mail-server/", "name": "Guides MCIE Mail (PDF)" }
    ]
  }
}
EOF
)
	for d in /etc/firefox/policies /etc/firefox-esr/policies /usr/lib/firefox-esr/distribution; do
		mkdir -p "$d"
		printf '%s\n' "$POL" > "$d/policies.json"
		chmod 644 "$d/policies.json"
	done
	# Menu Applications › MCIE Mail (Administration, Webmail, Diagnostic, Guides), icônes, raccourcis sur le bureau
	# et fond d'écran MCIE Mail : tout est fait par mcie-bureau (installé par install.sh)
	if [ -x /usr/local/sbin/mcie-bureau ]; then
		/usr/local/sbin/mcie-bureau
		[ -x /usr/local/sbin/mcie-langue ] && /usr/local/sbin/mcie-langue
	else
		echo "mcie-bureau absent : menu et fond d'écran non installés (sudo sh install.sh de MCIE Mail Server, puis sudo mcie-bureau)."
	fi
	# Firefox ouvre l'administration à chaque ouverture de session
	mkdir -p /etc/xdg/autostart
	sed -e 's/^Categories=.*$//' /usr/share/applications/mcie-admin.desktop 2>/dev/null > /etc/xdg/autostart/mcie-admin.desktop \
		&& printf 'X-GNOME-Autostart-enabled=true\n' >> /etc/xdg/autostart/mcie-admin.desktop
	# Réseau : laisser NetworkManager gérer la carte configurée en DHCP par l'installateur, pour pouvoir régler
	# l'adresse IP en mode graphique (sinon : « appareil non géré »). Une adresse fixe déjà écrite est conservée.
	if command -v nmcli >/dev/null 2>&1 && grep -Eq '^[[:space:]]*iface[[:space:]]+[^l][^[:space:]]*[[:space:]]+inet[[:space:]]+dhcp' /etc/network/interfaces 2>/dev/null; then
		cp /etc/network/interfaces /etc/network/interfaces.avant-mcie
		sed -i -E '/^[[:space:]]*(allow-hotplug|auto)[[:space:]]+[^l]/s/^/# (NetworkManager) /; /^[[:space:]]*iface[[:space:]]+[^l][^[:space:]]*[[:space:]]+inet6?[[:space:]]+(dhcp|auto)/s/^/# (NetworkManager) /' /etc/network/interfaces
		echo "Réseau : carte DHCP confiée à NetworkManager (copie : /etc/network/interfaces.avant-mcie), effectif au prochain démarrage."
	fi
	echo "Bureau : Firefox ouvre $URL à l'ouverture de session ; menu Applications › MCIE Mail ; fond d'écran MCIE Mail."
}

case "${1:-}" in
	certificat) certificat "${2:-}" ;;
	bureau) bureau ;;
	*) echo "Usage : sh $0 certificat [NOM-COMPLET] | bureau"; exit 1 ;;
esac
