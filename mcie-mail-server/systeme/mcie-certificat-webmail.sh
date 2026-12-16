#!/bin/sh
# mcie-certificat-webmail : MCIE Webmail utilise le MÊME certificat TLS que MCIE Mail Server (Postfix / Dovecot)
# Projet MCIE Mail pour Debian 13 (version Rocky Linux prévue prochainement) — https://github.com/mcie-project/mcie-mail
#
#   sudo mcie-certificat-webmail                 applique : webmail = certificat de la messagerie (Let's Encrypt, vos fichiers ou auto-signé)
#   sudo mcie-certificat-webmail --portail-aussi le portail d'administration (10999) reçoit aussi ce certificat
#   sudo mcie-certificat-webmail --cert F --cle K  utilise ces fichiers pour la messagerie ET le webmail
#   sudo mcie-certificat-webmail --etat          compare les certificats servis (webmail, portail, SMTP, IMAPS) sans rien changer
#
# Fonctionne avec MCIE Mail Server 2.5.1 et plus, et MCIE Webmail 1.0.1 et plus. Une sauvegarde de la configuration
# du webmail est faite avant toute modification ; le renouvellement Let's Encrypt redémarre aussi le webmail.
set -u
MC_CONF=/etc/mc-email-admin/config.json
WM_CONF=/etc/mcie-webmail/config.json
HOOK=/etc/letsencrypt/renewal-hooks/deploy/mc-email
PORTAIL=0; ETAT=0; CERT=""; CLE=""
while [ $# -gt 0 ]; do
	case "$1" in
		--portail-aussi) PORTAIL=1 ;;
		--etat) ETAT=1 ;;
		--cert) shift; CERT="${1:-}" ;;
		--cle) shift; CLE="${1:-}" ;;
		-h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
		*) echo "Option inconnue : $1 (mcie-certificat-webmail --help)"; exit 1 ;;
	esac
	shift
done
[ "$(id -u)" = 0 ] || { echo "Lancez : sudo mcie-certificat-webmail"; exit 1; }
command -v openssl >/dev/null || apt-get install -y openssl >/dev/null 2>&1

val() { python3 -c "import json,sys
try: c=json.load(open('$1'))
except Exception: sys.exit(0)
v=c
for k in '$2'.split('.'):
    v=v.get(k,'') if isinstance(v,dict) else ''
print(v)" 2>/dev/null; }

empreinte_fichier() { openssl x509 -in "$1" -noout -fingerprint -sha256 2>/dev/null | cut -d= -f2; }
empreinte_port() { # port [starttls]
	if [ -n "${2:-}" ]; then
		echo | timeout 8 openssl s_client -connect "127.0.0.1:$1" -starttls "$2" -servername "${HOTE:-localhost}" 2>/dev/null | openssl x509 -noout -fingerprint -sha256 2>/dev/null | cut -d= -f2
	else
		echo | timeout 8 openssl s_client -connect "127.0.0.1:$1" -servername "${HOTE:-localhost}" 2>/dev/null | openssl x509 -noout -fingerprint -sha256 2>/dev/null | cut -d= -f2
	fi
}
sujet() { openssl x509 -in "$1" -noout -subject -enddate 2>/dev/null | tr '\n' ' '; }

HOTE=$(val "$MC_CONF" serveur.hostname); [ -n "$HOTE" ] || HOTE=$(hostname -f 2>/dev/null || hostname)
TLS=$(val "$MC_CONF" serveur.tls)
P_WEB=$(val "$MC_CONF" ports.webmail); P_WEB=${P_WEB:-10445}
P_ADM=$(val "$MC_CONF" ports.admin); P_ADM=${P_ADM:-10999}
P_SUB=$(val "$MC_CONF" ports.submission); P_SUB=${P_SUB:-10587}
P_IMAPS=$(val "$MC_CONF" ports.imaps); P_IMAPS=${P_IMAPS:-10993}

etat() {
	echo "== Certificats servis sur $HOTE"
	printf "  %-28s %s\n" "Messagerie SMTP ($P_SUB)" "$(empreinte_port "$P_SUB" smtp || true)"
	printf "  %-28s %s\n" "Messagerie IMAPS ($P_IMAPS)" "$(empreinte_port "$P_IMAPS" || true)"
	printf "  %-28s %s\n" "MCIE Webmail ($P_WEB)" "$(empreinte_port "$P_WEB" || true)"
	printf "  %-28s %s\n" "Portail admin ($P_ADM)" "$(empreinte_port "$P_ADM" || true)"
	a=$(empreinte_port "$P_IMAPS"); b=$(empreinte_port "$P_WEB")
	if [ -z "$a" ]; then echo "  => messagerie IMAPS injoignable sur $P_IMAPS : comparaison impossible (sudo mcie-reparer)."
	elif [ "$a" = "$b" ]; then echo "  => le webmail utilise le MÊME certificat que la messagerie."
	else echo "  => certificats DIFFÉRENTS (ou service arrêté) : lancez « sudo mcie-certificat-webmail »."; fi
}
[ "$ETAT" = 1 ] && { etat; exit 0; }

echo "== MCIE Mail : même certificat TLS pour MCIE Webmail"
# 1. certificat de la messagerie
if [ -n "$CERT" ] || [ -n "$CLE" ]; then
	[ -n "$CERT" ] && [ -n "$CLE" ] || { echo "ERREUR : --cert et --cle vont ensemble."; exit 1; }
	ORIGINE="fichiers fournis"
else
	case "$TLS" in
		letsencrypt) CERT=/etc/letsencrypt/live/$HOTE/fullchain.pem; CLE=/etc/letsencrypt/live/$HOTE/privkey.pem; ORIGINE="Let's Encrypt ($HOTE)" ;;
		fichier) CERT=$(val "$MC_CONF" serveur.cert); CLE=$(val "$MC_CONF" serveur.cle); ORIGINE="fichiers de MCIE Mail Server" ;;
		*) CERT=/etc/ssl/certs/ssl-cert-snakeoil.pem; CLE=/etc/ssl/private/ssl-cert-snakeoil.key; ORIGINE="auto-signé Debian (essais)" ;;
	esac
fi
[ -r "$CERT" ] || { echo "ERREUR : certificat introuvable : $CERT"; [ "$TLS" = letsencrypt ] && echo "Obtenez-le d'abord : sudo mcie-configurer-domaine --email-le VOTRE-ADRESSE"; exit 2; }
[ -r "$CLE" ] || { echo "ERREUR : clé privée introuvable : $CLE"; exit 2; }
# la clé correspond-elle au certificat ?
PC=$(openssl x509 -in "$CERT" -noout -pubkey 2>/dev/null | openssl sha256 | awk '{print $NF}')
PK=$(openssl pkey -in "$CLE" -pubout 2>/dev/null | openssl sha256 | awk '{print $NF}')
[ -n "$PC" ] && [ "$PC" = "$PK" ] || { echo "ERREUR : la clé privée ne correspond pas au certificat ($CERT / $CLE)."; exit 3; }
openssl x509 -in "$CERT" -noout -checkend 0 >/dev/null 2>&1 || echo "ATTENTION : ce certificat est EXPIRÉ."
echo "  Certificat : $ORIGINE"
echo "  $(sujet "$CERT")"

# 2. configuration du webmail (sauvegarde avant)
[ -d /opt/mcie-webmail ] || { echo "ERREUR : MCIE Webmail n'est pas installé (/opt/mcie-webmail)."; exit 4; }
mkdir -p /etc/mcie-webmail /var/backups/mcie
[ -f "$WM_CONF" ] && cp -p "$WM_CONF" "/var/backups/mcie/webmail-config-$(date +%Y%m%d-%H%M%S).json"
[ -f "$WM_CONF" ] || printf '{\n "suivre_mcie": true\n}\n' > "$WM_CONF"
python3 - "$WM_CONF" "$CERT" "$CLE" <<'PY'
import json, os, sys
fic, cert, cle = sys.argv[1:4]
c = json.load(open(fic, encoding='utf-8'))
c['cert'], c['cle'] = cert, cle
c['certificat'] = 'mcie'          # 1.0.2 et plus : suit automatiquement le certificat de MCIE Mail Server
tmp = fic + '.tmp'
with open(tmp, 'w', encoding='utf-8') as f:
    json.dump(c, f, ensure_ascii=False, indent=1)
os.chmod(tmp, 0o600); os.replace(tmp, fic)
PY
echo "  $WM_CONF : cert = $CERT"

# 3. portail (option)
if [ "$PORTAIL" = 1 ]; then
	cp -p /etc/mc-email-admin/web.crt "/var/backups/mcie/web.crt-$(date +%Y%m%d-%H%M%S)" 2>/dev/null
	cp -p /etc/mc-email-admin/web.key "/var/backups/mcie/web.key-$(date +%Y%m%d-%H%M%S)" 2>/dev/null
	install -m 644 "$CERT" /etc/mc-email-admin/web.crt && install -m 600 "$CLE" /etc/mc-email-admin/web.key
	echo "  portail d'administration : même certificat (copie dans /etc/mc-email-admin/web.crt)"
fi

# 4. renouvellement Let's Encrypt : le webmail (et le portail) suivent
if [ -d /etc/letsencrypt ]; then
	mkdir -p "$(dirname "$HOOK")"
	cat > "$HOOK" <<EOH
#!/bin/sh
# MCIE Mail : recharge les services après renouvellement du certificat (messagerie, webmail, portail).
systemctl reload postfix dovecot 2>/dev/null || true
$( [ "$PORTAIL" = 1 ] && echo "install -m 644 '$CERT' /etc/mc-email-admin/web.crt; install -m 600 '$CLE' /etc/mc-email-admin/web.key" )
systemctl restart mc-email-admin 2>/dev/null || true
systemctl restart mcie-webmail 2>/dev/null || true
EOH
	chmod 755 "$HOOK"
	echo "  renouvellement Let's Encrypt : redémarre aussi MCIE Webmail ($HOOK)"
fi

# 5. redémarrage et contrôle
systemctl restart mcie-webmail || { echo "ERREUR : mcie-webmail ne redémarre pas : journalctl -u mcie-webmail -n 30"; exit 5; }
[ "$PORTAIL" = 1 ] && systemctl restart mc-email-admin
sleep 3
ATTENDU=$(empreinte_fichier "$CERT"); SERVI=$(empreinte_port "$P_WEB")
if [ -n "$SERVI" ] && [ "$SERVI" = "$ATTENDU" ]; then
	echo "OK : MCIE Webmail (port $P_WEB) sert bien le certificat de la messagerie."
else
	echo "ATTENTION : le webmail ne sert pas encore ce certificat (servi : ${SERVI:-rien}). Voir : journalctl -u mcie-webmail -n 30"
fi
echo
etat
